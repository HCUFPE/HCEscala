from typing import List, Optional, Any
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from src.models.funcionario import Funcionario
from src.models.funcionario_lotacao import FuncionarioLotacao
from src.models.funcionario_ferias import FuncionarioFerias

class FuncionarioProvider:
    @staticmethod
    async def get_all(session: AsyncSession) -> List[Funcionario]:
        stmt = select(Funcionario).options(
            selectinload(Funcionario.cargo),
            selectinload(Funcionario.escala),
            selectinload(Funcionario.vinculo),
            selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.uorg),
            selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.posto),
            selectinload(Funcionario.ferias)
        ).order_by(Funcionario.nome)
        result = await session.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def get_by_id(session: AsyncSession, id: int) -> Optional[Funcionario]:
        stmt = select(Funcionario).options(
            selectinload(Funcionario.cargo),
            selectinload(Funcionario.escala),
            selectinload(Funcionario.vinculo),
            selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.uorg),
            selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.posto),
            selectinload(Funcionario.ferias)
        ).where(Funcionario.id == id)
        result = await session.execute(stmt)
        return result.scalars().first()

    @staticmethod
    async def get_by_matricula(session: AsyncSession, matricula: str) -> Optional[Funcionario]:
        stmt = select(Funcionario).options(
            selectinload(Funcionario.cargo),
            selectinload(Funcionario.escala),
            selectinload(Funcionario.vinculo)
        ).where(Funcionario.matricula == matricula)
        result = await session.execute(stmt)
        return result.scalars().first()

    @staticmethod
    async def create(session: AsyncSession, data: dict, login: str) -> Funcionario:
        from ..helpers.audit_helper import registrar_log, model_to_dict
        data['login'] = login
        novo = Funcionario(**data)
        session.add(novo)
        await session.flush()

        await registrar_log(
            session=session,
            usuario=login,
            tela="Colaboradores",
            tabela="funcionarios",
            operacao="INSERT",
            registro_id=novo.id,
            dados_anteriores=None,
            dados_posteriores=model_to_dict(novo)
        )
        await session.commit()
        await session.refresh(novo, ["cargo", "escala", "vinculo", "lotacoes", "ferias"])
        return novo

    @staticmethod
    async def update(session: AsyncSession, id: int, data: dict, login: str) -> Optional[Funcionario]:
        from ..helpers.audit_helper import registrar_log, model_to_dict
        antigo = await FuncionarioProvider.get_by_id(session, id)
        if not antigo:
            return None
        dados_ant = model_to_dict(antigo)

        data['login'] = login
        stmt = update(Funcionario).where(Funcionario.id == id).values(**data)
        await session.execute(stmt)
        await session.flush()

        atualizado = await FuncionarioProvider.get_by_id(session, id)
        dados_pos = model_to_dict(atualizado)

        await registrar_log(
            session=session,
            usuario=login,
            tela="Colaboradores",
            tabela="funcionarios",
            operacao="UPDATE",
            registro_id=id,
            dados_anteriores=dados_ant,
            dados_posteriores=dados_pos
        )
        await session.commit()
        return atualizado

    @staticmethod
    async def delete(session: AsyncSession, id: int) -> bool:
        from ..helpers.audit_helper import registrar_log, model_to_dict
        antigo = await FuncionarioProvider.get_by_id(session, id)
        dados_ant = model_to_dict(antigo) if antigo else None
        login = getattr(antigo, "login", "sistema") if antigo else "sistema"

        stmt = delete(Funcionario).where(Funcionario.id == id)
        result = await session.execute(stmt)
        await session.flush()

        if result.rowcount > 0:
            await registrar_log(
                session=session,
                usuario=login,
                tela="Colaboradores",
                tabela="funcionarios",
                operacao="DELETE",
                registro_id=id,
                dados_anteriores=dados_ant,
                dados_posteriores=None
            )
        await session.commit()
        return result.rowcount > 0

    @staticmethod
    async def add_lotacao(session: AsyncSession, funcionario_id: int, data: dict, login: str) -> FuncionarioLotacao:
        data['funcionario_id'] = funcionario_id
        data['login'] = login
        
        # Sincroniza uorg_id a partir de unidade_id se fornecido
        uorg_val = data.get('uorg_id') or data.get('unidade_id')
        if uorg_val:
            data['uorg_id'] = int(uorg_val)
            
        # Remover campos extras e propriedades antes de instanciar o modelo SQLAlchemy
        data.pop('unidade_id', None)
        data.pop('uorg', None)
        data.pop('unidade', None)
        data.pop('posto', None)

        nova_lotacao = FuncionarioLotacao(**data)
        session.add(nova_lotacao)
        await session.commit()
        await session.refresh(nova_lotacao, ["uorg", "posto"])
        return nova_lotacao

    @staticmethod
    async def update_lotacao(session: AsyncSession, id: int, data: dict, login: str) -> Optional[FuncionarioLotacao]:
        data['login'] = login
        
        # Sincroniza uorg_id se fornecido
        if 'uorg_id' in data or 'unidade_id' in data:
            uorg_val = data.get('uorg_id') or data.get('unidade_id')
            data['uorg_id'] = int(uorg_val) if uorg_val else None
            
        data.pop('unidade_id', None)
        data.pop('uorg', None)
        data.pop('unidade', None)
        data.pop('posto', None)

        stmt = update(FuncionarioLotacao).where(FuncionarioLotacao.id == id).values(**data)
        await session.execute(stmt)
        await session.commit()
        
        # Carregar com relacionamentos
        res = await session.execute(
            select(FuncionarioLotacao).options(
                selectinload(FuncionarioLotacao.uorg),
                selectinload(FuncionarioLotacao.posto)
            ).where(FuncionarioLotacao.id == id)
        )
        return res.scalars().first()

    @staticmethod
    async def remove_lotacao(session: AsyncSession, id: int) -> bool:
        stmt = delete(FuncionarioLotacao).where(FuncionarioLotacao.id == id)
        result = await session.execute(stmt)
        await session.commit()
        return result.rowcount > 0

    @staticmethod
    async def ajustar_inicio_lotacoes_abertas(session: AsyncSession, nova_data_inicio: str, login: str) -> int:
        from datetime import datetime, date
        dt_obj = date.fromisoformat(nova_data_inicio) if isinstance(nova_data_inicio, str) else nova_data_inicio
        stmt = (
            update(FuncionarioLotacao)
            .where(FuncionarioLotacao.data_fim.is_(None))
            .values(
                data_inicio=dt_obj,
                login=login,
                data_alteracao=datetime.now()
            )
        )
        result = await session.execute(stmt)
        await session.commit()
        return result.rowcount

    @staticmethod
    async def _sincronizar_ferias_grades(
        session: AsyncSession,
        funcionario_id: int,
        old_ini: Optional[Any] = None,
        old_fim: Optional[Any] = None,
        new_ini: Optional[Any] = None,
        new_fim: Optional[Any] = None
    ) -> None:
        """
        Sincroniza automaticamente as grades mensais do colaborador quando um período de férias
        é inserido, alterado ou removido:
        - Remove marcações 'FE' de datas do período anterior que deixaram de estar em qualquer período de férias vigente;
        - Insere/atualiza 'FE' em todas as datas compreendidas nos períodos de férias vigentes.
        """
        import calendar
        from datetime import date
        from src.models.grade import Grade, GradeDia

        def _to_date(val: Any) -> Optional[date]:
            if not val:
                return None
            if isinstance(val, date):
                return val
            return date.fromisoformat(str(val)[:10])

        d_old_ini = _to_date(old_ini)
        d_old_fim = _to_date(old_fim)
        d_new_ini = _to_date(new_ini)
        d_new_fim = _to_date(new_fim)

        # Buscar todos os períodos de férias vigentes atuais do colaborador após a operação
        stmt_ferias = select(FuncionarioFerias).where(FuncionarioFerias.funcionario_id == funcionario_id)
        res_ferias = await session.execute(stmt_ferias)
        todas_ferias = res_ferias.scalars().all()

        def _esta_em_ferias(dt: date) -> bool:
            for f in todas_ferias:
                fi = _to_date(f.data_inicio)
                ff = _to_date(f.data_fim)
                if fi and ff and fi <= dt <= ff:
                    return True
            return False

        stmt_grades = (
            select(Grade)
            .options(selectinload(Grade.dias))
            .where(Grade.funcionario_id == funcionario_id)
            .execution_options(populate_existing=True)
        )
        res_grades = await session.execute(stmt_grades)
        for grade in res_grades.scalars().all():
            _, last_day = calendar.monthrange(grade.ano, grade.mes)
            m_start = date(grade.ano, grade.mes, 1)
            m_end = date(grade.ano, grade.mes, last_day)

            intercepta_old = bool(d_old_ini and d_old_fim and d_old_ini <= m_end and d_old_fim >= m_start)
            intercepta_new = bool(d_new_ini and d_new_fim and d_new_ini <= m_end and d_new_fim >= m_start)
            if not (intercepta_old or intercepta_new):
                continue

            dias_map = {d.dia: d for d in grade.dias}
            for d_num in range(1, last_day + 1):
                d_dt = date(grade.ano, grade.mes, d_num)
                em_ferias_agora = _esta_em_ferias(d_dt)
                estava_no_antigo = bool(d_old_ini and d_old_fim and d_old_ini <= d_dt <= d_old_fim)

                if em_ferias_agora:
                    if d_dt.weekday() == 6:
                        # Não colocar FE no domingo; remove marcação FE legada se existir
                        if d_num in dias_map:
                            sig_atual = (dias_map[d_num].legenda_sigla or "").strip().upper()
                            if sig_atual in ("FE", "FERIAS", "FÉRIAS") or sig_atual.startswith("FE"):
                                await session.delete(dias_map[d_num])
                        continue
                    if d_num in dias_map:
                        dias_map[d_num].legenda_sigla = "FE"
                        dias_map[d_num].escala_id = None
                        dias_map[d_num].descricao = "Férias"
                    else:
                        novo_gd = GradeDia(
                            grade_id=grade.id,
                            dia=d_num,
                            escala_id=None,
                            legenda_sigla="FE",
                            descricao="Férias"
                        )
                        grade.dias.append(novo_gd)
                        dias_map[d_num] = novo_gd
                elif estava_no_antigo and d_num in dias_map:
                    sig_atual = (dias_map[d_num].legenda_sigla or "").strip().upper()
                    if sig_atual in ("FE", "FERIAS", "FÉRIAS") or sig_atual.startswith("FE"):
                        await session.delete(dias_map[d_num])
            await session.flush()
            session.expire(grade, ["dias"])

        # Se foi inserido/atualizado um novo período (d_new_ini..d_new_fim) e o colaborador possui lotação ativa,
        # garante que exista Grade materializada com 'FE' para os meses abrangidos pelas novas férias
        if d_new_ini and d_new_fim:
            stmt_lot = select(FuncionarioLotacao).where(
                FuncionarioLotacao.funcionario_id == funcionario_id,
                FuncionarioLotacao.data_fim.is_(None)
            )
            lots_ativas = (await session.execute(stmt_lot)).scalars().all()
            if lots_ativas:
                lot_principal = lots_ativas[0]
                target_uorg = lot_principal.uorg_id or lot_principal.unidade_id
                if target_uorg:
                    cur_y, cur_m = d_new_ini.year, d_new_ini.month
                    end_y, end_m = d_new_fim.year, d_new_fim.month
                    while (cur_y, cur_m) <= (end_y, end_m):
                        stmt_g_check = select(Grade).where(
                            Grade.funcionario_id == funcionario_id,
                            Grade.uorg_id == target_uorg,
                            Grade.mes == cur_m,
                            Grade.ano == cur_y
                        )
                        g_exist = (await session.execute(stmt_g_check)).scalars().first()
                        if not g_exist:
                            _, m_last = calendar.monthrange(cur_y, cur_m)
                            nova_g = Grade(
                                funcionario_id=funcionario_id,
                                uorg_id=target_uorg,
                                posto_id=lot_principal.posto_id,
                                mes=cur_m,
                                ano=cur_y,
                                status="Rascunho",
                                observacao="Férias sincronizadas automaticamente da Fonte Única (DIVGP)",
                                login="sistema"
                            )
                            for d_num in range(1, m_last + 1):
                                d_dt = date(cur_y, cur_m, d_num)
                                if _esta_em_ferias(d_dt) and d_dt.weekday() != 6:
                                    nova_g.dias.append(GradeDia(dia=d_num, legenda_sigla="FE", descricao="Férias"))
                            session.add(nova_g)
                            await session.flush()
                        if cur_m == 12:
                            cur_m = 1
                            cur_y += 1
                        else:
                            cur_m += 1

    @staticmethod
    async def add_ferias(session: AsyncSession, funcionario_id: int, data: dict, login: str) -> FuncionarioFerias:
        from ..helpers.audit_helper import registrar_log, model_to_dict

        data['funcionario_id'] = funcionario_id
        data['login'] = login
        novas_ferias = FuncionarioFerias(**data)
        session.add(novas_ferias)
        await session.flush()

        await FuncionarioProvider._sincronizar_ferias_grades(
            session=session,
            funcionario_id=funcionario_id,
            new_ini=novas_ferias.data_inicio,
            new_fim=novas_ferias.data_fim
        )

        try:
            await registrar_log(
                session=session,
                usuario=login,
                tela="Colaboradores (Férias)",
                tabela="funcionarios_ferias",
                operacao="INSERT",
                registro_id=novas_ferias.id,
                dados_anteriores=None,
                dados_posteriores=model_to_dict(novas_ferias)
            )
        except Exception as e_audit:
            print(f"Aviso ao registrar log de auditoria de férias (INSERT): {e_audit}")

        await session.commit()
        return novas_ferias

    @staticmethod
    async def update_ferias(session: AsyncSession, funcionario_id: int, id: int, data: dict, login: str) -> Optional[FuncionarioFerias]:
        from ..helpers.audit_helper import registrar_log, model_to_dict

        res = await session.execute(
            select(FuncionarioFerias).where(
                FuncionarioFerias.id == id,
                FuncionarioFerias.funcionario_id == funcionario_id
            )
        )
        ferias_obj = res.scalars().first()
        if not ferias_obj:
            return None

        dados_ant = model_to_dict(ferias_obj)
        old_ini = ferias_obj.data_inicio
        old_fim = ferias_obj.data_fim

        if "data_inicio" in data and data["data_inicio"] is not None:
            ferias_obj.data_inicio = data["data_inicio"]
        if "data_fim" in data and data["data_fim"] is not None:
            ferias_obj.data_fim = data["data_fim"]
        if "origem_dados" in data and data["origem_dados"]:
            ferias_obj.origem_dados = data["origem_dados"]
        if "lote_importacao" in data:
            ferias_obj.lote_importacao = data["lote_importacao"]
        if "observacao" in data:
            ferias_obj.observacao = data["observacao"]
        ferias_obj.login = login
        await session.flush()

        await FuncionarioProvider._sincronizar_ferias_grades(
            session=session,
            funcionario_id=funcionario_id,
            old_ini=old_ini,
            old_fim=old_fim,
            new_ini=ferias_obj.data_inicio,
            new_fim=ferias_obj.data_fim
        )

        try:
            await registrar_log(
                session=session,
                usuario=login,
                tela="Colaboradores (Férias)",
                tabela="funcionarios_ferias",
                operacao="UPDATE",
                registro_id=ferias_obj.id,
                dados_anteriores=dados_ant,
                dados_posteriores=model_to_dict(ferias_obj)
            )
        except Exception as e_audit:
            print(f"Aviso ao registrar log de auditoria de férias (UPDATE): {e_audit}")

        await session.commit()
        await session.refresh(ferias_obj)
        return ferias_obj

    @staticmethod
    async def remove_ferias(session: AsyncSession, id: int, login: str = "sistema") -> bool:
        from ..helpers.audit_helper import registrar_log, model_to_dict

        res = await session.execute(select(FuncionarioFerias).where(FuncionarioFerias.id == id))
        ferias_obj = res.scalars().first()
        if not ferias_obj:
            return False

        dados_ant = model_to_dict(ferias_obj)
        func_id = ferias_obj.funcionario_id
        old_ini = ferias_obj.data_inicio
        old_fim = ferias_obj.data_fim

        stmt = delete(FuncionarioFerias).where(FuncionarioFerias.id == id)
        result = await session.execute(stmt)
        await session.flush()

        await FuncionarioProvider._sincronizar_ferias_grades(
            session=session,
            funcionario_id=func_id,
            old_ini=old_ini,
            old_fim=old_fim
        )

        try:
            await registrar_log(
                session=session,
                usuario=login,
                tela="Colaboradores (Férias)",
                tabela="funcionarios_ferias",
                operacao="DELETE",
                registro_id=id,
                dados_anteriores=dados_ant,
                dados_posteriores=None
            )
        except Exception as e_audit:
            print(f"Aviso ao registrar log de auditoria de férias (DELETE): {e_audit}")

        await session.commit()
        return result.rowcount > 0

    @staticmethod
    async def get_ferias_consolidado(
        session: AsyncSession,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        uorg_id: Optional[int] = None,
        search: Optional[str] = None,
        origem_dados: Optional[str] = None
    ) -> List[dict]:
        """
        Consulta a Fonte Única de Dados de Férias (funcionarios_ferias) com informações do colaborador,
        lotação, origem oficial do registro, responsável pela atualização e status de sincronização com a escala.
        """
        import calendar
        from datetime import date
        from sqlalchemy import and_, or_
        from src.models.grade import Grade

        stmt = (
            select(FuncionarioFerias)
            .options(
                selectinload(FuncionarioFerias.funcionario).selectinload(Funcionario.cargo),
                selectinload(FuncionarioFerias.funcionario).selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.uorg),
                selectinload(FuncionarioFerias.funcionario).selectinload(Funcionario.lotacoes).selectinload(FuncionarioLotacao.posto)
            )
            .order_by(FuncionarioFerias.data_inicio.desc(), FuncionarioFerias.id.desc())
        )

        if mes and ano:
            _, last_day = calendar.monthrange(ano, mes)
            start_m = date(ano, mes, 1)
            end_m = date(ano, mes, last_day)
            stmt = stmt.where(
                and_(
                    FuncionarioFerias.data_inicio <= end_m,
                    FuncionarioFerias.data_fim >= start_m
                )
            )
        elif ano:
            stmt = stmt.where(
                and_(
                    FuncionarioFerias.data_inicio <= date(ano, 12, 31),
                    FuncionarioFerias.data_fim >= date(ano, 1, 1)
                )
            )

        if origem_dados and origem_dados != "TODOS":
            stmt = stmt.where(FuncionarioFerias.origem_dados == origem_dados)

        res = await session.execute(stmt)
        registros = res.scalars().all()

        # Verificar grades existentes para status de sincronização
        func_ids = list({f.funcionario_id for f in registros})
        grades_por_func = {}
        if func_ids:
            stmt_g = select(Grade).options(selectinload(Grade.dias)).where(Grade.funcionario_id.in_(func_ids))
            for g in (await session.execute(stmt_g)).scalars().all():
                grades_por_func.setdefault(g.funcionario_id, []).append(g)

        itens = []
        for fer in registros:
            func = fer.funcionario
            if not func:
                continue

            if search and search.strip():
                term = search.strip().lower()
                if term not in (func.nome or "").lower() and term not in (func.matricula or "").lower():
                    continue

            lots_ativas = [l for l in (func.lotacoes or []) if l.data_fim is None] or (func.lotacoes or [])
            lot_principal = lots_ativas[0] if lots_ativas else None
            func_uorg_id = (lot_principal.uorg_id or lot_principal.unidade_id) if lot_principal else None

            if uorg_id and func_uorg_id != uorg_id:
                if not any((l.uorg_id or l.unidade_id) == uorg_id for l in (func.lotacoes or [])):
                    continue

            uorg_nome = lot_principal.uorg.nome if (lot_principal and lot_principal.uorg) else "Sem Lotação"
            posto_nome = lot_principal.posto.nome if (lot_principal and lot_principal.posto) else "Geral"

            # Verificar se as grades do(s) mês(es) das férias possuem 'FE' sincronizado
            f_grades = grades_por_func.get(func.id, [])
            grade_sincronizada = False
            for g in f_grades:
                if (g.ano, g.mes) >= (fer.data_inicio.year, fer.data_inicio.month) and (g.ano, g.mes) <= (fer.data_fim.year, fer.data_fim.month):
                    if any((d.legenda_sigla or "").strip().upper() == "FE" for d in g.dias):
                        grade_sincronizada = True
                        break

            dias_total = (fer.data_fim - fer.data_inicio).days + 1 if (fer.data_inicio and fer.data_fim) else 0
            itens.append({
                "id": fer.id,
                "funcionario_id": func.id,
                "matricula": func.matricula,
                "nome": func.nome,
                "cargo": func.cargo.nome if func.cargo else "-",
                "uorg_id": func_uorg_id,
                "uorg_nome": uorg_nome,
                "posto_nome": posto_nome,
                "data_inicio": fer.data_inicio.isoformat(),
                "data_fim": fer.data_fim.isoformat(),
                "dias_total": dias_total,
                "origem_dados": getattr(fer, "origem_dados", None) or "CADASTRO_DIVGP",
                "lote_importacao": getattr(fer, "lote_importacao", None),
                "observacao": getattr(fer, "observacao", None),
                "login": fer.login,
                "data_alteracao": fer.data_alteracao.isoformat() if fer.data_alteracao else None,
                "grade_sincronizada": grade_sincronizada
            })
        return itens

    @staticmethod
    async def importar_ferias_controlado(
        session: AsyncSession,
        registros: List[dict],
        login: str,
        origem_dados: str = "IMPORTACAO_PLANILHA",
        lote_importacao: Optional[str] = None,
        apenas_validar: bool = False
    ) -> dict:
        """
        Processo controlado de importação de férias na Fonte Única (funcionarios_ferias)
        com pré-validação de matrícula/SIAPE, datas e sobreposição, além de atualização
        automática das escalas dos colaboradores afetados.
        """
        from datetime import date, datetime
        from ..helpers.audit_helper import registrar_log

        res_funcs = await session.execute(select(Funcionario).options(selectinload(Funcionario.ferias)))
        funcs_by_mat = {}
        for f in res_funcs.scalars().all():
            m_clean = (f.matricula or "").strip()
            funcs_by_mat[m_clean] = f
            if m_clean.startswith("99") and m_clean.endswith("26") and len(m_clean) > 4:
                funcs_by_mat[m_clean[2:-2]] = f

        def _parse_date_flex(val: Any) -> Optional[date]:
            if not val:
                return None
            if isinstance(val, date):
                return val
            s = str(val).strip()[:10]
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    return datetime.strptime(s, fmt).date()
                except ValueError:
                    continue
            return None

        lote_id = lote_importacao or f"LOTE-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        validos = []
        erros = []
        inseridos = 0
        atualizados = 0

        for idx, item in enumerate(registros, start=1):
            mat_raw = str(item.get("matricula") or "").strip()
            if mat_raw.startswith("99") and mat_raw.endswith("26") and len(mat_raw) > 4:
                mat_raw = mat_raw[2:-2]
            dt_ini = _parse_date_flex(item.get("data_inicio"))
            dt_fim = _parse_date_flex(item.get("data_fim"))
            obs = str(item.get("observacao") or "").strip() or None

            if not mat_raw:
                erros.append({"linha": idx, "matricula": "-", "erro": "Matrícula/SIAPE não informada."})
                continue

            func = funcs_by_mat.get(mat_raw)
            if not func:
                erros.append({"linha": idx, "matricula": mat_raw, "erro": f"Colaborador com matrícula '{mat_raw}' não encontrado no cadastro."})
                continue

            if not dt_ini or not dt_fim:
                erros.append({"linha": idx, "matricula": mat_raw, "nome": func.nome, "erro": "Data de início ou data de fim inválida (use DD/MM/AAAA ou AAAA-MM-DD)."})
                continue

            if dt_ini > dt_fim:
                erros.append({"linha": idx, "matricula": mat_raw, "nome": func.nome, "erro": f"Data inicial ({dt_ini.strftime('%d/%m/%Y')}) maior que data final ({dt_fim.strftime('%d/%m/%Y')})."})
                continue

            # Verificar se já existe registro idêntico ou sobreposto para atualizar em vez de duplicar
            sobreposto = next(
                (ef for ef in (func.ferias or []) if ef.data_inicio <= dt_fim and ef.data_fim >= dt_ini),
                None
            )
            acao_prevista = "ATUALIZAR" if sobreposto else "INSERIR"
            validos.append({
                "linha": idx,
                "funcionario_id": func.id,
                "matricula": func.matricula,
                "nome": func.nome,
                "data_inicio": dt_ini.isoformat(),
                "data_fim": dt_fim.isoformat(),
                "dias_total": (dt_fim - dt_ini).days + 1,
                "acao": acao_prevista,
                "observacao": obs
            })

            if not apenas_validar:
                if sobreposto:
                    old_i, old_f = sobreposto.data_inicio, sobreposto.data_fim
                    sobreposto.data_inicio = dt_ini
                    sobreposto.data_fim = dt_fim
                    sobreposto.origem_dados = origem_dados
                    sobreposto.lote_importacao = lote_id
                    if obs:
                        sobreposto.observacao = obs
                    sobreposto.login = login
                    await session.flush()
                    await FuncionarioProvider._sincronizar_ferias_grades(
                        session, func.id, old_ini=old_i, old_fim=old_f, new_ini=dt_ini, new_fim=dt_fim
                    )
                    atualizados += 1
                else:
                    novo_f = FuncionarioFerias(
                        funcionario_id=func.id,
                        data_inicio=dt_ini,
                        data_fim=dt_fim,
                        origem_dados=origem_dados,
                        lote_importacao=lote_id,
                        observacao=obs or f"Importado via processo controlado ({lote_id})",
                        login=login
                    )
                    session.add(novo_f)
                    func.ferias.append(novo_f)
                    await session.flush()
                    await FuncionarioProvider._sincronizar_ferias_grades(
                        session, func.id, new_ini=dt_ini, new_fim=dt_fim
                    )
                    inseridos += 1

        if not apenas_validar and (inseridos > 0 or atualizados > 0):
            await registrar_log(
                session=session,
                usuario=login,
                tela="Central de Férias DIVGP",
                tabela="funcionarios_ferias",
                operacao="IMPORTACAO_LOTE_FERIAS",
                registro_id=lote_id,
                dados_anteriores=None,
                dados_posteriores={
                    "lote_importacao": lote_id,
                    "origem_dados": origem_dados,
                    "inseridos": inseridos,
                    "atualizados": atualizados,
                    "total_erros": len(erros)
                }
            )
            await session.commit()

        return {
            "apenas_validar": apenas_validar,
            "lote_importacao": lote_id,
            "origem_dados": origem_dados,
            "total_recebidos": len(registros),
            "total_validos": len(validos),
            "total_erros": len(erros),
            "inseridos": inseridos,
            "atualizados": atualizados,
            "validos": validos,
            "erros": erros
        }

    @staticmethod
    async def ressincronizar_todas_ferias_grades(
        session: AsyncSession,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        uorg_id: Optional[int] = None
    ) -> dict:
        """
        Força a sincronização de todos os períodos da Fonte Única de Férias com as grades de escala,
        garantindo reflexo funcional imediato dos dias 'FE' nas escalas.
        """
        import calendar
        from datetime import date
        from sqlalchemy import and_

        stmt = select(FuncionarioFerias)
        if mes and ano:
            _, last_day = calendar.monthrange(ano, mes)
            stmt = stmt.where(
                and_(
                    FuncionarioFerias.data_inicio <= date(ano, mes, last_day),
                    FuncionarioFerias.data_fim >= date(ano, mes, 1)
                )
            )
        res = await session.execute(stmt)
        ferias_list = res.scalars().all()
        sincronizados = 0
        for fer in ferias_list:
            await FuncionarioProvider._sincronizar_ferias_grades(
                session=session,
                funcionario_id=fer.funcionario_id,
                new_ini=fer.data_inicio,
                new_fim=fer.data_fim
            )
            sincronizados += 1
        await session.commit()
        return {
            "message": f"Sincronização concluída: {sincronizados} período(s) de férias refletido(s) automaticamente nas grades de escala.",
            "total_sincronizados": sincronizados
        }

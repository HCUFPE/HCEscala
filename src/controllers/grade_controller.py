from typing import Optional, List, Dict, Any
import calendar
from datetime import date, datetime
from fastapi import HTTPException
from sqlalchemy import select, and_, extract
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.providers.grade_provider import GradeProvider
from src.providers.funcionario_provider import FuncionarioProvider
from src.providers.gerencia_provider import GerenciaProvider
from src.models.grade import Grade
from src.models.feriado import Feriado
from src.models.escala import Escala
from src.models.legenda import Legenda
from src.helpers.audit_helper import registrar_log

import unicodedata

def _normalize_text(text: str) -> str:
    if not text:
        return ""
    nfkd = unicodedata.normalize('NFKD', text)
    return "".join([c for c in nfkd if not unicodedata.combining(c)]).upper().strip()

def _is_cargo_medico(nome: str) -> bool:
    norm = _normalize_text(nome)
    return "MEDICO" in norm

def _is_cargo_assistencial(nome: str) -> bool:
    norm = _normalize_text(nome)
    # Lista abrangente normalizada sem acentos
    assistenciais = [
        "ENFERMEIR",
        "TEC. ENFERMAGEM",
        "TEC ENFERMAGEM",
        "TEC. DE ENFERMAGEM",
        "TEC DE ENFERMAGEM",
        "TEC. EM ENFERMAGEM",
        "TEC EM ENFERMAGEM",
        "TECNICO EM ENFERMAGEM",
        "TECNICO DE ENFERMAGEM",
        "TECNICO ENFERMAGEM",
        "AUXILIAR DE ENFERMAGEM",
        "AUXILIAR EM ENFERMAGEM",
        "AUXILIAR ENFERMAGEM",
        "ENFERMAGEM",
        "FISIOTERAP",
        "MEDICO",
        "ODONTOLOG",
        "DENTISTA",
        "PSICOLOG",
        "NUTRICION",
        "FONOAUDIOLOG",
        "TERAPEUTA OCUPACIONAL",
        "ASSISTENTE SOCIAL",
        "BIOMEDIC",
        "FARMACEUTIC",
        "BIOLOGO",
        "TERAPIA OCUPACIONAL",
        "TECNICO EM RADIOLOGIA",
        "TECNICO DE RADIOLOGIA",
        "RADIOLOGIA",
        "TECNICO EM NUTRICAO",
        "TECNICO DE NUTRICAO",
        "TECNICO EM FARMACIA",
        "TECNICO DE FARMACIA",
        "TECNICO EM ANALISES CLINICAS",
        "TECNICO DE ANALISES CLINICAS",
        "TECNICO EM LABORATORIO",
        "TECNICO DE LABORATORIO"
    ]
    return any(a in norm for a in assistenciais)

class GradeController:
    @staticmethod
    async def _validar_bloqueio_ferias(
        session: AsyncSession,
        funcionario_id: int,
        mes: int,
        ano: int,
        dias: Optional[List[dict]]
    ) -> List[dict]:
        """
        Impede a inclusão de escala de trabalho em datas compreendidas no período de férias vigente
        do colaborador (considerando data_inicio e data_fim cadastradas) e garante a marcação 'FE'
        nos dias compreendidos nas férias.
        """
        _, last_day = calendar.monthrange(ano, mes)
        start_of_month = date(ano, mes, 1)
        end_of_month = date(ano, mes, last_day)

        func = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not func or not getattr(func, "ferias", None):
            return dias or []

        ferias_vigentes = [
            f for f in func.ferias
            if f.data_inicio <= end_of_month and f.data_fim >= start_of_month
        ]
        if not ferias_vigentes:
            return dias or []

        dias_list = list(dias or [])
        dias_map = {int(d.get("dia", 0)): d for d in dias_list if d.get("dia")}

        for dia_num, d in list(dias_map.items()):
            if not (1 <= dia_num <= last_day):
                continue
            dia_dt = date(ano, mes, dia_num)
            feria_match = next((f for f in ferias_vigentes if f.data_inicio <= dia_dt <= f.data_fim), None)
            if feria_match:
                sigla = (d.get("legenda_sigla") or "").strip().upper()
                if sigla and sigla not in ("FE", "FERIAS", "FÉRIAS") and not sigla.startswith("FE"):
                    ini_str = feria_match.data_inicio.strftime("%d/%m/%Y")
                    fim_str = feria_match.data_fim.strftime("%d/%m/%Y")
                    data_str = dia_dt.strftime("%d/%m/%Y")
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Não é permitida a inclusão da escala '{sigla}' na data {data_str}, "
                            f"pois o colaborador {func.nome} encontra-se em período de férias vigente "
                            f"({ini_str} a {fim_str})."
                        )
                    )

        # Garantir que todas as datas do mês compreendidas nas férias vigentes contenham a marcação 'FE'
        for dia_num in range(1, last_day + 1):
            dia_dt = date(ano, mes, dia_num)
            if any(f.data_inicio <= dia_dt <= f.data_fim for f in ferias_vigentes):
                if dia_num in dias_map:
                    dias_map[dia_num]["legenda_sigla"] = "FE"
                    dias_map[dia_num]["escala_id"] = None
                    dias_map[dia_num]["descricao"] = "Férias"
                else:
                    novo_dia = {
                        "dia": dia_num,
                        "escala_id": None,
                        "legenda_sigla": "FE",
                        "descricao": "Férias"
                    }
                    dias_list.append(novo_dia)
                    dias_map[dia_num] = novo_dia

        dias_list.sort(key=lambda x: int(x.get("dia", 0)))
        return dias_list

    @staticmethod
    async def _validar_regras_escala(
        session: AsyncSession,
        funcionario_id: int,
        dias: Optional[List[dict]],
        unidade_id: Optional[int] = None,
        posto_id: Optional[int] = None,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        grade_id_atual: Optional[int] = None
    ):
        if not dias:
            return

        func = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not func or not func.cargo:
            return

        cargo_nome = func.cargo.nome
        is_medico = _is_cargo_medico(cargo_nome)
        is_assistencial = _is_cargo_assistencial(cargo_nome)

        # 1. Validar duplicidade de lançamento no mesmo dia dentro da própria grade enviada
        dias_vistos = set()
        for d in (dias or []):
            dia_val = d.get("dia")
            sig_val = (d.get("legenda_sigla") or "").strip()
            if dia_val is not None and sig_val:
                dia_int = int(dia_val)
                if dia_int in dias_vistos:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Duplicidade no mesmo dia: o dia {dia_int:02d} possui mais de um lançamento na escala de {func.nome}."
                    )
                dias_vistos.add(dia_int)

        # Normalizar códigos legados de abono (AB, AB4, AB6, AB8, AB12D, AB12N) para o código único 'ABONO'
        for d in (dias or []):
            sig_raw = (d.get("legenda_sigla") or "").strip().upper()
            if sig_raw == "AB" or sig_raw.startswith("AB"):
                d["legenda_sigla"] = "ABONO"
                if not d.get("descricao"):
                    d["descricao"] = "Abono"

        # Buscar todas as escalas e legendas utilizadas nos dias informados
        siglas = list({(d.get("legenda_sigla") or "").strip().upper() for d in dias if d.get("legenda_sigla") and (d.get("legenda_sigla") or "").strip()})
        if not siglas:
            return

        stmt_esc = select(Escala)
        res_esc = await session.execute(stmt_esc)
        all_escalas = res_esc.scalars().all()
        escalas = {}
        codigos_validos_db = set()
        for e in all_escalas:
            if e.sigla:
                s_up = e.sigla.strip().upper()
                escalas[s_up] = e
                codigos_validos_db.add(s_up)
            if e.codigo:
                c_up = e.codigo.strip().upper()
                if c_up not in escalas:
                    escalas[c_up] = e
                codigos_validos_db.add(c_up)

        stmt_leg = select(Legenda)
        res_leg = await session.execute(stmt_leg)
        for leg in res_leg.scalars().all():
            if leg.sigla:
                codigos_validos_db.add(leg.sigla.strip().upper())

        codigos_padrao_sistema = (
            set(GradeProvider.TURNOS_DIARISTA_MAP.keys())
            | set(GradeProvider.TURNOS_PLANTONISTA_MAP.keys())
            | {
                "FE", "FERIAS", "FÉRIAS", "FR", "FD", "FD0", "FD6", "FD8", "FER", "FERIADO",
                "F", "FOLGA", "ABONO", "AB", "LM", "LP", "LIC", "A", "AF", "FJ", "PC1",
                "CH", "CH1", "CH2", "CH4", "CH6", "CH8", "CH12"
            }
        )

        # Buscar outras grades do colaborador no mesmo mês/ano para validar duplicidade no mesmo dia entre unidades/postos
        outras_grades_dias_map: Dict[int, List[Dict[str, Any]]] = {}
        if mes and ano:
            stmt_outras = (
                select(Grade)
                .options(selectinload(Grade.dias), selectinload(Grade.uorg), selectinload(Grade.posto))
                .where(
                    and_(
                        Grade.funcionario_id == funcionario_id,
                        Grade.mes == int(mes),
                        Grade.ano == int(ano)
                    )
                )
            )
            res_outras = await session.execute(stmt_outras)
            for og in res_outras.scalars().all():
                if grade_id_atual and og.id == grade_id_atual:
                    continue
                if not grade_id_atual and unidade_id and og.uorg_id == int(unidade_id) and (posto_id is None or og.posto_id == int(posto_id)):
                    continue
                unid_label = (
                    og.posto.nome if (og.posto and og.posto.nome)
                    else (og.uorg.nome if (og.uorg and og.uorg.nome) else f"Unidade #{og.uorg_id}")
                )
                for od in og.dias:
                    od_sig = (od.legenda_sigla or "").strip().upper()
                    if od_sig and od_sig not in ("F", "FOLGA", "FR", "FD", "FD0", "FER", "FERIADO", "FE", "FERIAS", "FÉRIAS"):
                        outras_grades_dias_map.setdefault(od.dia, []).append({
                            "sigla": od_sig,
                            "unidade_nome": unid_label
                        })

        for dia in dias:
            sigla_raw = (dia.get("legenda_sigla") or "").strip()
            if not sigla_raw:
                continue
            sigla_up = sigla_raw.upper()
            dia_num = int(dia.get("dia", 0))

            # 2. Validar Código de Escala Inexistente (5.2: Impedir lançamento)
            is_known = (
                sigla_up in codigos_validos_db
                or sigla_up in codigos_padrao_sistema
                or sigla_up.startswith("FOLGA")
                or sigla_up.startswith("CH")
            )
            if not is_known:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Código de escala inexistente: o código '{sigla_raw}' (dia {dia_num:02d}) não está cadastrado "
                        f"na tabela de códigos de escala ou legendas do sistema."
                    )
                )

            # 3. Validar Código Incompatível com o Cargo (5.2: Alertar ou impedir)
            escala = escalas.get(sigla_up)
            sigla_lower = sigla_up.lower()

            if sigla_lower.startswith("dn") or sigla_up in ("PM1", "P24", "24H", "SOB24"):
                if not is_medico:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Código incompatível: a escala '{sigla_up}' (Plantão 24h) é permitida apenas para médicos. Cargo atual: {cargo_nome}."
                    )
            elif (
                sigla_lower.startswith("d")
                or sigla_lower.startswith("n")
                or (escala and getattr(escala, "apenas_assistenciais", False))
            ) and sigla_up not in ("D8", "ADM"):
                if not is_assistencial:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Código incompatível: a escala '{sigla_up}' é permitida apenas para profissionais assistenciais. Cargo atual: {cargo_nome}."
                    )

            # 4. Validar Duplicidade no Mesmo Dia em outra unidade/lotação (5.2: Impedir ou alertar conforme regra)
            if dia_num in outras_grades_dias_map and sigla_up not in ("F", "FOLGA", "FR", "FD", "FD0", "FER", "FERIADO", "FE", "FERIAS", "FÉRIAS"):
                for conflito in outras_grades_dias_map[dia_num]:
                    outro_sig = conflito["sigla"]
                    outra_unid = conflito["unidade_nome"]
                    # Impede o mesmo turno no mesmo dia ou plantão que exceda 24h no mesmo dia civil
                    h_atual = GradeProvider.calcular_horas_turno(sigla_up, escala, horas_diarista=6.0)
                    h_outro = GradeProvider.calcular_horas_turno(outro_sig, escalas.get(outro_sig), horas_diarista=6.0)
                    if sigla_up == outro_sig or (h_atual + h_outro > 24.0):
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"Duplicidade no mesmo dia: o colaborador {func.nome} já possui o turno '{outro_sig}' "
                                f"alocado no dia {dia_num:02d}/{int(mes):02d}/{ano} em '{outra_unid}', conflitando com o lançamento '{sigla_up}'."
                            )
                        )

    @staticmethod
    async def _validar_carga_horaria(
        session: AsyncSession,
        funcionario_id: int,
        unidade_id: int,
        mes: int,
        ano: int,
        dias: Optional[List[dict]],
        permitir_excedente: bool = False,
        exigir_carga_completa_ou_justificativa: bool = False,
        observacao: Optional[str] = None,
        posto_id: Optional[int] = None,
        grade_id_atual: Optional[int] = None
    ):
        if (dias is None or len(dias) == 0) and not exigir_carga_completa_ou_justificativa:
            return

        func = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not func:
            return

        carga_semanal = getattr(func, "carga_horaria", None) or 40
        _, last_day = calendar.monthrange(ano, mes)

        # Feriados no mês
        stmt_feriados = select(Feriado).where(
            and_(
                extract('year', Feriado.data) == ano,
                extract('month', Feriado.data) == mes
            )
        )
        res_fer = await session.execute(stmt_feriados)
        feriados_dias = set(f.data.day for f in res_fer.scalars().all())

        escala_sigla = func.escala.sigla.upper() if func.escala and func.escala.sigla else ""
        escala_codigo = func.escala.codigo.upper() if func.escala and func.escala.codigo else ""
        is_diarista = (
            (func.escala and not func.escala.apenas_assistenciais)
            or any(term in escala_sigla for term in ["DIARISTA", "5X2", "ADM", "SEG-SEX", "40H", "30H", "20H"])
            or ("DIARISTA" in escala_codigo)
        )

        # Calcular horas em outros postos/unidades do colaborador no mesmo mês/ano
        stmt_outras = select(Grade).options(selectinload(Grade.dias)).where(
            and_(
                Grade.funcionario_id == funcionario_id,
                Grade.mes == mes,
                Grade.ano == ano
            )
        )
        res_outras = await session.execute(stmt_outras)
        outras_grades = [
            og for og in res_outras.scalars().all()
            if (grade_id_atual and og.id != grade_id_atual)
            or (
                not grade_id_atual
                and (
                    og.uorg_id != unidade_id
                    or (posto_id is not None and og.posto_id is not None and og.posto_id != int(posto_id))
                )
            )
        ]

        todas_siglas = [d.get("legenda_sigla") for d in dias if d.get("legenda_sigla")]
        for og in outras_grades:
            todas_siglas.extend([od.legenda_sigla for od in og.dias if od.legenda_sigla])

        horas_diarista = GradeProvider.obter_horas_diarista_colaborador(
            todas_siglas, escala_sigla, carga_semanal
        )
        if horas_diarista > 0:
            is_diarista = True
        elif any((s or "").strip().upper() in GradeProvider.TURNOS_PLANTONISTA_MAP for s in todas_siglas):
            is_diarista = False
        elif is_diarista:
            horas_diarista = round(carga_semanal / 5.0, 1)

        horas_ferias_padrao = round(carga_semanal / 5.0, 1) if carga_semanal == 24 else (
            horas_diarista if horas_diarista > 0 else round(carga_semanal / 5.0, 1)
        )
        horas_abono_padrao = GradeProvider.obter_horas_abono_colaborador(
            siglas=todas_siglas,
            escala_padrao=escala_sigla,
            carga_horaria_semanal=carga_semanal,
            horas_diarista=horas_diarista
        )
        tem_ferias_na_grade = any((s or "").strip().upper() in ("FE", "FERIAS", "FÉRIAS") for s in todas_siglas)

        # Calcular horas na grade sendo salva/alterada e nos dias úteis trabalhados
        horas_por_dia = {}
        horas_grade = 0.0
        for d in dias:
            sig = d.get("legenda_sigla")
            if sig:
                dia_num = int(d.get("dia", 0))
                is_dia_util_semana = (1 <= dia_num <= last_day and date(ano, mes, dia_num).weekday() < 5)
                horas_ferias_dia = horas_ferias_padrao if is_dia_util_semana else 0.0
                horas_diarista_dia = (
                    horas_ferias_padrao
                    if (sig.strip().upper() in ("FR", "FD", "FD0", "FER", "FERIADO") and carga_semanal == 24 and tem_ferias_na_grade)
                    else horas_diarista
                )
                h = GradeProvider.calcular_horas_turno(
                    sig,
                    horas_diarista=horas_diarista_dia,
                    horas_ferias_dia=horas_ferias_dia,
                    is_dia_util_semana=is_dia_util_semana,
                    horas_abono_dia=horas_abono_padrao
                )
                horas_grade += h
                if dia_num:
                    horas_por_dia[dia_num] = horas_por_dia.get(dia_num, 0.0) + h

        horas_outras = 0.0
        for og in outras_grades:
            for od in og.dias:
                if od.legenda_sigla:
                    is_dia_util_semana = (1 <= od.dia <= last_day and date(ano, mes, od.dia).weekday() < 5)
                    horas_ferias_dia = horas_ferias_padrao if is_dia_util_semana else 0.0
                    h = GradeProvider.calcular_horas_turno(
                        od.legenda_sigla,
                        horas_diarista=horas_diarista,
                        horas_ferias_dia=horas_ferias_dia,
                        is_dia_util_semana=is_dia_util_semana,
                        horas_abono_dia=horas_abono_padrao
                    )
                    horas_outras += h
                    horas_por_dia[od.dia] = horas_por_dia.get(od.dia, 0.0) + h

        dias_uteis = sum(
            1
            for d_num in range(1, last_day + 1)
            if date(ano, mes, d_num).weekday() < 5
            and (is_diarista or d_num not in feriados_dias or horas_por_dia.get(d_num, 0.0) > 0)
        )
        teto_mensal = GradeProvider.calcular_teto_mensal(carga_semanal, last_day, dias_uteis, is_diarista)

        total_acumulado = round(horas_grade + horas_outras, 1)

        if total_acumulado > teto_mensal and not permitir_excedente:
            excedente = round(total_acumulado - teto_mensal, 1)
            raise HTTPException(
                status_code=400,
                detail=f"A escala totaliza {total_acumulado:.1f}h e ultrapassa a carga horária mensal contratual de {teto_mensal:.1f}h do colaborador {func.nome} ({func.cargo.nome}, {carga_semanal}h/sem). Excedente: +{excedente:.1f}h."
            )

        if exigir_carga_completa_ou_justificativa:
            saldo_faltante = round(teto_mensal - total_acumulado, 1)
            tolerancia_deficit = 1.0 if is_diarista else 12.0
            tem_justificativa = bool(observacao and len(observacao.strip()) >= 3)
            if saldo_faltante > tolerancia_deficit and not tem_justificativa:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Divergência de carga horária não justificada: a escala de {func.nome} ({func.cargo.nome}, {carga_semanal}h/sem) "
                        f"possui {total_acumulado:.1f}h planejadas para um contrato mensal de {teto_mensal:.1f}h (faltam {saldo_faltante:.1f}h). "
                        f"Complete os turnos da escala ou registre uma justificativa no campo 'Observações' antes de enviar para aprovação."
                    )
                )

    @staticmethod
    async def get_matrix(
        session: AsyncSession,
        unidade_id: Optional[int],
        mes: int,
        ano: int,
        cargo_id: Optional[int] = None,
        search_term: Optional[str] = None,
        status_filter: Optional[str] = None,
        apenas_publicadas: bool = False,
        posto_id: Optional[int] = None,
        incluir_subordinadas: bool = True
    ) -> List[Dict[str, Any]]:
        if mes < 1 or mes > 12:
            raise HTTPException(status_code=400, detail="Mês inválido. O mês deve estar entre 1 e 12.")
        if ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Ano inválido.")

        return await GradeProvider.get_matrix_data(
            session=session,
            unidade_id=unidade_id,
            mes=mes,
            ano=ano,
            cargo_id=cargo_id,
            search_term=search_term,
            status_filter=status_filter,
            apenas_publicadas=apenas_publicadas,
            posto_id=posto_id,
            incluir_subordinadas=incluir_subordinadas
        )

    @staticmethod
    async def get_resumo_lote(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int
    ) -> Dict[str, Any]:
        """
        Analisa o conjunto de escalas de uma unidade para o Painel de Conferência da Unidade (5.3)
        e Controle de Envio por Lote, retornando:
        - Total de colaboradores
        - Quantidade de escalas preenchidas
        - Escalas pendentes
        - Colaboradores com férias
        - Colaboradores com divergência de carga horária (com detalhamento completo)
        - Pendências de revisão
        - Pendências impeditivas
        """
        if mes < 1 or mes > 12 or ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Mês ou ano inválido.")

        rows = await GradeProvider.get_matrix_data(session, unidade_id, mes, ano, incluir_subordinadas=False)
        total_colaboradores = len(rows)
        sem_escala = []
        divergentes_ch = []
        todas_divergencias_ch = []
        colaboradores_ferias = []
        pendencias_revisao = []
        pendencias_impeditivas = []
        escalas_incompletas = []
        devolvidas = []
        publicadas = []
        prontas_envio = []
        total_escalas_preenchidas = 0

        for r in rows:
            status = r.get("grade_status") or "Pendente"
            has_turnos = (r.get("total_horas_escaladas", 0) > 0) or any(
                d.get("sigla") or d.get("is_ferias") or d.get("is_outra_unidade")
                for d in (r.get("dias") or [])
            )

            # 1. Colaboradores com férias no mês
            if r.get("is_ferias_mes"):
                periodos_str = ", ".join(
                    f"{p.get('data_inicio', '')} a {p.get('data_fim', '')}"
                    for p in (r.get("ferias_periodos") or [])
                )
                colaboradores_ferias.append({
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "grade_id": r.get("grade_id"),
                    "status": status,
                    "periodos": periodos_str or "Férias no mês",
                    "ferias_periodos": r.get("ferias_periodos") or []
                })

            # 2. Escalas pendentes vs preenchidas
            if not r.get("grade_id") or status == "Pendente" or not has_turnos:
                motivo_pend = "Sem escala cadastrada" if not r.get("grade_id") else "Escala sem dias/turnos preenchidos"
                sem_escala.append({
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "motivo": motivo_pend
                })
                continue

            total_escalas_preenchidas += 1

            # Verificar alerta de escala parcialmente preenchida (dias sem lançamento)
            if r.get("escala_incompleta_dias"):
                escalas_incompletas.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "dias_preenchidos": r.get("dias_preenchidos_count", 0),
                    "total_dias_mes": r.get("total_dias_mes", 30),
                    "dias_sem_lancamento": r.get("dias_sem_lancamento_count", 0),
                    "motivo": f"{r.get('dias_preenchidos_count', 0)}/{r.get('total_dias_mes', 30)} dias preenchidos ({r.get('dias_sem_lancamento_count', 0)} dia(s) em branco)"
                })

            # 3. Pendências de revisão (escalas aguardando revisão, em revisão, em elaboração ou devolvidas)
            if status in ("Rascunho", "Em_Elaboracao", "Enviada_Superior", "Enviada", "Aguardando_Revisao", "Em_Revisao", "Devolvida", "Devolvida_Correcao"):
                etapa_label = {
                    "Rascunho": "Em elaboração (aguardando envio à chefia)",
                    "Em_Elaboracao": "Em elaboração (aguardando envio à chefia)",
                    "Enviada_Superior": "Aguardando revisão da chefia da unidade",
                    "Enviada": "Aguardando revisão da chefia da unidade",
                    "Aguardando_Revisao": "Aguardando revisão da chefia da unidade",
                    "Em_Revisao": "Em revisão pela chefia da unidade",
                    "Devolvida": "Devolvida para correção",
                    "Devolvida_Correcao": "Devolvida para correção"
                }.get(status, status)
                pendencias_revisao.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "status": status,
                    "etapa": etapa_label,
                    "justificativa_devolucao": r.get("justificativa_devolucao") or r.get("observacao")
                })

            if status == "Publicada":
                publicadas.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "nome": r["nome"],
                    "status": status
                })
                continue

            if status in ("Devolvida", "Devolvida_Correcao"):
                devolvidas.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "nome": r["nome"],
                    "justificativa_devolucao": r.get("justificativa_devolucao") or r.get("observacao")
                })

            # 4. Colaboradores com divergência de carga horária (todas + bloqueantes)
            detalhamento_ch = r.get("detalhamento_carga_horaria") or (
                f"Planejado: {r.get('total_horas_escaladas', 0)}h | Contratual: {r.get('carga_horaria_mensal_teto', 0)}h "
                f"({r.get('carga_horaria_semanal', 40)}h/sem)"
            )
            if r.get("ultrapassou_carga_horaria"):
                item_div = {
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "tipo": "EXCEDENTE",
                    "horas_planejadas": r.get("total_horas_escaladas", 0),
                    "horas_contratuais": r.get("carga_horaria_mensal_teto", 0),
                    "carga_horaria_semanal": r.get("carga_horaria_semanal", 40),
                    "diferenca_horas": r.get("horas_excedentes", 0),
                    "tem_justificativa": bool(r.get("tem_justificativa")),
                    "observacao": r.get("observacao"),
                    "detalhamento": detalhamento_ch,
                    "impeditiva": True,
                    "motivo": f"Excedente de +{r.get('horas_excedentes', 0)}h acima da carga contratual ({r.get('total_horas_escaladas', 0)}h / {r.get('carga_horaria_mensal_teto', 0)}h)"
                }
                divergentes_ch.append(item_div)
                todas_divergencias_ch.append(item_div)
                pendencias_impeditivas.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "tipo": "CARGA_HORARIA_EXCEDIDA",
                    "motivo": item_div["motivo"],
                    "detalhamento": detalhamento_ch
                })
            elif r.get("incompleta_carga_horaria"):
                tem_just = bool(r.get("tem_justificativa"))
                motivo_def = (
                    f"Déficit de -{r.get('saldo_horas', 0)}h justificado nas observações ({r.get('observacao')})"
                    if tem_just
                    else f"Déficit de -{r.get('saldo_horas', 0)}h sem justificativa nas observações"
                )
                item_div = {
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "cargo": r["cargo"],
                    "tipo": "DEFICIT",
                    "horas_planejadas": r.get("total_horas_escaladas", 0),
                    "horas_contratuais": r.get("carga_horaria_mensal_teto", 0),
                    "carga_horaria_semanal": r.get("carga_horaria_semanal", 40),
                    "diferenca_horas": -abs(r.get("saldo_horas", 0)),
                    "tem_justificativa": tem_just,
                    "observacao": r.get("observacao"),
                    "detalhamento": detalhamento_ch,
                    "impeditiva": not tem_just,
                    "motivo": motivo_def
                }
                todas_divergencias_ch.append(item_div)
                if not tem_just:
                    divergentes_ch.append(item_div)
                    pendencias_impeditivas.append({
                        "grade_id": r["grade_id"],
                        "funcionario_id": r["funcionario_id"],
                        "matricula": r["matricula"],
                        "nome": r["nome"],
                        "cargo": r["cargo"],
                        "tipo": "DIVERGENCIA_CH_SEM_JUSTIFICATIVA",
                        "motivo": motivo_def,
                        "detalhamento": detalhamento_ch
                    })
                else:
                    prontas_envio.append({
                        "grade_id": r["grade_id"],
                        "funcionario_id": r["funcionario_id"],
                        "matricula": r["matricula"],
                        "nome": r["nome"],
                        "status": status,
                        "enviado_por": r.get("enviado_por"),
                        "data_envio": r.get("data_envio"),
                        "revisado_por": r.get("revisado_por"),
                        "data_revisao": r.get("data_revisao"),
                        "aprovado_por": r.get("aprovado_por"),
                        "data_aprovacao": r.get("data_aprovacao")
                    })
            else:
                prontas_envio.append({
                    "grade_id": r["grade_id"],
                    "funcionario_id": r["funcionario_id"],
                    "matricula": r["matricula"],
                    "nome": r["nome"],
                    "status": status,
                    "enviado_por": r.get("enviado_por"),
                    "data_envio": r.get("data_envio"),
                    "revisado_por": r.get("revisado_por"),
                    "data_revisao": r.get("data_revisao"),
                    "aprovado_por": r.get("aprovado_por"),
                    "data_aprovacao": r.get("data_aprovacao")
                })

            # Verificar se há conflito de duplicidade no mesmo dia com outra unidade sinalizado na linha
            for alerta in (r.get("alertas_inconsistencias") or []):
                if alerta.get("codigo") in ("DUPLICIDADE_MESMO_DIA", "CODIGO_INCOMPATIVEL", "FERIAS_CONFLITO"):
                    pendencias_impeditivas.append({
                        "grade_id": r["grade_id"],
                        "funcionario_id": r["funcionario_id"],
                        "matricula": r["matricula"],
                        "nome": r["nome"],
                        "cargo": r["cargo"],
                        "tipo": alerta.get("codigo"),
                        "motivo": alerta.get("mensagem"),
                        "detalhamento": alerta.get("detalhe") or alerta.get("mensagem")
                    })

        lote_completo = (total_colaboradores > 0) and (len(sem_escala) == 0) and (len(pendencias_impeditivas) == 0)
        possui_impedimento_bloqueante = (len(pendencias_impeditivas) > 0) or (len(prontas_envio) == 0 and len(publicadas) < total_colaboradores)
        possui_alerta_incompleto = (len(sem_escala) > 0) or (len(escalas_incompletas) > 0)

        return {
            "unidade_id": unidade_id,
            "mes": mes,
            "ano": ano,
            "total_colaboradores": total_colaboradores,
            "total_escalas_preenchidas": total_escalas_preenchidas,
            "total_escalas_pendentes": len(sem_escala),
            "total_colaboradores_ferias": len(colaboradores_ferias),
            "total_divergentes_ch": len(divergentes_ch),
            "total_todas_divergencias_ch": len(todas_divergencias_ch),
            "total_pendencias_revisao": len(pendencias_revisao),
            "total_pendencias_impeditivas": len(pendencias_impeditivas),
            "total_escalas_incompletas": len(escalas_incompletas),
            "total_prontas_envio": len(prontas_envio),
            "total_publicadas": len(publicadas),
            "total_sem_escala": len(sem_escala),
            "total_devolvidas": len(devolvidas),
            "lote_completo": lote_completo,
            "possui_impedimento_bloqueante": possui_impedimento_bloqueante,
            "possui_alerta_incompleto": possui_alerta_incompleto,
            "sem_escala": sem_escala,
            "divergentes_ch": divergentes_ch,
            "todas_divergencias_ch": todas_divergencias_ch,
            "colaboradores_ferias": colaboradores_ferias,
            "pendencias_revisao": pendencias_revisao,
            "pendencias_impeditivas": pendencias_impeditivas,
            "escalas_incompletas": escalas_incompletas,
            "devolvidas": devolvidas,
            "prontas_envio": prontas_envio
        }

    @staticmethod
    async def get_historico_grade(session: AsyncSession, id: int) -> List[Dict[str, Any]]:
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        return await GradeProvider.get_historico_grade(session, id)

    @staticmethod
    async def get_historico_lote_unidade(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int
    ) -> List[Dict[str, Any]]:
        if mes < 1 or mes > 12 or ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Mês ou ano inválido.")
        return await GradeProvider.get_historico_lote_unidade(session, unidade_id, mes, ano)

    @staticmethod
    async def enviar_superior(session: AsyncSession, id: int, username: str, observacao: Optional[str] = None):
        """
        Libera/encaminha a escala individual para o superior imediato (UORG Pai).
        """
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        if grade.status == "Publicada":
            raise HTTPException(status_code=400, detail="Esta grade já foi homologada e publicada pela DIVGP.")

        status_ant = grade.status
        # Validar carga horária antes de liberar para o superior (exige carga contratual ou justificativa)
        obs_efetiva = observacao if (observacao and observacao.strip()) else grade.observacao
        dias_dict = [{"dia": d.dia, "legenda_sigla": d.legenda_sigla} for d in grade.dias]
        await GradeController._validar_carga_horaria(
            session=session,
            funcionario_id=grade.funcionario_id,
            unidade_id=grade.uorg_id,
            mes=grade.mes,
            ano=grade.ano,
            dias=dias_dict,
            permitir_excedente=False,
            exigir_carga_completa_ou_justificativa=True,
            observacao=obs_efetiva
        )

        atualizada = await GradeProvider.enviar_superior(session, id, username, observacao)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades",
            operacao="ENVIO_REVISAO",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Enviada_Superior",
                "enviado_por": username,
                "data_envio": atualizada.data_envio.isoformat() if (atualizada and atualizada.data_envio) else None,
                "observacao": obs_efetiva
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def enviar_lote_superior(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int,
        username: str,
        forcar_envio_incompleto: bool = False,
        justificativa_lote: Optional[str] = None
    ):
        """
        Libera/encaminha em lote o conjunto de escalas de uma UORG para a chefia superior imediata.
        Impede envio com divergências de carga horária não justificadas e impede/alerta sobre envio incompleto
        (colaboradores da unidade sem escala preenchida).
        """
        resumo = await GradeController.get_resumo_lote(session, unidade_id, mes, ano)

        if resumo["total_colaboradores"] == 0:
            raise HTTPException(
                status_code=400,
                detail="Nenhum colaborador lotado nesta unidade para o período selecionado."
            )

        if resumo["total_divergentes_ch"] > 0:
            divergentes = [f"{d['nome']} ({d['motivo']})" for d in resumo["divergentes_ch"]]
            lista_str = "; ".join(divergentes[:5])
            mais_str = f" e mais {len(divergentes) - 5} colaborador(es)" if len(divergentes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Envio do lote impedido: existem {len(divergentes)} escala(s) com divergência de carga horária não justificada: "
                    f"{lista_str}{mais_str}. Corrija os turnos ou informe uma justificativa nas observações da escala."
                )
            )

        if resumo["total_sem_escala"] > 0 and not forcar_envio_incompleto:
            faltantes = [f"{s['nome']} ({s['motivo']})" for s in resumo["sem_escala"]]
            lista_str = "; ".join(faltantes[:5])
            mais_str = f" e mais {len(faltantes) - 5} colaborador(es)" if len(faltantes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Envio de lote incompleto: existem {len(faltantes)} colaborador(es) na unidade sem escala preenchida ({lista_str}{mais_str}). "
                    f"Preencha todas as escalas do conjunto da unidade ou confirme o envio parcial justificado."
                )
            )

        if resumo["total_prontas_envio"] == 0:
            raise HTTPException(
                status_code=400,
                detail="Não há escalas pendentes prontas para envio nesta unidade."
            )

        agora = datetime.now()
        total = await GradeProvider.enviar_lote_superior(
            session, unidade_id, mes, ano, username, justificativa_lote=justificativa_lote
        )
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades_lote",
            operacao="ENVIO_LOTE_REVISAO",
            registro_id=f"{unidade_id}:{mes}:{ano}",
            dados_anteriores={"total_prontas": resumo["total_prontas_envio"], "total_sem_escala": resumo["total_sem_escala"]},
            dados_posteriores={
                "status_lote": "Enviada_Superior",
                "total_enviadas": total,
                "enviado_por": username,
                "data_envio": agora.isoformat(),
                "lote_completo": resumo["lote_completo"],
                "justificativa_lote": justificativa_lote
            }
        )
        await session.commit()
        return {
            "message": f"Lote de {total} escala(s) enviado para revisão da chefia da unidade por {username} em {agora.strftime('%d/%m/%Y %H:%M')}.",
            "total": total,
            "enviado_por": username,
            "data_envio": agora.isoformat(),
            "lote_completo": resumo["lote_completo"],
            "total_sem_escala": resumo["total_sem_escala"]
        }

    @staticmethod
    async def iniciar_revisao(session: AsyncSession, id: int, username: str, observacao: Optional[str] = None, user_groups: List[str] = None, is_admin: bool = False):
        """
        Chefia da unidade inicia a revisão da escala ('Em_Revisao' — Em revisão).
        """
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        is_top = await GerenciaProvider.is_top_level_manager(session, username, grade.uorg_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas a chefia da unidade ou a DIVGP pode iniciar a revisão da escala."
            )
        status_ant = grade.status
        atualizada = await GradeProvider.iniciar_revisao(session, id, username, observacao)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades",
            operacao="INICIO_REVISAO",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Em_Revisao",
                "revisado_por": username,
                "data_revisao": atualizada.data_revisao.isoformat() if (atualizada and atualizada.data_revisao) else None
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def enviar_divgp(session: AsyncSession, id: int, username: str, observacao: Optional[str] = None, user_groups: List[str] = None, is_admin: bool = False):
        """
        Chefia da unidade encaminha a escala revisada para a DIVGP ('Aguardando_DIVGP' — Aguardando DIVGP).
        """
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        if grade.status == "Publicada":
            raise HTTPException(status_code=400, detail="Esta escala já foi publicada.")

        is_top = await GerenciaProvider.is_top_level_manager(session, username, grade.uorg_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas a chefia da unidade (ou a DIVGP) pode encaminhar a escala para a DIVGP."
            )

        status_ant = grade.status
        obs_efetiva = observacao if (observacao and observacao.strip()) else grade.observacao
        dias_dict = [{"dia": d.dia, "legenda_sigla": d.legenda_sigla} for d in grade.dias]
        await GradeController._validar_carga_horaria(
            session=session,
            funcionario_id=grade.funcionario_id,
            unidade_id=grade.uorg_id,
            mes=grade.mes,
            ano=grade.ano,
            dias=dias_dict,
            permitir_excedente=is_admin,
            exigir_carga_completa_ou_justificativa=True,
            observacao=obs_efetiva
        )
        atualizada = await GradeProvider.enviar_divgp(session, id, username, observacao)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades",
            operacao="ENVIO_DIVGP",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Aguardando_DIVGP",
                "revisado_por": username,
                "data_revisao": atualizada.data_revisao.isoformat() if (atualizada and atualizada.data_revisao) else None
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def enviar_lote_divgp(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int,
        username: str,
        user_groups: List[str] = None,
        is_admin: bool = False,
        forcar_envio_incompleto: bool = False,
        justificativa_lote: Optional[str] = None
    ):
        """
        Chefia da unidade encaminha em lote as escalas da unidade para a DIVGP ('Aguardando_DIVGP' — Aguardando DIVGP).
        Impede ou alerta sobre envio incompleto e registra quem revisou/enviou e a data/hora.
        """
        is_top = await GerenciaProvider.is_top_level_manager(session, username, unidade_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas a chefia da unidade (ou a DIVGP) pode encaminhar o lote de escalas para a DIVGP."
            )

        resumo = await GradeController.get_resumo_lote(session, unidade_id, mes, ano)

        if resumo["total_colaboradores"] == 0:
            raise HTTPException(
                status_code=400,
                detail="Nenhum colaborador lotado nesta unidade para o período selecionado."
            )

        divergentes = []
        for d in resumo["divergentes_ch"]:
            if "Excedente" in d["motivo"] and is_admin:
                continue
            divergentes.append(f"{d['nome']} ({d['motivo']})")

        if divergentes:
            lista_str = "; ".join(divergentes[:5])
            mais_str = f" e mais {len(divergentes) - 5} colaborador(es)" if len(divergentes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Não foi possível encaminhar o lote para a DIVGP pois existem {len(divergentes)} escala(s) com divergência de carga horária não justificada: "
                    f"{lista_str}{mais_str}. Corrija os turnos ou informe uma justificativa nas observações da escala."
                )
            )

        if resumo["total_sem_escala"] > 0 and not forcar_envio_incompleto:
            faltantes = [f"{s['nome']} ({s['motivo']})" for s in resumo["sem_escala"]]
            lista_str = "; ".join(faltantes[:5])
            mais_str = f" e mais {len(faltantes) - 5} colaborador(es)" if len(faltantes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Envio de lote incompleto para a DIVGP: existem {len(faltantes)} colaborador(es) na unidade sem escala preenchida ({lista_str}{mais_str}). "
                    f"Complete todas as escalas da unidade ou confirme o envio parcial justificado."
                )
            )

        if resumo["total_prontas_envio"] == 0:
            raise HTTPException(
                status_code=400,
                detail="Não há escalas pendentes prontas para encaminhamento à DIVGP nesta unidade."
            )

        agora = datetime.now()
        total = await GradeProvider.enviar_lote_divgp(
            session, unidade_id, mes, ano, username, justificativa_lote=justificativa_lote
        )
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades_lote",
            operacao="ENVIO_LOTE_DIVGP",
            registro_id=f"{unidade_id}:{mes}:{ano}",
            dados_anteriores={"total_prontas": resumo["total_prontas_envio"], "total_sem_escala": resumo["total_sem_escala"]},
            dados_posteriores={
                "status_lote": "Aguardando_DIVGP",
                "total_encaminhadas": total,
                "revisado_por": username,
                "data_revisao": agora.isoformat(),
                "lote_completo": resumo["lote_completo"],
                "justificativa_lote": justificativa_lote
            }
        )
        await session.commit()
        return {
            "message": f"Lote de {total} escala(s) revisado e encaminhado para a DIVGP por {username} em {agora.strftime('%d/%m/%Y %H:%M')}.",
            "total": total,
            "revisado_por": username,
            "data_revisao": agora.isoformat(),
            "lote_completo": resumo["lote_completo"],
            "total_sem_escala": resumo["total_sem_escala"]
        }

    @staticmethod
    async def iniciar_analise_divgp(session: AsyncSession, id: int, username: str, observacao: Optional[str] = None, is_admin: bool = False):
        """
        DIVGP inicia a análise da escala ('Em_Analise_DIVGP' — Em análise DIVGP).
        """
        if not is_admin:
            raise HTTPException(status_code=403, detail="Apenas usuários com perfil DIVGP podem colocar a escala em análise DIVGP.")
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        status_ant = grade.status
        atualizada = await GradeProvider.iniciar_analise_divgp(session, id, username, observacao)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="grades",
            operacao="INICIO_ANALISE_DIVGP",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={"status": "Em_Analise_DIVGP", "analisado_por": username}
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def aprovar_grade(session: AsyncSession, id: int, username: str, observacao: Optional[str] = None, is_admin: bool = False):
        """
        DIVGP aprova a escala para publicação ('Aprovada' — Aprovada para publicação).
        """
        if not is_admin:
            raise HTTPException(status_code=403, detail="Apenas usuários com perfil DIVGP podem aprovar a escala para publicação.")
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        status_ant = grade.status
        obs_efetiva = observacao if (observacao and observacao.strip()) else grade.observacao
        dias_dict = [{"dia": d.dia, "legenda_sigla": d.legenda_sigla} for d in grade.dias]
        await GradeController._validar_carga_horaria(
            session=session,
            funcionario_id=grade.funcionario_id,
            unidade_id=grade.uorg_id,
            mes=grade.mes,
            ano=grade.ano,
            dias=dias_dict,
            permitir_excedente=is_admin,
            exigir_carga_completa_ou_justificativa=True,
            observacao=obs_efetiva
        )
        atualizada = await GradeProvider.aprovar_grade(session, id, username, observacao)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="grades",
            operacao="APROVACAO",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Aprovada",
                "aprovado_por": username,
                "data_aprovacao": atualizada.data_aprovacao.isoformat() if (atualizada and atualizada.data_aprovacao) else None
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def devolver_grade(session: AsyncSession, id: int, username: str, motivo: Optional[str] = None, user_groups: List[str] = None, is_admin: bool = False):
        """
        Devolve a escala para o gestor subordinado realizar correções, exigindo e registrando a justificativa de devolução.
        """
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        # Apenas gestores do nível superior (ou DIVGP) podem devolver
        is_top = await GerenciaProvider.is_top_level_manager(session, username, grade.uorg_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas o gestor de nível hierárquico superior ou a DIVGP pode devolver a escala para correções."
            )

        if not motivo or len(motivo.strip()) < 3:
            raise HTTPException(
                status_code=400,
                detail="É obrigatório informar a justificativa de devolução (mínimo de 3 caracteres) para devolver a escala para correção."
            )

        status_ant = grade.status
        motivo_limpo = motivo.strip()
        atualizada = await GradeProvider.devolver_grade(session, id, username, motivo_limpo)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Gestão de Escalas",
            tabela="grades",
            operacao="DEVOLUCAO_CORRECAO",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Devolvida",
                "devolvido_por": username,
                "data_devolucao": atualizada.data_devolucao.isoformat() if (atualizada and atualizada.data_devolucao) else None,
                "justificativa_devolucao": motivo_limpo
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def publish_grade(session: AsyncSession, id: int, username: str, user_groups: List[str] = None, is_admin: bool = False):
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        # Validar se o usuário é gestor do nível hierárquico mais alto
        is_top = await GerenciaProvider.is_top_level_manager(session, username, grade.uorg_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas o gerente do nível hierárquico mais alto (ou a DIVGP) pode homologar e liberar a escala para publicação. Utilize a opção 'Liberar para Superior'."
            )
        
        status_ant = grade.status
        # Validar carga horária antes de publicar (exige carga contratual ou justificativa)
        dias_dict = [{"dia": d.dia, "legenda_sigla": d.legenda_sigla} for d in grade.dias]
        await GradeController._validar_carga_horaria(
            session=session,
            funcionario_id=grade.funcionario_id,
            unidade_id=grade.uorg_id,
            mes=grade.mes,
            ano=grade.ano,
            dias=dias_dict,
            permitir_excedente=is_admin,
            exigir_carga_completa_ou_justificativa=True,
            observacao=grade.observacao
        )

        atualizada = await GradeProvider.publish_grade(session, id, username)
        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="grades",
            operacao="PUBLICACAO",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={
                "status": "Publicada",
                "publicado_por": username,
                "data_publicacao": atualizada.data_publicacao.isoformat() if (atualizada and atualizada.data_publicacao) else None
            }
        )
        await session.commit()
        return atualizada

    @staticmethod
    async def get_versoes_publicadas_unidade(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int
    ) -> List[Dict[str, Any]]:
        if mes < 1 or mes > 12 or ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Mês ou ano inválido.")
        return await GradeProvider.get_versoes_publicadas_unidade(session, unidade_id, mes, ano)

    @staticmethod
    async def get_versao_publicada_by_id(
        session: AsyncSession,
        versao_id: int
    ) -> Dict[str, Any]:
        versao = await GradeProvider.get_versao_publicada_by_id(session, versao_id)
        if not versao:
            raise HTTPException(status_code=404, detail="Versão publicada não encontrada.")
        return versao

    @staticmethod
    async def get_opcoes_consulta_publica(session: AsyncSession) -> Dict[str, Any]:
        return await GradeProvider.get_opcoes_consulta_publica(session)

    @staticmethod
    async def get_consulta_publica_escalas(
        session: AsyncSession,
        mes: int,
        ano: int,
        unidade_id: Optional[int] = None,
        posto_id: Optional[int] = None,
        cargo_id: Optional[int] = None,
        search_term: Optional[str] = None,
        incluir_subordinadas: bool = True
    ) -> Dict[str, Any]:
        if mes < 1 or mes > 12:
            raise HTTPException(status_code=400, detail="Mês inválido. O mês deve estar entre 1 e 12.")
        if ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Ano inválido.")
        return await GradeProvider.get_consulta_publica_escalas(
            session=session,
            mes=mes,
            ano=ano,
            unidade_id=unidade_id,
            posto_id=posto_id,
            cargo_id=cargo_id,
            search_term=search_term,
            incluir_subordinadas=incluir_subordinadas
        )

    @staticmethod
    async def get_consulta_publica_historico(
        session: AsyncSession,
        unidade_id: Optional[int] = None,
        posto_id: Optional[int] = None,
        search_term: Optional[str] = None,
        ano: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        return await GradeProvider.get_consulta_publica_historico_colaborador_ou_unidade(
            session=session,
            unidade_id=unidade_id,
            posto_id=posto_id,
            search_term=search_term,
            ano=ano
        )

    @staticmethod
    async def get_historico_escalas_publicadas_unidades(
        session: AsyncSession,
        unidade_id: Optional[int] = None,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        search_unidade: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return await GradeProvider.get_historico_escalas_publicadas_unidades(
            session=session,
            unidade_id=unidade_id,
            mes=mes,
            ano=ano,
            search_unidade=search_unidade
        )

    @staticmethod
    async def reabrir_unidade_para_correcao(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int,
        username: str,
        motivo: Optional[str] = None,
        is_admin: bool = False
    ) -> Dict[str, Any]:
        if not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas a DIVGP ou administradores podem reabrir uma unidade publicada para correção e republicação."
            )
        if mes < 1 or mes > 12 or ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Mês ou ano inválido.")

        total = await GradeProvider.reabrir_unidade_para_correcao(
            session, unidade_id, mes, ano, username, motivo=motivo
        )
        if total == 0:
            raise HTTPException(
                status_code=400,
                detail="Nenhuma escala publicada encontrada nesta unidade para reabertura."
            )
        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="grades_lote",
            operacao="REABERTURA_UNIDADE_CORRECAO",
            registro_id=f"{unidade_id}:{mes}:{ano}",
            dados_anteriores={"status_unidade": "Publicada"},
            dados_posteriores={
                "status_unidade": "Em_Analise_DIVGP",
                "total_reabertas": total,
                "reaberto_por": username,
                "motivo": motivo
            }
        )
        await session.commit()
        return {
            "message": f"Unidade reaberta para correção ({total} escala(s)). A versão publicada anterior foi preservada no histórico e a unidade poderá ser republicada após os ajustes.",
            "total": total,
            "unidade_id": unidade_id,
            "mes": mes,
            "ano": ano
        }

    @staticmethod
    async def publish_all_in_unit(
        session: AsyncSession,
        unidade_id: int,
        mes: int,
        ano: int,
        username: str,
        user_groups: List[str] = None,
        is_admin: bool = False,
        forcar_envio_incompleto: bool = False,
        justificativa_lote: Optional[str] = None
    ):
        # Validar se o usuário é gestor do nível hierárquico mais alto ou DIVGP
        is_top = await GerenciaProvider.is_top_level_manager(session, username, unidade_id, user_groups)
        if not is_top and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Apenas a DIVGP (ou gestor de nível hierárquico superior) pode publicar ou republicar uma unidade."
            )

        resumo = await GradeController.get_resumo_lote(session, unidade_id, mes, ano)

        if resumo["total_colaboradores"] == 0:
            raise HTTPException(
                status_code=400,
                detail="Nenhum colaborador lotado nesta unidade para o período selecionado."
            )

        divergentes = []
        for d in resumo["divergentes_ch"]:
            if "Excedente" in d["motivo"] and is_admin:
                continue
            divergentes.append(f"{d['nome']} ({d['motivo']})")

        if divergentes:
            lista_str = "; ".join(divergentes[:5])
            mais_str = f" e mais {len(divergentes) - 5} colaborador(es)" if len(divergentes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Não foi possível publicar a unidade pois existem {len(divergentes)} escala(s) com divergência de carga horária não justificada: "
                    f"{lista_str}{mais_str}. Corrija os turnos ou informe uma justificativa nas observações da escala."
                )
            )

        if resumo["total_sem_escala"] > 0 and not forcar_envio_incompleto:
            faltantes = [f"{s['nome']} ({s['motivo']})" for s in resumo["sem_escala"]]
            lista_str = "; ".join(faltantes[:5])
            mais_str = f" e mais {len(faltantes) - 5} colaborador(es)" if len(faltantes) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Publicação de unidade com lote incompleto: existem {len(faltantes)} colaborador(es) na unidade sem escala preenchida ({lista_str}{mais_str}). "
                    f"Complete todas as escalas da unidade ou confirme a publicação parcial justificada."
                )
            )

        pub_res = await GradeProvider.publish_all_in_unit(
            session, unidade_id, mes, ano, username, justificativa_lote=justificativa_lote
        )
        total = pub_res["total"]
        versao = pub_res["versao"]
        is_repub = pub_res["is_republicacao"]
        uorg_nome = pub_res["uorg_nome"]
        data_pub_iso = pub_res["data_publicacao"]
        agora_fmt = datetime.fromisoformat(data_pub_iso).strftime("%d/%m/%Y %H:%M")

        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="unidade_publicacao_versoes",
            operacao="REPUBLICACAO_UNIDADE" if is_repub else "PUBLICACAO_UNIDADE",
            registro_id=f"{unidade_id}:{mes}:{ano}:v{versao}",
            dados_anteriores={
                "total_prontas": resumo["total_prontas_envio"],
                "total_publicadas_antes": resumo["total_publicadas"],
                "versao_anterior_preservada": (versao - 1) if is_repub else None
            },
            dados_posteriores={
                "status_unidade": "Publicada",
                "uorg_id": unidade_id,
                "uorg_nome": uorg_nome,
                "versao": versao,
                "is_republicacao": is_repub,
                "total_publicadas": total,
                "publicado_por": username,
                "data_publicacao": data_pub_iso,
                "lote_completo": resumo["lote_completo"],
                "motivo_republicacao": justificativa_lote
            }
        )
        await session.commit()

        tipo_label = f"Republicada (Versão v{versao} — versão anterior v{versao - 1} preservada no histórico)" if is_repub else f"Publicada (Versão v{versao})"
        return {
            "message": f"Unidade '{uorg_nome}' {tipo_label}: {total} escala(s) disponibilizada(s) para consulta por {username} em {agora_fmt}.",
            "total": total,
            "versao": versao,
            "versao_id": pub_res["versao_id"],
            "is_republicacao": is_repub,
            "uorg_id": unidade_id,
            "uorg_nome": uorg_nome,
            "publicado_por": username,
            "data_publicacao": data_pub_iso,
            "lote_completo": resumo["lote_completo"]
        }

    @staticmethod
    async def get_indicators(
        session: AsyncSession,
        unidade_id: Optional[int],
        mes: int,
        ano: int,
        posto_id: Optional[int] = None,
        cargo_id: Optional[int] = None,
        search_term: Optional[str] = None,
        incluir_subordinadas: bool = True
    ) -> Dict[str, int]:
        if mes < 1 or mes > 12:
            raise HTTPException(status_code=400, detail="Mês inválido. O mês deve estar entre 1 e 12.")
        if ano < 2000 or ano > 2100:
            raise HTTPException(status_code=400, detail="Ano inválido.")

        return await GradeProvider.get_indicators(
            session=session,
            unidade_id=unidade_id,
            mes=mes,
            ano=ano,
            posto_id=posto_id,
            cargo_id=cargo_id,
            search_term=search_term,
            incluir_subordinadas=incluir_subordinadas
        )

    @staticmethod
    async def get_by_id(session: AsyncSession, id: int):
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        return grade

    @staticmethod
    async def create(session: AsyncSession, data: dict, username: str, is_admin: bool = False):
        funcionario_id = data.get("funcionario_id")
        unidade_id = data.get("unidade_id")
        posto_id = data.get("posto_id")
        mes = data.get("mes")
        ano = data.get("ano")
        permitir_excedente = data.pop("permitir_excedente", False)

        if not funcionario_id or not unidade_id or not mes or not ano:
            raise HTTPException(
                status_code=400, 
                detail="Funcionário, Unidade, Mês e Ano são obrigatórios."
            )

        # Se posto_id não veio no payload, resolver automaticamente pela lotação ativa do colaborador naquela unidade
        if not posto_id:
            func_obj = await FuncionarioProvider.get_by_id(session, int(funcionario_id))
            if func_obj and getattr(func_obj, "lotacoes", None):
                _, last_d = calendar.monthrange(int(ano), int(mes))
                m_ini = date(int(ano), int(mes), 1)
                m_fim = date(int(ano), int(mes), last_d)
                lot_match = next(
                    (
                        l for l in func_obj.lotacoes
                        if l.uorg_id == int(unidade_id)
                        and l.posto_id is not None
                        and l.data_inicio <= m_fim
                        and (l.data_fim is None or l.data_fim >= m_ini)
                    ),
                    None
                )
                if lot_match:
                    posto_id = lot_match.posto_id
                    data["posto_id"] = posto_id

        existente = await GradeProvider.get_by_funcionario_unidade_mes_ano(
            session, funcionario_id, unidade_id, mes, ano, posto_id=posto_id
        )
        if existente and existente.status == "Publicada" and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="A grade deste colaborador já foi publicada para a DIVGP e está bloqueada para alterações pelo gerente. Contate a DIVGP ou o administrador."
            )

        dias = data.pop("dias", [])

        # Validação de bloqueio de inclusão de escala em período de férias vigente
        dias = await GradeController._validar_bloqueio_ferias(
            session=session,
            funcionario_id=int(funcionario_id),
            mes=int(mes),
            ano=int(ano),
            dias=dias
        )

        # Validação de regras específicas de negócio por escala
        await GradeController._validar_regras_escala(
            session=session,
            funcionario_id=funcionario_id,
            dias=dias,
            unidade_id=int(unidade_id),
            posto_id=int(posto_id) if posto_id else None,
            mes=int(mes),
            ano=int(ano),
            grade_id_atual=existente.id if existente else None
        )

        # Validação da carga horária (exige carga completa ou justificativa se já estiver enviando/publicando)
        status_req = data.get("status", "Rascunho")
        exigir_completa = status_req in (
            "Enviada", "Enviada_Superior", "Aguardando_Revisao",
            "Em_Revisao", "Aguardando_DIVGP", "Em_Analise_DIVGP",
            "Aprovada", "Publicada"
        )
        await GradeController._validar_carga_horaria(
            session=session,
            funcionario_id=funcionario_id,
            unidade_id=unidade_id,
            mes=mes,
            ano=ano,
            dias=dias,
            permitir_excedente=permitir_excedente or is_admin,
            exigir_carga_completa_ou_justificativa=exigir_completa,
            observacao=data.get("observacao"),
            posto_id=int(posto_id) if posto_id else None,
            grade_id_atual=existente.id if existente else None
        )

        if existente:
            return await GradeProvider.update(session, existente.id, data, dias, username)

        return await GradeProvider.create(session, data, dias, username)

    @staticmethod
    async def update(session: AsyncSession, id: int, data: dict, username: str, is_admin: bool = False):
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        if grade.status == "Publicada" and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="A grade já foi publicada para a DIVGP e está bloqueada para alterações pelo gerente da área. Contate a DIVGP para solicitar reabertura."
            )

        permitir_excedente = data.pop("permitir_excedente", False)
        dias = data.pop("dias", None)
        posto_efetivo = data.get("posto_id") if ("posto_id" in data and data.get("posto_id") is not None) else grade.posto_id

        # IMPORTANTE: Se o usuário selecionou um Posto de Serviço diferente do posto gravado nesta grade
        # (e a grade atual já pertencia a outro posto válido), cria ou atualiza a grade daquele novo Posto de Serviço
        # sem apagar ou sobrescrever a grade do posto anterior!
        if (
            posto_efetivo is not None
            and grade.posto_id is not None
            and int(posto_efetivo) != int(grade.posto_id)
        ):
            target_grade_posto = await GradeProvider.get_by_funcionario_unidade_mes_ano(
                session,
                grade.funcionario_id,
                grade.uorg_id,
                grade.mes,
                grade.ano,
                posto_id=int(posto_efetivo)
            )
            if target_grade_posto and target_grade_posto.id != grade.id:
                return await GradeController.update(
                    session=session,
                    id=target_grade_posto.id,
                    data={**data, "dias": dias, "permitir_excedente": permitir_excedente},
                    username=username,
                    is_admin=is_admin
                )
            else:
                return await GradeController.create(
                    session=session,
                    data={
                        "funcionario_id": grade.funcionario_id,
                        "unidade_id": grade.uorg_id,
                        "posto_id": int(posto_efetivo),
                        "mes": grade.mes,
                        "ano": grade.ano,
                        "status": data.get("status") or "Rascunho",
                        "observacao": data.get("observacao") if ("observacao" in data) else grade.observacao,
                        "permitir_excedente": permitir_excedente,
                        "dias": dias or []
                    },
                    username=username,
                    is_admin=is_admin
                )

        if dias is not None:
            # Validação de bloqueio de inclusão de escala em período de férias vigente
            dias = await GradeController._validar_bloqueio_ferias(
                session=session,
                funcionario_id=grade.funcionario_id,
                mes=grade.mes,
                ano=grade.ano,
                dias=dias
            )

            # Validação de regras específicas de negócio por escala
            await GradeController._validar_regras_escala(
                session=session,
                funcionario_id=grade.funcionario_id,
                dias=dias,
                unidade_id=grade.uorg_id,
                posto_id=int(posto_efetivo) if posto_efetivo else None,
                mes=grade.mes,
                ano=grade.ano,
                grade_id_atual=grade.id
            )

            # Validação da carga horária (exige carga completa ou justificativa se estiver enviando/publicando)
            status_req = data.get("status") or grade.status or "Rascunho"
            exigir_completa = status_req in (
                "Enviada", "Enviada_Superior", "Aguardando_Revisao",
                "Em_Revisao", "Aguardando_DIVGP", "Em_Analise_DIVGP",
                "Aprovada", "Publicada"
            )
            obs_efetiva = data.get("observacao") if ("observacao" in data) else grade.observacao
            await GradeController._validar_carga_horaria(
                session=session,
                funcionario_id=grade.funcionario_id,
                unidade_id=grade.unidade_id,
                mes=grade.mes,
                ano=grade.ano,
                dias=dias,
                permitir_excedente=permitir_excedente or is_admin,
                exigir_carga_completa_ou_justificativa=exigir_completa,
                observacao=obs_efetiva,
                posto_id=int(posto_efetivo) if posto_efetivo else None,
                grade_id_atual=grade.id
            )

        atualizado = await GradeProvider.update(session, id, data, dias, username)
        return atualizado

    @staticmethod
    async def delete(session: AsyncSession, id: int, is_admin: bool = False):
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")

        if grade.status == "Publicada" and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="A grade já foi publicada para a DIVGP. e não pode ser excluída pelo gerente da área."
            )

        sucesso = await GradeProvider.delete(session, id)
        if not sucesso:
            raise HTTPException(status_code=500, detail="Erro ao excluir a grade.")
        return {"message": "Grade excluída com sucesso."}

    @staticmethod
    async def copy_grade(session: AsyncSession, data: dict, username: str, is_admin: bool = False):
        source_func_id = data.get("source_func_id")
        source_func_ids = data.get("source_func_ids") or []
        source_unidade_id = data.get("source_unidade_id")
        source_mes = data.get("source_mes")
        source_ano = data.get("source_ano")
        target_func_ids = data.get("target_func_ids", [])
        target_unidade_id = data.get("target_unidade_id") or source_unidade_id
        target_posto_id = data.get("target_posto_id")
        target_mes = data.get("target_mes") or source_mes
        target_ano = data.get("target_ano") or source_ano

        if not source_unidade_id or not source_mes or not source_ano:
            raise HTTPException(
                status_code=400,
                detail="Dados de origem (Unidade, Mês, Ano) são obrigatórios."
            )

        if not source_func_id and not source_func_ids:
            raise HTTPException(
                status_code=400,
                detail="Selecione ao menos um colaborador de origem."
            )

        if not target_func_ids:
            raise HTTPException(
                status_code=400,
                detail="Selecione ao menos um colaborador de destino para copiar a grade."
            )

        # Se não for admin, verificar se algum colaborador de destino já possui grade publicada
        if not is_admin:
            for t_func_id in target_func_ids:
                t_existente = await GradeProvider.get_by_funcionario_unidade_mes_ano(
                    session, t_func_id, target_unidade_id, target_mes, target_ano, posto_id=target_posto_id
                )
                if t_existente and t_existente.status == "Publicada":
                    raise HTTPException(
                        status_code=403,
                        detail=f"O colaborador de destino (ID {t_func_id}) já possui grade 'Publicada' para a DIVGP. e está bloqueado para sobrescrita."
                    )

        try:
            return await GradeProvider.copy_grade(
                session=session,
                source_func_id=source_func_id,
                source_unidade_id=source_unidade_id,
                source_mes=source_mes,
                source_ano=source_ano,
                target_func_ids=target_func_ids,
                target_unidade_id=target_unidade_id,
                target_mes=target_mes,
                target_ano=target_ano,
                login=username,
                source_func_ids=source_func_ids,
                target_posto_id=target_posto_id
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @staticmethod
    async def reabrir_grade(session: AsyncSession, id: int, username: str, is_admin: bool = False):
        if not is_admin:
            raise HTTPException(status_code=403, detail="Apenas a DIVGP. ou administradores podem reabrir uma grade já publicada.")
        grade = await GradeProvider.get_by_id(session, id)
        if not grade:
            raise HTTPException(status_code=404, detail="Grade não encontrada.")
        status_ant = grade.status
        agora = datetime.now()
        grade.status = "Rascunho"
        grade.login = username
        await GradeProvider.registrar_movimentacao(
            session=session,
            grade=grade,
            status_anterior=status_ant,
            status_novo="Rascunho",
            acao="REABERTURA",
            usuario=username,
            justificativa="Escala reaberta pela DIVGP para ajustes",
            data_hora=agora
        )
        await registrar_log(
            session=session,
            usuario=username,
            tela="Painel DIVGP",
            tabela="grades",
            operacao="REABERTURA",
            registro_id=id,
            dados_anteriores={"status": status_ant},
            dados_posteriores={"status": "Rascunho", "reaberto_por": username}
        )
        await session.commit()
        return await GradeProvider.get_by_id(session, id)

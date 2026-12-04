from typing import Optional
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.providers.funcionario_provider import FuncionarioProvider

class FuncionarioController:
    @staticmethod
    async def get_all(session: AsyncSession):
        return await FuncionarioProvider.get_all(session)
        
    @staticmethod
    async def get_by_id(session: AsyncSession, id: int):
        funcionario = await FuncionarioProvider.get_by_id(session, id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
        return funcionario

    @staticmethod
    def _sanitize_matricula(matricula: str) -> str:
        if not matricula:
            return ""
        m = str(matricula).strip()
        if m.startswith("99") and m.endswith("26") and len(m) > 4:
            m = m[2:-2]
        return m

    @staticmethod
    def _gerar_login_rede_padrao(nome: str) -> Optional[str]:
        import unicodedata
        if not nome:
            return None
        nfkd = unicodedata.normalize("NFKD", str(nome))
        limpo = "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()
        partes = [
            "".join(ch for ch in p if ch.isalnum())
            for p in limpo.split()
        ]
        partes = [p for p in partes if p and p not in ("de", "da", "do", "das", "dos", "e")]
        if not partes:
            return None
        if len(partes) == 1:
            return partes[0]
        return f"{partes[0]}.{partes[-1]}"

    @staticmethod
    async def create(session: AsyncSession, data: dict, login: str):
        if not data.get("matricula") or not data.get("nome"):
            raise HTTPException(status_code=400, detail="Matrícula e Nome são obrigatórios.")
        
        data["matricula"] = FuncionarioController._sanitize_matricula(data["matricula"])
        data["nome"] = data["nome"].strip().upper()
        if data.get("login_rede"):
            data["login_rede"] = str(data["login_rede"]).strip().lower()
        else:
            data["login_rede"] = FuncionarioController._gerar_login_rede_padrao(data["nome"])
            
        existente = await FuncionarioProvider.get_by_matricula(session, data["matricula"])
        if existente:
            raise HTTPException(status_code=400, detail="Já existe um colaborador com esta matrícula.")
            
        return await FuncionarioProvider.create(session, data, login)

    @staticmethod
    async def update(session: AsyncSession, id: int, data: dict, login: str):
        funcionario = await FuncionarioProvider.get_by_id(session, id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
            
        if "matricula" in data:
            data["matricula"] = FuncionarioController._sanitize_matricula(data["matricula"])
            if data["matricula"] != funcionario.matricula:
                existente = await FuncionarioProvider.get_by_matricula(session, data["matricula"])
                if existente:
                    raise HTTPException(status_code=400, detail="Já existe um colaborador com esta matrícula.")
        
        if "nome" in data and data["nome"]:
            data["nome"] = data["nome"].strip().upper()

        if "login_rede" in data:
            val_lr = (data.get("login_rede") or "").strip().lower()
            data["login_rede"] = val_lr if val_lr else None
                
        atualizado = await FuncionarioProvider.update(session, id, data, login)
        return atualizado

    @staticmethod
    async def delete(session: AsyncSession, id: int):
        funcionario = await FuncionarioProvider.get_by_id(session, id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
            
        from sqlalchemy import select, func
        from src.models.grade import Grade
        from src.models.funcionario_ferias import FuncionarioFerias

        # 1. Grades de escala associadas
        stmt_grade = select(func.count(Grade.id)).where(Grade.funcionario_id == id)
        res_grade = await session.execute(stmt_grade)
        total_grade = res_grade.scalar_one() or 0
        if total_grade > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Não é possível excluir o colaborador pois existem {total_grade} grade(s) de escala gerada(s) para ele no sistema."
            )

        # 2. Registros de férias
        stmt_ferias = select(func.count(FuncionarioFerias.id)).where(FuncionarioFerias.funcionario_id == id)
        res_ferias = await session.execute(stmt_ferias)
        total_ferias = res_ferias.scalar_one() or 0
        if total_ferias > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Não é possível excluir o colaborador pois existem {total_ferias} registro(s) de férias cadastrado(s) para ele."
            )

        sucesso = await FuncionarioProvider.delete(session, id)
        if not sucesso:
            raise HTTPException(status_code=500, detail="Erro ao excluir o colaborador.")
        return {"message": "Colaborador excluído com sucesso."}

    @staticmethod
    async def ajustar_inicio_lotacoes_abertas(session: AsyncSession, login: str):
        total_atualizados = await FuncionarioProvider.ajustar_inicio_lotacoes_abertas(session, "2025-01-01", login)
        return {
            "message": f"Data de início de {total_atualizados} lotações em aberto ajustadas com sucesso para 01/01/2025.",
            "total_atualizados": total_atualizados
        }

    @staticmethod
    async def add_lotacao(session: AsyncSession, funcionario_id: int, data: dict, login: str):
        funcionario = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
        
        return await FuncionarioProvider.add_lotacao(session, funcionario_id, data, login)

    @staticmethod
    async def update_lotacao(session: AsyncSession, funcionario_id: int, lotacao_id: int, data: dict, login: str):
        funcionario = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
            
        lotacao = await FuncionarioProvider.update_lotacao(session, lotacao_id, data, login)
        if not lotacao:
            raise HTTPException(status_code=404, detail="Lotação não encontrada.")
        return lotacao
        
    @staticmethod
    async def remove_lotacao(session: AsyncSession, funcionario_id: int, lotacao_id: int):
        # Could verify if lotacao belongs to funcionario_id, but skipping for simplicity
        sucesso = await FuncionarioProvider.remove_lotacao(session, lotacao_id)
        if not sucesso:
            raise HTTPException(status_code=404, detail="Lotação não encontrada.")
        return {"message": "Lotação removida com sucesso."}
        
    @staticmethod
    async def _verificar_permissao_divgp_ferias(session: AsyncSession, login: str, user_groups: list = None):
        from src.providers.gerencia_provider import GerenciaProvider
        scope = await GerenciaProvider.get_user_scope(session, login, user_groups or [])
        if not scope.get("is_admin"):
            raise HTTPException(
                status_code=403,
                detail="Apenas usuários com perfil DIVGP podem inserir, alterar ou excluir férias de colaboradores. Os demais perfis possuem acesso somente para visualização."
            )

    @staticmethod
    async def add_ferias(session: AsyncSession, funcionario_id: int, data: dict, login: str, user_groups: list = None):
        await FuncionarioController._verificar_permissao_divgp_ferias(session, login, user_groups)
        funcionario = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
            
        if data["data_inicio"] > data["data_fim"]:
            raise HTTPException(status_code=400, detail="Data de início não pode ser maior que a data de fim.")
        
        return await FuncionarioProvider.add_ferias(session, funcionario_id, data, login)

    @staticmethod
    async def update_ferias(session: AsyncSession, funcionario_id: int, ferias_id: int, data: dict, login: str, user_groups: list = None):
        await FuncionarioController._verificar_permissao_divgp_ferias(session, login, user_groups)
        funcionario = await FuncionarioProvider.get_by_id(session, funcionario_id)
        if not funcionario:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")

        if data.get("data_inicio") and data.get("data_fim") and data["data_inicio"] > data["data_fim"]:
            raise HTTPException(status_code=400, detail="Data de início não pode ser maior que a data de fim.")

        atualizada = await FuncionarioProvider.update_ferias(session, funcionario_id, ferias_id, data, login)
        if not atualizada:
            raise HTTPException(status_code=404, detail="Registro de férias não encontrado.")
        return atualizada
        
    @staticmethod
    async def remove_ferias(session: AsyncSession, funcionario_id: int, ferias_id: int, login: str = "sistema", user_groups: list = None):
        await FuncionarioController._verificar_permissao_divgp_ferias(session, login, user_groups)
        sucesso = await FuncionarioProvider.remove_ferias(session, ferias_id, login)
        if not sucesso:
            raise HTTPException(status_code=404, detail="Férias não encontrada.")
        return {"message": "Férias removida com sucesso."}

    @staticmethod
    async def get_ferias_consolidado(
        session: AsyncSession,
        mes: int = None,
        ano: int = None,
        uorg_id: int = None,
        search: str = None,
        origem_dados: str = None
    ):
        return await FuncionarioProvider.get_ferias_consolidado(
            session=session,
            mes=mes,
            ano=ano,
            uorg_id=uorg_id,
            search=search,
            origem_dados=origem_dados
        )

    @staticmethod
    async def importar_ferias_controlado(
        session: AsyncSession,
        registros: list,
        login: str,
        user_groups: list = None,
        origem_dados: str = "IMPORTACAO_PLANILHA",
        lote_importacao: str = None,
        apenas_validar: bool = False
    ):
        await FuncionarioController._verificar_permissao_divgp_ferias(session, login, user_groups)
        if not registros:
            raise HTTPException(status_code=400, detail="Nenhum registro de férias informado para importação.")
        return await FuncionarioProvider.importar_ferias_controlado(
            session=session,
            registros=registros,
            login=login,
            origem_dados=origem_dados,
            lote_importacao=lote_importacao,
            apenas_validar=apenas_validar
        )

    @staticmethod
    async def ressincronizar_todas_ferias_grades(
        session: AsyncSession,
        login: str,
        user_groups: list = None,
        mes: int = None,
        ano: int = None,
        uorg_id: int = None
    ):
        await FuncionarioController._verificar_permissao_divgp_ferias(session, login, user_groups)
        return await FuncionarioProvider.ressincronizar_todas_ferias_grades(
            session=session,
            mes=mes,
            ano=ano,
            uorg_id=uorg_id
        )

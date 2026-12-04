from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from src.resources.database import get_app_db_session
from src.controllers.grade_controller import GradeController
from src.auth.auth import auth_handler

router = APIRouter(
    prefix="/api/grades",
    tags=["Grades"],
    dependencies=[Depends(auth_handler.decode_token)]
)

# Roteador público (sem exigência de login) que expõe EXCLUSIVAMENTE escalas com status == 'Publicada'
public_router = APIRouter(
    prefix="/api/consulta-publica",
    tags=["Consulta Pública de Escalas"]
)

# --- Schemas ---
class GradeDiaBase(BaseModel):
    dia: int
    escala_id: Optional[int] = None
    legenda_sigla: Optional[str] = None
    descricao: Optional[str] = None

class GradeDiaCreate(GradeDiaBase):
    pass

class GradeDiaResponse(GradeDiaBase):
    id: int
    grade_id: int
    model_config = ConfigDict(from_attributes=True)

class GradeBase(BaseModel):
    funcionario_id: int
    unidade_id: int
    posto_id: Optional[int] = None
    mes: int
    ano: int
    status: Optional[str] = "Rascunho"
    carga_horaria_informada: Optional[float] = None
    observacao: Optional[str] = None

class GradeCreate(GradeBase):
    permitir_excedente: bool = False
    dias: List[GradeDiaCreate] = []

class GradeUpdate(BaseModel):
    posto_id: Optional[int] = None
    status: Optional[str] = None
    carga_horaria_informada: Optional[float] = None
    observacao: Optional[str] = None
    permitir_excedente: bool = False
    dias: Optional[List[GradeDiaCreate]] = None

class GradeMovimentacaoResponse(BaseModel):
    id: int
    grade_id: int
    uorg_id: Optional[int] = None
    mes: Optional[int] = None
    ano: Optional[int] = None
    funcionario_nome: Optional[str] = None
    funcionario_matricula: Optional[str] = None
    status_anterior: Optional[str] = None
    status_novo: str
    acao: str
    usuario: str
    justificativa: Optional[str] = None
    data_hora: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class GradeResponse(GradeBase):
    id: int
    login: Optional[str] = ""
    data_alteracao: Optional[datetime] = None
    enviado_por: Optional[str] = None
    data_envio: Optional[datetime] = None
    revisado_por: Optional[str] = None
    data_revisao: Optional[datetime] = None
    aprovado_por: Optional[str] = None
    data_aprovacao: Optional[datetime] = None
    publicado_por: Optional[str] = None
    data_publicacao: Optional[datetime] = None
    versao_publicada: Optional[int] = 0
    devolvido_por: Optional[str] = None
    data_devolucao: Optional[datetime] = None
    justificativa_devolucao: Optional[str] = None
    dias: List[GradeDiaResponse] = []
    movimentacoes: List[GradeMovimentacaoResponse] = []
    model_config = ConfigDict(from_attributes=True)

class LotacaoItemInfo(BaseModel):
    unidade_id: Optional[int] = None
    unidade_nome: str
    posto_id: Optional[int] = None
    posto_nome: str
    is_atual: bool = False

class OutraAlocacaoDiaItemResponse(BaseModel):
    sigla: str
    uorg_id: Optional[int] = None
    posto_id: Optional[int] = None
    unidade_nome: str
    posto_nome: Optional[str] = None
    horas: float = 0.0
    descricao: Optional[str] = None
    is_atual: bool = False

class AlocacaoDiaCompletaItemResponse(BaseModel):
    sigla: str
    uorg_id: Optional[int] = None
    posto_id: Optional[int] = None
    local_nome: str
    posto_nome: Optional[str] = None
    horas: float = 0.0
    is_atual: bool = False

class DiaMatrixItem(BaseModel):
    dia: int
    sigla: Optional[str] = None
    escala_id: Optional[int] = None
    descricao: Optional[str] = None
    horas: float = 0.0
    horas_outras: float = 0.0
    is_ferias: bool = False
    is_feriado: bool = False
    feriado_nome: Optional[str] = None
    outra_unidade_sigla: Optional[str] = None
    outra_unidade_nome: Optional[str] = None
    is_outra_unidade: bool = False
    outras_alocacoes: List[OutraAlocacaoDiaItemResponse] = []
    todas_alocacoes_dia: List[AlocacaoDiaCompletaItemResponse] = []

class AlertaInconsistenciaMatrixItemResponse(BaseModel):
    codigo: str
    severidade: str
    comportamento: str
    mensagem: str
    detalhe: Optional[str] = None

class FeriasPeriodoMatrixItem(BaseModel):
    id: int
    data_inicio: str
    data_fim: str
    origem_dados: Optional[str] = "CADASTRO_DIVGP"
    lote_importacao: Optional[str] = None
    observacao: Optional[str] = None
    login: Optional[str] = None
    data_alteracao: Optional[str] = None

class GradeMatrixItemResponse(BaseModel):
    funcionario_id: int
    matricula: str
    nome: str
    cargo: str
    cargo_id: int
    unidade_id: Optional[int] = None
    posto_id: Optional[int] = None
    escala_padrao: str
    escala_codigo: Optional[str] = "-"
    posto_nome: str
    carga_horaria_total: Optional[int] = None
    carga_horaria_semanal: int = 40
    vinculo: Optional[str] = None
    carga_horaria_sugerida: Optional[float] = None
    carga_horaria_informada: Optional[float] = None
    carga_horaria_mensal_teto: float = 160.0
    total_horas_escaladas: float = 0.0
    total_horas_unidade: float = 0.0
    horas_excedentes: float = 0.0
    saldo_horas: float = 0.0
    ultrapassou_carga_horaria: bool = False
    incompleta_carga_horaria: bool = False
    tem_inconsistencia: bool = False
    tipo_inconsistencia: Optional[str] = None
    tem_justificativa: bool = False
    dias_preenchidos_count: Optional[int] = 0
    total_dias_mes: Optional[int] = 30
    dias_sem_lancamento_count: Optional[int] = 0
    escala_incompleta_dias: bool = False
    detalhamento_carga_horaria: Optional[str] = None
    alertas_inconsistencias: List[AlertaInconsistenciaMatrixItemResponse] = []
    has_multiple_lotacoes: bool = False
    total_lotacoes: int = 1
    lotacoes_info: List[LotacaoItemInfo] = []
    is_ferias_mes: bool = False
    ferias_periodos: List[FeriasPeriodoMatrixItem] = []
    is_diarista: bool = False
    grade_id: Optional[int] = None
    grade_status: str
    is_bloqueada: bool = False
    observacao: Optional[str] = None
    enviado_por: Optional[str] = None
    data_envio: Optional[str] = None
    revisado_por: Optional[str] = None
    data_revisao: Optional[str] = None
    aprovado_por: Optional[str] = None
    data_aprovacao: Optional[str] = None
    publicado_por: Optional[str] = None
    data_publicacao: Optional[str] = None
    versao_publicada: Optional[int] = 0
    devolvido_por: Optional[str] = None
    data_devolucao: Optional[str] = None
    justificativa_devolucao: Optional[str] = None
    dias: List[DiaMatrixItem]

class GradeIndicatorsResponse(BaseModel):
    total_colaboradores: int
    total_ferias: int
    total_multiplas_lotacoes: int
    total_inconsistencias: int = 0

class GradeCopyRequest(BaseModel):
    source_func_id: Optional[int] = None
    source_func_ids: Optional[List[int]] = None
    source_unidade_id: int
    source_mes: int
    source_ano: int
    target_func_ids: Optional[List[int]] = None
    target_unidade_id: Optional[int] = None
    target_posto_id: Optional[int] = None
    target_mes: Optional[int] = None
    target_ano: Optional[int] = None

class GradeDevolverRequest(BaseModel):
    motivo: Optional[str] = None

class GradeEnviarSuperiorRequest(BaseModel):
    observacao: Optional[str] = None

class GradeEnvioLoteRequest(BaseModel):
    forcar_envio_incompleto: bool = False
    apenas_corretas: bool = False
    justificativa_lote: Optional[str] = None


# --- Dependência de Usuário e Papel ---
async def get_current_user_info(
    current_user: dict = Depends(auth_handler.decode_token),
    session: AsyncSession = Depends(get_app_db_session)
) -> dict:
    from src.providers.gerencia_provider import GerenciaProvider
    username = current_user.get("sub") or current_user.get("username") or "user"
    groups = current_user.get("groups", []) or []
    scope = await GerenciaProvider.get_user_scope(session, username, groups)
    is_admin = bool(scope.get("is_admin") or scope.get("nivel") in ("DIVGP_ADMIN", "DIGP_ADMIN"))
    return {
        "username": username,
        "groups": groups,
        "is_admin": is_admin,
        "is_system_admin": bool(scope.get("is_system_admin")),
        "nivel": scope.get("nivel")
    }


# --- Endpoints ---

@router.get("", response_model=List[GradeMatrixItemResponse])
async def get_matrix(
    mes: int = Query(..., ge=1, le=12, description="Mês da grade (1-12)"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano da grade (ex: 2026)"),
    unidade_id: Optional[int] = Query(None, description="ID da Unidade"),
    cargo_id: Optional[int] = Query(None, description="Filtrar por Categoria/Cargo"),
    posto_id: Optional[int] = Query(None, description="Filtrar por Posto de Serviço"),
    search: Optional[str] = Query(None, description="Busca por nome ou matrícula"),
    status: Optional[str] = Query(None, description="Filtrar por Status (Rascunho, Enviada, Aprovada, Publicada)"),
    apenas_publicadas: bool = Query(False, description="Exibir apenas grades publicadas (Visão DIVGP.)"),
    incluir_subordinadas: bool = Query(True, description="Incluir unidades subordinadas da hierarquia"),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.get_matrix(
        session=session,
        unidade_id=unidade_id,
        mes=mes,
        ano=ano,
        cargo_id=cargo_id,
        search_term=search,
        status_filter=status,
        apenas_publicadas=apenas_publicadas,
        posto_id=posto_id,
        incluir_subordinadas=incluir_subordinadas,
        username=user_info["username"],
        user_groups=user_info.get("groups"),
        is_admin=user_info.get("is_admin", False)
    )


@router.get("/indicadores", response_model=GradeIndicatorsResponse)
async def get_indicators(
    mes: int = Query(..., ge=1, le=12),
    ano: int = Query(..., ge=2000, le=2100),
    unidade_id: Optional[int] = Query(None),
    cargo_id: Optional[int] = Query(None),
    posto_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    incluir_subordinadas: bool = Query(True),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.get_indicators(
        session=session,
        unidade_id=unidade_id,
        mes=mes,
        ano=ano,
        posto_id=posto_id,
        cargo_id=cargo_id,
        search_term=search,
        incluir_subordinadas=incluir_subordinadas,
        username=user_info["username"],
        user_groups=user_info.get("groups"),
        is_admin=user_info.get("is_admin", False)
    )


@router.get("/resumo-lote")
async def get_resumo_lote(
    unidade_id: Optional[int] = Query(None, description="ID da Unidade/UORG (opcional)"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço (opcional)"),
    cargo_id: Optional[int] = Query(None, description="ID do Cargo/Categoria (opcional)"),
    status: Optional[str] = Query(None, description="Filtro de status da escala (opcional)"),
    apenas_publicadas: bool = Query(False, description="Filtrar apenas escalas publicadas"),
    search: Optional[str] = Query(None, description="Busca por nome ou matrícula do colaborador"),
    incluir_subordinadas: bool = Query(False, description="Incluir unidades subordinadas na hierarquia"),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna diagnóstico completo do conjunto de escalas correspondente aos filtros ativos antes do envio/publicação em lote.
    """
    return await GradeController.get_resumo_lote(
        session, unidade_id, mes, ano,
        username=user_info["username"],
        user_groups=user_info.get("groups"),
        is_admin=user_info.get("is_admin", False),
        posto_id=posto_id,
        cargo_id=cargo_id,
        status_filter=status,
        apenas_publicadas=apenas_publicadas,
        search_term=search,
        incluir_subordinadas=incluir_subordinadas
    )


@router.get("/historico-lote")
async def get_historico_lote_unidade(
    unidade_id: int = Query(..., description="ID da Unidade/UORG"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna o histórico cronológico das movimentações do conjunto de escalas de uma unidade.
    """
    return await GradeController.get_historico_lote_unidade(session, unidade_id, mes, ano)


@router.get("/versoes-publicadas")
async def get_versoes_publicadas_unidade(
    unidade_id: int = Query(..., description="ID da Unidade/UORG"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna o histórico de todas as versões publicadas de uma unidade (v1, v2, v3...),
    preservando os snapshots anteriores após republicações.
    """
    return await GradeController.get_versoes_publicadas_unidade(session, unidade_id, mes, ano)


@router.get("/historico-escalas-publicadas")
async def get_historico_escalas_publicadas_unidades(
    unidade_id: Optional[int] = Query(None, description="Filtrar por Unidade/UORG"),
    mes: Optional[int] = Query(None, ge=1, le=12, description="Filtrar por Mês"),
    ano: Optional[int] = Query(None, ge=2000, le=2100, description="Filtrar por Ano"),
    search_unidade: Optional[str] = Query(None, description="Busca textual pelo nome da unidade"),
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna o histórico estruturado de escalas publicadas de meses anteriores e atuais
    (Unidade | Competência | Versão | Publicação).
    """
    return await GradeController.get_historico_escalas_publicadas_unidades(
        session=session,
        unidade_id=unidade_id,
        mes=mes,
        ano=ano,
        search_unidade=search_unidade
    )


@router.get("/versoes-publicadas/{versao_id}")
async def get_versao_publicada_by_id(
    versao_id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna o snapshot completo preservado de uma versão específica publicada de uma unidade.
    """
    return await GradeController.get_versao_publicada_by_id(session, versao_id)


@router.post("/reabrir-unidade")
async def reabrir_unidade_para_correcao(
    unidade_id: int = Query(..., description="ID da Unidade/UORG"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    data: Optional[GradeDevolverRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Reabre as escalas publicadas de uma unidade para correção e posterior republicação,
    preservando a versão publicada anterior no histórico.
    """
    motivo = data.motivo if data else None
    return await GradeController.reabrir_unidade_para_correcao(
        session=session,
        unidade_id=unidade_id,
        mes=mes,
        ano=ano,
        username=user_info["username"],
        motivo=motivo,
        is_admin=user_info["is_admin"]
    )


@router.get("/{id}/historico")
async def get_historico_grade(
    id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Retorna o histórico de movimentações de uma escala específica.
    """
    return await GradeController.get_historico_grade(session, id)


@router.get("/{id}", response_model=GradeResponse)
async def get_by_id(
    id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.get_by_id(session, id)


@router.post("", response_model=GradeResponse)
async def create(
    data: GradeCreate,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.create(
        session=session, 
        data=data.model_dump(), 
        username=user_info["username"], 
        is_admin=user_info["is_admin"],
        user_groups=user_info.get("groups")
    )


@router.put("/{id}", response_model=GradeResponse)
async def update(
    id: int,
    data: GradeUpdate,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.update(
        session=session, 
        id=id, 
        data=data.model_dump(exclude_unset=True), 
        username=user_info["username"], 
        is_admin=user_info["is_admin"],
        user_groups=user_info.get("groups")
    )


@router.post("/{id}/enviar-superior", response_model=GradeResponse)
async def enviar_superior(
    id: int,
    data: Optional[GradeEnviarSuperiorRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Libera/encaminha a escala para o nível hierárquico superior (UORG Pai).
    """
    observacao = data.observacao if data else None
    return await GradeController.enviar_superior(
        session, id, user_info["username"], observacao,
        user_groups=user_info.get("groups"),
        is_admin=user_info.get("is_admin", False)
    )


@router.post("/enviar-lote-superior")
async def enviar_lote_superior(
    unidade_id: Optional[int] = Query(None, description="ID da UORG (opcional)"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço (opcional)"),
    cargo_id: Optional[int] = Query(None, description="ID do Cargo/Categoria (opcional)"),
    status: Optional[str] = Query(None, description="Filtro de status da escala (opcional)"),
    apenas_publicadas: bool = Query(False, description="Filtrar apenas escalas publicadas"),
    search: Optional[str] = Query(None, description="Busca por nome ou matrícula do colaborador"),
    incluir_subordinadas: bool = Query(False, description="Incluir unidades subordinadas na hierarquia"),
    forcar_envio_incompleto: bool = Query(False, description="Confirmar envio parcial quando houver colaboradores sem escala"),
    apenas_corretas: bool = Query(False, description="Enviar somente as escalas corretas/válidas"),
    data: Optional[GradeEnvioLoteRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Libera em lote todas as escalas filtradas na tela para a chefia superior imediata (Aguardando revisão).
    """
    forcar = forcar_envio_incompleto or (data.forcar_envio_incompleto if data else False)
    somente_corretas = apenas_corretas or (data.apenas_corretas if data else False)
    justif = data.justificativa_lote if data else None
    return await GradeController.enviar_lote_superior(
        session, unidade_id, mes, ano, user_info["username"],
        forcar_envio_incompleto=forcar, justificativa_lote=justif,
        apenas_corretas=somente_corretas,
        user_groups=user_info.get("groups"),
        is_admin=user_info.get("is_admin", False),
        posto_id=posto_id,
        cargo_id=cargo_id,
        status_filter=status,
        apenas_publicadas=apenas_publicadas,
        search_term=search,
        incluir_subordinadas=incluir_subordinadas
    )


@router.post("/{id}/iniciar-revisao", response_model=GradeResponse)
async def iniciar_revisao(
    id: int,
    data: Optional[GradeEnviarSuperiorRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Chefia da unidade inicia a revisão da escala (Em revisão).
    """
    observacao = data.observacao if data else None
    return await GradeController.iniciar_revisao(
        session, id, user_info["username"], observacao, user_info.get("groups"), user_info.get("is_admin", False)
    )


@router.post("/{id}/enviar-divgp", response_model=GradeResponse)
async def enviar_divgp(
    id: int,
    data: Optional[GradeEnviarSuperiorRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Chefia da unidade encaminha a escala para a DIVGP (Aguardando DIVGP).
    """
    observacao = data.observacao if data else None
    return await GradeController.enviar_divgp(
        session, id, user_info["username"], observacao, user_info.get("groups"), user_info.get("is_admin", False)
    )


@router.post("/enviar-lote-divgp")
async def enviar_lote_divgp(
    unidade_id: Optional[int] = Query(None, description="ID da Unidade/UORG (opcional)"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço (opcional)"),
    cargo_id: Optional[int] = Query(None, description="ID do Cargo/Categoria (opcional)"),
    status: Optional[str] = Query(None, description="Filtro de status da escala (opcional)"),
    apenas_publicadas: bool = Query(False, description="Filtrar apenas escalas publicadas"),
    search: Optional[str] = Query(None, description="Busca por nome ou matrícula do colaborador"),
    incluir_subordinadas: bool = Query(False, description="Incluir unidades subordinadas na hierarquia"),
    forcar_envio_incompleto: bool = Query(False, description="Confirmar envio parcial quando houver colaboradores sem escala"),
    apenas_corretas: bool = Query(False, description="Enviar somente as escalas corretas/válidas para a DIVGP"),
    data: Optional[GradeEnvioLoteRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Chefia da unidade encaminha em lote as escalas filtradas na tela para a DIVGP (Aguardando DIVGP).
    """
    forcar = forcar_envio_incompleto or (data.forcar_envio_incompleto if data else False)
    somente_corretas = apenas_corretas or (data.apenas_corretas if data else False)
    justif = data.justificativa_lote if data else None
    return await GradeController.enviar_lote_divgp(
        session, unidade_id, mes, ano, user_info["username"],
        user_info.get("groups"), user_info.get("is_admin", False),
        forcar_envio_incompleto=forcar, justificativa_lote=justif,
        apenas_corretas=somente_corretas,
        posto_id=posto_id,
        cargo_id=cargo_id,
        status_filter=status,
        apenas_publicadas=apenas_publicadas,
        search_term=search,
        incluir_subordinadas=incluir_subordinadas
    )


@router.post("/{id}/iniciar-analise-divgp", response_model=GradeResponse)
async def iniciar_analise_divgp(
    id: int,
    data: Optional[GradeEnviarSuperiorRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    DIVGP inicia a análise da escala (Em análise DIVGP).
    """
    observacao = data.observacao if data else None
    return await GradeController.iniciar_analise_divgp(
        session, id, user_info["username"], observacao, user_info.get("is_admin", False)
    )


@router.post("/{id}/aprovar", response_model=GradeResponse)
async def aprovar_grade(
    id: int,
    data: Optional[GradeEnviarSuperiorRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    DIVGP aprova a escala para publicação (Aprovada).
    """
    observacao = data.observacao if data else None
    return await GradeController.aprovar_grade(
        session, id, user_info["username"], observacao, user_info.get("is_admin", False)
    )


@router.post("/{id}/devolver", response_model=GradeResponse)
async def devolver_grade(
    id: int,
    data: Optional[GradeDevolverRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Devolve a escala para o gestor subordinado realizar correções, registrando justificativa de devolução.
    """
    motivo = data.motivo if data else None
    return await GradeController.devolver_grade(
        session, id, user_info["username"], motivo, user_info.get("groups"), user_info.get("is_admin", False)
    )


@router.post("/{id}/publicar", response_model=GradeResponse)
async def publish_grade(
    id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Homologa e libera a escala para publicação pela DIVGP. Restrito ao gestor de nível superior mais alto da cadeia ou DIVGP.
    """
    return await GradeController.publish_grade(
        session, id, user_info["username"], user_info.get("groups"), user_info.get("is_admin", False)
    )


@router.post("/{id}/reabrir", response_model=GradeResponse)
async def reabrir_grade(
    id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Reabre uma grade bloqueada (retorna para status 'Rascunho'). Permitido apenas para DIVGP. e Administradores.
    """
    return await GradeController.reabrir_grade(
        session=session,
        id=id,
        username=user_info["username"],
        is_admin=user_info["is_admin"]
    )


@router.post("/publicar-lote")
async def publish_all_in_unit(
    unidade_id: Optional[int] = Query(None, description="ID da Unidade/UORG (opcional)"),
    mes: int = Query(..., ge=1, le=12, description="Mês"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço (opcional)"),
    cargo_id: Optional[int] = Query(None, description="ID do Cargo/Categoria (opcional)"),
    status: Optional[str] = Query(None, description="Filtro de status da escala (opcional)"),
    apenas_publicadas: bool = Query(False, description="Filtrar apenas escalas publicadas"),
    search: Optional[str] = Query(None, description="Busca por nome ou matrícula do colaborador"),
    incluir_subordinadas: bool = Query(False, description="Incluir unidades subordinadas na hierarquia"),
    forcar_envio_incompleto: bool = Query(False, description="Confirmar publicação parcial quando houver colaboradores sem escala"),
    data: Optional[GradeEnvioLoteRequest] = None,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    """
    Homologa e publica em lote as escalas filtradas na tela para a DIVGP. Restrito ao nível mais alto da cadeia.
    """
    forcar = forcar_envio_incompleto or (data.forcar_envio_incompleto if data else False)
    justif = data.justificativa_lote if data else None
    return await GradeController.publish_all_in_unit(
        session, unidade_id, mes, ano, user_info["username"],
        user_info.get("groups"), user_info.get("is_admin", False),
        forcar_envio_incompleto=forcar, justificativa_lote=justif,
        posto_id=posto_id,
        cargo_id=cargo_id,
        status_filter=status,
        apenas_publicadas=apenas_publicadas,
        search_term=search,
        incluir_subordinadas=incluir_subordinadas
    )


@router.delete("/{id}")
async def delete(
    id: int,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.delete(
        session, id,
        is_admin=user_info["is_admin"],
        username=user_info["username"],
        user_groups=user_info.get("groups")
    )


@router.post("/copiar", response_model=List[GradeResponse])
async def copy_grade(
    data: GradeCopyRequest,
    session: AsyncSession = Depends(get_app_db_session),
    user_info: dict = Depends(get_current_user_info)
):
    return await GradeController.copy_grade(
        session=session, 
        data=data.model_dump(), 
        username=user_info["username"], 
        is_admin=user_info["is_admin"],
        user_groups=user_info.get("groups")
    )


# --- Endpoints Públicos (Sem Login — Somente Escalas Efetivamente Publicadas) ---

@public_router.get("/opcoes")
async def get_opcoes_consulta_publica(
    session: AsyncSession = Depends(get_app_db_session)
):
    """
    Retorna unidades, postos de serviço, cargos, legendas e competências disponíveis para a Consulta Pública.
    Não exige autenticação.
    """
    return await GradeController.get_opcoes_consulta_publica(session)


@public_router.get("/escalas")
async def get_consulta_publica_escalas(
    mes: int = Query(..., ge=1, le=12, description="Mês da escala publicada (1-12)"),
    ano: int = Query(..., ge=2000, le=2100, description="Ano da escala publicada"),
    unidade_id: Optional[int] = Query(None, description="ID da Unidade Organizacional (UORG)"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço"),
    cargo_id: Optional[int] = Query(None, description="ID do Cargo"),
    colaborador: Optional[str] = Query(None, description="Busca por nome ou matrícula/SIAPE do colaborador"),
    incluir_subordinadas: bool = Query(True, description="Incluir unidades subordinadas"),
    session: AsyncSession = Depends(get_app_db_session)
):
    """
    Retorna EXCLUSIVAMENTE as escalas efetivamente publicadas (status == 'Publicada')
    para visualização web, impressão e geração de PDF na página de Consulta Pública.
    Escalas não publicadas jamais são expostas por este endpoint.
    """
    return await GradeController.get_consulta_publica_escalas(
        session=session,
        mes=mes,
        ano=ano,
        unidade_id=unidade_id,
        posto_id=posto_id,
        cargo_id=cargo_id,
        search_term=colaborador,
        incluir_subordinadas=incluir_subordinadas
    )


@public_router.get("/historico")
async def get_consulta_publica_historico(
    unidade_id: Optional[int] = Query(None, description="ID da Unidade"),
    posto_id: Optional[int] = Query(None, description="ID do Posto de Serviço"),
    colaborador: Optional[str] = Query(None, description="Nome ou matrícula/SIAPE"),
    ano: Optional[int] = Query(None, description="Ano de referência"),
    session: AsyncSession = Depends(get_app_db_session)
):
    """
    Permite consultar escalas publicadas de meses/períodos anteriores por unidade, posto ou colaborador.
    """
    return await GradeController.get_consulta_publica_historico(
        session=session,
        unidade_id=unidade_id,
        posto_id=posto_id,
        search_term=colaborador,
        ano=ano
    )


@public_router.get("/historico-unidades")
async def get_consulta_publica_historico_unidades(
    unidade_id: Optional[int] = Query(None, description="ID da Unidade"),
    mes: Optional[int] = Query(None, ge=1, le=12, description="Mês de referência"),
    ano: Optional[int] = Query(None, description="Ano de referência"),
    search_unidade: Optional[str] = Query(None, description="Busca por nome da unidade"),
    session: AsyncSession = Depends(get_app_db_session)
):
    """
    Retorna o histórico estruturado de escalas publicadas por Unidade e Competência
    (Unidade | Competência | Versão | Publicação) para consulta de meses anteriores.
    """
    return await GradeController.get_historico_escalas_publicadas_unidades(
        session=session,
        unidade_id=unidade_id,
        mes=mes,
        ano=ano,
        search_unidade=search_unidade
    )


@public_router.get("/versoes/{versao_id}")
async def get_consulta_publica_versao_detalhe(
    versao_id: int,
    session: AsyncSession = Depends(get_app_db_session)
):
    """
    Retorna o snapshot preservado de uma versão publicada da unidade no histórico público.
    """
    return await GradeController.get_versao_publicada_by_id(session, versao_id)

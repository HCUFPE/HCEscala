import api from './api';

export interface LotacaoItemInfo {
  unidade_id?: number | null;
  unidade_nome: string;
  posto_nome: string;
  is_atual: boolean;
}

export interface FeriasPeriodoMatrixItem {
  id: number;
  data_inicio: string;
  data_fim: string;
  origem_dados?: string;
  lote_importacao?: string | null;
  observacao?: string | null;
  login?: string | null;
  data_alteracao?: string | null;
}

export interface FeriasConsolidadoItem {
  id: number;
  funcionario_id: number;
  matricula: string;
  nome: string;
  cargo: string;
  uorg_id?: number | null;
  uorg_nome: string;
  posto_nome: string;
  data_inicio: string;
  data_fim: string;
  dias_total: number;
  origem_dados: string;
  lote_importacao?: string | null;
  observacao?: string | null;
  login?: string | null;
  data_alteracao?: string | null;
  grade_sincronizada: boolean;
}

export interface OutraAlocacaoDiaItem {
  sigla: string;
  uorg_id?: number | null;
  posto_id?: number | null;
  unidade_nome: string;
  posto_nome?: string | null;
  horas?: number;
  descricao?: string | null;
  is_atual?: boolean;
}

export interface DiaMatrixItem {
  dia: number;
  sigla: string | null;
  escala_id: number | null;
  descricao: string | null;
  horas?: number;
  horas_outras?: number;
  is_ferias: boolean;
  is_feriado?: boolean;
  feriado_nome?: string | null;
  outra_unidade_sigla?: string | null;
  outra_unidade_nome?: string | null;
  is_outra_unidade?: boolean;
  outras_alocacoes?: OutraAlocacaoDiaItem[];
  todas_alocacoes_dia?: Array<{
    sigla: string;
    uorg_id?: number | null;
    posto_id?: number | null;
    local_nome: string;
    posto_nome?: string | null;
    horas?: number;
    is_atual?: boolean;
  }>;
}

export interface AlertaInconsistenciaMatrixItem {
  codigo: string;
  severidade: 'INFO' | 'AVISO' | 'ERRO' | string;
  comportamento: string;
  mensagem: string;
  detalhe?: string;
}

export interface ColaboradorGradeRow {
  funcionario_id: number;
  matricula: string;
  nome: string;
  cargo: string;
  cargo_id: number;
  unidade_id?: number | null;
  posto_id?: number | null;
  escala_padrao: string;
  escala_codigo?: string;
  escala_nome?: string;
  posto_nome: string;
  carga_horaria_total?: number | null;
  carga_horaria_semanal?: number;
  vinculo?: string | null;
  carga_horaria_sugerida?: number | null;
  carga_horaria_informada?: number | null;
  carga_horaria_mensal_teto?: number;
  total_horas_escaladas?: number;
  total_horas_unidade?: number;
  horas_excedentes?: number;
  saldo_horas?: number;
  ultrapassou_carga_horaria?: boolean;
  incompleta_carga_horaria?: boolean;
  tem_inconsistencia?: boolean;
  tipo_inconsistencia?: 'EXCEDENTE' | 'DEFICIT' | null;
  tem_justificativa?: boolean;
  dias_preenchidos_count?: number;
  total_dias_mes?: number;
  dias_sem_lancamento_count?: number;
  escala_incompleta_dias?: boolean;
  detalhamento_carga_horaria?: string;
  alertas_inconsistencias?: AlertaInconsistenciaMatrixItem[];
  has_multiple_lotacoes: boolean;
  total_lotacoes: number;
  lotacoes_info?: LotacaoItemInfo[];
  is_ferias_mes: boolean;
  ferias_periodos?: FeriasPeriodoMatrixItem[];
  is_diarista?: boolean;
  grade_id: number | null;
  grade_status: string;
  is_bloqueada?: boolean;
  observacao?: string | null;
  enviado_por?: string | null;
  data_envio?: string | null;
  revisado_por?: string | null;
  data_revisao?: string | null;
  aprovado_por?: string | null;
  data_aprovacao?: string | null;
  publicado_por?: string | null;
  data_publicacao?: string | null;
  versao_publicada?: number;
  devolvido_por?: string | null;
  data_devolucao?: string | null;
  justificativa_devolucao?: string | null;
  dias: DiaMatrixItem[];
}

export interface GradeMovimentacaoItem {
  id: number;
  grade_id: number;
  uorg_id?: number | null;
  mes?: number | null;
  ano?: number | null;
  funcionario_nome?: string | null;
  funcionario_matricula?: string | null;
  status_anterior?: string | null;
  status_novo: string;
  acao: string;
  usuario: string;
  justificativa?: string | null;
  data_hora?: string | null;
}

export interface EscalaSnapshotVersaoItem {
  grade_id: number;
  funcionario_id: number;
  matricula: string;
  nome: string;
  cargo: string;
  posto_nome: string;
  carga_horaria_semanal: number;
  carga_horaria_mensal_teto: number;
  total_horas_escaladas: number;
  status: string;
  observacao?: string | null;
  enviado_por?: string | null;
  revisado_por?: string | null;
  aprovado_por?: string | null;
  publicado_por?: string | null;
  versao: number;
  dias: Array<{
    dia: number;
    sigla?: string | null;
    descricao?: string | null;
    horas?: number;
    is_ferias?: boolean;
  }>;
}

export interface UnidadePublicacaoVersaoItem {
  id: number;
  uorg_id: number;
  uorg_nome: string;
  uorg_pai_nome?: string | null;
  mes: number;
  ano: number;
  versao: number;
  is_republicacao: boolean;
  total_colaboradores_unidade: number;
  total_escalas_publicadas: number;
  publicado_por: string;
  data_publicacao?: string | null;
  motivo_republicacao?: string | null;
  escalas: EscalaSnapshotVersaoItem[];
}

export interface HistoricoEscalaPublicadaUnidadeItem {
  id: string;
  versao_id?: number | null;
  unidade_id: number;
  unidade: string;
  uorg_pai_nome?: string;
  mes: number;
  ano: number;
  competencia: string;
  versao: number;
  publicacao: 'Publicada' | 'Republicada' | string;
  is_republicacao: boolean;
  total_escalas_publicadas: number;
  total_colaboradores_unidade: number;
  publicado_por?: string | null;
  data_publicacao?: string | null;
  motivo_republicacao?: string | null;
  possui_snapshot: boolean;
}

export interface ResumoLoteUnidade {
  unidade_id: number;
  unidade_tem_postos_servico?: boolean;
  modo_posto_informativo?: boolean;
  mes: number;
  ano: number;
  total_colaboradores: number;
  total_escalas_preenchidas: number;
  total_escalas_pendentes: number;
  total_colaboradores_ferias: number;
  total_divergentes_ch: number;
  total_todas_divergencias_ch?: number;
  total_pendencias_revisao: number;
  total_pendencias_impeditivas: number;
  total_escalas_incompletas?: number;
  total_prontas_envio: number;
  total_prontas_envio_divgp?: number;
  total_ja_na_divgp?: number;
  total_publicadas: number;
  total_sem_escala: number;
  total_devolvidas: number;
  lote_completo: boolean;
  possui_impedimento_bloqueante: boolean;
  possui_alerta_incompleto: boolean;
  sem_escala: Array<{
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    motivo: string;
  }>;
  divergentes_ch: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    tipo?: string;
    horas_planejadas: number;
    horas_contratuais: number;
    carga_horaria_semanal?: number;
    diferenca_horas?: number;
    tem_justificativa?: boolean;
    observacao?: string | null;
    detalhamento?: string;
    impeditiva?: boolean;
    motivo: string;
  }>;
  todas_divergencias_ch?: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    tipo?: string;
    horas_planejadas: number;
    horas_contratuais: number;
    carga_horaria_semanal?: number;
    diferenca_horas?: number;
    tem_justificativa?: boolean;
    observacao?: string | null;
    detalhamento?: string;
    impeditiva?: boolean;
    motivo: string;
  }>;
  colaboradores_ferias?: Array<{
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    grade_id?: number | null;
    status: string;
    periodos: string;
  }>;
  pendencias_revisao?: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    status: string;
    etapa: string;
    justificativa_devolucao?: string | null;
  }>;
  pendencias_impeditivas?: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    tipo: string;
    motivo: string;
    detalhamento?: string;
  }>;
  escalas_incompletas?: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo: string;
    dias_preenchidos: number;
    total_dias_mes: number;
    dias_sem_lancamento: number;
    motivo: string;
  }>;
  devolvidas: Array<{
    grade_id: number;
    funcionario_id: number;
    nome: string;
    justificativa_devolucao?: string | null;
  }>;
  prontas_envio: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo?: string;
    status: string;
    enviado_por?: string | null;
    data_envio?: string | null;
    revisado_por?: string | null;
    data_revisao?: string | null;
    aprovado_por?: string | null;
    data_aprovacao?: string | null;
  }>;
  prontas_envio_divgp?: Array<{
    grade_id: number;
    funcionario_id: number;
    matricula: string;
    nome: string;
    cargo?: string;
    status: string;
    enviado_por?: string | null;
    data_envio?: string | null;
    revisado_por?: string | null;
    data_revisao?: string | null;
    aprovado_por?: string | null;
    data_aprovacao?: string | null;
  }>;
}

export interface GradeIndicators {
  total_colaboradores: number;
  total_ferias: number;
  total_multiplas_lotacoes: number;
  total_inconsistencias?: number;
}

export interface GradeDiaPayload {
  dia: number;
  escala_id?: number | null;
  legenda_sigla?: string | null;
  descricao?: string | null;
}

export interface CreateGradePayload {
  funcionario_id: number;
  unidade_id: number;
  posto_id?: number | null;
  mes: number;
  ano: number;
  status?: string;
  carga_horaria_informada?: number | null;
  observacao?: string;
  permitir_excedente?: boolean;
  dias: GradeDiaPayload[];
}

export interface CopyGradePayload {
  source_func_id?: number;
  source_func_ids?: number[];
  source_unidade_id: number;
  source_mes: number;
  source_ano: number;
  target_func_ids: number[];
  target_unidade_id?: number;
  target_posto_id?: number | null;
  target_mes?: number;
  target_ano?: number;
}

export const gradeService = {
  async getMatrix(params: {
    mes: number;
    ano: number;
    unidade_id?: number;
    cargo_id?: number;
    posto_id?: number;
    search?: string;
    status?: string;
    apenas_publicadas?: boolean;
    incluir_subordinadas?: boolean;
  }): Promise<ColaboradorGradeRow[]> {
    const { data } = await api.get('/api/grades', { params });
    return data;
  },

  async getIndicators(params: {
    mes: number;
    ano: number;
    unidade_id?: number;
    cargo_id?: number;
    posto_id?: number;
    search?: string;
    incluir_subordinadas?: boolean;
  }): Promise<GradeIndicators> {
    const { data } = await api.get('/api/grades/indicadores', { params });
    return data;
  },

  async getGradeById(id: number) {
    const { data } = await api.get(`/api/grades/${id}`);
    return data;
  },

  async createGrade(payload: CreateGradePayload) {
    const { data } = await api.post('/api/grades', payload);
    return data;
  },

  async updateGrade(id: number, payload: Partial<CreateGradePayload>) {
    const { data } = await api.put(`/api/grades/${id}`, payload);
    return data;
  },

  async enviarSuperior(id: number, observacao?: string) {
    const { data } = await api.post(`/api/grades/${id}/enviar-superior`, { observacao });
    return data;
  },

  async enviarLoteSuperior(
    unidade_id: number | undefined,
    mes: number,
    ano: number,
    options?: {
      forcar_envio_incompleto?: boolean;
      apenas_corretas?: boolean;
      justificativa_lote?: string;
      posto_id?: number;
      cargo_id?: number;
      status?: string;
      apenas_publicadas?: boolean;
      search?: string;
      incluir_subordinadas?: boolean;
    }
  ) {
    const { data } = await api.post('/api/grades/enviar-lote-superior', options || {}, {
      params: {
        unidade_id: unidade_id || undefined,
        mes,
        ano,
        posto_id: options?.posto_id || undefined,
        cargo_id: options?.cargo_id || undefined,
        status: options?.status || undefined,
        apenas_publicadas: options?.apenas_publicadas || false,
        search: options?.search || undefined,
        incluir_subordinadas: options?.incluir_subordinadas || false,
        forcar_envio_incompleto: options?.forcar_envio_incompleto || false,
        apenas_corretas: options?.apenas_corretas || false
      }
    });
    return data;
  },

  async iniciarRevisao(id: number, observacao?: string) {
    const { data } = await api.post(`/api/grades/${id}/iniciar-revisao`, { observacao });
    return data;
  },

  async enviarDivgp(id: number, observacao?: string) {
    const { data } = await api.post(`/api/grades/${id}/enviar-divgp`, { observacao });
    return data;
  },

  async enviarLoteDivgp(
    unidade_id: number | undefined,
    mes: number,
    ano: number,
    options?: {
      forcar_envio_incompleto?: boolean;
      apenas_corretas?: boolean;
      justificativa_lote?: string;
      posto_id?: number;
      cargo_id?: number;
      status?: string;
      apenas_publicadas?: boolean;
      search?: string;
      incluir_subordinadas?: boolean;
    }
  ) {
    const { data } = await api.post('/api/grades/enviar-lote-divgp', options || {}, {
      params: {
        unidade_id: unidade_id || undefined,
        mes,
        ano,
        posto_id: options?.posto_id || undefined,
        cargo_id: options?.cargo_id || undefined,
        status: options?.status || undefined,
        apenas_publicadas: options?.apenas_publicadas || false,
        search: options?.search || undefined,
        incluir_subordinadas: options?.incluir_subordinadas || false,
        forcar_envio_incompleto: options?.forcar_envio_incompleto || false,
        apenas_corretas: options?.apenas_corretas || false
      }
    });
    return data;
  },

  async iniciarAnaliseDivgp(id: number, observacao?: string) {
    const { data } = await api.post(`/api/grades/${id}/iniciar-analise-divgp`, { observacao });
    return data;
  },

  async aprovarGrade(id: number, observacao?: string) {
    const { data } = await api.post(`/api/grades/${id}/aprovar`, { observacao });
    return data;
  },

  async devolverGrade(id: number, motivo?: string) {
    const { data } = await api.post(`/api/grades/${id}/devolver`, { motivo });
    return data;
  },

  async publishGrade(id: number) {
    const { data } = await api.post(`/api/grades/${id}/publicar`);
    return data;
  },

  async publishAllInUnit(
    unidade_id: number | undefined,
    mes: number,
    ano: number,
    options?: {
      forcar_envio_incompleto?: boolean;
      justificativa_lote?: string;
      posto_id?: number;
      cargo_id?: number;
      status?: string;
      apenas_publicadas?: boolean;
      search?: string;
      incluir_subordinadas?: boolean;
    }
  ) {
    const { data } = await api.post('/api/grades/publicar-lote', options || {}, {
      params: {
        unidade_id: unidade_id || undefined,
        mes,
        ano,
        posto_id: options?.posto_id || undefined,
        cargo_id: options?.cargo_id || undefined,
        status: options?.status || undefined,
        apenas_publicadas: options?.apenas_publicadas || false,
        search: options?.search || undefined,
        incluir_subordinadas: options?.incluir_subordinadas || false,
        forcar_envio_incompleto: options?.forcar_envio_incompleto || false
      }
    });
    return data;
  },

  async getResumoLote(
    unidade_id: number | undefined,
    mes: number,
    ano: number,
    postoIdOrFilters?: number | {
      posto_id?: number;
      cargo_id?: number;
      status?: string;
      apenas_publicadas?: boolean;
      search?: string;
      incluir_subordinadas?: boolean;
    }
  ): Promise<ResumoLoteUnidade> {
    const filtros = typeof postoIdOrFilters === 'number'
      ? { posto_id: postoIdOrFilters }
      : (postoIdOrFilters || {});
    const { data } = await api.get('/api/grades/resumo-lote', {
      params: {
        unidade_id: unidade_id || undefined,
        mes,
        ano,
        posto_id: filtros.posto_id || undefined,
        cargo_id: filtros.cargo_id || undefined,
        status: filtros.status || undefined,
        apenas_publicadas: filtros.apenas_publicadas || false,
        search: filtros.search || undefined,
        incluir_subordinadas: filtros.incluir_subordinadas || false
      }
    });
    return data;
  },

  async getHistoricoGrade(grade_id: number): Promise<GradeMovimentacaoItem[]> {
    const { data } = await api.get(`/api/grades/${grade_id}/historico`);
    return data;
  },

  async getHistoricoLote(unidade_id: number, mes: number, ano: number): Promise<GradeMovimentacaoItem[]> {
    const { data } = await api.get('/api/grades/historico-lote', {
      params: { unidade_id, mes, ano }
    });
    return data;
  },

  async getVersoesPublicadasUnidade(unidade_id: number, mes: number, ano: number): Promise<UnidadePublicacaoVersaoItem[]> {
    const { data } = await api.get('/api/grades/versoes-publicadas', {
      params: { unidade_id, mes, ano }
    });
    return data;
  },

  async getVersaoPublicadaById(versao_id: number): Promise<UnidadePublicacaoVersaoItem> {
    const { data } = await api.get(`/api/grades/versoes-publicadas/${versao_id}`);
    return data;
  },

  async reabrirUnidadeParaCorrecao(unidade_id: number, mes: number, ano: number, motivo?: string) {
    const { data } = await api.post('/api/grades/reabrir-unidade', { motivo }, {
      params: { unidade_id, mes, ano }
    });
    return data;
  },

  // --- Consulta Pública (Sem exigência de Login — Somente Escalas Publicadas) ---
  async getOpcoesConsultaPublica() {
    const { data } = await api.get('/api/consulta-publica/opcoes');
    return data;
  },

  async getConsultaPublicaEscalas(params: {
    mes: number;
    ano: number;
    unidade_id?: number;
    posto_id?: number;
    cargo_id?: number;
    colaborador?: string;
    incluir_subordinadas?: boolean;
  }) {
    const { data } = await api.get('/api/consulta-publica/escalas', { params });
    return data;
  },

  async getConsultaPublicaHistorico(params: {
    unidade_id?: number;
    posto_id?: number;
    colaborador?: string;
    ano?: number;
  }) {
    const { data } = await api.get('/api/consulta-publica/historico', { params });
    return data;
  },

  async getHistoricoEscalasPublicadasUnidades(params?: {
    unidade_id?: number;
    mes?: number;
    ano?: number;
    search_unidade?: string;
  }): Promise<HistoricoEscalaPublicadaUnidadeItem[]> {
    const { data } = await api.get('/api/consulta-publica/historico-unidades', { params });
    return data;
  },

  async getConsultaPublicaVersaoDetalhe(versao_id: number): Promise<UnidadePublicacaoVersaoItem> {
    const { data } = await api.get(`/api/consulta-publica/versoes/${versao_id}`);
    return data;
  },

  // --- Fonte Única de Férias, Importação Controlada e Sincronização com Escalas ---
  async getFeriasConsolidado(params?: {
    mes?: number;
    ano?: number;
    uorg_id?: number;
    search?: string;
    origem_dados?: string;
  }): Promise<FeriasConsolidadoItem[]> {
    const { data } = await api.get('/api/funcionarios/ferias/consolidado', { params });
    return data;
  },

  async importarFeriasControlado(payload: {
    registros: Array<{
      matricula: string;
      data_inicio: string;
      data_fim: string;
      observacao?: string;
    }>;
    origem_dados?: string;
    lote_importacao?: string;
    apenas_validar?: boolean;
  }) {
    const { data } = await api.post('/api/funcionarios/ferias/importar-lote', payload);
    return data;
  },

  async ressincronizarFeriasEscalas(params?: {
    mes?: number;
    ano?: number;
    uorg_id?: number;
  }) {
    const { data } = await api.post('/api/funcionarios/ferias/ressincronizar-escalas', null, { params });
    return data;
  },

  async reabrirGrade(id: number) {
    const { data } = await api.post(`/api/grades/${id}/reabrir`);
    return data;
  },

  async copyGrade(payload: CopyGradePayload) {
    const { data } = await api.post('/api/grades/copiar', payload);
    return data;
  },

  async deleteGrade(id: number) {
    const { data } = await api.delete(`/api/grades/${id}`);
    return data;
  }
};

export default gradeService;

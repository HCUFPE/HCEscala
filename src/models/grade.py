from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, UniqueConstraint, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.resources.database import Base

class Grade(Base):
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    funcionario_id = Column(Integer, ForeignKey("funcionarios.id"), nullable=False, index=True)
    uorg_id = Column(Integer, ForeignKey("uorgs.id"), nullable=False, index=True)
    posto_id = Column(Integer, ForeignKey("postos.id"), nullable=True)
    mes = Column(Integer, nullable=False)  # 1 a 12
    ano = Column(Integer, nullable=False)  # ex: 2026
    status = Column(String(50), default="Rascunho", nullable=False)
    carga_horaria_informada = Column(Float, nullable=True)
    observacao = Column(String(500), nullable=True)

    # Rastreabilidade do Fluxo e Envio por Lote
    enviado_por = Column(String(100), nullable=True)
    data_envio = Column(DateTime(timezone=True), nullable=True)
    revisado_por = Column(String(100), nullable=True)
    data_revisao = Column(DateTime(timezone=True), nullable=True)
    aprovado_por = Column(String(100), nullable=True)
    data_aprovacao = Column(DateTime(timezone=True), nullable=True)
    publicado_por = Column(String(100), nullable=True)
    data_publicacao = Column(DateTime(timezone=True), nullable=True)
    versao_publicada = Column(Integer, default=0, nullable=True)
    devolvido_por = Column(String(100), nullable=True)
    data_devolucao = Column(DateTime(timezone=True), nullable=True)
    justificativa_devolucao = Column(String(500), nullable=True)

    # Auditoria
    login = Column(String(100), nullable=False)
    data_alteracao = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relacionamentos
    funcionario = relationship("Funcionario")
    uorg = relationship("Uorg")
    posto = relationship("Posto")
    dias = relationship("GradeDia", back_populates="grade", cascade="all, delete-orphan", order_by="GradeDia.dia")
    movimentacoes = relationship(
        "GradeMovimentacao",
        back_populates="grade",
        cascade="all, delete-orphan",
        order_by="GradeMovimentacao.data_hora.desc(), GradeMovimentacao.id.desc()"
    )

    # Alias de compatibilidade
    @property
    def unidade(self):
        return self.uorg

    @property
    def unidade_id(self):
        return self.uorg_id

    __table_args__ = (
        UniqueConstraint("funcionario_id", "uorg_id", "posto_id", "mes", "ano", name="uq_grade_func_uorg_posto_mes_ano"),
    )


class GradeDia(Base):
    __tablename__ = "grade_dias"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    grade_id = Column(Integer, ForeignKey("grades.id", ondelete="CASCADE"), nullable=False, index=True)
    dia = Column(Integer, nullable=False)  # 1 a 31
    escala_id = Column(Integer, ForeignKey("escalas.id"), nullable=True)
    legenda_sigla = Column(String(20), nullable=True)  # ex: 'M', 'T', 'N', 'FE', 'F', 'SN', 'D'
    descricao = Column(String(100), nullable=True)

    # Relacionamentos
    grade = relationship("Grade", back_populates="dias")
    escala = relationship("Escala")

    __table_args__ = (
        UniqueConstraint("grade_id", "dia", name="uq_grade_dia"),
    )


class GradeMovimentacao(Base):
    __tablename__ = "grade_movimentacoes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    grade_id = Column(Integer, ForeignKey("grades.id", ondelete="CASCADE"), nullable=False, index=True)
    uorg_id = Column(Integer, ForeignKey("uorgs.id"), nullable=True, index=True)
    mes = Column(Integer, nullable=True)
    ano = Column(Integer, nullable=True)
    status_anterior = Column(String(50), nullable=True)
    status_novo = Column(String(50), nullable=False)
    acao = Column(String(100), nullable=False)  # ex: ENVIO_LOTE_REVISAO, REVISAO, ENVIO_LOTE_DIVGP, DEVOLUCAO, APROVACAO, PUBLICACAO
    usuario = Column(String(100), nullable=False, index=True)
    justificativa = Column(Text, nullable=True)
    data_hora = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    grade = relationship("Grade", back_populates="movimentacoes")


class UnidadePublicacaoVersao(Base):
    """
    Armazena o histórico imutável de versões publicadas por unidade (UORG) no mês/ano,
    preservando o snapshot completo das escalas anteriores quando houver republicação após correção.
    """
    __tablename__ = "unidade_publicacao_versoes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    uorg_id = Column(Integer, ForeignKey("uorgs.id"), nullable=False, index=True)
    uorg_nome = Column(String(200), nullable=False)
    uorg_pai_nome = Column(String(200), nullable=True)
    mes = Column(Integer, nullable=False, index=True)
    ano = Column(Integer, nullable=False, index=True)
    versao = Column(Integer, nullable=False, default=1)  # 1, 2, 3...
    is_republicacao = Column(Boolean, default=False, nullable=False)
    total_colaboradores_unidade = Column(Integer, nullable=False, default=0)
    total_escalas_publicadas = Column(Integer, nullable=False, default=0)
    publicado_por = Column(String(100), nullable=False, index=True)
    data_publicacao = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    motivo_republicacao = Column(Text, nullable=True)
    snapshot_json = Column(Text, nullable=False)  # JSON com o snapshot completo das escalas e dias da versão

    uorg = relationship("Uorg")

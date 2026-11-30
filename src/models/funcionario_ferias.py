from sqlalchemy import Column, Integer, String, DateTime, Date, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.resources.database import Base

class FuncionarioFerias(Base):
    """
    Fonte Única de Dados de Férias dos Colaboradores (Gerenciada pela DIVGP).
    Armazena períodos vigentes, origem oficial do dado (Cadastro DIVGP, Importação Controlada ou Integração RH)
    e auditoria do responsável pela atualização.
    """
    __tablename__ = "funcionarios_ferias"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    funcionario_id = Column(Integer, ForeignKey("funcionarios.id"), nullable=False, index=True)
    
    data_inicio = Column(Date, nullable=False, index=True)
    data_fim = Column(Date, nullable=False, index=True)

    # Governança e Origem Oficial dos Dados de Férias
    origem_dados = Column(String(50), default="CADASTRO_DIVGP", nullable=False)  # CADASTRO_DIVGP, IMPORTACAO_PLANILHA, INTEGRACAO_RH
    lote_importacao = Column(String(100), nullable=True)
    observacao = Column(String(300), nullable=True)

    # Auditoria (Responsável pela Atualização)
    login = Column(String(100), nullable=False)
    data_alteracao = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relacionamentos
    funcionario = relationship("Funcionario", back_populates="ferias")

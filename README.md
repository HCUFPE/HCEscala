# HC Escalas — Sistema de Gestão de Escalas de Serviço (HC-UFPE / EBSERH)

Sistema corporativo Full-Stack para elaboração, homologação, publicação e auditoria das escalas de serviço dos colaboradores do **Hospital das Clínicas da UFPE / EBSERH**.

O sistema é construído sobre uma arquitetura monolítica moderna em **Python (FastAPI)** no backend e **Vue 3 (Vite + TypeScript + Tailwind CSS)** no frontend, integrando dados organizacionais de RH e sistemas hospitalares (AGHU/PostgreSQL e Oracle).

---

## 🌟 Principais Funcionalidades

- **Matriz de Escalas Mensal (`/grade`):**
  - Calendário interativo diário para escala de turnos (M, T, N, D, 12x36, etc.).
  - **Cálculo e Validação de Carga Horária Contratual:** Comparação automática entre a carga horária planejada e a carga horária contratual do colaborador (20h, 24h, 30h, 36h, 40h semanais), com KPI de **Inconsistências (CH)** e bloqueio de envio para aprovação quando houver divergências não justificadas.
  - **Código Único `ABONO`:** Código unificado sem faixa fixa de horas, contabilizando dinamicamente a carga horária correspondente ao dia do colaborador (jornada diária para diaristas ou plantão para plantonistas) e impedindo duplicidade de códigos de abono.
  - **Bloqueio de Escala em Período de Férias Vigente (`FE`):** Impede a inclusão de turnos de trabalho em datas compreendidas entre a data inicial e final de férias vigentes do colaborador, mantendo a marcação `FE` bloqueada e sincronizando automaticamente as escalas caso a DIVGP altere as datas das férias.
  - Regimes especiais: detecção automática de Diaristas (segunda a sexta com folgas automáticas em feriados oficiais).
  - Identificação de múltiplos vínculos e divisão de carga entre unidades hospitalares.

- **Fluxo Formal de Aprovação em 8 Etapas e Controle de Envio por Lote:**
  - **8 Etapas e Status Controlados:**
    1. `⚪ Em elaboração` — Escala sendo preenchida pelo supervisor
    2. `🔵 Aguardando revisão` — Enviada à chefia da unidade
    3. `🟣 Em revisão` — Chefia da unidade está revisando
    4. `🔷 Aguardando DIVGP` — Lote encaminhado à DIVGP
    5. `💠 Em análise DIVGP` — DIVGP está analisando
    6. `🟠 Devolvida para correção` — Necessita ajuste (com justificativa obrigatória)
    7. `🟡 Aprovada` — Aprovada para publicação
    8. `🟢 Publicada` — Escala disponibilizada para consulta (bloqueada para alterações locais)
  - **Painel de Conferência da Unidade (5.3) e Controle de Envio por Lote:**
    - Painel pré-envio (`GET /api/grades/resumo-lote`) acionado pelo botão **`📋 Painel de Conferência`** ou antes de **`Enviar Lote p/ Revisão`**, **`Encaminhar Lote à DIVGP`** e **`Publicar Unidade`**, exibindo os **7 indicadores obrigatórios**:
      1. **Total de colaboradores** da unidade (`total_colaboradores`)
      2. **Quantidade de escalas preenchidas** (`total_escalas_preenchidas`)
      3. **Escalas pendentes** (`total_escalas_pendentes`)
      4. **Colaboradores com férias** (`total_colaboradores_ferias`)
      5. **Colaboradores com divergência de carga horária** (`total_todas_divergencias_ch` e `total_divergentes_ch` com detalhamento nominal)
      6. **Pendências de revisão** (`total_pendencias_revisao`)
      7. **Pendências impeditivas** (`total_pendencias_impeditivas`)
    - Impede o envio com pendências impeditivas (divergências de carga horária não justificadas, duplicidade no mesmo dia) e alerta sobre envio incompleto (colaboradores sem escala preenchida ou com dias em branco).
    - Rastreabilidade completa: registra data/hora e identifica quem enviou, quem revisou, quem aprovou/publicou e quem devolveu (com justificativa obrigatória).
    - **Histórico de Movimentações (`grade_movimentacoes`):** Linha do tempo completa de todas as mudanças de status por escala individual e por lote da unidade.
  - **Publicação Independente por Unidade e Histórico de Escalas Publicadas (`unidade_publicacao_versoes`):**
    - A DIVGP pode publicar cada unidade individualmente, sem necessidade de aguardar que todas as unidades hospitalares estejam concluídas.
    - Estrutura padronizada de **Histórico de Escalas Publicadas (`Unidade | Competência | Versão | Publicação`)**: ex. `Unidade A | Dezembro/2026 | Versão 1 | Publicada` e `Unidade A | Outubro/2026 | Versão 2 | Republicada`.
    - Permissão de **reabertura para correção** e **republicação da unidade** (`v(N+1)`), preservando integralmente o snapshot JSON completo das versões anteriores (`v1`, `v2`...) para consulta histórica.
  - **Alertas e Inconsistências na Elaboração da Escala (5.2):**
    - **Colaborador de férias:** Impede lançamento de turnos em dias de férias vigentes (`FE`).
    - **Carga horária excedida / insuficiente e Divergência de carga horária:** Apresenta detalhamento completo (`detalhamento_carga_horaria`), alerta déficits e impede excedentes ou envios não justificados.
    - **Código de escala inexistente:** Impede lançamento de siglas não cadastradas em `Escala` ou `Legenda`.
    - **Código incompatível:** Impede plantões médicos 24h (`DN*`, `P24`) para não médicos e plantões assistenciais (`D*`, `N*`) para cargos administrativos.
    - **Duplicidade no mesmo dia:** Impede lançamentos duplicados no mesmo dia na grade e conflitos de plantão no mesmo dia civil em outra unidade/posto do colaborador.
    - **Escala incompleta:** Alerta antes do envio quando há colaboradores sem escala ou com dias em branco.
  - Painel consolidado da Divisão de Gestão de Pessoas (`/painel-divgp`).
  - **Consulta Pública de Escalas (`/consulta-publica`):**
    - Página pública (**HC Escalas | Consulta Pública**) acessível sem necessidade de login.
    - Filtros por Unidade Organizacional, Posto de Serviço, Colaborador (nome ou SIAPE), Mês e Ano (incluindo consulta a escalas anteriores).
    - Disponibiliza **somente escalas efetivamente publicadas** (`status == 'Publicada'`), garantindo que escalas em elaboração, revisão ou devolvidas jamais sejam expostas.
    - Visualização em formato web, **Impressão** formatada em A4 Paisagem, **Exportação / Geração de PDF** e consulta ao **Histórico de Versões Publicadas**.

- **Gestão de Pessoas, Lotações e Férias (`/funcionarios`):**
  - Cadastro completo de colaboradores (EBSERH, RJU, Cedidos, Temporários).
  - Histórico de lotações ativas por Unidade Organizacional (UORG) e Posto de Serviço.
  - **Governança de Férias Restrita à DIVGP:** Apenas usuários com perfil `DIVGP` podem inserir, alterar/corrigir ou remover períodos de férias dos colaboradores; os demais perfis possuem acesso somente para visualização. Qualquer alteração nas datas de férias atualiza e revalida automaticamente as escalas do colaborador.

- **Estrutura Organizacional Hierárquica (`/organizacao`):**
  - Árvore hierárquica das Unidades Organizacionais (UORGs) com importação direta de planilhas oficiais de estrutura.
  - Gerenciamento de Postos de Serviço vinculados ou independentes.
  - Permissões por escopo de lotação e perfis administrativos.

- **Cadastros de Apoio e Parâmetros:**
  - **Escalas e Turnos (`/escalas`):** Definição de horários de início e término de plantões.
  - **Legendas de Plantão (`/legendas`):** Siglas padronizadas para grade.
  - **Cargos e Cargas Horárias (`/cargos`):** Configuração de cargos com jornada semanal (permitindo mesma descrição com diferentes cargas horárias através de restrição composta `nome + carga_horaria`).
  - **Vínculos Jurídicos (`/vinculos`):** Tipos de contrato com a instituição.
  - **Feriados Oficiais (`/feriados`):** Calendário anual de feriados nacionais, estaduais e municipais.
  - **Logs de Auditoria (`/audit-logs`):** Registro de alterações com autor, data/hora e valores anteriores/novos.

---

## 📌 Últimos Ajustes e Melhorias Implementadas

1. **Fluxo Formal de Aprovação (8 Etapas), Painel de Conferência da Unidade (5.3) e Controle de Envio por Lote (`/grade` e `/painel-divgp`):**
   - **Formalização das 8 Etapas de Status:** `Em elaboração`, `Aguardando revisão`, `Em revisão`, `Aguardando DIVGP`, `Em análise DIVGP`, `Devolvida para correção`, `Aprovada` e `Publicada`.
   - **Painel de Conferência da Unidade (5.3) & Controle de Envio por Lote (`GET /api/grades/resumo-lote`):**
     - Painel pré-envio com os 7 indicadores consolidados da unidade: **Total de colaboradores**, **Quantidade de escalas preenchidas**, **Escalas pendentes**, **Colaboradores com férias**, **Colaboradores com divergência de carga horária** (com detalhamento nominal), **Pendências de revisão** e **Pendências impeditivas**.
     - Bloqueio de envio de lote quando há pendências impeditivas (divergência de carga horária sem justificativa, duplicidade no mesmo dia) e alerta/confirmação justificada antes do envio de lote incompleto.
   - **Histórico de Escalas Publicadas (`Unidade | Competência | Versão | Publicação`):**
     - Mantém o histórico estruturado de todas as versões publicadas por unidade e competência (`Dezembro/2026 | Versão 1 | Publicada`, `Outubro/2026 | Versão 2 | Republicada`) tanto no Painel DIVGP (`GET /api/grades/historico-escalas-publicadas`) quanto na Consulta Pública (`GET /api/consulta-publica/historico-unidades`), com preservação integral do snapshot JSON de cada versão.
   - **Rastreabilidade e Histórico de Movimentações:**
     - Registro de `enviado_por` / `data_envio`, `revisado_por` / `data_revisao`, `aprovado_por` / `data_aprovacao`, `publicado_por` / `data_publicacao` e `devolvido_por` / `data_devolucao` + `justificativa_devolucao`.
     - Tabela dedicada `grade_movimentacoes` e modais de **Histórico do Lote** e **Histórico da Escala** (`GET /api/grades/{id}/historico` e `GET /api/grades/historico-lote`).

2. **Alertas e Validações de Inconsistências na Elaboração da Escala (5.2):**
   - **Colaborador de férias:** Impede o lançamento de turnos de trabalho em datas compreendidas em período de férias vigente (`_validar_bloqueio_ferias`), mantendo a marcação `FE`.
   - **Carga horária excedida / insuficiente e Divergência de carga horária:** Compara a carga planejada com a contratual, apresentando detalhamento completo (`detalhamento_carga_horaria`), alertando déficits e impedindo excedentes ou envios com divergência não justificada.
   - **Código de escala inexistente:** Impede o lançamento de códigos/siglas que não existam nas tabelas de `Escala` ou `Legenda` do sistema.
   - **Código incompatível:** Impede o lançamento de plantões médicos 24h (`DN*`, `P24`) para cargos não médicos e de plantões assistenciais (`D*`, `N*`, `apenas_assistenciais`) para cargos administrativos.
   - **Duplicidade no mesmo dia:** Impede lançamentos duplicados para o mesmo dia na grade e bloqueia conflitos de plantão no mesmo dia civil em outra unidade/posto do colaborador.
   - **Escala incompleta:** Alerta antes do envio quando há colaboradores sem escala ou com dias em branco na unidade.

2. **Integração e Gerenciamento de Férias — Fonte Única Oficial (`/funcionarios` e `/grade`):**
   - **Fonte Única e Origem Oficial dos Dados (`funcionarios_ferias`):** Todos os registros de férias são centralizados com identificação de origem oficial (`CADASTRO_DIVGP`, `IMPORTACAO_PLANILHA` ou `INTEGRACAO_RH`), código do lote de importação e auditoria do responsável pela atualização.
   - **Processo Controlado de Importação de Férias (`POST /api/funcionarios/ferias/importar-lote`):** A Central de Férias da DIVGP permite importar férias em lote a partir de planilhas/CSV do sistema de RH/SIGEPE (`MATRICULA;DATA_INICIO;DATA_FIM;OBSERVACAO`), com etapa de **Pré-Validação do Lote** e sincronização imediata das escalas.
   - **Reflexo Funcional e Sincronização Automática na Elaboração da Escala:** Qualquer inclusão, importação, alteração ou exclusão de férias pela DIVGP reflete automaticamente a sigla `FE` nos dias correspondentes das grades existentes (ou materializa a grade em rascunho) e bloqueia a inclusão de turnos de trabalho no período (`_validar_bloqueio_ferias` e `_sincronizar_ferias_grades`).
   - **Exclusividade DIVGP:** Apenas usuários com perfil `DIVGP` podem cadastrar, importar, editar ou excluir férias; os demais perfis consultam a Fonte Única de Férias em modo somente leitura.

3. **Revisão do Cálculo de Carga Horária e Código Único `ABONO`:**
   - **Cálculo de Carga Horária Contratual vs. Planejada:** Suporte preciso a jornadas semanais de 20h, 24h (incluindo turnos de 6h/dia e férias proporcionais), 30h, 36h e 40h, considerando distribuição de dias úteis, feriados, férias e múltiplas lotações.
   - **Indicadores de Inconsistência:** Card KPI `Inconsistências (CH)` e bloqueio de finalização/envio para aprovação quando houver déficit ou excedente de horas não justificado nas observações.
   - **Unificação do Código `ABONO`:** Remoção de códigos de abono com faixas fixas de horas (`AB4`, `AB6`, `AB8`, `AB12D`, `AB12N`), mantendo exclusivamente o código `ABONO`, cuja carga horária é contabilizada conforme a jornada do dia do colaborador (`obter_horas_abono_colaborador`).

4. **UX da Grade Mensal, Cópia Inteligente e Cadastros:**
   - **Cópia de Escala Inteligente:** Replica escalas 1-para-1 preservando o posto de serviço, sem copiar Férias (`FE`), Feriados (`FR`), Licenças/Afastamentos ou Abonos (`ABONO`), e respeitando férias vigentes no mês de destino.
   - **Alternância de Visualização (Tabela vs. Calendário):** Seletor integrado no cabeçalho superior permitindo visualizar em grade matricial ou calendário diário.
   - **Barra de Rolagem Horizontal Superior Sincronizada** e **Ordenação Inteligente** (priorizando colaboradores com dias alocados, seguidos por Cargo e Nome).

---

## 🏛️ Arquitetura do Sistema

```
                  ┌──────────────────────────────────────────────┐
                  │          Navegador Web (Usuário)             │
                  └──────────────────────┬───────────────────────┘
                                         │ HTTP / REST / WebSocket
                                         ▼
                  ┌──────────────────────────────────────────────┐
                  │        FastAPI (Backend Monolítico)          │
                  │  - /api/*        (Rotas REST Pydantic)       │
                  │  - /*            (Serve SPA Vue 3 estático)  │
                  └──────┬───────────────────────┬───────────────┘
                         │                       │
         ┌───────────────▼──────────────┐ ┌──────▼─────────────────────┐
         │     SQLite (app.db)          │ │  PostgreSQL / Oracle AGHU  │
         │ - Colaboradores & Lotações   │ │  (Acesso a dados clínicos  │
         │ - Grades, Dias e Legendas    │ │   e registros hospitalares)│
         │ - UORGs & Postos de Serviço  │ └────────────────────────────┘
         │ - Feriados e Auditoria       │
         └──────────────────────────────┘
```

### Estrutura de Pastas

```
.
├── src/                          # Backend FastAPI
│   ├── main.py                   # Ponto de entrada, lifespan e middlewares
│   ├── routers/                  # Endpoints REST (grade, funcionario, uorg, etc.)
│   ├── controllers/              # Regras de negócio e validações
│   ├── providers/                # Camada de persistência e consultas SQL
│   ├── models/                   # Modelos ORM SQLAlchemy 2.0
│   ├── resources/                # Conexões com banco de dados (SQLite, Postgres, Oracle)
│   ├── auth/                     # Autenticação LDAP/AD e tokens JWT
│   └── static/dist/              # Build estático do frontend Vue empacotado
│
├── frontend/                     # Frontend Vue 3 + TypeScript
│   ├── src/
│   │   ├── views/                # Telas (Grade, Funcionarios, Organizacao, etc.)
│   │   ├── components/           # Componentes reutilizáveis
│   │   ├── stores/               # Gerenciamento de estado (Pinia: auth, etc.)
│   │   ├── services/             # Cliente HTTP Axios configurado
│   │   └── router/               # Roteamento Vue Router com Navigation Guards
│   ├── package.json
│   └── vite.config.ts
│
├── data/                         # Arquivos de dados de carga e templates
├── docs/                         # Documentações detalhadas de arquitetura e setup
├── dados_rh.tsv                  # Dados consolidados de RH do hospital
└── app.db                        # Banco de dados local da aplicação (SQLite)
```

---

## 🚀 Como Executar

### 1. Pré-requisitos
- Python 3.10+
- Node.js 18+ e npm
- Gerenciador de pacotes `uv` (recomendado) ou `pip`

### 2. Configuração Inicial
Copie o arquivo de exemplo de variáveis de ambiente:
```bash
cp .env.example .env
```

### 3. Modo de Desenvolvimento (Hot Reload)
Inicie o backend e o frontend simultaneamente:
```bash
# Terminal 1 - Backend FastAPI (Porta 8080 ou 8000)
python -m uvicorn src.main:app --host 127.0.0.1 --port 8080 --reload

# Terminal 2 - Frontend Vite (Porta 5173)
cd frontend
npm install
npm run dev
```
Acesse: **`http://localhost:5173`**

### 4. Modo Produção Local (Servidor Único)
Compila o frontend e serve tudo diretamente pela porta do FastAPI:
```bash
# Executa build do frontend e inicia o FastAPI
cd frontend && npm run build && cd ..
python -m uvicorn src.main:app --host 0.0.0.0 --port 8080
```
Acesse: **`http://localhost:8080`**

---

## 🔐 Autenticação e Perfis

O sistema oferece autenticação híbrida:
- **Produção:** Active Directory (LDAP EBSERH / HC-UFPE).
- **Desenvolvimento Local:** Provedor Mock habilitado quando `AD_URL` não estiver configurado.
  - **Usuário padrão:** `admin` | **Senha:** `admin` (concede permissões completas de Administrador).

### Os 4 Papéis de Acesso + Consulta Pública:
1. **Supervisor de Posto de Serviço (`POSTO`):** Elabora ou copia as escalas dos colaboradores de seu posto (ou múltiplos postos). As escalas iniciam em `⚪ Em elaboração`. Consulta o **Painel de Conferência da Unidade** e envia individualmente ou em lote para a chefia (`🔵 Aguardando revisão`).
2. **Gerente da Unidade (`UORG`):** Revisa as escalas dos postos subordinados (`🟣 Em revisão`). Se houver divergências, devolve com justificativa obrigatória (`🟠 Devolvida para correção`); se estiver tudo em conformidade no **Painel de Conferência da Unidade**, encaminha o lote à DIVGP (`🔷 Aguardando DIVGP`).
3. **Gerente da DIVGP (`DIVGP_ADMIN`):** Gerencia com exclusividade a **Fonte Única de Férias** (incluindo importação controlada em lote), analisa tecnicamente as escalas (`💠 Em análise DIVGP`), aprova (`🟡 Aprovada`) e realiza a **publicação ou republicação independente por unidade** (`🟢 Publicada`), preservando o histórico de versões (`v1`, `v2`...).
4. **Administrador do Sistema (`ADMIN`):** Alçada total sobre todas as funcionalidades, unidades, postos, usuários, auditoria, configurações e reabertura de unidades publicadas para correção.
5. **Consulta Pública e Colaboradores (`/consulta-publica`):** Página pública sem exigência de login que disponibiliza exclusivamente escalas com status **`🟢 Publicada`** para visualização web, impressão A4 Paisagem, geração de PDF e consulta ao **Histórico de Escalas Publicadas (`Unidade | Competência | Versão | Publicação`)**.

### Autenticação Obrigatória nas Rotas Internas e Isolamento da Consulta Pública:
- **Proteção das Rotas Internas:** Todas as rotas administrativas e de gestão (`/grade`, `/painel-divgp`, `/funcionarios`, etc.) exigem login ativo e redirecionam acessos anônimos para `/login?redirect=...`.
- **Rota Pública Isolada (`/consulta-publica`):** Acessível sem autenticação, consumindo apenas os endpoints públicos `/api/consulta-publica/*` que filtram estritamente `Grade.status == 'Publicada'`.
- **Sessão Persistente:** O token de acesso e os dados do usuário autenticado são mantidos em `localStorage`, com renovação via Refresh Token em cookie `HttpOnly`.
- **Badge do Papel no Cabeçalho:** A tela de escalas identifica dinamicamente o papel de governança do usuário conectado.

---

## 📖 Documentação Detalhada

- **[Arquitetura do Sistema (docs/ARCHITECTURE.md)](./docs/ARCHITECTURE.md)**
- **[Sistema de Autenticação e Permissões (docs/AUTHENTICATION.md)](./docs/AUTHENTICATION.md)**
- **[Guia de Instalação e Execução (docs/SETUP.md)](./docs/SETUP.md)**
- **[Guia de Desenvolvimento de Módulos (docs/GUIA_DESENVOLVIMENTO.md)](./docs/GUIA_DESENVOLVIMENTO.md)**

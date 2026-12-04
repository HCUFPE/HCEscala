# Arquitetura do Sistema HC Escalas

Este documento detalha a arquitetura em camadas, o fluxo de dados e os padrões de persistência adotados no **HC Escalas** (Sistema de Gestão de Escalas de Serviço do Hospital das Clínicas da UFPE / EBSERH).

---

## 1. Visão Geral da Arquitetura

O sistema adota uma arquitetura em camadas desacoplada com injeção de dependência assíncrona do FastAPI:

```
[ Frontend: Vue 3 + Vite + Tailwind ]
                  │
                  ▼  (HTTP REST com Bearer JWT)
         [ src/routers/ ] 
        (Validação Pydantic & Dependências)
                  │
                  ▼
       [ src/controllers/ ] 
        (Regras de Negócio & Orquestração)
                  │
                  ▼
        [ src/providers/ ] 
        (Acesso a Dados & Consultas ORM/SQL)
                  │
                  ▼
        [ src/resources/ ] 
        (Gerenciamento de Sessões e Pools Assíncronos)
                  │
        ┌─────────┴─────────┐
        ▼                   ▼
  [ SQLite: app.db ]   [ PostgreSQL / Oracle: AGHU ]
```

---

## 2. Camadas da Aplicação

### 2.1. Routers (`src/routers/`)
- Ponto de entrada das requisições HTTP REST.
- Validação estrita de contratos de entrada e saída via schemas **Pydantic**.
- Injeção de dependências (`Depends`) para sessões de banco e usuário autenticado (`auth_handler.decode_token` e `auth_handler.auth_wrapper`).
- Extração segura de identidade do usuário autenticado compatível com claims padrão JWT (`sub` e `username`) com fallback para auditoria.
- Tratamento de status codes HTTP (200, 201, 400, 401, 403, 404).

### 2.2. Controllers (`src/controllers/`)
- Camada responsável pelas regras de negócio, cálculos e orquestração.
- Exemplos:
  - Verificação de limites mensais de horas escaladas.
  - Regra de alçada para aprovação e devolução de escalas (Chefia imediata vs Chefia Superior vs DIVGP).
  - Controle de bloqueio e reabertura de escalas publicadas.
  - Formatação de respostas consolidadas e geração de logs de auditoria.
  - Garantia de unicidade de cargos por tupla `(nome, carga_horaria)`.

### 2.3. Providers (`src/providers/`)
- Responsabilidade exclusiva de persistência e consulta.
- Utiliza **SQLAlchemy 2.0** com carregamento otimizado de relacionamentos (`selectinload`).
- Responsável por montar a matriz consolidada da grade mensal unindo colaboradores, turnos diários, feriados e ocorrências de férias.

### 2.4. Resources (`src/resources/`)
- Gerenciamento de conexões assíncronas (`AsyncEngine`, `AsyncSession` com pool `NullPool` ou `QueuePool`).
- Suporte a múltiplos bancos simultâneos:
  - **SQLite Local (`app.db`):** Dados transacionais de escalas, funcionários, lotações, UORGs, feriados e logs de auditoria.
  - **PostgreSQL / Oracle AGHU:** Acesso federado aos dados clínicos e hospitalares institucionais.

---

## 3. Modelo de Dados e Relacionamentos Críticos

```
                  ┌────────────────────────┐
                  │      Uorg (UORGs)      │
                  │ - id, nome, sigla      │
                  │ - uorg_pai_id (Árvore) │
                  └───────────┬────────────┘
                              │ 1:N
                              ▼
┌──────────────┐  1:N   ┌───────────────────────┐   1:N   ┌─────────────┐
│ Funcionarios ├───────►│ FuncionariosLotacoes  │◄────────┤   Postos    │
│              │        │ - data_inicio         │         │             │
│              │        │ - data_fim (aberto)   │         └─────────────┘
└──────┬───────┘        └───────────────────────┘
       │
       │ 1:N
       ├─────────────────────────────────┐
       ▼                                 ▼
┌───────────────────────────┐         ┌───────────────┐
│          Grades           │         │     Ferias    │
│ - uorg_id, posto_id       │         │ - data_inicio │
│ - mes, ano, status        │         │ - data_fim    │
│ - carga_horaria_informada │         │ (Excl. DIVGP) │
│ - UQ(func,uorg,posto,m,a) │         └───────────────┘
│ - enviado_por/data        │
│ - revisado_por/data       │
│ - aprovado_por/data       │
│ - devolvido_por/just      │
└────────┬──────────┬───────┘
       │ 1:N      │ 1:N
       ▼          ▼
┌──────────────┐ ┌─────────────────────┐   ┌───────────────────────────┐
│  GradeDias   │ │ GradeMovimentacoes  │   │ UnidadePublicacaoVersoes  │
│ - dia (1-31) │ │ - status_anterior   │   │ - uorg_id, mes, ano       │
│ - escala_id  │ │ - status_novo, acao │   │ - versao (1, 2...)        │
│ - sigla      │ │ - usuario, data_hora│   │ - is_republicacao         │
└──────────────┘ │ - justificativa     │   │ - snapshot_json (Imutável)│
                 └─────────────────────┘   └───────────────────────────┘
```

---

## 4. Fluxo Formal de Aprovação (8 Etapas) e Controle de Envio por Lote

O sistema implementa um fluxo formal de aprovação com **8 etapas controladas**, rastreabilidade nominal/temporal e histórico de movimentações:

### 4.1. As 8 Etapas do Fluxo de Aprovação

| Etapa | Status Exibido | Código Interno | Descrição | Responsável pela Ação |
| :---: | :--- | :--- | :--- | :--- |
| **1** | ⚪ **Em elaboração** | `Rascunho` / `Em_Elaboracao` | Escala sendo preenchida pelo supervisor | Supervisor de Posto / Chefia |
| **2** | 🔵 **Aguardando revisão** | `Enviada_Superior` / `Aguardando_Revisao` | Enviada à chefia da unidade | Supervisor (`Enviar p/ Revisão` ou Lote) |
| **3** | 🟣 **Em revisão** | `Em_Revisao` | Chefia da unidade está revisando | Chefia da Unidade (`Iniciar Revisão`) |
| **4** | 🔷 **Aguardando DIVGP** | `Aguardando_DIVGP` | Lote encaminhado à DIVGP | Chefia da Unidade (`Encaminhar à DIVGP` ou Lote) |
| **5** | 💠 **Em análise DIVGP** | `Em_Analise_DIVGP` | DIVGP está analisando | DIVGP (`Iniciar Análise DIVGP`) |
| **6** | 🟠 **Devolvida para correção** | `Devolvida` / `Devolvida_Correcao` | Necessita ajuste (com justificativa obrigatória) | Chefia da Unidade ou DIVGP (`Devolver`) |
| **7** | 🟡 **Aprovada** | `Aprovada` | Aprovada para publicação | DIVGP (`Aprovar`) |
| **8** | 🟢 **Publicada** | `Publicada` | Escala disponibilizada para consulta (bloqueada) | DIVGP (`Publicar` ou `Publicar Lote`) |

### 4.2. Controle de Envio por Lote, Escalas por Posto de Serviço e Rastreabilidade

1. **Persistência Independente por Posto de Serviço & Múltiplas Alocações no Mesmo Dia (`v1.3.0`):**
   - A tabela `grades` utiliza a restrição composta `uq_grade_func_uorg_posto_mes_ano` sobre `(funcionario_id, uorg_id, posto_id, mes, ano)`.
   - Quando um colaborador atua em 2 ou mais postos na mesma unidade (inclusive no mesmo dia civil, como `M` em Enfermaria + `T` em Ambulatório), cada posto mantém sua própria `Grade` independente sem sobrescrever os demais.
   - `GradeProvider.get_matrix_data` retorna `horas_outras`, `outras_alocacoes` e `todas_alocacoes_dia` em cada `DiaMatrixItem`, permitindo renderizar todos os turnos do dia empilhados na matriz e somar a carga horária consolidada de todos os postos.
2. **Diagnóstico Prévio do Conjunto de Escalas (`GET /api/grades/resumo-lote`) e Envio Seletivo (`apenas_corretas`):**
   - Aceita filtro opcional `posto_id` (aplicado automaticamente para Supervisores de Posto) e retorna `unidade_tem_postos_servico`, `prontas_envio_divgp` e `total_prontas_envio_divgp`.
   - **Impedimento no Modo Padrão:** bloqueia o envio quando houver divergência de carga horária não justificada, conflitos impeditivos ou colaboradores sem escala sem confirmação justificada.
   - **Modo Seletivo (`apenas_corretas=True`, `v1.3.1`):** disponível em `POST /api/grades/enviar-lote-divgp` e `POST /api/grades/enviar-lote-superior`. Filtra os `funcionario_ids` válidos/corretos (enviando todos os seus postos na unidade) e preserva na unidade os colaboradores com pendências ou sem escala para ajuste posterior, sem rebaixar escalas já em `Aguardando_DIVGP`, `Em_Analise_DIVGP`, `Aprovada` ou `Publicada`.
   - **Fluxo Direto sem Posto de Serviço (`v1.3.2`):** `GerenciaProvider.unidade_tem_postos_servico(session, uorg_id)` identifica se a unidade possui ao menos um posto próprio com nome diferente do nome da própria unidade. Unidades sem postos próprios e Chefes de Unidade (`nivel='UORG'`) pulam a etapa intermediária de revisão e encaminham diretamente à **DIVGP**.
   - **Isolamento Estrito por Escopo (`_validar_escopo_usuario`):** todas as rotas de consulta e mutação (`/api/grades`, `/indicadores`, `/resumo-lote`, `POST/PUT/DELETE`, `/copiar`, `/enviar-superior`, `/enviar-lote-superior`) validam o escopo de `uorg_ids` e `posto_ids` do usuário autenticado, retornando HTTP `403` fora da alçada.
3. **Rastreabilidade de Envio, Revisão, Aprovação e Devolução:**
   - **Envio:** grava `enviado_por` e `data_envio`.
   - **Revisão:** grava `revisado_por` e `data_revisao`.
   - **Aprovação e Publicação:** grava `aprovado_por`, `data_aprovacao`, `publicado_por` e `data_publicacao`.
   - **Devolução para Correção:** exige justificativa obrigatória e grava `devolvido_por`, `data_devolucao` e `justificativa_devolucao`.
3. **Histórico de Movimentações (`grade_movimentacoes`):**
   - Todas as transições individuais ou por lote registram um evento imutável em `grade_movimentacoes` (além de `audit_logs`), consultável por escala (`GET /api/grades/{id}/historico`) ou por lote da unidade (`GET /api/grades/historico-lote`).
4. **Publicação Independente por Unidade e Histórico de Versões Publicadas (`unidade_publicacao_versoes`):**
   - A DIVGP publica cada unidade individualmente (`POST /api/divgp/unidades/{unidade_id}/publicar` ou `POST /api/grades/publicar-lote`), sem depender da conclusão das demais unidades do hospital.
   - Cada publicação gera uma versão numerada (`v1`, `v2`, `v3`...) na tabela `unidade_publicacao_versoes`, armazenando identificação da unidade (`uorg_id`, `uorg_nome`, `uorg_pai_nome`), data/hora da publicação (`data_publicacao`), autor (`publicado_por`) e o snapshot completo em JSON (`snapshot_json`) de todas as escalas e dias daquela versão.
   - Caso seja necessária correção após a publicação, a DIVGP pode reabrir a unidade (`POST /api/divgp/unidades/{unidade_id}/reabrir-correcao`), realizar os ajustes e **republicar** a unidade (`is_republicacao = True`), gerando uma nova versão `v(N+1)` e preservando integralmente a versão anterior `v(N)` para fins de histórico (`GET /api/divgp/unidades/{unidade_id}/versoes-publicadas`).
5. **Consulta Pública das Escalas (`/consulta-publica` e `/api/consulta-publica/*`):**
   - Acesso público sem exigência de login (`meta: { isPublic: true, layout: 'PublicLayout' }`).
   - Isolamento estrito no backend (`Grade.status == "Publicada"` e `apenas_publicadas=True`): escalas em qualquer outro status jamais são retornadas.
   - Permite consulta por Unidade, Posto de Serviço, Colaborador, Mês e Ano (incluindo períodos anteriores), visualização web, impressão, geração de PDF institucional A4 Paisagem e consulta ao histórico de versões publicadas.
6. **Histórico Estruturado de Escalas Publicadas (`Unidade | Competência | Versão | Publicação`):**
   - Endpoints `GET /api/grades/historico-escalas-publicadas` e `GET /api/consulta-publica/historico-unidades` consolidam o histórico de meses anteriores na estrutura padronizada `Unidade | Competência (ex: Outubro/2026) | Versão (1, 2...) | Publicação (Publicada / Republicada)`, permitindo abrir diretamente a grade publicada da competência ou o snapshot histórico preservado de qualquer versão.
7. **Alertas e Inconsistências (5.2) e Painel de Conferência da Unidade (5.3):**
   - **Validações (5.2):** Bloqueio de lançamento em férias (`FE`), bloqueio de código de escala inexistente, bloqueio de código incompatível com o cargo, bloqueio de duplicidade no mesmo dia (na mesma grade ou entre unidades/lotações), alerta de escala incompleta antes do envio e apresentação detalhada de divergência de carga horária (`detalhamento_carga_horaria` e `alertas_inconsistencias`).
   - **Painel de Conferência da Unidade (5.3):** Exibido antes do envio do lote para a chefia da unidade ou DIVGP (`GET /api/grades/resumo-lote`), apresentando os 7 indicadores obrigatórios: Total de colaboradores, Quantidade de escalas preenchidas, Escalas pendentes, Colaboradores com férias, Colaboradores com divergência de carga horária (com detalhamento), Pendências de revisão e Pendências impeditivas.

---

## 5. Regras de Férias, Carga Horária, Código `ABONO` e Cópia de Escala

### 5.1. Fonte Única de Férias, Importação Controlada, Bloqueio e Gestão Exclusiva DIVGP
- **Fonte Única e Origem Oficial (`funcionarios_ferias`):** Consolida todos os períodos de férias dos colaboradores com rastreabilidade de origem oficial (`origem_dados`: `CADASTRO_DIVGP`, `IMPORTACAO_PLANILHA` ou `INTEGRACAO_RH`), `lote_importacao`, `observacao` e identificação do usuário responsável pela atualização (`login`, `data_alteracao`).
- **Processo Controlado de Importação (`POST /api/funcionarios/ferias/importar-lote`):** Caso a integração direta com o sistema de origem (SIGEPE/RH) não esteja ativa em tempo real, a DIVGP dispõe de um importador controlado em lote (CSV/TSV/Planilha) com modo de **Pré-Validação (`apenas_validar=True`)** e confirmação de importação.
- **Reflexo Funcional e Atualização Automática na Escala:** Toda inclusão, importação ou alteração de datas de férias dispara `_sincronizar_ferias_grades` (e `POST /api/funcionarios/ferias/ressincronizar-escalas`), atualizando ou materializando automaticamente os dias `FE` na tela de elaboração da escala e exibindo os períodos vigentes (`ferias_periodos`) diretamente na linha do colaborador.
- **Bloqueio de Inclusão de Escala em Férias (sem `FE` nos domingos):** O sistema não permite incluir qualquer código de trabalho em datas compreendidas no período de férias vigente do colaborador (`data_inicio <= data <= data_fim`), mantendo a marcação `FE` de segunda a sábado e deixando os **domingos sem `FE`** (em branco e bloqueados para plantões) tanto na criação/edição quanto na sincronização e cópia de escala.
- **Permissão Exclusiva DIVGP:** Apenas usuários com perfil `DIVGP` podem cadastrar (`POST`), importar em lote, alterar/corrigir (`PUT /api/funcionarios/{id}/ferias/{ferias_id}`) ou excluir (`DELETE`) períodos de férias dos colaboradores. Os demais perfis possuem acesso somente para visualização.

### 5.2. Regras de Carga Horária (EBSERH/RJU/24h/Noturno), Carga Informada × Calculada, Código Único `ABONO` e Painel de Conferência (5.3)

- **Regras de Cálculo Sugerido por Vínculo e Jornada (descontando apenas Feriados Oficiais — Nacional, Estadual e Municipal — sem descontar Pontos Facultativos):**
  - **Assistenciais 24h/sem (EBSERH/RJU):** `4h/dia` de segunda a sábado, descontando domingos e feriados oficiais (`FE = 4h` nos dias seg–sáb não feriado; `FR = 0h`).
  - **EBSERH / CLT 36h/sem:** `6h/dia` de segunda a sábado, descontando domingos e feriados oficiais (`FE = 6h` nos dias seg–sáb não feriado; `FR = 0h`).
  - **RJU 30h/36h/sem:** `6h/dia` de segunda a sexta, descontando sábados, domingos e feriados oficiais (`FE = 6h` nos dias seg–sex não feriado; `FR = 0h`).
  - **Profissional Noturno (`+1h`):** Plantões noturnos que cobrem `22h–05h` (`N`, `N1`–`N9`, `N8`, `SN`, `NOITE`, `NOTURNO`, `P12N`, `FE12N`) contabilizam **`13h`** e `DN*` (24h) contabilizam **`25h`** na Carga Horária Calculada (turnos até `22h` como `N11`/`TN2`–`TN4` e turnos diurnos não recebem acréscimo).
- **Carga Horária Informada (`grades.carga_horaria_informada`) × Carga Horária Calculada:**
  - O campo `Carga Horária (Mensal - h)` no modal de cadastro/edição vem pré-preenchido com a regra acima (editável pelo gestor) e é **obrigatório (`> 0`)** para cadastrar, salvar ou enviar qualquer escala (individual ou em lote).
  - Na grade mensal (`/grade`), a coluna **`Carga Horária`** exibe o valor informado e a coluna **`Carga Horária Calculada`** exibe exclusivamente a soma das horas lançadas nos dias.
  - Todas as comparações (acompanhamento no modal, aviso pós-salvamento, conferência de lote, validações de envio e Painel DIVGP) comparam exclusivamente **Calculada × Informada**. O salvamento na tela de edição nunca é bloqueado por divergência de horas (salva e notifica via alerta informativo em âmbar).
- **Código Único `ABONO`:** Não possui faixa fixa de horas própria. A quantidade de horas contabilizada para `ABONO` é determinada dinamicamente conforme a carga horária correspondente ao dia do colaborador (`obter_horas_abono_colaborador`: jornada diária de `4h`, `6h` ou `8h` para diaristas, ou jornada de plantão como `12h`/`13h` para plantonistas). O cadastro de códigos duplicados de abono é bloqueado.
- **Matriz de Alertas e Inconsistências (5.2):**

| Validação | Regra e Comportamento no Sistema |
| :--- | :--- |
| **Colaborador de férias** | **Impedir lançamento:** Bloqueia qualquer código diferente de `FE` nos dias compreendidos nas férias vigentes do colaborador (`_validar_bloqueio_ferias`), sem gravar `FE` nos domingos. |
| **Carga horária não informada** | **Impedir cadastro/envio:** Bloqueia criação, edição e envio (individual ou em lote, inclusive para Supervisor de Posto) quando `carga_horaria_informada` não for informada (`<= 0`). |
| **Carga horária excedida** | **Alertar na edição / validar no envio:** Na tela de edição salva normalmente e exibe aviso informativo; no envio para revisão/DIVGP pela chefia compara **Calculada × Informada** (`_validar_carga_horaria`). |
| **Carga horária insuficiente** | **Alertar na edição / validar no envio:** Na tela de edição salva normalmente e exibe aviso informativo; para Supervisor de Posto aparece como alerta informativo (`⚠️ Divergência de Carga Horária`); para Chefia de Unidade bloqueia envio sem justificativa nas `Observações`. |
| **Código de escala inexistente** | **Impedir lançamento:** Valida todos os lançamentos contra as tabelas `Escala` e `Legenda`, recusando códigos não cadastrados com HTTP 400 (`_validar_regras_escala`). |
| **Código incompatível** | **Alertar ou impedir:** Impede plantões médicos 24h (`DN*`, `P24`) para cargos não médicos e escalas assistenciais (`D*`, `N*`, `apenas_assistenciais`) para cargos administrativos. |
| **Duplicidade no mesmo dia** | **Impedir ou alertar conforme regra:** Impede múltiplos lançamentos para o mesmo dia na grade e bloqueia conflitos de plantão no mesmo dia civil em outra unidade/posto do colaborador. |
| **Escala incompleta** | **Alertar antes do envio:** Sinaliza escalas com dias em branco (`escala_incompleta_dias`) e colaboradores da unidade sem escala preenchida antes do envio do lote. |
| **Divergência de carga horária** | **Apresentar detalhamento:** Retorna `detalhamento_carga_horaria` em cada linha e na tabela dedicada do Painel de Conferência (`Calculada / Informada`, diferença e status da justificativa). |

- **Painel de Conferência da Unidade (5.3 — `GET /api/grades/resumo-lote`):**
  - Exibido antes do envio da escala para a chefia da unidade ou DIVGP (e acessível a qualquer momento pelo botão **`📋 Painel de Conferência`**), contendo:
    1. **Total de colaboradores** (`total_colaboradores`)
    2. **Quantidade de escalas preenchidas** (`total_escalas_preenchidas`)
    3. **Escalas pendentes** (`total_escalas_pendentes` e lista nominal `sem_escala`)
    4. **Colaboradores com férias** (`total_colaboradores_ferias` e lista nominal `colaboradores_ferias`)
    5. **Colaboradores com divergência de carga horária** (`total_todas_divergencias_ch`, `total_divergentes_ch` e detalhamento `todas_divergencias_ch`)
    6. **Pendências de revisão** (`total_pendencias_revisao` e lista nominal `pendencias_revisao`)
    7. **Pendências impeditivas** (`total_pendencias_impeditivas` e lista nominal `pendencias_impeditivas`)

### 5.3. Regras de Cópia de Escala
- **Origem Dinâmica e Correspondência 1-para-1:** Cada colaborador tem sua escala replicada para ele mesmo no mês de destino, preservando o posto de serviço.
- **Filtro de Férias, Feriados, Afastamentos e Abonos:** Dias marcados como Férias (`FE`), Feriados (`FR`/`FD0`), Licenças/Afastamentos (`LM`, `LP`, `A`, `FJ`, etc.) ou Abono (`ABONO`) **não são copiados** como turnos de trabalho.
- **Respeito às Férias e Feriados de Destino:** Se o colaborador estiver em férias vigentes em dias do mês de destino, o sistema preenche automaticamente `FE` e bloqueia a cópia de plantão para aquelas datas.

---

## 6. Auditoria de Alterações

Todas as operações críticas (inserções, atualizações e exclusões em colaboradores, escalas, lotações e estruturas) são registradas na tabela `audit_logs`, gravando:
- Usuário responsável (login / matrícula).
- Data e hora com fuso horário.
- Tela e entidade afetada.
- Snapshot do estado anterior e do novo estado em JSON.

---

## 7. Arquitetura Frontend & Otimizações de UX

- **Alternância de Visualização (Tabela vs. Calendário):**
  - Seletor de modo posicionado no cabeçalho superior permitindo alternar entre a **Grade Matricial Mensal** e o **Calendário Mensal** detalhado por dia.
- **Matriz de Escala com Rolagem Sincronizada:**
  - Implementação de scrollbar horizontal espelhada no topo (`topScrollContainer`), permitindo navegação rápida em tabelas largas sem necessidade de rolar verticalmente até o rodapé.
  - Sincronização de largura e evento de rolagem via `ResizeObserver` e `requestAnimationFrame`.
- **Coluna Sticky do Colaborador (70 caracteres):**
  - Fixação da primeira coluna (`sticky left-0`) com largura dimensionada para `420px`.
  - Formatação concisa: `{SIAPE} - {Nome} ({Cargo})` limitada a 70 caracteres com tipografia compacta (`text-[10.5px]`).
  - Tooltip acessível (`title`) preservando matrícula, nome e cargo completos.
- **Coluna de Status Dedicada:**
  - Posicionada logo após a coluna de Carga Horária, exibindo com clareza o estado da escala (`Em Elaboração`, `Enviada para Unidade`, `Devolvida para Posto`, `Publicada (DIVGP)`).
- **Filtros Dependentes de Dados Reais:**
  - Selects de UORGs e Postos de Serviço alimentados apenas por entidades com colaboradores lotados.
  - Combo de categorias enriquecido com carga horária semanal e dependente da unidade ativa.

---

## 8. Segurança, Login Forçado e Persistência de Navegação

- **Autenticação Obrigatória Global:**
  - Todas as rotas da aplicação (ex: `/`, `/grade`, `/funcionarios`, `/escalas`, `/gerentes`, `/painel-divgp`, etc.) são estritamente protegidas por guarda de rotas (`router.beforeEach`).
  - Caso um usuário não autenticado tente acessar qualquer endereço, é imediatamente direcionado para a página `/login` com a rota solicitada preservada no parâmetro `?redirect=...`.
  - Ao concluir a autenticação com sucesso, ele é conduzido de volta para a tela de destino solicitada.
- **Persistência Completa da Sessão:**
  - O `accessToken` e o perfil completo do usuário autenticado (`authUser`) são armazenados de forma persistente no `localStorage`.
  - O usuário navega livremente pelo sistema, recarrega a página (F5) ou abre novas abas sem perder a sessão ou o contexto de permissões do hospital.
  - No encerramento da sessão (Logout), todos os tokens e dados de sessão são eliminados e o usuário é redirecionado para a tela de login.
- **Badge do Papel Ativo no Topo da Escala:**
  - O cabeçalho da tela de escala identifica visualmente o papel e o nível do usuário logado:
    - `🛡️ Administrador do Sistema`
    - `🏢 Gerente da DIVGP`
    - `🏛️ Gerente da Unidade`
    - `📋 Supervisor de Posto`
    - `👤 Usuário Externo / Colaborador`

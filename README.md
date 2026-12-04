# HC Escalas — Sistema de Gestão de Escalas de Serviço (HC-UFPE / EBSERH)

> **Versão atual:** `v1.3.24` · **Padrão Arquitetural:** Framework SETISD (Python 3.12+ / FastAPI + Vue 3 / TypeScript)

Sistema corporativo Full-Stack para elaboração, homologação, publicação e auditoria das escalas de serviço dos colaboradores do **Hospital das Clínicas da UFPE / EBSERH**.

O sistema é construído sobre uma arquitetura monolítica moderna em **Python (FastAPI)** no backend e **Vue 3 (Vite + TypeScript + Tailwind CSS)** no frontend, integrando dados organizacionais de RH e sistemas hospitalares (AGHU/PostgreSQL e Oracle).

---

## 🌟 Principais Funcionalidades

- **Matriz de Escalas Mensal (`/grade`):**
  - Calendário interativo diário para escala de turnos (M, T, N, D, D6, 12x36, etc.).
  - **Gravação e Edição Independente por Posto de Serviço:** Cada escala é persistida por `(colaborador, unidade, posto de serviço, mês, ano)` (`uq_grade_func_uorg_posto_mes_ano`), impedindo que a inclusão/edição em um posto apague a escala do colaborador em outro posto da mesma unidade. Quando o profissional atua em 2 ou mais postos no mesmo dia (ex.: `M` na Enfermaria + `T` no Ambulatório), todas as alocações são exibidas empilhadas na célula da matriz e no modal de edição, com soma consolidada da carga horária semanal/mensal.
  - **Duas Colunas de Carga Horária (`Carga Horária` × `Carga Horária Calculada`) e Comparação Direta:**
    - Ao cadastrar ou editar a escala, o campo obrigatório **`Carga Horária (Mensal - h)`** abre em branco para novas escalas (sem sugestão nem texto auxiliar abaixo do campo), enquanto o cálculo das horas lançadas nos dias segue as regras por vínculo/jornada:
      - **Assistenciais 24h/sem (EBSERH/RJU):** `4h` de segunda a sábado, descontando domingos e feriados oficiais (ex.: Dez/2026 = `100h`).
      - **EBSERH / CLT 36h/sem:** `6h` de segunda a sábado, descontando domingos e feriados oficiais (ex.: Dez/2026 = `150h`).
      - **RJU 30h/36h/sem:** `6h` de segunda a sexta, descontando sábados, domingos e feriados oficiais (ex.: Dez/2026 = `126h`).
      - **Profissional Noturno (`+1h`):** plantões noturnos que cobrem `22h–05h` (`N`, `N1`–`N9`, `N8`, `SN`, `P12N`, `FE12N`) contabilizam **`13h`** e `DN*` (24h) contabilizam **`25h`** na carga calculada (turnos até `22h` como `N11`/`TN2` não ganham `+1h`).
    - Na tabela **Gerenciamento de Escala**, a coluna **`Carga Horária`** mostra a carga informada no cadastro e **`Carga Horária Calculada`** mostra apenas a soma das horas lançadas nos dias. Todas as comparações e alertas comparam exclusivamente **Calculada × Informada**.
    - O salvamento na tela de edição nunca é bloqueado por divergência de carga horária (salva e exibe alerta informativo em âmbar), porém **não é permitido cadastrar, salvar nem enviar escala sem informar a Carga Horária (`> 0`)**.
  - **Envio Seletivo em Lote ("Somente as Escalas Corretas"):** Nos envios em lote para a DIVGP e para revisão da chefia, permite marcar **`Enviar somente as escalas corretas`** (`apenas_corretas=True`), encaminhando apenas os colaboradores sem divergências/pendências impeditivas e mantendo os demais na unidade para ajuste posterior.
  - **Código Único `ABONO`:** Código unificado sem faixa fixa de horas, contabilizando dinamicamente a carga horária correspondente ao dia do colaborador (jornada diária para diaristas ou plantão para plantonistas) e impedindo duplicidade de códigos de abono.
  - **Bloqueio de Escala em Período de Férias Vigente (`FE`, sem `FE` nos domingos):** Impede a inclusão de turnos de trabalho em datas compreendidas entre a data inicial e final de férias vigentes do colaborador, marcando automaticamente `FE` nos dias de férias **exceto domingos** (domingos durante férias ficam em branco e bloqueados para plantão), sincronizando automaticamente as escalas caso a DIVGP altere as datas das férias.
  - Regimes especiais: detecção automática de Diaristas (segunda a sexta com folgas automáticas em feriados oficiais).
  - Identificação de múltiplos vínculos e divisão de carga entre unidades e postos de serviço (com aviso nominal exibindo unidade + posto de serviço no editor).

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

- **Cadastros de Apoio e Parâmetros (Acesso Restrito por Perfil):**
  - **Escalas e Turnos (`/escalas`)** *(Administrador ou Gerente DIVGP)*: Definição de horários de início e término de plantões.
  - **Legendas de Plantão (`/legendas`)** *(Administrador ou Gerente DIVGP)*: Siglas padronizadas para grade.
  - **Cargos e Cargas Horárias (`/cargos`)** *(Administrador ou Gerente DIVGP)*: Configuração de cargos com jornada semanal (restrição composta `nome + carga_horaria`).
  - **Vínculos Jurídicos (`/vinculos`)** *(Administrador ou Gerente DIVGP)*: Tipos de contrato com a instituição.
  - **Feriados Oficiais (`/feriados`)** *(Administrador ou Gerente DIVGP)*: Calendário anual de feriados nacionais, estaduais e municipais.
  - **Logs de Auditoria (`/audit-logs`)** *(Exclusivo Administrador do Sistema)*: Registro imutável de alterações com autor, data/hora, valores anteriores/novos e reversão.
  - **Backup do Banco (`/admin`)** *(Exclusivo Administrador do Sistema)*: Geração, listagem e download de backups do banco SQLite.

---

## 📌 Últimos Ajustes e Melhorias Implementadas (`v1.3.0` – `v1.3.23`)

1. **Regras de Carga Horária por Vínculo (EBSERH/RJU/24h), Adicional Noturno (`+1h`), Carga Informada Obrigatória e Férias sem `FE` no Domingo (`v1.3.13` – `v1.3.23`):**
   - **Regras Mensais por Vínculo/Jornada (descontando apenas Feriados Oficiais, sem descontar Pontos Facultativos):**
     - **24h/sem (EBSERH/RJU):** `4h/dia` seg–sáb exceto domingos e feriados oficiais.
     - **EBSERH/CLT 36h/sem:** `6h/dia` seg–sáb exceto domingos e feriados oficiais.
     - **RJU 30h/36h/sem:** `6h/dia` seg–sex exceto sábados, domingos e feriados oficiais.
   - **Adicional Noturno (`+1h`):** plantões noturnos que cobrem `22h–05h` (`N`, `N1`–`N9`, `N8`, `SN`, `P12N`, `FE12N`) somam `13h` e `DN*` somam `25h` na carga calculada.
   - **Carga Horária Informada (`grades.carga_horaria_informada`):** pré-preenchida pela regra no modal (editável), obrigatória para cadastrar, editar e enviar escalas (individual ou em lote), exibida em coluna própria (**`Carga Horária`**) ao lado de **`Carga Horária Calculada`** (soma exclusiva dos dias lançados). Todas as comparações no sistema são **Calculada × Informada** (sem bloquear o salvamento na edição, apenas alertando em âmbar).
   - **Férias sem `FE` no domingo:** marcação automática de `FE` aplicada apenas de segunda a sábado durante o período de férias; domingos permanecem em branco (`-`) e protegidos contra lançamento de plantões.
   - **Alocação Diária com Legendas Gerais & Troca de Posto:** incluído o grupo *Legendas / Turnos Gerais* (`M`, `T`, `MT`, `D`, `N`, etc.) nos seletores diários do modal para exibir todos os códigos já salvos ao trocar o Posto de Serviço.
   - **Toggle Ativo/Inativo em Gerentes (`/gerentes`), Restrição de Painel DIVGP & Gerentes (`isDivgp`) e Modo Informativo para Supervisor de Posto (`v1.3.8` – `v1.3.12`):** ativação/desativação direta com um clique em `/gerentes`, cabeçalho compacto em linha única na grade, e alertas informativos (não impeditivos) de carga horária parcial para Supervisores de Posto (mantendo apenas `CARGA_HORARIA_NAO_INFORMADA` como bloqueante).

2. **Escalas Independentes por Posto de Serviço & Múltiplas Alocações no Mesmo Dia (`v1.3.0`):**
   - Unicidade da tabela `grades` migrada para `(funcionario_id, uorg_id, posto_id, mes, ano)`, impedindo sobrescrita entre postos da mesma unidade.
   - Seletor interativo de **Posto de Serviço** dentro do modal de edição para alternar e salvar escalas de cada posto separadamente, exibindo os turnos dos outros postos abaixo de cada dia e somando todas as horas na carga horária mensal.
   - Células da matriz mensal e da Consulta Pública exibem todas as alocações do mesmo dia empilhadas com tooltip completo (código, posto de serviço e horas).

2. **Envio Seletivo em Lote — "Somente as Escalas Corretas" (`v1.3.1`):**
   - Adicionada opção `apenas_corretas=True` nos endpoints `POST /api/grades/enviar-lote-divgp` e `POST /api/grades/enviar-lote-superior` e no modal de envio em lote de `Grade.vue`.
   - Permite encaminhar apenas as escalas sem divergências/pendências impeditivas, preservando na unidade os colaboradores pendentes ou divergentes para correção e envio posterior (sem sobrescrever escalas já encaminhadas/aprovadas/publicadas).

3. **Isolamento por Unidade/Posto e Fluxo Direto à DIVGP sem Postos de Serviço (`v1.3.2` & `v1.3.7`):**
   - **Chefe de Unidade (`UORG`):** trava seleção de unidade no frontend e bloqueia com HTTP `403` qualquer leitura ou mutação de escalas de outra unidade no backend (`_validar_escopo_usuario`).
   - **Unidade sem Posto de Serviço (`unidade_tem_postos_servico`):** unidades sem postos próprios (ou apenas com posto espelho de mesmo nome da unidade) e Chefes de Unidade não exibem a etapa intermediária **"Enviar para Revisão"**, encaminhando diretamente à **DIVGP**.
   - **Supervisor de Posto (`POSTO`):** suporta **1 ou vários postos** vinculados ao mesmo usuário, filtrando matriz, modal, Painel de Conferência (`GET /api/grades/resumo-lote?posto_id=...`) e envio em lote à Chefia da Unidade (`POST /api/grades/enviar-lote-superior?posto_id=...`) estritamente para o(s) posto(s) sob sua gestão.

4. **Governança de Menus/Rotas por Perfil & Contas de Teste Multi-Perfil (`v1.3.3` – `v1.3.6`):**
   - **Logs & Auditoria (`/audit-logs`)** e **Backup do Banco (`/admin`)** restritos exclusivamente ao perfil **Administrador do Sistema** (`isSystemAdmin`: grupo AD `GLO-SEC-HCPE-SETISD`, `admin` ou `root`).
   - **Legendas (`/legendas`)**, **Códigos de Escala (`/escalas`)**, **Cargos (`/cargos`)**, **Vínculos (`/vinculos`)** e **Feriados (`/feriados`)** restritos exclusivamente a **Administrador** ou **Gerente DIVGP** (`isDivgp`), com enriquecimento de RBAC local em `GET /api/users/me`.
   - **Contas de Teste Multi-Perfil (`ENABLE_TEST_USERS` / `TEST_USERS_PASSWORD` no `.env`):** suporte opcional para homologação cobrindo os 5 perfis (`teste.admin`, `teste.divgp`, `teste.chefe.unidade`, `teste.posto`, `teste.colaborador`), desabilitado por padrão em produção.

5. **Fluxo Formal de Aprovação (8 Etapas), Painel de Conferência da Unidade (5.3) e Controle de Envio por Lote (`/grade` e `/painel-divgp`):**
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

### Os 4 Papéis de Gestão + Consulta Pública (e Restrição de Menus):
1. **Supervisor de Posto de Serviço (`POSTO`):** Vinculado a **1 ou vários postos de serviço**. Visualiza, elabora e copia escalas apenas do(s) seu(s) posto(s) (`⚪ Em elaboração`) e envia individualmente ou por lote (restrito ao seu posto) para revisão da Chefia da Unidade (`🔵 Aguardando revisão`). Não vê menus administrativos nem encaminha direto à DIVGP.
2. **Chefe / Gerente da Unidade (`UORG`):** Acesso estrito à(s) sua(s) unidade(s) (bloqueado no frontend e com HTTP `403` no backend para outras unidades). Revisa escalas enviadas por supervisores de posto (`🟣 Em revisão`), devolve com justificativa (`🟠 Devolvida para correção`) ou encaminha direto à DIVGP (`🔷 Aguardando DIVGP`), com opção de enviar **somente as escalas corretas**. Unidades **sem Posto de Serviço** não exibem a etapa de revisão, indo direto para a DIVGP. Não vê **Logs**, **Backup**, **Feriados**, **Legendas**, **Códigos de Escala**, **Cargos** nem **Vínculos**.
3. **Gerente da DIVGP (`DIVGP_ADMIN` ou grupo AD `DIVGP`/`DIGP`):** Acesso global às unidades, **Feriados**, **Legendas**, **Códigos de Escala**, **Cargos**, **Vínculos**, **Painel DIVGP** e gestão exclusiva da **Fonte Única de Férias** (incluindo importação em lote). Analisa (`💠 Em análise DIVGP`), aprova (`🟡 Aprovada`), publica/republica unidades independentemente (`🟢 Publicada`) e preserva histórico de versões (`v1`, `v2`...). **Não** visualiza **Logs & Auditoria** nem **Backup do Banco**.
4. **Administrador do Sistema (`GLO-SEC-HCPE-SETISD`, `admin` ou `root`):** Alçada irrestrita sobre todo o sistema, sendo o **único** perfil com acesso aos menus e rotas de **Logs & Auditoria (`/audit-logs`)** e **Backup do Banco (`/admin`)**.
5. **Consulta Pública e Colaboradores (`/consulta-publica`):** Página pública sem exigência de login que disponibiliza exclusivamente escalas com status **`🟢 Publicada`** para visualização web, impressão A4 Paisagem, geração de PDF e consulta ao **Histórico de Escalas Publicadas (`Unidade | Competência | Versão | Publicação`)**.

### Contas de Teste Multi-Perfil (Homologação via `.env`):
Quando `ENABLE_TEST_USERS=true` e `TEST_USERS_PASSWORD` estiverem configurados no `.env` (mantido `false` em produção), o sistema disponibiliza contas de teste isoladas para cada perfil:
- `teste.admin` ou `teste.administrador` *(Administrador do Sistema)*
- `teste.divgp` *(Gerente DIVGP)*
- `teste.chefe.unidade` *(Chefe de Unidade)*
- `teste.posto` *(Supervisor de Posto de Serviço)*
- `teste.colaborador` *(Colaborador Comum)*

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

# Sistema de Autenticação e Controle de Acesso (HC Escalas)

Este documento descreve o funcionamento do sistema de autenticação, geração de tokens JWT e controle de acesso baseado em papéis e escopo organizacional do **HC Escalas**.

---

## 1. Modos de Autenticação

O sistema conta com estratégia de autenticação híbrida:

### 1.1. Modo Produção: Active Directory (LDAP)
Conecta-se ao servidor de domínio corporativo da EBSERH/HC-UFPE para validação de credenciais via *Simple Bind* seguro:
- **Variáveis de Ambiente Necessárias:**
  - `AD_URL`: URL do servidor LDAP (ex: `ldap://ad.domain.local` ou `ldaps://ad.domain.local`).
  - `AD_BASEDN`: Base DN para busca de contas e grupos (ex: `DC=ebserhnet,DC=gov,DC=br`).
  - `AD_BIND_USER` e `AD_BIND_PASSWORD`: Credenciais do usuário de serviço (opcional).

### 1.2. Modo Desenvolvimento: Mock Auth
Ativado automaticamente quando a variável `AD_URL` não estiver definida no arquivo `.env`. Permite trabalhar offline com dados e permissões completas de teste.
- **Credenciais de Teste:**
  - **Usuário:** `admin`
  - **Senha:** `admin`
  - **Grupos Injetados:** Concede o grupo de administração de TI (`GLO-SEC-HCPE-SETISD`) e perfil de `DIVGP.`, permitindo acesso total a todas as rotas e funções do sistema.

### 1.3. Contas de Teste Multi-Perfil (Homologação via `.env`)
Controladas exclusivamente pelas variáveis `ENABLE_TEST_USERS` e `TEST_USERS_PASSWORD` em `src/config.py` / `.env` (sem senhas hardcoded no código-fonte e desabilitadas por padrão quando `ENABLE_TEST_USERS=false`):

| Login | Perfil Simulado | Grupos AD Injetados | Vínculo Local (`usuario_gerencias`) |
| :--- | :--- | :--- | :--- |
| **`teste.admin`** / **`teste.administrador`** | Administrador do Sistema | `["GLO-SEC-HCPE-SETISD", "Users"]` | `nivel='DIVGP_ADMIN'` *(Acesso Total + Logs e Backup)* |
| **`teste.divgp`** | Gerente DIVGP | `["DIVGP", "Users"]` | `nivel='DIVGP_ADMIN'` *(Sem Logs e Backup)* |
| **`teste.chefe.unidade`** | Chefe de Unidade | `["Users"]` | `nivel='UORG'`, `uorg_id=33` *(Travado na unidade)* |
| **`teste.posto`** | Supervisor de Posto de Serviço | `["Users"]` | `nivel='POSTO'`, `uorg_id=33`, `posto_id=754` *(1 ou vários postos)* |
| **`teste.colaborador`** | Colaborador Comum | `["Users"]` | Nenhum *(Sem gestão/lançamento)* |

> **Nota sobre Precedência Híbrida (AD × Banco Local — `v1.3.30`):** No modelo híbrido (Pilar 2 do Framework SETISD), o **Active Directory** autentica login/senha e informa os grupos corporativos (`GLO-SEC-HCPE-SETISD`, `DIVGP`/`DIGP`), enquanto a tabela local `usuario_gerencias` (tela `/gerentes`) define os vínculos de **Gerente DIVGP (`DIVGP_ADMIN`)**, **Chefe de Unidade (`UORG`)** e **Supervisor de Posto (`POSTO`)**. **Quando o usuário possui vínculo explícito cadastrado em `usuario_gerencias` (`POSTO` ou `UORG`), o perfil local prevalece sobre o grupo genérico do AD (`GLO-SEC-HCPE-SETISD` / `DIVGP`)**, garantindo que o escopo atribuído na aplicação seja estritamente respeitado. Usuários do grupo AD `GLO-SEC-HCPE-SETISD` **sem** vínculo local restritivo (bem como as contas `admin`/`root`) recebem permissão global de **Administrador do Sistema (`isSystemAdmin`)**.

---

## 2. Fluxo de Sessão, Enriquecimento RBAC e Tokens JWT

1. **Login (`POST /api/login`):**
   - Recebe `username` e `password`.
   - Autentica no AD/LDAP (ou conta de teste quando `ENABLE_TEST_USERS=true`, ou Mock offline).
   - Em caso de sucesso, gera um **Access Token JWT** assinado com `JWT_SECRET` (preservando os grupos reais do usuário sem escalonamento automático quando `groups` estiver vazio).
   - Gera um **Refresh Token** de longa duração gravado exclusivamente em cookie `HttpOnly`.

2. **Perfil Híbrido (`GET /api/users/me`):**
   - Combina os claims/grupos do Active Directory com o escopo local da tabela `usuario_gerencias` (`GerenciaProvider.get_user_scope`), retornando `gerencia_nivel`, `is_divgp_gerente`, `is_system_admin` e `has_explicit_gerencia`.
   - No frontend (`frontend/src/stores/auth.ts`) e nos roteadores do backend (`gerencia.py`, `grade.py`, `admin.py`, `uorg.py`), respeita a precedência local:
     - **`isSystemAdmin`**: contas `admin`/`root`, ou grupo AD `GLO-SEC-HCPE-SETISD` quando o usuário não possuir vínculo local restritivo (`POSTO`/`UORG`) em `usuario_gerencias`.
     - **`isDivgp`**: `isSystemAdmin`, perfil local `DIVGP_ADMIN`/`DIGP_ADMIN`, ou grupo AD `DIVGP`/`DIVGP.`/`DIGP` (quando não houver vínculo local restritivo).

3. **Autorização nas Requisições:**
   - O cliente frontend envia `Authorization: Bearer <token>` via interceptor do Axios (`frontend/src/services/api.ts`).
   - O middleware `auth_handler.decode_token` valida o token e `GradeController._validar_escopo_usuario` impede acesso/edição fora da unidade ou posto do gestor (`HTTP 403`).

4. **Renovação Transparente (`POST /api/token/refresh`):**
   - Caso o Access Token expire, o frontend utiliza o Refresh Token em cookie `HttpOnly` para renovar a sessão.

---

## 3. Matriz de Perfis, Permissões e Visibilidade de Menus

| Perfil / Papel | Critério de Detecção | Permissões e Escopo no Sistema |
| :--- | :--- | :--- |
| **1. Supervisor de Posto de Serviço** | Usuário cadastrado no nível `POSTO` *(1 ou múltiplos postos)* | • Travado na unidade e no(s) posto(s) vinculados (`posto_ids`).<br>• Elabora/edita escalas apenas no(s) seu(s) posto(s) (`⚪ Em elaboração`) e envia individualmente ou por lote (filtrado pelo posto) para revisão da Chefia da Unidade (`🔵 Aguardando revisão`).<br>• Divergências parciais de carga horária no posto são exibidas em **modo informativo** (`⚠️ Alerta: Divergência de Carga Horária`, não impeditivo), mantendo apenas a obrigatoriedade de informar a **Carga Horária mensal** em cada escala antes de enviar.<br>• Visualiza a **Fonte Única de Férias** (somente leitura). |
| **2. Chefe / Gerente da Unidade** | Usuário cadastrado no nível `UORG` / Unidade | • Travado na(s) sua(s) unidade(s) (bloqueado com `403` para outras unidades no backend e filtro travado no frontend).<br>• Revisa escalas dos postos (`🟣 Em revisão`), devolve com justificativa (`🟠 Devolvida`) ou encaminha direto à DIVGP (`🔷 Aguardando DIVGP`, inclusive com opção **"Enviar somente as escalas corretas"**).<br>• Unidades **sem Posto de Serviço** próprio não exigem a etapa de revisão e encaminham direto à DIVGP. |
| **3. Gerente da DIVGP** | Nível local `DIVGP_ADMIN`/`DIGP_ADMIN` ou grupo AD `DIVGP`/`DIGP` *(sem vínculo local restritivo)* | • Acesso global às unidades e aos cadastros operacionais (**Feriados**, **Legendas**, **Códigos de Escala**, **Cargos**, **Vínculos**).<br>• **Exclusividade na Gestão da Fonte Única de Férias** (cadastro, edição, exclusão e importação controlada em lote).<br>• Analisa (`💠 Em análise DIVGP`), aprova (`🟡 Aprovada`), devolve (`🟠 Devolvida`) e publica unidades ou lotes filtrados (`🟢 Publicada`), com rastreabilidade de autor e data/hora em log.<br>• **Não** acessa **Logs & Auditoria** nem **Backup do Banco**. |
| **4. Administrador do Sistema** | Grupo AD `GLO-SEC-HCPE-SETISD` *(sem vínculo local restritivo)*, `admin` ou `root` | • Alçada irrestrita sobre todas as funcionalidades, sendo o **único** perfil autorizado a visualizar e operar **Logs & Auditoria (`/audit-logs`)** e **Backup do Banco (`/admin`)**. |
| **5. Consulta Pública / Colaborador (`/consulta-publica`)** | Acesso público sem login ou colaborador sem gerência | • Consulta pública sem login em `/consulta-publica` (`/api/consulta-publica/*`) exibindo **exclusivamente escalas publicadas** (`🟢 Publicada`) e combos alimentados apenas por unidades/postos publicados, com impressão A4 Paisagem e PDF. |

### 3.1. Matriz de Visibilidade de Menus Laterais e Proteção de Rotas

| Menu / Rota | Administrador (`isSystemAdmin`) | Gerente DIVGP (`isDivgp`) | Chefe de Unidade (`UORG`) | Supervisor de Posto (`POSTO`) | Colaborador |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Home (`/`)**, **Escala (`/grade`)**, **Consulta Pública (`/consulta-publica`)** | ✅ | ✅ | ✅ *(sua unidade)* | ✅ *(seu(s) posto(s))* | ✅ *(consulta)* |
| **Legendas (`/legendas`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Códigos de Escala (`/escalas`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Cargos (`/cargos`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Vínculos (`/vinculos`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Feriados (`/feriados`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Painel DIVGP (`/painel-divgp`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Gerentes (`/gerentes`)** | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Logs & Auditoria (`/audit-logs`)** | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Backup do Banco (`/admin`)** | ✅ | ❌ | ❌ | ❌ | ❌ |

---

## 4. Escopo Hierárquico de Unidades Organizacionais

O endpoint `GET /api/gerencias/meu-escopo` (ou `GET /api/gerencias/me`) retorna dinamicamente a árvore de UORGs e postos permitidos para o usuário conectado:
- **Administrador ou Gerente da DIVGP:** `uorg_ids = null` e `posto_ids = null` (significa acesso global irrestrito a todo o hospital).
- **Gerente de Unidade:** `uorg_ids = [id1, id2, ...]` (inclui a unidade gerenciada e recursivamente todas as suas subordinadas em cascata).
- **Supervisor de Posto:** `posto_ids = [p1, p2, ...]` e `uorg_ids = [u1, ...]` (restrito exclusivamente aos postos de serviço sob sua responsabilidade).
- **Usuário Final / Colaborador:** visualiza apenas escalas já oficializadas e publicadas.
- O dropdown de seleção de unidades na Grade filtra automaticamente para exibir apenas o escopo autorizado ao usuário logado.

---

## 5. Proteção das Rotas Internas, Consulta Pública Isolada e Persistência de Sessão

- **Obrigatoriedade de Autenticação nas Rotas Internas:**
  - Todas as páginas administrativas e de gestão (`/grade`, `/painel-divgp`, `/funcionarios`, `/organizacao`, `/gerentes`, `/audit-logs`, etc.) são protegidas contra acesso anônimo via `router.beforeEach` e `Depends(auth_handler.decode_token)`.
  - Ao entrar em qualquer rota protegida sem credenciais ativas, o sistema redireciona automaticamente para `/login?redirect={url}`, garantindo retorno fluido à página desejada após o login.
- **Página Pública de Consulta (`/consulta-publica`):**
  - Declarada com `meta: { isPublic: true, layout: 'PublicLayout' }`, permitindo consulta sem login por Unidade, Posto de Serviço, Colaborador, Mês e Ano.
  - Consome exclusivamente os endpoints `/api/consulta-publica/*`, que aplicam filtro rígido `Grade.status == "Publicada"` no banco de dados para garantir que escalas não publicadas jamais sejam expostas.
- **Persistência de Dados e Sessão:**
  - O token JWT (`accessToken`) e o objeto do usuário logado (`authUser`) são armazenados no `localStorage` do navegador, enquanto o Refresh Token é mantido exclusivamente em cookie `HttpOnly`.
  - O usuário permanece autenticado durante toda a navegação, permitindo alternar abas ou atualizar a página (F5) sem interrupções.
  - Ao executar o Logout, todos os dados salvos em cache e cookies de sessão são purgados imediatamente.

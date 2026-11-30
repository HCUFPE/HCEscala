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

---

## 2. Fluxo de Sessão e Tokens JWT

1. **Login (`POST /api/auth/login`):**
   - Recebe `username` e `password`.
   - Autentica no AD/LDAP ou via Mock.
   - Em caso de sucesso, gera um **Access Token JWT** assinado com o segredo `JWT_SECRET`.
   - Gera um **Refresh Token** de longa duração gravado com flag `HttpOnly` em cookie seguro.

2. **Autorização nas Requisições:**
   - O cliente frontend envia o cabeçalho `Authorization: Bearer <token>` em todas as chamadas à API via interceptor do Axios (`frontend/src/services/api.ts`).
   - O middleware `auth_handler.decode_token` valida a assinatura e expiração do token.

3. **Renovação Transparente (`POST /api/auth/refresh`):**
   - Caso o Access Token expire, o frontend utiliza o Refresh Token para obter um novo token sem desconectar o usuário.

---

## 3. Matriz de Perfis e Permissões (4 Papéis + Usuário Final)

| Perfil / Papel | Critério de Detecção | Permissões no Sistema |
| :--- | :--- | :--- |
| **1. Supervisor de Posto de Serviço** | Usuário cadastrado no nível `POSTO` | • Elabora manualmente ou copia escalas dos colaboradores do seu posto (`⚪ Em elaboração`).<br>• Consulta o **Painel de Conferência da Unidade (5.3)** e envia individualmente ou por lote para revisão da chefia da unidade (`🔵 Aguardando revisão`), mediante validação de carga horária e inconsistências (5.2).<br>• Visualiza a **Fonte Única de Férias** dos colaboradores (sem permissão de edição de férias). |
| **2. Gerente da Unidade** | Usuário cadastrado no nível `UORG` / Unidade | • Inicia revisão (`🟣 Em revisão`) e valida as escalas dos postos de sua unidade.<br>• Se encontrar divergências: devolve para correção com justificativa obrigatória (`🟠 Devolvida para correção`).<br>• Estando em conformidade no **Painel de Conferência da Unidade**: encaminha individualmente ou o lote da unidade para a DIVGP (`🔷 Aguardando DIVGP`).<br>• Visualiza a **Fonte Única de Férias** dos colaboradores (sem permissão de edição de férias). |
| **3. Gerente da DIVGP** | Usuário com nível `DIVGP_ADMIN` ou grupo AD `DIVGP` | • **Exclusividade na Gestão da Fonte Única de Férias:** Único perfil autorizado a cadastrar, importar em lote (planilha/CSV com pré-validação), alterar/corrigir ou excluir períodos de férias (`POST/PUT/DELETE /api/funcionarios/{id}/ferias` e `POST /api/funcionarios/ferias/importar-lote`), com reflexo automático nas escalas.<br>• Inicia análise técnica (`💠 Em análise DIVGP`), aprova (`🟡 Aprovada`), devolve para correção (`🟠 Devolvida para correção`), publica/republica cada unidade individualmente (`🟢 Publicada`) e reabre unidades para correção preservando o histórico de versões (`v1`, `v2`...). |
| **4. Administrador do Sistema** | Usuário `admin` ou grupo AD `GLO-SEC-HCPE-SETISD` | • Acesso irrestrito a todas as funcionalidades do sistema (UORGs, postos, funcionários, atribuição de chefias/gerências, legendas, auditoria, cadastros, reabertura de escalas e unidades). |
| **5. Consulta Pública / Colaborador (`/consulta-publica`)** | Acesso público sem login ou colaboradores autenticados | • Consulta pública sem exigência de autenticação em `/consulta-publica` (`/api/consulta-publica/*`).<br>• Visualiza **exclusivamente escalas publicadas** (`🟢 Publicada`) por Unidade, Posto de Serviço, Colaborador, Mês e Ano, com impressão A4 Paisagem, exportação em PDF e **Histórico de Escalas Publicadas (`Unidade \| Competência \| Versão \| Publicação`)**. |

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

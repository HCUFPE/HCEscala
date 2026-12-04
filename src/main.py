from fastapi import FastAPI, HTTPException
# Reload trigger: sync_cargos_sequence_v1
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

from .resources.database import DatabaseManager, Base
import src.models

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting up...")

    # Initialize AGHU DB Manager and store in app.state
    aghu_dsn = os.getenv("POSTGRES_DSN")
    if aghu_dsn:
        app.state.aghu_db = DatabaseManager(aghu_dsn)
        print("AGHU PostgreSQL connection pool initialized.")
    else:
        print("WARNING: POSTGRES_DSN not found. Skipping AGHU DB initialization.")

    # Initialize App DB Manager (SQLite) and store in app.state
    app_dsn = os.getenv("SQLITE_DSN")
    if not app_dsn:
        raise ValueError("SQLITE_DSN not found in environment variables.")
    app.state.app_db = DatabaseManager(app_dsn)
    print("App SQLite connection pool initialized.")

    # Create tables for App DB (if they don't exist) - for development only, Alembic handles this in production
    async with app.state.app_db.engine.begin() as conn:
        # Migração automática de colunas para SQLite
        def _check_and_migrate(sync_conn):
            from sqlalchemy import text
            cursor = sync_conn.connection.cursor()
            
            # 1. Tabela escalas -> descricao
            cursor.execute("PRAGMA table_info(escalas)")
            columns = [row[1] for row in cursor.fetchall()]
            if columns and "descricao" not in columns:
                cursor.execute("ALTER TABLE escalas ADD COLUMN descricao VARCHAR(255) DEFAULT ''")
                print("Coluna 'descricao' adicionada à tabela 'escalas'.")

            # 2. Tabela postos -> garantir uorg_id e unidade_id compatíveis
            cursor.execute("PRAGMA table_info(postos)")
            posto_cols_info = cursor.fetchall()
            posto_col_names = [row[1] for row in posto_cols_info]
            
            if posto_cols_info:
                # Se existe coluna 'unidade_id' marcada como NOT NULL (notnull == 1)
                # ou se falta 'uorg_id'
                needs_postos_migration = False
                for col in posto_cols_info:
                    # row: (cid, name, type, notnull, dflt_value, pk)
                    if col[1] == 'unidade_id' and col[3] == 1:
                        needs_postos_migration = True
                        break

                if "uorg_id" not in posto_col_names:
                    needs_postos_migration = True

                if needs_postos_migration:
                    print("Executando migração de compatibilidade na tabela 'postos'...")
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS postos_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            nome VARCHAR(200) NOT NULL,
                            uorg_id INTEGER,
                            unidade_id INTEGER,
                            login VARCHAR(100) NOT NULL,
                            data_alteracao DATETIME
                        )
                    """)
                    
                    # Copiar dados existentes
                    if "uorg_id" in posto_col_names and "unidade_id" in posto_col_names:
                        cursor.execute("INSERT OR IGNORE INTO postos_new (id, nome, uorg_id, unidade_id, login, data_alteracao) SELECT id, nome, uorg_id, unidade_id, login, data_alteracao FROM postos")
                    elif "uorg_id" in posto_col_names:
                        cursor.execute("INSERT OR IGNORE INTO postos_new (id, nome, uorg_id, unidade_id, login, data_alteracao) SELECT id, nome, uorg_id, uorg_id, login, data_alteracao FROM postos")
                    elif "unidade_id" in posto_col_names:
                        cursor.execute("INSERT OR IGNORE INTO postos_new (id, nome, uorg_id, unidade_id, login, data_alteracao) SELECT id, nome, unidade_id, unidade_id, login, data_alteracao FROM postos")
                    
                    cursor.execute("DROP TABLE postos")
                    cursor.execute("ALTER TABLE postos_new RENAME TO postos")
                    print("Tabela 'postos' migrada com sucesso (uorg_id/unidade_id flexibilizados).")

            # 2.1 Tabela funcionarios_lotacoes -> garantir compatibilidade de colunas (uorg_id, unidade_id, posto_id nullable)
            cursor.execute("PRAGMA table_info(funcionarios_lotacoes)")
            lot_cols_info = cursor.fetchall()
            lot_col_names = [row[1] for row in lot_cols_info]
            if lot_cols_info:
                needs_lot_mig = False
                if "uorg_id" not in lot_col_names or "unidade_id" not in lot_col_names:
                    needs_lot_mig = True
                for col in lot_cols_info:
                    # Se unidade_id ou uorg_id ou posto_id estiver notnull indevidamente
                    if col[1] in ('unidade_id', 'uorg_id', 'posto_id') and col[3] == 1:
                        needs_lot_mig = True
                        break
                
                if needs_lot_mig:
                    print("Executando migração na tabela 'funcionarios_lotacoes'...")
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS funcionarios_lotacoes_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            funcionario_id INTEGER NOT NULL,
                            uorg_id INTEGER,
                            unidade_id INTEGER,
                            posto_id INTEGER,
                            data_inicio DATE NOT NULL,
                            data_fim DATE,
                            login VARCHAR(100) NOT NULL,
                            data_alteracao DATETIME
                        )
                    """)
                    # Copiar registros existentes de forma segura
                    cursor.execute("""
                        INSERT OR IGNORE INTO funcionarios_lotacoes_new (id, funcionario_id, uorg_id, unidade_id, posto_id, data_inicio, data_fim, login, data_alteracao)
                        SELECT 
                            id, 
                            funcionario_id, 
                            COALESCE(NULLIF(uorg_id, ''), NULLIF(unidade_id, '')), 
                            COALESCE(NULLIF(unidade_id, ''), NULLIF(uorg_id, '')), 
                            posto_id, 
                            data_inicio, 
                            data_fim, 
                            login, 
                            data_alteracao 
                        FROM funcionarios_lotacoes
                    """)
                    cursor.execute("DROP TABLE funcionarios_lotacoes")
                    cursor.execute("ALTER TABLE funcionarios_lotacoes_new RENAME TO funcionarios_lotacoes")
                    print("Tabela 'funcionarios_lotacoes' migrada com sucesso.")

            # 2.2 Migração: Transferir carga_horaria de cargos para funcionarios
            cursor.execute("PRAGMA table_info(funcionarios)")
            func_cols = [r[1] for r in cursor.fetchall()]
            if func_cols and "carga_horaria" not in func_cols:
                cursor.execute("ALTER TABLE funcionarios ADD COLUMN carga_horaria INTEGER NOT NULL DEFAULT 40")
                print("Coluna 'carga_horaria' adicionada à tabela 'funcionarios'.")
                # Inicializar carga_horaria dos funcionários com base na carga horária do cargo atual
                cursor.execute("PRAGMA table_info(cargos)")
                cargo_cols_temp = [r[1] for r in cursor.fetchall()]
                if "carga_horaria" in cargo_cols_temp:
                    cursor.execute("""
                        UPDATE funcionarios 
                        SET carga_horaria = COALESCE(
                            (SELECT c.carga_horaria FROM cargos c WHERE c.id = funcionarios.cargo_id), 
                            40
                        )
                    """)
                    print("Valores de 'carga_horaria' transferidos para os funcionários.")

            # 2.3 Tabela cargos -> migrar para tabela sem carga_horaria e com nome UNIQUE
            cursor.execute("PRAGMA table_info(cargos)")
            cargo_cols_info = [r[1] for r in cursor.fetchall()]
            if "carga_horaria" in cargo_cols_info:
                print("Migrando tabela 'cargos' para remover 'carga_horaria' e consolidar nomes únicos...")
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS cargos_unificados (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        nome VARCHAR(100) NOT NULL UNIQUE,
                        login VARCHAR(100) NOT NULL,
                        data_alteracao DATETIME
                    )
                """)
                # Inserir cargos distintos agrupados por nome
                cursor.execute("""
                    INSERT OR IGNORE INTO cargos_unificados (id, nome, login, data_alteracao)
                    SELECT MIN(id), TRIM(nome), login, data_alteracao FROM cargos GROUP BY TRIM(UPPER(nome))
                """)
                # Atualizar os funcionários para apontar para o ID canônico de cada cargo
                cursor.execute("""
                    UPDATE funcionarios
                    SET cargo_id = (
                        SELECT cu.id FROM cargos_unificados cu 
                        JOIN cargos c_antigo ON TRIM(UPPER(c_antigo.nome)) = TRIM(UPPER(cu.nome))
                        WHERE c_antigo.id = funcionarios.cargo_id
                    )
                    WHERE EXISTS (
                        SELECT 1 FROM cargos c_antigo WHERE c_antigo.id = funcionarios.cargo_id
                    )
                """)
                cursor.execute("DROP TABLE cargos")
                cursor.execute("ALTER TABLE cargos_unificados RENAME TO cargos")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_cargos_nome ON cargos (nome)")
                print("Tabela 'cargos' migrada com sucesso (carga horária agora fica em 'funcionarios').")

            # 2.4 Limpeza de matrículas com prefixo 99 e sufixo 26
            try:
                cursor.execute("SELECT id, matricula FROM funcionarios WHERE matricula LIKE '99%26'")
                funcs_to_clean = cursor.fetchall()
                for f_id, f_mat in funcs_to_clean:
                    cleaned_mat = f_mat.strip()
                    if cleaned_mat.startswith("99") and cleaned_mat.endswith("26") and len(cleaned_mat) > 4:
                        new_mat = cleaned_mat[2:-2]
                        # Verificar se já existe outro funcionário com a nova matrícula
                        cursor.execute("SELECT id FROM funcionarios WHERE matricula = ? AND id != ?", (new_mat, f_id))
                        conflito = cursor.fetchone()
                        if not conflito:
                            cursor.execute("UPDATE funcionarios SET matricula = ? WHERE id = ?", (new_mat, f_id))
                            print(f"Matrícula do funcionário {f_id} limpa: {f_mat} -> {new_mat}")
            except Exception as e_clean:
                print(f"Aviso ao limpar matrículas com 99...26: {e_clean}")

            # 2.5 Garantir tabela usuario_gerencias
            try:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS usuario_gerencias (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        usuario VARCHAR(100) NOT NULL,
                        nome VARCHAR(200) NOT NULL,
                        nivel VARCHAR(50) NOT NULL,
                        uorg_id INTEGER,
                        posto_id INTEGER,
                        ativo BOOLEAN DEFAULT 1 NOT NULL,
                        login VARCHAR(100) NOT NULL,
                        data_alteracao DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (uorg_id) REFERENCES uorgs (id),
                        FOREIGN KEY (posto_id) REFERENCES postos (id)
                    )
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_usuario_gerencias_usuario ON usuario_gerencias (usuario)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_usuario_gerencias_uorg_id ON usuario_gerencias (uorg_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_usuario_gerencias_posto_id ON usuario_gerencias (posto_id)")

                # Garantir tabela audit_logs
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS audit_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        usuario VARCHAR(100) NOT NULL,
                        tela VARCHAR(100) NOT NULL,
                        tabela VARCHAR(100) NOT NULL,
                        operacao VARCHAR(20) NOT NULL,
                        registro_id VARCHAR(100) NOT NULL,
                        dados_anteriores TEXT,
                        dados_posteriores TEXT,
                        data_hora DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                        revertido BOOLEAN DEFAULT 0 NOT NULL,
                        revertido_por VARCHAR(100),
                        revertido_em DATETIME
                    )
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_usuario ON audit_logs (usuario)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_tela ON audit_logs (tela)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_tabela ON audit_logs (tabela)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_operacao ON audit_logs (operacao)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_registro_id ON audit_logs (registro_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_data_hora ON audit_logs (data_hora)")

                # 2.6 Garantir colunas de rastreabilidade de lote/fluxo na tabela grades e tabela grade_movimentacoes
                cursor.execute("PRAGMA table_info(grades)")
                grade_cols = [r[1] for r in cursor.fetchall()]
                if grade_cols:
                    novas_colunas_grades = [
                        ("enviado_por", "VARCHAR(100)"),
                        ("data_envio", "DATETIME"),
                        ("revisado_por", "VARCHAR(100)"),
                        ("data_revisao", "DATETIME"),
                        ("aprovado_por", "VARCHAR(100)"),
                        ("data_aprovacao", "DATETIME"),
                        ("publicado_por", "VARCHAR(100)"),
                        ("data_publicacao", "DATETIME"),
                        ("versao_publicada", "INTEGER DEFAULT 0"),
                        ("devolvido_por", "VARCHAR(100)"),
                        ("data_devolucao", "DATETIME"),
                        ("justificativa_devolucao", "VARCHAR(500)"),
                        ("carga_horaria_informada", "REAL"),
                    ]
                    for col_name, col_type in novas_colunas_grades:
                        if col_name not in grade_cols:
                            cursor.execute(f"ALTER TABLE grades ADD COLUMN {col_name} {col_type}")

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS grade_movimentacoes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        grade_id INTEGER NOT NULL,
                        uorg_id INTEGER,
                        mes INTEGER,
                        ano INTEGER,
                        status_anterior VARCHAR(50),
                        status_novo VARCHAR(50) NOT NULL,
                        acao VARCHAR(100) NOT NULL,
                        usuario VARCHAR(100) NOT NULL,
                        justificativa TEXT,
                        data_hora DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                        FOREIGN KEY (grade_id) REFERENCES grades (id) ON DELETE CASCADE,
                        FOREIGN KEY (uorg_id) REFERENCES uorgs (id)
                    )
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_grade_mov_grade_id ON grade_movimentacoes (grade_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_grade_mov_uorg_id ON grade_movimentacoes (uorg_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_grade_mov_data_hora ON grade_movimentacoes (data_hora)")

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS unidade_publicacao_versoes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        uorg_id INTEGER NOT NULL,
                        uorg_nome VARCHAR(200) NOT NULL,
                        uorg_pai_nome VARCHAR(200),
                        mes INTEGER NOT NULL,
                        ano INTEGER NOT NULL,
                        versao INTEGER NOT NULL DEFAULT 1,
                        is_republicacao BOOLEAN NOT NULL DEFAULT 0,
                        total_colaboradores_unidade INTEGER NOT NULL DEFAULT 0,
                        total_escalas_publicadas INTEGER NOT NULL DEFAULT 0,
                        publicado_por VARCHAR(100) NOT NULL,
                        data_publicacao DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                        motivo_republicacao TEXT,
                        snapshot_json TEXT NOT NULL,
                        FOREIGN KEY (uorg_id) REFERENCES uorgs (id)
                    )
                """)
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_unid_pub_ver_uorg_mes_ano ON unidade_publicacao_versoes (uorg_id, mes, ano)")
                cursor.execute("CREATE INDEX IF NOT EXISTS ix_unid_pub_ver_data ON unidade_publicacao_versoes (data_publicacao)")

                # 2.7 Garantir colunas de governança e origem oficial na Fonte Única de Férias (funcionarios_ferias)
                cursor.execute("PRAGMA table_info(funcionarios_ferias)")
                ferias_cols = [r[1] for r in cursor.fetchall()]
                if ferias_cols:
                    novas_colunas_ferias = [
                        ("origem_dados", "VARCHAR(50) NOT NULL DEFAULT 'CADASTRO_DIVGP'"),
                        ("lote_importacao", "VARCHAR(100)"),
                        ("observacao", "VARCHAR(300)"),
                    ]
                    for col_name, col_type in novas_colunas_ferias:
                        if col_name not in ferias_cols:
                            cursor.execute(f"ALTER TABLE funcionarios_ferias ADD COLUMN {col_name} {col_type}")

                # 2.8 Garantir coluna login_rede na tabela funcionarios e popular padrão corporativo (nome.sobrenome)
                cursor.execute("PRAGMA table_info(funcionarios)")
                func_cols_current = [r[1] for r in cursor.fetchall()]
                if func_cols_current and "login_rede" not in func_cols_current:
                    cursor.execute("ALTER TABLE funcionarios ADD COLUMN login_rede VARCHAR(100)")
                    cursor.execute("CREATE INDEX IF NOT EXISTS ix_funcionarios_login_rede ON funcionarios (login_rede)")
                    print("Coluna 'login_rede' adicionada à tabela 'funcionarios'.")

                if func_cols_current:
                    import unicodedata
                    cursor.execute("SELECT id, nome FROM funcionarios WHERE login_rede IS NULL OR TRIM(login_rede) = ''")
                    funcs_sem_login = cursor.fetchall()
                    if funcs_sem_login:
                        usados: dict[str, int] = {}
                        cursor.execute("SELECT LOWER(TRIM(login_rede)) FROM funcionarios WHERE login_rede IS NOT NULL AND TRIM(login_rede) != ''")
                        for (lr_exist,) in cursor.fetchall():
                            if lr_exist:
                                usados[lr_exist] = usados.get(lr_exist, 0) + 1
                        for f_id, f_nome in funcs_sem_login:
                            if not f_nome:
                                continue
                            nfkd = unicodedata.normalize("NFKD", str(f_nome))
                            limpo = "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()
                            partes = ["".join(ch for ch in p if ch.isalnum()) for p in limpo.split()]
                            partes = [p for p in partes if p and p not in ("de", "da", "do", "das", "dos", "e")]
                            if not partes:
                                continue
                            base_login = partes[0] if len(partes) == 1 else f"{partes[0]}.{partes[-1]}"
                            if base_login in usados:
                                usados[base_login] += 1
                                login_gerado = f"{base_login}.{usados[base_login] - 1}"
                            else:
                                usados[base_login] = 1
                                login_gerado = base_login
                            cursor.execute("UPDATE funcionarios SET login_rede = ? WHERE id = ?", (login_gerado, f_id))

                # 2.9 Garantir que a tabela grades permita gravação por Posto de Serviço (uq_grade_func_uorg_posto_mes_ano)
                # e preencher posto_id automaticamente nas grades legadas a partir da lotação ativa do colaborador
                cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='grades'")
                grades_sql_row = cursor.fetchone()
                grades_sql_str = (grades_sql_row[0] if grades_sql_row else "") or ""
                if grades_sql_str and "uq_grade_func_uorg_posto_mes_ano" not in grades_sql_str:
                    print("Migrando constraint de unicidade da tabela 'grades' para incluir 'posto_id' (gravação por posto de serviço)...")
                    cursor.execute("PRAGMA foreign_keys=OFF")
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS grades_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            funcionario_id INTEGER NOT NULL,
                            uorg_id INTEGER NOT NULL,
                            posto_id INTEGER,
                            mes INTEGER NOT NULL,
                            ano INTEGER NOT NULL,
                            status VARCHAR(50) NOT NULL DEFAULT 'Rascunho',
                            carga_horaria_informada REAL,
                            observacao VARCHAR(500),
                            enviado_por VARCHAR(100),
                            data_envio DATETIME,
                            revisado_por VARCHAR(100),
                            data_revisao DATETIME,
                            aprovado_por VARCHAR(100),
                            data_aprovacao DATETIME,
                            publicado_por VARCHAR(100),
                            data_publicacao DATETIME,
                            versao_publicada INTEGER DEFAULT 0,
                            devolvido_por VARCHAR(100),
                            data_devolucao DATETIME,
                            justificativa_devolucao VARCHAR(500),
                            login VARCHAR(100) NOT NULL,
                            data_alteracao DATETIME,
                            CONSTRAINT uq_grade_func_uorg_posto_mes_ano UNIQUE (funcionario_id, uorg_id, posto_id, mes, ano),
                            FOREIGN KEY(funcionario_id) REFERENCES funcionarios (id),
                            FOREIGN KEY(uorg_id) REFERENCES uorgs (id),
                            FOREIGN KEY(posto_id) REFERENCES postos (id)
                        )
                    """)
                    cursor.execute("""
                        INSERT OR IGNORE INTO grades_new (
                            id, funcionario_id, uorg_id, posto_id, mes, ano, status, carga_horaria_informada, observacao,
                            enviado_por, data_envio, revisado_por, data_revisao, aprovado_por, data_aprovacao,
                            publicado_por, data_publicacao, versao_publicada, devolvido_por, data_devolucao,
                            justificativa_devolucao, login, data_alteracao
                        )
                        SELECT
                            id, funcionario_id, uorg_id, posto_id, mes, ano, status, carga_horaria_informada, observacao,
                            enviado_por, data_envio, revisado_por, data_revisao, aprovado_por, data_aprovacao,
                            publicado_por, data_publicacao, versao_publicada, devolvido_por, data_devolucao,
                            justificativa_devolucao, login, data_alteracao
                        FROM grades
                    """)
                    cursor.execute("DROP TABLE grades")
                    cursor.execute("ALTER TABLE grades_new RENAME TO grades")
                    cursor.execute("CREATE INDEX IF NOT EXISTS ix_grades_funcionario_id ON grades (funcionario_id)")
                    cursor.execute("CREATE INDEX IF NOT EXISTS ix_grades_uorg_id ON grades (uorg_id)")
                    cursor.execute("CREATE INDEX IF NOT EXISTS ix_grades_posto_id ON grades (posto_id)")
                    cursor.execute("PRAGMA foreign_keys=ON")
                    print("Tabela 'grades' migrada com sucesso para gravação por posto de serviço.")

                # Preencher posto_id de grades existentes que estavam com posto_id NULL a partir da lotação do colaborador na UORG
                cursor.execute("""
                    UPDATE grades
                    SET posto_id = (
                        SELECT fl.posto_id
                        FROM funcionarios_lotacoes fl
                        WHERE fl.funcionario_id = grades.funcionario_id
                          AND fl.uorg_id = grades.uorg_id
                          AND fl.posto_id IS NOT NULL
                        ORDER BY (CASE WHEN fl.data_fim IS NULL THEN 0 ELSE 1 END), fl.data_inicio DESC
                        LIMIT 1
                    )
                    WHERE posto_id IS NULL
                      AND EXISTS (
                          SELECT 1
                          FROM funcionarios_lotacoes fl2
                          WHERE fl2.funcionario_id = grades.funcionario_id
                            AND fl2.uorg_id = grades.uorg_id
                            AND fl2.posto_id IS NOT NULL
                      )
                """)
            except Exception as e_ger:
                print(f"Aviso ao verificar tabelas usuario_gerencias/audit_logs/grade_movimentacoes: {e_ger}")

            sync_conn.connection.commit()

        await conn.run_sync(_check_and_migrate)
        await conn.run_sync(Base.metadata.create_all)

    print("App SQLite tables checked/created.")

    yield

    # Shutdown
    print("Shutting down...")
    if hasattr(app.state, 'aghu_db') and app.state.aghu_db:
        await app.state.aghu_db.close_connection()
        print("AGHU PostgreSQL connection pool closed.")
    if hasattr(app.state, 'app_db') and app.state.app_db:
        await app.state.app_db.close_connection()
        print("App SQLite connection pool closed.")

from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from .version import VERSION

app = FastAPI(
    title="HC Escalas — Sistema de Gestão de Escalas de Serviço do Hospital das Clínicas da UFPE",
    description="API do Sistema de Gestão de Escalas de Serviço do Hospital das Clínicas da UFPE (HC-UFPE / EBSERH).",
    version=VERSION,
    lifespan=lifespan,
)

# Configuração de CORS para comunicação segura entre frontend e backend
# Permite origens locais típicas de desenvolvimento e produção
allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:8000,http://localhost:8000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed_origins if origin.strip()] or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware de cabeçalhos de segurança anti-ataque
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        # Proteção contra Clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        # Proteção contra MIME-sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Proteção contra XSS em navegadores mais antigos
        response.headers["X-XSS-Protection"] = "1; mode=block"
        # Referrer Policy segura
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Controle de cache para rotas de API (evita armazenamento de dados sensíveis)
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

app.add_middleware(SecurityHeadersMiddleware)

# Serve o frontend Vue 3 empacotado
os.makedirs("src/static/dist/assets", exist_ok=True)
app.mount("/assets", StaticFiles(directory="src/static/dist/assets"), name="assets")
# Outros arquivos estáticos na raiz do dist (como favicon.ico)
app.mount("/static", StaticFiles(directory="src/static/dist"), name="static")

# Placeholder para incluir os roteadores da API
from .routers import paciente, auth, admin, aih, bpa, material, legenda, escala, cargo, vinculo, uorg, setor, unidade, posto, funcionario, feriado, grade, gerencia, divgp, digp, audit, health
app.include_router(paciente.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(audit.router)
app.include_router(aih.router)
app.include_router(bpa.router)
app.include_router(material.router)
app.include_router(legenda.router)
app.include_router(escala.router)
app.include_router(cargo.router)
app.include_router(vinculo.router)
app.include_router(uorg.router)
app.include_router(setor.router)
app.include_router(unidade.router)
app.include_router(posto.router)
app.include_router(funcionario.router)
app.include_router(feriado.router)
app.include_router(grade.router)
app.include_router(grade.public_router)
app.include_router(gerencia.router)
app.include_router(divgp.router)
app.include_router(digp.router)
app.include_router(health.router)

@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    """
    Serve o arquivo index.html para todas as rotas que não são da API ou arquivos estáticos.
    Isso é necessário para que o roteamento do Vue (SPA) funcione.
    """
    # Se a rota começa com 'api', deixa o roteador do FastAPI lidar
    if full_path.startswith("api"):
        raise HTTPException(status_code=404, detail="API route not found")
    
    index_path = os.path.join("src", "static", "dist", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"error": "Frontend build not found"}

# Exemplo de criação e inclusão de roteador protegido por padrão:
# from fastapi import APIRouter, Depends
# from .auth.auth import auth_handler
# 
# # Proteção aplicada no nível do Roteador (Todas as rotas deste arquivo nascem trancadas)
# router = APIRouter(
#     prefix="/api/modulo",
#     tags=["Modulo"],
#     dependencies=[Depends(auth_handler.decode_token)] # Exige Token JWT válido
# )
# app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

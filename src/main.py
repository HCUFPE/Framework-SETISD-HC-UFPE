from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

from sqlalchemy import text

from .resources.database import DatabaseManager, Base
from .models import macroscopia_processamento as _models_mp
from .models import microscopia_ihq as _models_mi  # noqa: F401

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
    app_dsn = os.getenv("SQLITE_DSN") or os.getenv("APP_DB_URL") or "sqlite+aiosqlite:///data/app.db"
    os.makedirs("data", exist_ok=True)
    app.state.app_db = DatabaseManager(app_dsn)
    print(f"App SQLite connection pool initialized ({app_dsn}).")

    # Create tables for App DB (if they don't exist) - for development only, Alembic handles this in production
    async with app.state.app_db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Garante colunas novas em bancos locais já existentes antes da migração Alembic.
        colunas = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(exames)"))).all()
        }
        if colunas:
            if "liberado_em" not in colunas:
                await conn.execute(text("ALTER TABLE exames ADD COLUMN liberado_em DATETIME"))
            if "arquivado_em" not in colunas:
                await conn.execute(text("ALTER TABLE exames ADD COLUMN arquivado_em DATETIME"))
        colunas_laudos = {
            row[1] for row in (await conn.execute(text("PRAGMA table_info(laudos)"))).all()
        }
        if colunas_laudos:
            if "microscopia_texto" not in colunas_laudos:
                await conn.execute(text("ALTER TABLE laudos ADD COLUMN microscopia_texto TEXT"))
            if "comentario_residente" not in colunas_laudos:
                await conn.execute(text("ALTER TABLE laudos ADD COLUMN comentario_residente TEXT"))
            if "liberar_com_hp" not in colunas_laudos:
                await conn.execute(
                    text("ALTER TABLE laudos ADD COLUMN liberar_com_hp BOOLEAN NOT NULL DEFAULT 0")
                )
        colunas_ant = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(rodadas_ihq_anticorpos)"))).all()
        }
        if colunas_ant:
            for col in ("percentual_celulas", "intensidade", "padrao"):
                if col not in colunas_ant:
                    await conn.execute(
                        text(f"ALTER TABLE rodadas_ihq_anticorpos ADD COLUMN {col} VARCHAR")
                    )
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

from .version import VERSION, APP_NAME

app = FastAPI(
    title=APP_NAME,
    description="Framework Monolítico Padrão (API REST FastAPI + Vue 3 SPA) para desenvolvimento de sistemas no HC-UFPE.",
    version=VERSION,
    swagger_ui_parameters={"persistAuthorization": True},
    lifespan=lifespan,
)

# Configuração de CORS (Cross-Origin Resource Sharing)
raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware de Cabeçalhos de Segurança HTTP (Security Headers)
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response

# Handler Global para Padronizar Erros de Validação (Pydantic / FastAPI) no formato {"detail": "..."}
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    errors = exc.errors()
    if errors:
        first_err = errors[0]
        field = first_err.get("loc", [])[-1] if first_err.get("loc") else "campo"
        msg = first_err.get("msg", "Valor inválido")
        detail_msg = f"Erro de validação no campo '{field}': {msg}"
    else:
        detail_msg = "Dados de requisição inválidos."

    return JSONResponse(
        status_code=400,
        content={"detail": detail_msg}
    )


# Serve o frontend Vue 3 empacotado (se o build existir)
assets_dir = os.path.join("src", "static", "dist", "assets")
static_dir = os.path.join("src", "static", "dist")

if os.path.exists(assets_dir):
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Roteadores da API
from .routers import paciente, auth, admin, health
app.include_router(health.router)
app.include_router(paciente.router)
app.include_router(auth.router)
app.include_router(admin.router)

from .routers import recebimento, macroscopia_processamento
app.include_router(recebimento.router)
app.include_router(macroscopia_processamento.router)

from .routers import congelacao
app.include_router(congelacao.router)

from .routers import consulta, nao_conformidade
app.include_router(consulta.router)
app.include_router(nao_conformidade.router)

from .models import usuario as _models_usuario  # noqa: F401 (cria as tabelas do RBAC local)
from .routers import administracao, indicadores
app.include_router(administracao.router)
app.include_router(indicadores.router)
from .routers import estorno_cancelamento
app.include_router(estorno_cancelamento.router)
from .routers import ihq, microscopia
app.include_router(ihq.router)
app.include_router(microscopia.router)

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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
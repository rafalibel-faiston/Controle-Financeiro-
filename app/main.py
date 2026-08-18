import json
import logging

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.deps import RedirectToLogin, redirect_to_login_handler
from app.models import ReservaConta
from app.routers import (
    auth, cartoes, dashboard, dividas, metas, rapido, recorrencias,
    reservas, simuladores, transacoes,
)
from app.schema_sync import sync_schema
from app.security import ensure_admin_user

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(title="Cofre — Controle Financeiro", docs_url=None, redoc_url=None)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, same_site="lax", https_only=False)
app.add_exception_handler(RedirectToLogin, redirect_to_login_handler)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(dividas.router)
app.include_router(transacoes.router)
app.include_router(reservas.router)
app.include_router(metas.router)
app.include_router(cartoes.router)
app.include_router(recorrencias.router)
app.include_router(simuladores.router)
app.include_router(rapido.router)


def format_brl(valor: float | None) -> str:
    """1234.5 -> 'R$ 1.234,50'. Feito à mão porque locale pt_BR não existe no container."""
    if valor is None:
        valor = 0.0
    inteiro, decimal = f"{abs(valor):,.2f}".split(".")
    texto = f"R$ {inteiro.replace(',', '.')},{decimal}"
    return f"-{texto}" if valor < 0 else texto


def format_pct(valor: float | None) -> str:
    if valor is None:
        valor = 0.0
    return f"{valor * 100:.0f}%"


def format_taxa(valor: float | None, casas: int = 2) -> str:
    """0.045 -> '4,5%'. Vírgula decimal e sem zeros à toa."""
    if valor is None:
        valor = 0.0
    texto = f"{valor * 100:.{casas}f}".rstrip("0").rstrip(".")
    return f"{texto.replace('.', ',') or '0'}%"


def format_num(valor: float | None, casas: int = 2) -> str:
    """Número cru, sem zeros à toa. Ponto decimal — é o que `input[type=number]` aceita."""
    if valor is None:
        return ""
    return f"{valor:.{casas}f}".rstrip("0").rstrip(".") or "0"


def format_dec(valor: float | None, casas: int = 1) -> str:
    """Número pra leitura: vírgula decimal, sem zeros à toa. Nunca use em value= de input."""
    if valor is None:
        return "0"
    texto = f"{valor:.{casas}f}".rstrip("0").rstrip(".") or "0"
    return texto.replace(".", ",")


def to_json(valor) -> str:
    return json.dumps(valor, ensure_ascii=False)


for modulo in (auth, dashboard, dividas, transacoes, reservas, metas, cartoes,
               recorrencias, simuladores):
    modulo.templates.env.filters["brl"] = format_brl
    modulo.templates.env.filters["pct"] = format_pct
    modulo.templates.env.filters["taxa"] = format_taxa
    modulo.templates.env.filters["num"] = format_num
    modulo.templates.env.filters["dec"] = format_dec
    modulo.templates.env.filters["tojson"] = to_json


RESERVAS_PADRAO = [
    ("antifogo", "Antifogo", 1000.0),
    ("emergencia", "Reserva de emergência", 0.0),
    ("carro", "Meta carro", 0.0),
    ("outro", "Outras reservas", 0.0),
]


@app.get("/health", include_in_schema=False)
def health():
    """Endpoint de healthcheck pro Railway."""
    return {"status": "ok"}


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)

    alteracoes = sync_schema(engine)
    if alteracoes:
        logger.info("schema atualizado: %s", ", ".join(alteracoes))

    db = SessionLocal()
    try:
        ensure_admin_user(db)
        existentes = {r.tipo for r in db.query(ReservaConta).all()}
        for tipo, nome, meta in RESERVAS_PADRAO:
            if tipo not in existentes:
                db.add(ReservaConta(tipo=tipo, nome=nome, saldo=0.0, meta_valor=meta))
        db.commit()
    finally:
        db.close()

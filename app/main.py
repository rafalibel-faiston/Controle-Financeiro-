import json

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.deps import RedirectToLogin, redirect_to_login_handler
from app.models import ReservaConta
from app.routers import auth, cartoes, dashboard, dividas, metas, reservas, transacoes
from app.security import ensure_admin_user

settings = get_settings()

app = FastAPI(title="Controle Financeiro")
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, same_site="lax")
app.add_exception_handler(RedirectToLogin, redirect_to_login_handler)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(dividas.router)
app.include_router(transacoes.router)
app.include_router(reservas.router)
app.include_router(metas.router)
app.include_router(cartoes.router)


def format_brl(value: float | None) -> str:
    if value is None:
        value = 0.0
    negativo = value < 0
    value = abs(value)
    inteiro, decimal = f"{value:,.2f}".split(".")
    inteiro = inteiro.replace(",", ".")
    texto = f"R$ {inteiro},{decimal}"
    return f"-{texto}" if negativo else texto


def format_pct(value: float | None) -> str:
    if value is None:
        value = 0.0
    return f"{value * 100:.1f}%"


for router_module in (auth, dashboard, dividas, transacoes, reservas, metas, cartoes):
    router_module.templates.env.filters["brl"] = format_brl
    router_module.templates.env.filters["pct"] = format_pct
    router_module.templates.env.filters["tojson"] = lambda v: json.dumps(v, ensure_ascii=False)

RESERVAS_PADRAO = [
    ("antifogo", "Antifogo (R$ 1.000)"),
    ("emergencia", "Reserva de emergência"),
    ("carro", "Meta carro"),
    ("outro", "Outras reservas"),
]


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_admin_user(db)
        existentes = {r.tipo for r in db.query(ReservaConta).all()}
        for tipo, nome in RESERVAS_PADRAO:
            if tipo not in existentes:
                db.add(ReservaConta(tipo=tipo, nome=nome, saldo=0.0, meta_valor=1000.0 if tipo == "antifogo" else 0.0))
        db.commit()
    finally:
        db.close()

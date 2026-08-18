import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import charts
from app.automation import rodar_automacoes
from app.database import get_db
from app.deps import require_login
from app.models import CartaoCredito, Transacao, User
from app.routers.rapido import atalhos_frequentes

router = APIRouter(prefix="/transacoes")
templates = Jinja2Templates(directory="app/templates")

CATEGORIAS_RECEITA = ["salario", "freela", "outro"]
CATEGORIAS_DESPESA = [
    "moradia", "alimentacao", "transporte", "saude", "lazer", "assinaturas",
    "educacao", "cartao", "divida", "outro",
]


def _parse_mes(mes_str: str | None) -> tuple[int, int]:
    hoje = dt.date.today()
    if mes_str:
        try:
            ano, mes = mes_str.split("-")
            return int(ano), int(mes)
        except ValueError:
            pass
    return hoje.year, hoje.month


@router.get("")
def listar(request: Request, mes: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rodar_automacoes(db)
    ano, m = _parse_mes(mes)
    inicio = dt.date(ano, m, 1)
    fim = dt.date(ano + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)

    transacoes = (
        db.query(Transacao)
        .filter(Transacao.data >= inicio, Transacao.data <= fim)
        .order_by(Transacao.data.desc(), Transacao.id.desc())
        .all()
    )
    receitas = sum(t.valor for t in transacoes if t.tipo == "receita")
    despesas = sum(t.valor for t in transacoes if t.tipo == "despesa")
    fixos = sum(t.valor for t in transacoes if t.tipo == "despesa" and t.is_fixo)
    cartoes = db.query(CartaoCredito).filter(CartaoCredito.ativo.is_(True)).all()

    por_categoria: dict[str, float] = {}
    for t in transacoes:
        if t.tipo == "despesa":
            por_categoria[t.categoria] = por_categoria.get(t.categoria, 0.0) + t.valor

    return templates.TemplateResponse(
        "transacoes.html",
        {
            "request": request,
            "user": user,
            "transacoes": transacoes,
            "receitas": receitas,
            "despesas": despesas,
            "fixos": fixos,
            "variaveis": despesas - fixos,
            "saldo": receitas - despesas,
            "mes_atual": f"{ano:04d}-{m:02d}",
            "primeiro_dia": inicio.isoformat(),
            "hoje": dt.date.today().isoformat(),
            "categorias_receita": CATEGORIAS_RECEITA,
            "categorias_despesa": CATEGORIAS_DESPESA,
            "cartoes": cartoes,
            "gr_categorias": charts.barras_categorias(list(por_categoria.items())),
            "atalhos": atalhos_frequentes(db),
        },
    )


@router.post("")
async def criar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    data_str = form.get("data") or dt.date.today().isoformat()
    transacao = Transacao(
        tipo=form.get("tipo", "despesa"),
        categoria=form.get("categoria", "outro"),
        descricao=form.get("descricao", "").strip(),
        valor=float(form.get("valor") or 0),
        data=dt.date.fromisoformat(data_str),
        is_fixo=form.get("is_fixo") == "on",
        cartao_id=int(form["cartao_id"]) if form.get("cartao_id") else None,
    )
    db.add(transacao)
    db.commit()
    return RedirectResponse(url="/transacoes", status_code=303)


@router.post("/{transacao_id}/excluir")
def excluir(transacao_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    transacao = db.get(Transacao, transacao_id)
    if transacao:
        db.delete(transacao)
        db.commit()
    return RedirectResponse(url="/transacoes", status_code=303)

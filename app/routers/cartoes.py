import datetime as dt
import uuid

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_login
from app.models import CartaoCredito, Transacao, User

router = APIRouter(prefix="/cartoes")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def listar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    cartoes = db.query(CartaoCredito).order_by(CartaoCredito.ativo.desc(), CartaoCredito.nome).all()
    hoje = dt.date.today()
    inicio_mes = hoje.replace(day=1)

    resumo = []
    for c in cartoes:
        transacoes_futuras = (
            db.query(Transacao)
            .filter(Transacao.cartao_id == c.id, Transacao.data >= inicio_mes)
            .order_by(Transacao.data)
            .all()
        )
        fatura_mes = sum(t.valor for t in transacoes_futuras if inicio_mes <= t.data <= (inicio_mes + relativedelta(months=1) - dt.timedelta(days=1)))
        comprometido_total = sum(t.valor for t in transacoes_futuras)
        resumo.append({
            "cartao": c,
            "fatura_mes": fatura_mes,
            "comprometido_total": comprometido_total,
            "disponivel": max(c.limite - comprometido_total, 0.0),
            "proximas_parcelas": transacoes_futuras[:12],
        })

    return templates.TemplateResponse(
        "cartoes.html",
        {"request": request, "user": user, "resumo": resumo},
    )


@router.post("")
async def criar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    cartao = CartaoCredito(
        nome=form.get("nome", "").strip() or "Cartão",
        banco=form.get("banco", "").strip(),
        limite=float(form.get("limite") or 0),
        dia_fechamento=int(form.get("dia_fechamento") or 1),
        dia_vencimento=int(form.get("dia_vencimento") or 10),
    )
    db.add(cartao)
    db.commit()
    return RedirectResponse(url="/cartoes", status_code=303)


@router.post("/{cartao_id}/excluir")
def excluir(cartao_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    cartao = db.get(CartaoCredito, cartao_id)
    if cartao:
        cartao.ativo = False
        db.commit()
    return RedirectResponse(url="/cartoes", status_code=303)


@router.post("/{cartao_id}/compra")
async def registrar_compra(cartao_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    cartao = db.get(CartaoCredito, cartao_id)
    if not cartao:
        return RedirectResponse(url="/cartoes", status_code=303)

    form = await request.form()
    descricao = form.get("descricao", "").strip() or "Compra"
    categoria = form.get("categoria", "outro")
    valor_total = float(form.get("valor_total") or 0)
    parcelas = max(int(form.get("parcelas") or 1), 1)
    data_str = form.get("data") or dt.date.today().isoformat()
    data_compra = dt.date.fromisoformat(data_str)

    if valor_total > 0:
        grupo_id = str(uuid.uuid4())
        valor_parcela = round(valor_total / parcelas, 2)
        for i in range(parcelas):
            db.add(Transacao(
                tipo="despesa",
                categoria=categoria,
                descricao=f"{descricao} ({i + 1}/{parcelas})" if parcelas > 1 else descricao,
                valor=valor_parcela,
                data=data_compra + relativedelta(months=i),
                is_fixo=False,
                cartao_id=cartao.id,
                parcela_atual=i + 1,
                parcela_total=parcelas,
                compra_grupo_id=grupo_id,
            ))
        db.commit()
    return RedirectResponse(url="/cartoes", status_code=303)

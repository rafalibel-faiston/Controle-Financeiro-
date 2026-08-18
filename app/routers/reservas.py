from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_login
from app.models import MovimentoReserva, OutroAtivo, ReservaConta, User

router = APIRouter(prefix="/reservas")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def listar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    reservas = db.query(ReservaConta).all()
    outros_ativos = db.query(OutroAtivo).all()
    movimentos_por_reserva = {
        r.id: sorted(r.movimentos, key=lambda m: m.data, reverse=True)[:10] for r in reservas
    }
    return templates.TemplateResponse(
        "reservas.html",
        {
            "request": request,
            "user": user,
            "reservas": reservas,
            "movimentos_por_reserva": movimentos_por_reserva,
            "outros_ativos": outros_ativos,
        },
    )


@router.post("/{reserva_id}/movimento")
async def movimentar(reserva_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    reserva = db.get(ReservaConta, reserva_id)
    if reserva:
        form = await request.form()
        tipo = form.get("tipo", "aporte")
        valor = float(form.get("valor") or 0)
        if valor > 0:
            if tipo == "resgate":
                valor_aplicado = min(valor, reserva.saldo)
                reserva.saldo -= valor_aplicado
            else:
                valor_aplicado = valor
                reserva.saldo += valor_aplicado
            mov = MovimentoReserva(
                reserva_id=reserva.id,
                tipo=tipo,
                valor=valor_aplicado,
                observacao=form.get("observacao", ""),
            )
            db.add(mov)
            db.commit()
    return RedirectResponse(url="/reservas", status_code=303)


@router.post("/{reserva_id}/meta")
async def definir_meta(reserva_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    reserva = db.get(ReservaConta, reserva_id)
    if reserva:
        form = await request.form()
        reserva.meta_valor = float(form.get("meta_valor") or 0)
        db.commit()
    return RedirectResponse(url="/reservas", status_code=303)


@router.post("/ativos")
async def criar_ativo(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    nome = form.get("nome", "").strip()
    valor = float(form.get("valor") or 0)
    if nome:
        db.add(OutroAtivo(nome=nome, valor=valor))
        db.commit()
    return RedirectResponse(url="/reservas", status_code=303)


@router.post("/ativos/{ativo_id}/excluir")
def excluir_ativo(ativo_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    ativo = db.get(OutroAtivo, ativo_id)
    if ativo:
        db.delete(ativo)
        db.commit()
    return RedirectResponse(url="/reservas", status_code=303)

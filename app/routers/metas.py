import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_login
from app.models import Meta, ReservaConta, User

router = APIRouter(prefix="/metas")
templates = Jinja2Templates(directory="app/templates")

TIPOS_META = ["antifogo", "reserva_emergencia", "carro", "outro"]


@router.get("")
def listar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    metas = db.query(Meta).order_by(Meta.concluida.asc(), Meta.data_alvo.asc()).all()
    reservas = db.query(ReservaConta).all()
    return templates.TemplateResponse(
        "metas.html",
        {"request": request, "user": user, "metas": metas, "reservas": reservas, "tipos": TIPOS_META},
    )


@router.post("")
async def criar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    data_alvo = form.get("data_alvo") or None
    meta = Meta(
        nome=form.get("nome", "").strip() or "Meta sem nome",
        tipo=form.get("tipo", "outro"),
        valor_alvo=float(form.get("valor_alvo") or 0),
        data_alvo=dt.date.fromisoformat(data_alvo) if data_alvo else None,
        reserva_vinculada_id=int(form["reserva_vinculada_id"]) if form.get("reserva_vinculada_id") else None,
    )
    db.add(meta)
    db.commit()
    return RedirectResponse(url="/metas", status_code=303)


@router.post("/{meta_id}/concluir")
def concluir(meta_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    meta = db.get(Meta, meta_id)
    if meta:
        meta.concluida = True
        db.commit()
    return RedirectResponse(url="/metas", status_code=303)


@router.post("/{meta_id}/excluir")
def excluir(meta_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    meta = db.get(Meta, meta_id)
    if meta:
        db.delete(meta)
        db.commit()
    return RedirectResponse(url="/metas", status_code=303)

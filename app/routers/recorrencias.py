import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.automation import competencia, rodar_automacoes
from app.database import get_db
from app.deps import require_login
from app.models import Recorrencia, User
from app.routers.transacoes import CATEGORIAS_DESPESA, CATEGORIAS_RECEITA

router = APIRouter(prefix="/recorrencias")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def listar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rodar_automacoes(db)
    recorrencias = db.query(Recorrencia).order_by(Recorrencia.ativa.desc(), Recorrencia.tipo, Recorrencia.dia_do_mes).all()

    entradas = sum(r.valor for r in recorrencias if r.ativa and r.tipo == "receita")
    saidas = sum(r.valor for r in recorrencias if r.ativa and r.tipo == "despesa")

    return templates.TemplateResponse(
        "recorrencias.html",
        {
            "request": request,
            "user": user,
            "recorrencias": recorrencias,
            "entradas": entradas,
            "saidas": saidas,
            "sobra": entradas - saidas,
            "categorias_receita": CATEGORIAS_RECEITA,
            "categorias_despesa": CATEGORIAS_DESPESA,
        },
    )


@router.post("")
async def criar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    tipo = form.get("tipo", "despesa")
    rec = Recorrencia(
        tipo=tipo,
        categoria=form.get("categoria", "outro"),
        descricao=form.get("descricao", "").strip() or "Recorrência",
        valor=float(form.get("valor") or 0),
        dia_do_mes=max(1, min(int(form.get("dia_do_mes") or 1), 31)),
        # Receita recorrente não é "custo fixo"; só despesa entra no cálculo de pista.
        is_fixo=(tipo == "despesa" and form.get("is_fixo") == "on"),
    )
    db.add(rec)
    db.commit()

    # Já materializa o lançamento do mês corrente, pra tela não parecer inerte.
    rodar_automacoes(db)
    return RedirectResponse(url="/recorrencias", status_code=303)


@router.post("/{rec_id}/alternar")
def alternar(rec_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rec = db.get(Recorrencia, rec_id)
    if rec:
        rec.ativa = not rec.ativa
        if rec.ativa:
            # Ao reativar, não recupera os meses parados — retoma a partir de agora.
            rec.ultimo_lancamento = competencia(dt.date.today())
        db.commit()
    return RedirectResponse(url="/recorrencias", status_code=303)


@router.post("/{rec_id}/excluir")
def excluir(rec_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rec = db.get(Recorrencia, rec_id)
    if rec:
        db.delete(rec)
        db.commit()
    return RedirectResponse(url="/recorrencias", status_code=303)

"""Lançamento rápido: uma frase vira uma transação.

Fica disponível em todas as telas, então o caminho entre "gastei" e
"registrado" é digitar e apertar enter.
"""

import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_login
from app.models import Transacao, User
from app.parser_rapido import TextoSemValor, interpretar

router = APIRouter()


def atalhos_frequentes(db: Session, limite: int = 6) -> list[dict]:
    """Gastos que se repetem viram botão de um toque.

    Agrupa por descrição nos últimos 90 dias e devolve os mais recorrentes
    com o valor mais recente — repetir "Mercado 45,90" deixa de exigir digitação.
    """
    corte = dt.date.today() - dt.timedelta(days=90)
    linhas = (
        db.query(
            Transacao.descricao,
            Transacao.categoria,
            func.count(Transacao.id).label("vezes"),
            func.max(Transacao.id).label("ultimo_id"),
        )
        .filter(
            Transacao.tipo == "despesa",
            Transacao.data >= corte,
            Transacao.descricao != "",
            Transacao.cartao_id.is_(None),
        )
        .group_by(Transacao.descricao, Transacao.categoria)
        .having(func.count(Transacao.id) >= 2)
        .order_by(func.count(Transacao.id).desc())
        .limit(limite)
        .all()
    )

    atalhos = []
    for descricao, categoria, vezes, ultimo_id in linhas:
        ultima = db.get(Transacao, ultimo_id)
        if ultima is None:
            continue
        atalhos.append({
            "descricao": descricao,
            "categoria": categoria,
            "valor": ultima.valor,
            "vezes": vezes,
        })
    return atalhos


@router.post("/rapido")
async def lancar_rapido(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    texto = (form.get("texto") or "").strip()
    destino = form.get("destino") or "/"

    try:
        dados = interpretar(texto)
    except TextoSemValor:
        # Sem valor não dá pra lançar; devolve pra tela com o texto preservado
        # em vez de gravar lixo no banco.
        separador = "&" if "?" in destino else "?"
        return RedirectResponse(url=f"{destino}{separador}erro_rapido=1", status_code=303)

    db.add(Transacao(
        tipo=dados["tipo"],
        categoria=dados["categoria"],
        descricao=dados["descricao"],
        valor=dados["valor"],
        data=dados["data"],
        is_fixo=False,
    ))
    db.commit()

    separador = "&" if "?" in destino else "?"
    return RedirectResponse(url=f"{destino}{separador}ok_rapido=1", status_code=303)


@router.post("/rapido/atalho")
async def lancar_atalho(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    """Repete um gasto frequente com um clique."""
    form = await request.form()
    destino = form.get("destino") or "/"

    valor = float(form.get("valor") or 0)
    if valor > 0:
        db.add(Transacao(
            tipo="despesa",
            categoria=form.get("categoria", "outro"),
            descricao=form.get("descricao", "Gasto"),
            valor=valor,
            data=dt.date.today(),
            is_fixo=False,
        ))
        db.commit()

    separador = "&" if "?" in destino else "?"
    return RedirectResponse(url=f"{destino}{separador}ok_rapido=1", status_code=303)

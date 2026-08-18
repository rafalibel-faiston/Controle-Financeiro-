import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import charts
from app.automation import competencia, rodar_automacoes
from app.database import get_db
from app.deps import require_login
from app.engine import simular_avalanche, tem_amortizacao_negativa
from app.models import Divida, PagamentoDivida, User

router = APIRouter(prefix="/dividas")
templates = Jinja2Templates(directory="app/templates")

TIPOS_DIVIDA = ["rotativo", "parcelado", "emprestimo", "consignado", "financiamento", "outro"]


@router.get("")
def listar(request: Request, excedente: float = 0.0, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rodar_automacoes(db)
    dividas = db.query(Divida).order_by(Divida.ativa.desc(), Divida.taxa_mensal.desc()).all()
    linhas = [
        {
            "divida": d,
            "amortizacao_negativa": tem_amortizacao_negativa(d.saldo_devedor, d.taxa_mensal, d.parcela_minima),
            "juros": d.saldo_devedor * d.taxa_mensal,
        }
        for d in dividas
    ]

    ativas = [d for d in dividas if d.ativa and d.saldo_devedor > 0]
    simulacao = None
    if excedente and excedente > 0 and ativas:
        payload = [
            {"id": d.id, "nome": d.nome, "saldo": d.saldo_devedor, "taxa_mensal": d.taxa_mensal, "parcela_minima": d.parcela_minima}
            for d in ativas
        ]
        simulacao = simular_avalanche(payload, excedente)

    # Comparativo pronto: quanto cada nível de esforço muda o resultado.
    cenarios = []
    if ativas:
        base = excedente if excedente > 0 else max(sum(d.parcela_minima for d in ativas) * 0.5, 300)
        for multiplicador in (0.5, 1.0, 1.5, 2.0):
            valor = round(base * multiplicador, 2)
            payload = [
                {"id": d.id, "nome": d.nome, "saldo": d.saldo_devedor, "taxa_mensal": d.taxa_mensal, "parcela_minima": d.parcela_minima}
                for d in ativas
            ]
            cenarios.append({"excedente": valor, "resultado": simular_avalanche(payload, valor)})

    return templates.TemplateResponse(
        "dividas.html",
        {
            "request": request,
            "user": user,
            "linhas": linhas,
            "tipos": TIPOS_DIVIDA,
            "excedente": excedente,
            "simulacao": simulacao,
            "cenarios": cenarios,
            "total_ativo": sum(d.saldo_devedor for d in ativas),
            "juros_totais": sum(d.saldo_devedor * d.taxa_mensal for d in ativas),
            "grafico_projecao": charts.linha_projecao(simulacao["historico"]) if simulacao and simulacao["historico"] else "",
        },
    )


@router.post("")
async def criar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    form = await request.form()
    divida = Divida(
        nome=form.get("nome", "").strip() or "Dívida sem nome",
        credor=form.get("credor", "").strip(),
        saldo_devedor=float(form.get("saldo_devedor") or 0),
        taxa_mensal=float(form.get("taxa_mensal") or 0) / 100,
        parcela_minima=float(form.get("parcela_minima") or 0),
        dia_vencimento=int(form.get("dia_vencimento") or 1),
        tipo=form.get("tipo", "outro"),
        # O saldo informado é o de hoje: os juros passam a correr do mês que vem.
        juros_aplicados_ate=competencia(dt.date.today()),
    )
    db.add(divida)
    db.commit()
    return RedirectResponse(url="/dividas", status_code=303)


@router.post("/{divida_id}/editar")
async def editar(divida_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    divida = db.get(Divida, divida_id)
    if divida:
        form = await request.form()
        divida.nome = form.get("nome", divida.nome).strip()
        divida.credor = form.get("credor", divida.credor).strip()
        divida.saldo_devedor = float(form.get("saldo_devedor") or divida.saldo_devedor)
        divida.taxa_mensal = float(form.get("taxa_mensal") or divida.taxa_mensal * 100) / 100
        divida.parcela_minima = float(form.get("parcela_minima") or divida.parcela_minima)
        divida.dia_vencimento = int(form.get("dia_vencimento") or divida.dia_vencimento)
        divida.tipo = form.get("tipo", divida.tipo)
        divida.updated_at = dt.datetime.utcnow()
        db.commit()
    return RedirectResponse(url="/dividas", status_code=303)


@router.post("/{divida_id}/pagamento")
async def registrar_pagamento(divida_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    divida = db.get(Divida, divida_id)
    if divida:
        form = await request.form()
        valor = float(form.get("valor") or 0)
        if valor > 0:
            pagamento = PagamentoDivida(divida_id=divida.id, valor=valor, observacao=form.get("observacao", ""))
            db.add(pagamento)
            divida.saldo_devedor = max(divida.saldo_devedor - valor, 0.0)
            if divida.saldo_devedor <= 0.01:
                divida.ativa = False
            db.commit()
    return RedirectResponse(url="/dividas", status_code=303)


@router.post("/{divida_id}/reativar")
def reativar(divida_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    divida = db.get(Divida, divida_id)
    if divida:
        divida.ativa = True
        divida.juros_aplicados_ate = competencia(dt.date.today())
        db.commit()
    return RedirectResponse(url="/dividas", status_code=303)


@router.post("/{divida_id}/excluir")
def excluir(divida_id: int, db: Session = Depends(get_db), user: User = Depends(require_login)):
    divida = db.get(Divida, divida_id)
    if divida:
        db.delete(divida)
        db.commit()
    return RedirectResponse(url="/dividas", status_code=303)

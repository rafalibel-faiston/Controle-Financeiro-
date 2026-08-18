"""Página de simulações.

Todas as contas rodam no GET, com os parâmetros na URL — assim cada
simulação vira um link que dá pra salvar e voltar depois.
"""

import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import charts
from app.database import get_db
from app.deps import require_login
from app.models import Divida, ReservaConta, Transacao, User
from app.simuladores import (
    CDI_ANUAL_PADRAO,
    anual_para_mensal,
    aporte_para_meta,
    comprar_carro,
    divida_versus_investimento,
    projetar_aportes,
    tempo_para_meta,
)

router = APIRouter(prefix="/simuladores")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def pagina(
    request: Request,
    # rendimento
    r_aporte: float = 500.0,
    r_meses: int = 24,
    r_inicial: float = 0.0,
    r_taxa: float = CDI_ANUAL_PADRAO * 100,
    # meta
    m_alvo: float = 20000.0,
    m_meses: int = 24,
    m_inicial: float = 0.0,
    # tempo
    t_alvo: float = 10000.0,
    t_aporte: float = 800.0,
    t_inicial: float = 0.0,
    # dívida x investimento
    d_valor: float = 3000.0,
    d_taxa: float = 4.5,
    d_meses: int = 12,
    # carro
    c_valor: float = 50000.0,
    c_entrada: float = 0.0,
    c_parcelas: int = 48,
    c_taxa: float = 1.9,
    c_posse: float = 1000.0,
    db: Session = Depends(get_db),
    user: User = Depends(require_login),
):
    taxa_anual = max(r_taxa, 0.0) / 100

    rendimento = projetar_aportes(
        aporte_mensal=max(r_aporte, 0.0),
        meses=max(int(r_meses), 1),
        taxa_anual=taxa_anual,
        valor_inicial=max(r_inicial, 0.0),
    )

    meta = aporte_para_meta(
        valor_alvo=max(m_alvo, 0.0),
        meses=max(int(m_meses), 1),
        taxa_anual=taxa_anual,
        valor_inicial=max(m_inicial, 0.0),
    )

    tempo = tempo_para_meta(
        valor_alvo=max(t_alvo, 0.0),
        aporte_mensal=max(t_aporte, 0.0),
        taxa_anual=taxa_anual,
        valor_inicial=max(t_inicial, 0.0),
    )

    comparacao_divida = divida_versus_investimento(
        valor=max(d_valor, 0.0),
        taxa_divida_mensal=max(d_taxa, 0.0) / 100,
        meses=max(int(d_meses), 1),
        taxa_investimento_anual=taxa_anual,
    )

    carro = comprar_carro(
        valor_carro=max(c_valor, 0.0),
        entrada=max(c_entrada, 0.0),
        parcelas=max(int(c_parcelas), 1),
        taxa_financiamento_mensal=max(c_taxa, 0.0) / 100,
        taxa_investimento_anual=taxa_anual,
        custo_posse_mensal=max(c_posse, 0.0),
    )

    # Pré-preenche o simulador de dívida com a dívida mais cara que existe.
    divida_mais_cara = (
        db.query(Divida)
        .filter(Divida.ativa.is_(True))
        .order_by(Divida.taxa_mensal.desc())
        .first()
    )

    return templates.TemplateResponse(
        "simuladores.html",
        {
            "request": request,
            "user": user,
            "taxa_anual_pct": r_taxa,
            "taxa_mensal_pct": anual_para_mensal(taxa_anual) * 100,
            "rendimento": rendimento,
            "meta": meta,
            "tempo": tempo,
            "comparacao_divida": comparacao_divida,
            "carro": carro,
            "divida_mais_cara": divida_mais_cara,
            "gr_rendimento": charts.area_projecao_aportes(rendimento["evolucao"]),
            # ecoa os parâmetros pra manter os campos preenchidos
            "p": {
                "r_aporte": r_aporte, "r_meses": r_meses, "r_inicial": r_inicial, "r_taxa": r_taxa,
                "m_alvo": m_alvo, "m_meses": m_meses, "m_inicial": m_inicial,
                "t_alvo": t_alvo, "t_aporte": t_aporte, "t_inicial": t_inicial,
                "d_valor": d_valor, "d_taxa": d_taxa, "d_meses": d_meses,
                "c_valor": c_valor, "c_entrada": c_entrada, "c_parcelas": c_parcelas,
                "c_taxa": c_taxa, "c_posse": c_posse,
            },
        },
    )

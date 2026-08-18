import calendar
import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import require_login
from app.engine import (
    NOMES_FASE,
    calcular_kpis,
    detectar_fase,
    simular_avalanche,
    sugerir_alocacao,
    tem_amortizacao_negativa,
)
from app.models import Divida, Meta, OutroAtivo, ReservaConta, Transacao, User

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _mes_atual_range(hoje: dt.date) -> tuple[dt.date, dt.date]:
    inicio = hoje.replace(day=1)
    ultimo_dia = calendar.monthrange(hoje.year, hoje.month)[1]
    fim = hoje.replace(day=ultimo_dia)
    return inicio, fim


def _custo_fixo_mensal(db: Session, inicio: dt.date, fim: dt.date) -> float:
    fixos = (
        db.query(Transacao)
        .filter(Transacao.tipo == "despesa", Transacao.is_fixo.is_(True), Transacao.data >= inicio, Transacao.data <= fim)
        .all()
    )
    total = sum(t.valor for t in fixos)
    if total > 0:
        return total
    # fallback: média dos últimos 3 meses de despesas fixas
    tres_meses_atras = inicio - dt.timedelta(days=90)
    fixos_recentes = (
        db.query(Transacao)
        .filter(Transacao.tipo == "despesa", Transacao.is_fixo.is_(True), Transacao.data >= tres_meses_atras, Transacao.data < inicio)
        .all()
    )
    if not fixos_recentes:
        return 0.0
    return sum(t.valor for t in fixos_recentes) / 3


@router.get("/")
def dashboard(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    settings = get_settings()
    hoje = dt.date.today()
    inicio, fim = _mes_atual_range(hoje)

    dividas = db.query(Divida).filter(Divida.ativa.is_(True)).order_by(Divida.taxa_mensal.desc()).all()
    reservas = db.query(ReservaConta).all()
    outros_ativos = sum(a.valor for a in db.query(OutroAtivo).all())
    reserva_total = sum(r.saldo for r in reservas)

    transacoes_mes = db.query(Transacao).filter(Transacao.data >= inicio, Transacao.data <= fim).all()
    receitas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "receita")
    despesas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "despesa")
    custo_fixo_mensal = _custo_fixo_mensal(db, inicio, fim)

    kpis = calcular_kpis(
        reserva_total=reserva_total,
        dividas=dividas,
        receitas_mes=receitas_mes,
        despesas_mes=despesas_mes,
        custo_fixo_mensal=custo_fixo_mensal,
        outros_ativos=outros_ativos,
    )

    fase = detectar_fase(
        reserva_total=reserva_total,
        custo_fixo_mensal=custo_fixo_mensal,
        tem_divida_ativa=len(dividas) > 0,
        meses_alvo_emergencia=settings.meses_alvo_emergencia,
    )

    excedente = max(receitas_mes - despesas_mes, 0.0)
    alocacao = sugerir_alocacao(fase, excedente)

    dividas_alerta = [
        {"divida": d, "amortizacao_negativa": tem_amortizacao_negativa(d.saldo_devedor, d.taxa_mensal, d.parcela_minima)}
        for d in dividas
    ]

    simulacao = None
    if dividas and alocacao["divida"] > 0:
        payload = [
            {
                "id": d.id,
                "nome": d.nome,
                "saldo": d.saldo_devedor,
                "taxa_mensal": d.taxa_mensal,
                "parcela_minima": d.parcela_minima,
            }
            for d in dividas
        ]
        simulacao = simular_avalanche(payload, alocacao["divida"])

    metas = db.query(Meta).filter(Meta.concluida.is_(False)).all()

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "kpis": kpis,
            "fase": fase,
            "nome_fase": NOMES_FASE[fase],
            "alocacao": alocacao,
            "excedente": excedente,
            "dividas_alerta": dividas_alerta,
            "reservas": reservas,
            "metas": metas,
            "simulacao": simulacao,
            "meses_alvo_emergencia": settings.meses_alvo_emergencia,
            "meta_emergencia_valor": custo_fixo_mensal * settings.meses_alvo_emergencia,
        },
    )

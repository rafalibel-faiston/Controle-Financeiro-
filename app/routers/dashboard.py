import datetime as dt

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import charts
from app.automation import range_do_mes, rodar_automacoes
from app.config import get_settings
from app.database import get_db
from app.deps import require_login
from app.engine import (
    NOMES_FASE,
    calcular_kpis,
    detectar_fase,
    gerar_insights,
    planejar_alocacao,
    simular_avalanche,
    tem_amortizacao_negativa,
)
from app.models import (
    Divida,
    Meta,
    MovimentoReserva,
    OutroAtivo,
    PagamentoDivida,
    ReservaConta,
    Snapshot,
    Transacao,
    User,
)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _custo_fixo_mensal(db: Session, inicio: dt.date, fim: dt.date) -> float:
    """Custo fixo do mês; se o mês ainda está vazio, usa a média dos 3 anteriores."""
    fixos = (
        db.query(Transacao)
        .filter(
            Transacao.tipo == "despesa",
            Transacao.is_fixo.is_(True),
            Transacao.data >= inicio,
            Transacao.data <= fim,
        )
        .all()
    )
    total = sum(t.valor for t in fixos)
    if total > 0:
        return total

    tres_meses_atras = inicio - relativedelta(months=3)
    anteriores = (
        db.query(Transacao)
        .filter(
            Transacao.tipo == "despesa",
            Transacao.is_fixo.is_(True),
            Transacao.data >= tres_meses_atras,
            Transacao.data < inicio,
        )
        .all()
    )
    return sum(t.valor for t in anteriores) / 3 if anteriores else 0.0


def _fatura_cartoes_mes(db: Session, inicio: dt.date, fim: dt.date) -> float:
    lancamentos = (
        db.query(Transacao)
        .filter(Transacao.cartao_id.isnot(None), Transacao.data >= inicio, Transacao.data <= fim)
        .all()
    )
    return sum(t.valor for t in lancamentos)


@router.get("/")
def painel(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    settings = get_settings()
    hoje = dt.date.today()

    # Juros, recorrências e snapshot do mês acontecem sozinhos, aqui.
    automacoes = rodar_automacoes(db, hoje)

    inicio, fim = range_do_mes(hoje)
    dividas = db.query(Divida).filter(Divida.ativa.is_(True)).order_by(Divida.taxa_mensal.desc()).all()
    reservas = db.query(ReservaConta).all()
    outros_ativos = sum(a.valor for a in db.query(OutroAtivo).all())
    reserva_total = sum(r.saldo for r in reservas)

    transacoes_mes = db.query(Transacao).filter(Transacao.data >= inicio, Transacao.data <= fim).all()
    receitas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "receita")
    despesas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "despesa")
    custo_fixo_mensal = _custo_fixo_mensal(db, inicio, fim)
    fatura_cartoes = _fatura_cartoes_mes(db, inicio, fim)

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
    plano = planejar_alocacao(
        fase, excedente, dividas, reservas,
        custo_fixo_mensal=custo_fixo_mensal,
        meses_alvo_emergencia=settings.meses_alvo_emergencia,
    )

    insights = gerar_insights(
        kpis=kpis,
        fase=fase,
        dividas=dividas,
        reservas=reservas,
        excedente=excedente,
        meses_alvo_emergencia=settings.meses_alvo_emergencia,
        fatura_cartoes=fatura_cartoes,
    )

    historico = (
        db.query(Snapshot).order_by(Snapshot.competencia.asc()).all()
    )
    ultimos_12 = historico[-12:]
    anterior = historico[-2] if len(historico) >= 2 else None
    delta_patrimonio = (
        kpis.patrimonio_liquido - anterior.patrimonio_liquido if anterior else None
    )

    simulacao = None
    if dividas and plano["valor_divida"] > 0:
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
        simulacao = simular_avalanche(payload, plano["valor_divida"])

    por_categoria: dict[str, float] = {}
    for t in transacoes_mes:
        if t.tipo == "despesa":
            por_categoria[t.categoria] = por_categoria.get(t.categoria, 0.0) + t.valor

    linhas_divida = [
        {
            "divida": d,
            "alerta": tem_amortizacao_negativa(d.saldo_devedor, d.taxa_mensal, d.parcela_minima),
            "juros": d.saldo_devedor * d.taxa_mensal,
        }
        for d in dividas
    ]

    metas = db.query(Meta).filter(Meta.concluida.is_(False)).order_by(Meta.data_alvo.asc()).all()

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "kpis": kpis,
            "fase": fase,
            "nome_fase": NOMES_FASE[fase],
            "plano": plano,
            "excedente": excedente,
            "insights": insights,
            "linhas_divida": linhas_divida,
            "reservas": reservas,
            "metas": metas,
            "simulacao": simulacao,
            "automacoes": automacoes,
            "delta_patrimonio": delta_patrimonio,
            "meses_alvo_emergencia": settings.meses_alvo_emergencia,
            "meta_emergencia": custo_fixo_mensal * settings.meses_alvo_emergencia,
            "fatura_cartoes": fatura_cartoes,
            # gráficos já renderizados
            "gr_patrimonio": charts.area_patrimonio(ultimos_12),
            "gr_fluxo": charts.barras_receita_despesa(ultimos_12[-6:]),
            "gr_categorias": charts.barras_categorias(list(por_categoria.items())),
            "gr_projecao": charts.linha_projecao(simulacao["historico"]) if simulacao else "",
            "spark_patrimonio": charts.sparkline([s.patrimonio_liquido for s in ultimos_12]),
            # Dívida caindo é o resultado bom — a cor segue o significado, não a direção.
            "spark_divida": charts.sparkline([s.custo_divida for s in ultimos_12], subir_e_bom=False),
            "spark_reserva": charts.sparkline([s.total_reservas for s in ultimos_12]),
        },
    )


@router.post("/plano/aplicar")
def aplicar_plano(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    """Executa a alocação sugerida da fase: paga a dívida cara e aporta na reserva certa.

    É o botão que troca "olhar o número e decidir" por "conferir e confirmar".
    """
    settings = get_settings()
    hoje = dt.date.today()
    inicio, fim = range_do_mes(hoje)

    dividas = db.query(Divida).filter(Divida.ativa.is_(True)).all()
    reservas = db.query(ReservaConta).all()
    transacoes_mes = db.query(Transacao).filter(Transacao.data >= inicio, Transacao.data <= fim).all()
    receitas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "receita")
    despesas_mes = sum(t.valor for t in transacoes_mes if t.tipo == "despesa")
    custo_fixo_mensal = _custo_fixo_mensal(db, inicio, fim)
    reserva_total = sum(r.saldo for r in reservas)

    fase = detectar_fase(
        reserva_total=reserva_total,
        custo_fixo_mensal=custo_fixo_mensal,
        tem_divida_ativa=len(dividas) > 0,
        meses_alvo_emergencia=settings.meses_alvo_emergencia,
    )
    excedente = max(receitas_mes - despesas_mes, 0.0)
    plano = planejar_alocacao(
        fase, excedente, dividas, reservas,
        custo_fixo_mensal=custo_fixo_mensal,
        meses_alvo_emergencia=settings.meses_alvo_emergencia,
    )

    if plano["divida_alvo"] is not None and plano["valor_divida"] > 0:
        divida = plano["divida_alvo"]
        valor = plano["valor_divida"]
        db.add(PagamentoDivida(
            divida_id=divida.id,
            valor=valor,
            data=hoje,
            observacao=f"Alocação automática da Fase {fase}",
        ))
        divida.saldo_devedor = max(divida.saldo_devedor - valor, 0.0)
        if divida.saldo_devedor <= 0.01:
            divida.ativa = False

    if plano["reserva_alvo"] is not None and plano["valor_reserva"] > 0:
        reserva = plano["reserva_alvo"]
        valor = plano["valor_reserva"]
        db.add(MovimentoReserva(
            reserva_id=reserva.id,
            tipo="aporte",
            valor=valor,
            data=hoje,
            observacao=f"Alocação automática da Fase {fase}",
        ))
        reserva.saldo += valor

    db.commit()
    return RedirectResponse(url="/", status_code=303)

import datetime as dt

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import charts
from app.automation import range_do_mes, rodar_automacoes
from app.database import get_db
from app.deps import require_login
from app.models import Meta, MovimentoReserva, ReservaConta, Transacao, User
from app.planos import (
    ESTRATEGIAS,
    comparar_estrategias,
    gerar_cronograma,
    meses_entre,
    sugestoes_de_poupanca,
)
from app.simuladores import CDI_ANUAL_PADRAO, aporte_para_meta, tempo_para_meta

router = APIRouter(prefix="/metas")
templates = Jinja2Templates(directory="app/templates")

TIPOS_META = ["antifogo", "reserva_emergencia", "carro", "viagem", "estudo", "outro"]


def analisar_meta(meta: Meta, aporte_medio: float, hoje: dt.date) -> dict:
    """Responde a pergunta central: quanto preciso guardar por mês nesta meta?

    Se há prazo, calcula o aporte necessário e compara com o ritmo real.
    Se não há prazo, usa o ritmo real pra estimar quando ela chega.
    """
    saldo = meta.reserva_vinculada.saldo if meta.reserva_vinculada else 0.0
    falta = max(meta.valor_alvo - saldo, 0.0)
    pct = min(saldo / meta.valor_alvo * 100, 100.0) if meta.valor_alvo > 0 else 0.0

    analise = {
        "saldo": round(saldo, 2),
        "falta": round(falta, 2),
        "pct": round(pct, 1),
        "tem_prazo": meta.data_alvo is not None,
        "atingida": falta <= 0.01,
        "aporte_medio": round(aporte_medio, 2),
    }

    if falta <= 0.01:
        analise.update({"status": "atingida", "aporte_necessario": 0.0, "meses_restantes": 0})
        return analise

    if meta.data_alvo:
        meses = meses_entre(hoje, meta.data_alvo)
        vencida = meta.data_alvo < hoje
        # Guardar sem render e guardar rendendo dão números diferentes; mostramos os dois.
        com_juros = aporte_para_meta(meta.valor_alvo, meses, CDI_ANUAL_PADRAO, saldo)

        analise.update({
            "meses_restantes": meses,
            "vencida": vencida,
            "aporte_necessario": round(falta / meses, 2),
            "aporte_com_rendimento": com_juros["aporte_mensal"],
            "economia_do_rendimento": com_juros["economia_do_rendimento"],
        })

        if vencida:
            analise["status"] = "vencida"
        elif aporte_medio <= 0:
            analise["status"] = "sem_ritmo"
        elif aporte_medio >= analise["aporte_necessario"] * 0.98:
            analise["status"] = "no_prazo"
        else:
            analise["status"] = "atrasada"
            analise["deficit_mensal"] = round(analise["aporte_necessario"] - aporte_medio, 2)
    else:
        # Sem prazo: o ritmo atual define a data de chegada.
        analise["meses_restantes"] = None
        analise["aporte_necessario"] = 0.0
        if aporte_medio > 0:
            projecao = tempo_para_meta(meta.valor_alvo, aporte_medio, CDI_ANUAL_PADRAO, saldo)
            analise["status"] = "sem_prazo"
            analise["meses_projetados"] = projecao["meses"]
            analise["data_projetada"] = (
                hoje + dt.timedelta(days=30 * projecao["meses"]) if projecao["meses"] else None
            )
        else:
            analise["status"] = "sem_ritmo"

    return analise


def _aporte_medio_da_reserva(db: Session, reserva_id: int | None, meses: int = 3) -> float:
    """Média de aportes dos últimos meses — é o 'ritmo real' contra o necessário."""
    if not reserva_id:
        return 0.0
    corte = dt.date.today() - dt.timedelta(days=30 * meses)
    movimentos = (
        db.query(MovimentoReserva)
        .filter(
            MovimentoReserva.reserva_id == reserva_id,
            MovimentoReserva.tipo == "aporte",
            MovimentoReserva.data >= corte,
        )
        .all()
    )
    if not movimentos:
        return 0.0
    return sum(m.valor for m in movimentos) / meses


@router.get("")
def listar(request: Request, db: Session = Depends(get_db), user: User = Depends(require_login)):
    rodar_automacoes(db)
    hoje = dt.date.today()

    metas = db.query(Meta).order_by(Meta.concluida.asc(), Meta.data_alvo.asc().nulls_last()).all()
    reservas = db.query(ReservaConta).all()

    linhas = []
    for m in metas:
        aporte_medio = _aporte_medio_da_reserva(db, m.reserva_vinculada_id)
        analise = analisar_meta(m, aporte_medio, hoje)
        cronograma = None
        if analise["falta"] > 0 and analise.get("meses_restantes"):
            cronograma = gerar_cronograma(
                m.estrategia_aporte or "constante",
                analise["falta"],
                analise["meses_restantes"],
                hoje,
                m.intensidade if m.intensidade is not None else 0.5,
            )
        linhas.append({"meta": m, "analise": analise, "cronograma": cronograma})

    # Total mensal comprometido com todas as metas em aberto.
    total_mensal = sum(
        l["analise"].get("aporte_necessario", 0.0)
        for l in linhas
        if not l["meta"].concluida
    )

    inicio, fim = range_do_mes(hoje)
    transacoes = db.query(Transacao).filter(Transacao.data >= inicio, Transacao.data <= fim).all()
    receitas = sum(t.valor for t in transacoes if t.tipo == "receita")
    fixas = sum(t.valor for t in transacoes if t.tipo == "despesa" and t.is_fixo)
    variaveis = sum(t.valor for t in transacoes if t.tipo == "despesa" and not t.is_fixo)
    por_categoria: dict[str, float] = {}
    for t in transacoes:
        if t.tipo == "despesa":
            por_categoria[t.categoria] = por_categoria.get(t.categoria, 0.0) + t.valor

    from app.models import Divida
    tem_divida_cara = (
        db.query(Divida).filter(Divida.ativa.is_(True), Divida.taxa_mensal >= 0.02).count() > 0
    )

    sugestoes = sugestoes_de_poupanca(
        receitas_mes=receitas,
        despesas_fixas=fixas,
        despesas_variaveis=variaveis,
        gastos_por_categoria=por_categoria,
        excedente=max(receitas - fixas - variaveis, 0.0),
        tem_divida_cara=tem_divida_cara,
        aporte_necessario=total_mensal,
    )

    return templates.TemplateResponse(
        "metas.html",
        {
            "request": request,
            "user": user,
            "linhas": linhas,
            "reservas": reservas,
            "tipos": TIPOS_META,
            "estrategias": ESTRATEGIAS,
            "total_mensal": round(total_mensal, 2),
            "receitas": receitas,
            "peso_na_renda": (total_mensal / receitas * 100) if receitas > 0 else 0.0,
            "sugestoes": sugestoes,
            "hoje": hoje.isoformat(),
        },
    )


@router.get("/{meta_id}")
def detalhe(meta_id: int, request: Request, estrategia: str | None = None,
            intensidade: float | None = None,
            db: Session = Depends(get_db), user: User = Depends(require_login)):
    """Página da meta: cronograma da estratégia escolhida e comparação com as outras."""
    meta = db.get(Meta, meta_id)
    if meta is None:
        return RedirectResponse(url="/metas", status_code=303)

    hoje = dt.date.today()
    aporte_medio = _aporte_medio_da_reserva(db, meta.reserva_vinculada_id)
    analise = analisar_meta(meta, aporte_medio, hoje)

    escolhida = estrategia or meta.estrategia_aporte or "constante"
    forca = intensidade if intensidade is not None else (meta.intensidade or 0.5)
    meses = analise.get("meses_restantes") or 12

    inicio, fim = range_do_mes(hoje)
    receitas = sum(
        t.valor for t in db.query(Transacao)
        .filter(Transacao.data >= inicio, Transacao.data <= fim, Transacao.tipo == "receita").all()
    )

    cronograma = gerar_cronograma(escolhida, analise["falta"], meses, hoje, forca, receitas)
    comparacao = comparar_estrategias(analise["falta"], meses, hoje, forca, receitas)

    return templates.TemplateResponse(
        "meta_detalhe.html",
        {
            "request": request,
            "user": user,
            "meta": meta,
            "analise": analise,
            "cronograma": cronograma,
            "comparacao": comparacao,
            "estrategias": ESTRATEGIAS,
            "escolhida": escolhida,
            "intensidade": forca,
            "meses": meses,
            "receitas": receitas,
            "grafico_cronograma": charts.barras_cronograma(cronograma["parcelas"]),
        },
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
        estrategia_aporte=form.get("estrategia_aporte", "constante"),
    )
    db.add(meta)
    db.commit()
    return RedirectResponse(url=f"/metas/{meta.id}", status_code=303)


@router.post("/{meta_id}/estrategia")
async def salvar_estrategia(meta_id: int, request: Request,
                            db: Session = Depends(get_db), user: User = Depends(require_login)):
    meta = db.get(Meta, meta_id)
    if meta:
        form = await request.form()
        meta.estrategia_aporte = form.get("estrategia_aporte", "constante")
        meta.intensidade = float(form.get("intensidade") or 0.5)
        db.commit()
    return RedirectResponse(url=f"/metas/{meta_id}", status_code=303)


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

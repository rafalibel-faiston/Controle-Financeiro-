"""Motor de cálculo do método "dívida + reserva em paralelo".

Toda a matemática do sistema mora aqui, separada de rotas e templates,
pra poder ser testada e lida isoladamente.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

META_ANTIFOGO = 1000.0
ALOCACAO_POR_FASE = {
    1: {"pct_divida": 0.20, "pct_reserva": 0.80},
    2: {"pct_divida": 0.80, "pct_reserva": 0.20},
    3: {"pct_divida": 0.0, "pct_reserva": 1.0},
    4: {"pct_divida": 0.0, "pct_reserva": 1.0},
}
NOMES_FASE = {
    1: "Fase 1 — Antifogo (R$ 1.000)",
    2: "Fase 2 — Matando dívida cara",
    3: "Fase 3 — Reserva de emergência (3–6 meses)",
    4: "Fase 4 — Reserva ok, meta é o carro",
}


def juros_do_mes(saldo: float, taxa_mensal: float) -> float:
    return saldo * taxa_mensal


def tem_amortizacao_negativa(saldo: float, taxa_mensal: float, parcela_minima: float) -> bool:
    return juros_do_mes(saldo, taxa_mensal) > parcela_minima


def detectar_fase(
    reserva_total: float,
    custo_fixo_mensal: float,
    tem_divida_ativa: bool,
    meses_alvo_emergencia: int = 4,
) -> int:
    if reserva_total < META_ANTIFOGO:
        return 1
    if tem_divida_ativa:
        return 2
    meta_emergencia = custo_fixo_mensal * meses_alvo_emergencia
    if custo_fixo_mensal > 0 and reserva_total < meta_emergencia:
        return 3
    return 4


def sugerir_alocacao(fase: int, excedente: float) -> dict:
    pct = ALOCACAO_POR_FASE[fase]
    return {
        "divida": round(excedente * pct["pct_divida"], 2),
        "reserva": round(excedente * pct["pct_reserva"], 2),
        "pct_divida": pct["pct_divida"],
        "pct_reserva": pct["pct_reserva"],
    }


@dataclass
class KPIs:
    patrimonio_liquido: float
    taxa_poupanca: float
    custo_divida_mensal: float
    meses_pista: float
    reserva_total: float
    saldo_dividas_total: float
    receitas_mes: float
    despesas_mes: float
    custo_fixo_mensal: float


def calcular_kpis(
    reserva_total: float,
    dividas: list,
    receitas_mes: float,
    despesas_mes: float,
    custo_fixo_mensal: float,
    outros_ativos: float = 0.0,
) -> KPIs:
    saldo_dividas_total = sum(d.saldo_devedor for d in dividas if d.ativa)
    patrimonio_liquido = reserva_total + outros_ativos - saldo_dividas_total
    taxa_poupanca = (receitas_mes - despesas_mes) / receitas_mes if receitas_mes > 0 else 0.0
    custo_divida_mensal = sum(
        juros_do_mes(d.saldo_devedor, d.taxa_mensal) for d in dividas if d.ativa
    )
    meses_pista = reserva_total / custo_fixo_mensal if custo_fixo_mensal > 0 else 0.0
    return KPIs(
        patrimonio_liquido=round(patrimonio_liquido, 2),
        taxa_poupanca=round(taxa_poupanca, 4),
        custo_divida_mensal=round(custo_divida_mensal, 2),
        meses_pista=round(meses_pista, 2),
        reserva_total=round(reserva_total, 2),
        saldo_dividas_total=round(saldo_dividas_total, 2),
        receitas_mes=round(receitas_mes, 2),
        despesas_mes=round(despesas_mes, 2),
        custo_fixo_mensal=round(custo_fixo_mensal, 2),
    )


def simular_avalanche(
    dividas: list[dict],
    excedente_mensal: float,
    max_meses: int = 480,
) -> dict:
    """Simula quitação pelo método avalanche (maior taxa primeiro).

    `dividas` é uma lista de dicts: {id, nome, saldo, taxa_mensal, parcela_minima}.
    Retorna meses até zerar, juros totais pagos e histórico mês a mês.
    """
    estado = copy.deepcopy(dividas)
    for d in estado:
        d["saldo"] = float(d["saldo"])

    if not estado or all(d["saldo"] <= 0.01 for d in estado):
        return {"meses": 0, "juros_total": 0.0, "historico": [], "impossivel": False}

    historico = []
    total_juros = 0.0
    mes = 0
    saldo_anterior = sum(d["saldo"] for d in estado)

    while any(d["saldo"] > 0.01 for d in estado) and mes < max_meses:
        mes += 1
        ativos = [d for d in estado if d["saldo"] > 0.01]
        ativos.sort(key=lambda d: -d["taxa_mensal"])

        juros_mes = 0.0
        for d in ativos:
            j = d["saldo"] * d["taxa_mensal"]
            d["saldo"] += j
            juros_mes += j
        total_juros += juros_mes

        for d in ativos:
            d["saldo"] -= min(d["parcela_minima"], d["saldo"])

        # Todo o excedente vai pra dívida de maior taxa que ainda tem saldo;
        # quando ela zera, o que sobrar escorre pra próxima da fila.
        orcamento_livre = excedente_mensal
        for d in ativos:
            if orcamento_livre <= 0:
                break
            if d["saldo"] <= 0.01:
                continue
            pago = min(orcamento_livre, d["saldo"])
            d["saldo"] -= pago
            orcamento_livre -= pago

        saldo_total = sum(max(d["saldo"], 0.0) for d in estado)
        historico.append({"mes": mes, "saldo_total": round(saldo_total, 2), "juros_mes": round(juros_mes, 2)})

        # O saldo parou de cair: o pagamento não cobre nem os juros. Não adianta
        # rodar mais 400 meses — é caso de renegociação, não de paciência.
        if saldo_total >= saldo_anterior - 0.01:
            return {"meses": None, "juros_total": None, "historico": historico, "impossivel": True}
        saldo_anterior = saldo_total

    convergiu = all(d["saldo"] <= 0.01 for d in estado)
    return {
        "meses": mes if convergiu else None,
        "juros_total": round(total_juros, 2) if convergiu else None,
        "historico": historico,
        "impossivel": not convergiu,
    }


def gerar_insights(
    kpis: KPIs,
    fase: int,
    dividas: list,
    reservas: list,
    excedente: float,
    meses_alvo_emergencia: int,
    fatura_cartoes: float = 0.0,
) -> list[dict]:
    """Lê o estado atual e devolve o que merece atenção, em ordem de urgência.

    Cada insight é {nivel, titulo, texto, acao?, acao_label?}. O objetivo é o
    sistema te dizer o que fazer, em vez de você ter que garimpar as tabelas.
    """
    insights: list[dict] = []

    for d in dividas:
        if not d.ativa or d.saldo_devedor <= 0:
            continue
        juros = juros_do_mes(d.saldo_devedor, d.taxa_mensal)
        if juros > d.parcela_minima:
            crescimento = juros - d.parcela_minima
            insights.append({
                "nivel": "critico",
                "titulo": f"{d.nome} está crescendo mesmo você pagando",
                "texto": (
                    f"Os juros são {_moeda(juros)}/mês e a parcela mínima é "
                    f"{_moeda(d.parcela_minima)}. A dívida sobe {_moeda(crescimento)} por mês "
                    "pagando em dia. Isso não se paga, se renegocia: portabilidade, "
                    "parcelamento da fatura ou consignado."
                ),
                "acao": "/dividas",
                "acao_label": "Ver dívidas",
            })

    if kpis.custo_divida_mensal > 0 and kpis.receitas_mes > 0:
        peso = kpis.custo_divida_mensal / kpis.receitas_mes
        if peso >= 0.10:
            insights.append({
                "nivel": "serio",
                "titulo": f"{peso * 100:.0f}% da sua renda vira juros",
                "texto": (
                    f"Você paga {_moeda(kpis.custo_divida_mensal)} de juros por mês — dinheiro "
                    "que sai sem abater saldo nenhum. Derrubar a taxa vale mais que "
                    "qualquer escolha de investimento agora."
                ),
                "acao": "/dividas",
                "acao_label": "Simular quitação",
            })

    if kpis.receitas_mes > 0 and kpis.taxa_poupanca < 0:
        insights.append({
            "nivel": "critico",
            "titulo": "Você gastou mais do que ganhou este mês",
            "texto": (
                f"Saíram {_moeda(kpis.despesas_mes)} contra {_moeda(kpis.receitas_mes)} de entrada. "
                "Enquanto isso for verdade, nenhuma das fases avança."
            ),
            "acao": "/transacoes",
            "acao_label": "Ver lançamentos",
        })
    elif kpis.receitas_mes > 0 and kpis.taxa_poupanca < 0.20 and fase in (1, 2):
        insights.append({
            "nivel": "aviso",
            "titulo": f"Taxa de poupança em {kpis.taxa_poupanca * 100:.0f}%, meta é 20%",
            "texto": (
                f"Sobram {_moeda(excedente)} por mês. Cada R$ 300 a mais no excedente corta "
                "entre R$ 1.000 e R$ 2.000 de juros no total."
            ),
        })

    antifogo = next((r for r in reservas if r.tipo == "antifogo"), None)
    if antifogo is not None and antifogo.saldo < META_ANTIFOGO:
        falta = META_ANTIFOGO - antifogo.saldo
        insights.append({
            "nivel": "aviso",
            "titulo": f"Faltam {_moeda(falta)} pro antifogo",
            "texto": (
                "Sem esse colchão, o primeiro imprevisto volta pro cartão e desfaz "
                "meses de esforço. É a Fase 1 justamente por isso."
            ),
            "acao": "/reservas",
            "acao_label": "Aportar",
        })

    if fase >= 3 and kpis.custo_fixo_mensal > 0:
        meta = kpis.custo_fixo_mensal * meses_alvo_emergencia
        if kpis.reserva_total < meta:
            insights.append({
                "nivel": "info",
                "titulo": f"Reserva em {kpis.meses_pista:.1f} de {meses_alvo_emergencia} meses de pista",
                "texto": (
                    f"Faltam {_moeda(meta - kpis.reserva_total)} pra reserva de emergência "
                    "completa. É ela que te deixa recusar proposta ruim."
                ),
                "acao": "/reservas",
                "acao_label": "Aportar",
            })

    if fatura_cartoes > 0 and kpis.receitas_mes > 0:
        peso_fatura = fatura_cartoes / kpis.receitas_mes
        if peso_fatura >= 0.35:
            insights.append({
                "nivel": "serio",
                "titulo": f"Fatura do cartão come {peso_fatura * 100:.0f}% da renda",
                "texto": (
                    f"{_moeda(fatura_cartoes)} comprometidos no cartão este mês. Acima de 35% "
                    "da renda, um mês ruim vira rotativo — e rotativo é 15% a.m."
                ),
                "acao": "/cartoes",
                "acao_label": "Ver cartões",
            })

    if not insights:
        insights.append({
            "nivel": "ok",
            "titulo": "Nada pegando fogo",
            "texto": (
                "Nenhuma dívida crescendo, contas no azul e reservas no rumo. "
                "Segue o plano da fase atual."
            ),
        })

    ordem = {"critico": 0, "serio": 1, "aviso": 2, "info": 3, "ok": 4}
    insights.sort(key=lambda i: ordem.get(i["nivel"], 9))
    return insights


def _moeda(valor: float) -> str:
    inteiro, decimal = f"{abs(valor):,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{decimal}"


def planejar_alocacao(
    fase: int,
    excedente: float,
    dividas: list,
    reservas: list,
    custo_fixo_mensal: float = 0.0,
    meses_alvo_emergencia: int = 4,
) -> dict:
    """Traduz o split da fase em movimentos concretos, prontos pra executar.

    Devolve qual dívida receberia o pagamento e qual reserva receberia o
    aporte, pra tela poder oferecer "aplicar" num clique só.

    O que sobra depois de encher o alvo da fase transborda em vez de ficar
    parado: se o antifogo já bateu os R$ 1.000, o resto vai pra dívida cara —
    despejar R$ 2.000 num colchão de R$ 1.000 seria seguir a regra e errar a
    intenção dela.
    """
    split = sugerir_alocacao(fase, excedente)

    ativas = sorted(
        [d for d in dividas if d.ativa and d.saldo_devedor > 0],
        key=lambda d: -d.taxa_mensal,
    )
    alvo_divida = ativas[0] if ativas else None

    # A reserva que recebe o aporte é definida pela fase, não pelo humor do mês.
    por_tipo = {r.tipo: r for r in reservas}
    prioridade = {1: "antifogo", 2: "antifogo", 3: "emergencia", 4: "carro"}[fase]
    alvo_reserva = por_tipo.get(prioridade) or (reservas[0] if reservas else None)

    if fase == 2 and alvo_reserva is not None and alvo_reserva.saldo >= META_ANTIFOGO:
        alvo_reserva = por_tipo.get("emergencia", alvo_reserva)

    # Quanto ainda falta pro alvo da reserva desta fase.
    def _falta_para_alvo(reserva) -> float | None:
        if reserva is None:
            return 0.0
        if reserva.tipo == "antifogo":
            return max(META_ANTIFOGO - reserva.saldo, 0.0)
        if reserva.tipo == "emergencia" and custo_fixo_mensal > 0:
            return max(custo_fixo_mensal * meses_alvo_emergencia - reserva.saldo, 0.0)
        if reserva.meta_valor > 0:
            return max(reserva.meta_valor - reserva.saldo, 0.0)
        return None  # sem alvo definido: aceita o aporte inteiro

    falta = _falta_para_alvo(alvo_reserva)
    valor_reserva = split["reserva"] if falta is None else min(split["reserva"], falta)
    sobra = split["reserva"] - valor_reserva

    # A sobra vai pra dívida cara; sem dívida, procura a próxima reserva da fila.
    valor_divida = split["divida"] + sobra
    if alvo_divida is not None:
        valor_divida = min(valor_divida, alvo_divida.saldo_devedor)
    else:
        valor_divida = 0.0
        for tipo_seguinte in ("emergencia", "carro", "outro"):
            candidata = por_tipo.get(tipo_seguinte)
            if candidata is not None and candidata is not alvo_reserva:
                if valor_reserva <= 0:
                    alvo_reserva = candidata
                    valor_reserva = split["reserva"]
                else:
                    valor_reserva += sobra
                break
        else:
            valor_reserva += sobra

    return {
        **split,
        "divida_alvo": alvo_divida,
        "valor_divida": round(valor_divida, 2),
        "reserva_alvo": alvo_reserva,
        "valor_reserva": round(valor_reserva, 2),
        "transbordou": round(sobra, 2) > 0,
        "executavel": excedente > 0 and (valor_divida > 0 or valor_reserva > 0),
    }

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

    # checagem de amortização negativa com o orçamento disponível: se mesmo somando
    # excedente ao maior credor os juros ainda superarem o pagamento, a simulação
    # nunca converge — sinalizamos em vez de rodar pra sempre.
    historico = []
    total_juros = 0.0
    mes = 0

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

        orcamento_livre = excedente_mensal
        for d in ativos:
            pago = min(d["parcela_minima"], d["saldo"])
            d["saldo"] -= pago

        for d in ativos:
            if d["saldo"] <= 0.01:
                continue
            pago = min(orcamento_livre, d["saldo"])
            d["saldo"] -= pago
            orcamento_livre -= pago
            if orcamento_livre <= 0:
                break

        saldo_total = sum(max(d["saldo"], 0.0) for d in estado)
        historico.append({"mes": mes, "saldo_total": round(saldo_total, 2), "juros_mes": round(juros_mes, 2)})

        if mes >= 2 and historico[-1]["saldo_total"] >= historico[-2]["saldo_total"]:
            # saldo não está caindo: orçamento insuficiente pra cobrir os juros
            impossivel = True
            for d in ativos:
                pass
        else:
            impossivel = False

    convergiu = mes < max_meses and all(d["saldo"] <= 0.01 for d in estado)
    return {
        "meses": mes if convergiu else None,
        "juros_total": round(total_juros, 2) if convergiu else None,
        "historico": historico,
        "impossivel": not convergiu,
    }

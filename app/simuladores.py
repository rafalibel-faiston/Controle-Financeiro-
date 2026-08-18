"""Simuladores financeiros — funções puras, sem banco e sem HTTP.

Todas trabalham com taxa mensal em decimal (0,01 = 1% a.m.) e devolvem
dicionários prontos pra tela. Onde o imposto muda a resposta, ele entra na
conta: projeção de rendimento sem IR é propaganda, não simulação.
"""

from __future__ import annotations

# Selic em 14,00% a.a.; o CDI acompanha um pouco abaixo.
CDI_ANUAL_PADRAO = 0.1390


def anual_para_mensal(taxa_anual: float) -> float:
    """14% a.a. -> 1,0979% a.m. Juro compõe, não se divide por 12.

    Dividir por 12 é o erro que faz 440% a.a. virar "36,7% a.m." e subestimar
    o rotativo pela metade.
    """
    return (1 + taxa_anual) ** (1 / 12) - 1


def mensal_para_anual(taxa_mensal: float) -> float:
    return (1 + taxa_mensal) ** 12 - 1


def aliquota_ir(meses: int) -> float:
    """Tabela regressiva de renda fixa, pelo prazo em meses."""
    dias = meses * 30
    if dias <= 180:
        return 0.225
    if dias <= 360:
        return 0.20
    if dias <= 720:
        return 0.175
    return 0.15


def projetar_aportes(
    aporte_mensal: float,
    meses: int,
    taxa_anual: float = CDI_ANUAL_PADRAO,
    valor_inicial: float = 0.0,
    descontar_ir: bool = True,
) -> dict:
    """Quanto vira, guardando `aporte_mensal` por `meses`.

    Aporte no fim de cada mês (convenção conservadora).
    """
    taxa = anual_para_mensal(taxa_anual)
    saldo = float(valor_inicial)
    investido = float(valor_inicial)
    evolucao = []

    for mes in range(1, int(meses) + 1):
        saldo = saldo * (1 + taxa) + aporte_mensal
        investido += aporte_mensal
        evolucao.append({"mes": mes, "saldo": round(saldo, 2), "investido": round(investido, 2)})

    rendimento_bruto = saldo - investido
    ir = rendimento_bruto * aliquota_ir(int(meses)) if (descontar_ir and rendimento_bruto > 0) else 0.0

    return {
        "montante_bruto": round(saldo, 2),
        "montante_liquido": round(saldo - ir, 2),
        "investido": round(investido, 2),
        "rendimento_bruto": round(rendimento_bruto, 2),
        "imposto": round(ir, 2),
        "rendimento_liquido": round(rendimento_bruto - ir, 2),
        "aliquota_ir": aliquota_ir(int(meses)),
        "taxa_mensal": taxa,
        "evolucao": evolucao,
    }


def aporte_para_meta(
    valor_alvo: float,
    meses: int,
    taxa_anual: float = CDI_ANUAL_PADRAO,
    valor_inicial: float = 0.0,
) -> dict:
    """Quanto guardar por mês pra chegar em `valor_alvo` no prazo.

    Fórmula do valor futuro de uma série uniforme, invertida.
    """
    meses = max(int(meses), 1)
    taxa = anual_para_mensal(taxa_anual)
    futuro_do_inicial = valor_inicial * (1 + taxa) ** meses
    falta = max(valor_alvo - futuro_do_inicial, 0.0)

    if taxa <= 0:
        aporte = falta / meses
    else:
        fator = ((1 + taxa) ** meses - 1) / taxa
        aporte = falta / fator

    # Sem contar rendimento nenhum — útil pra comparar e pra quem não investe.
    aporte_sem_juros = max(valor_alvo - valor_inicial, 0.0) / meses

    return {
        "aporte_mensal": round(aporte, 2),
        "aporte_sem_rendimento": round(aporte_sem_juros, 2),
        "economia_do_rendimento": round(aporte_sem_juros - aporte, 2),
        "meses": meses,
        "taxa_mensal": taxa,
    }


def tempo_para_meta(
    valor_alvo: float,
    aporte_mensal: float,
    taxa_anual: float = CDI_ANUAL_PADRAO,
    valor_inicial: float = 0.0,
    limite_meses: int = 600,
) -> dict:
    """Em quantos meses o aporte chega no alvo."""
    if aporte_mensal <= 0 and valor_inicial * (1 + anual_para_mensal(taxa_anual)) <= valor_inicial:
        return {"meses": None, "inalcancavel": True, "saldo_final": round(valor_inicial, 2)}

    taxa = anual_para_mensal(taxa_anual)
    saldo = float(valor_inicial)
    meses = 0

    while saldo < valor_alvo and meses < limite_meses:
        meses += 1
        saldo = saldo * (1 + taxa) + aporte_mensal

    alcancou = saldo >= valor_alvo
    return {
        "meses": meses if alcancou else None,
        "anos": round(meses / 12, 1) if alcancou else None,
        "inalcancavel": not alcancou,
        "saldo_final": round(saldo, 2),
    }


def divida_versus_investimento(
    valor: float,
    taxa_divida_mensal: float,
    meses: int,
    taxa_investimento_anual: float = CDI_ANUAL_PADRAO,
) -> dict:
    """Vale mais abater a dívida ou aplicar o dinheiro?

    Abater dívida é um "investimento" que rende exatamente a taxa da dívida,
    livre de imposto e de risco. Essa comparação quase sempre encerra a
    dúvida — e o "quase" é o que a função calcula.
    """
    meses = max(int(meses), 1)

    # Caminho A: abater a dívida agora — evita todos os juros que ela cobraria.
    juros_evitados = valor * ((1 + taxa_divida_mensal) ** meses - 1)

    # Caminho B: aplicar e deixar a dívida correr.
    taxa_inv = anual_para_mensal(taxa_investimento_anual)
    bruto = valor * ((1 + taxa_inv) ** meses - 1)
    ir = bruto * aliquota_ir(meses)
    rendimento_liquido = bruto - ir

    vantagem = juros_evitados - rendimento_liquido

    return {
        "juros_evitados": round(juros_evitados, 2),
        "rendimento_liquido": round(rendimento_liquido, 2),
        "imposto": round(ir, 2),
        "vantagem_abater": round(vantagem, 2),
        "vencedor": "divida" if vantagem > 0 else "investimento",
        "taxa_divida_anual": mensal_para_anual(taxa_divida_mensal),
        "taxa_investimento_anual": taxa_investimento_anual,
        "meses": meses,
    }


def comprar_carro(
    valor_carro: float,
    entrada: float = 0.0,
    parcelas: int = 48,
    taxa_financiamento_mensal: float = 0.019,
    taxa_admin_consorcio: float = 0.20,
    meses_ate_juntar: int | None = None,
    taxa_investimento_anual: float = CDI_ANUAL_PADRAO,
    custo_posse_mensal: float = 1000.0,
) -> dict:
    """Compara à vista, financiado e consórcio — o custo real de cada caminho.

    Inclui o custo de posse, que quase ninguém soma: o carro não custa a
    parcela, custa a parcela mais IPVA, seguro, manutenção e combustível.
    """
    parcelas = max(int(parcelas), 1)
    financiado_valor = max(valor_carro - entrada, 0.0)

    # ---- financiado: sistema Price ----
    i = taxa_financiamento_mensal
    if i > 0:
        parcela = financiado_valor * (i * (1 + i) ** parcelas) / ((1 + i) ** parcelas - 1)
    else:
        parcela = financiado_valor / parcelas
    total_financiado = parcela * parcelas + entrada
    juros_financiamento = total_financiado - valor_carro

    # ---- consórcio: sem juros, mas com taxa de administração ----
    total_consorcio = valor_carro * (1 + taxa_admin_consorcio)
    parcela_consorcio = total_consorcio / parcelas
    custo_consorcio = total_consorcio - valor_carro

    # ---- à vista: junta antes, e o dinheiro rende enquanto junta ----
    meses_juntando = meses_ate_juntar or parcelas
    # À vista costuma abrir desconto no seminovo; 7% é um meio-termo do 5–10%.
    valor_com_desconto = valor_carro * 0.93
    plano = aporte_para_meta(valor_com_desconto, meses_juntando, taxa_investimento_anual, entrada)

    return {
        "valor_carro": round(valor_carro, 2),
        "financiado": {
            "parcela": round(parcela, 2),
            "total": round(total_financiado, 2),
            "juros": round(juros_financiamento, 2),
            "parcelas": parcelas,
            "custo_mensal_real": round(parcela + custo_posse_mensal, 2),
        },
        "consorcio": {
            "parcela": round(parcela_consorcio, 2),
            "total": round(total_consorcio, 2),
            "taxa_admin": round(custo_consorcio, 2),
            "parcelas": parcelas,
            "custo_mensal_real": round(parcela_consorcio + custo_posse_mensal, 2),
        },
        "a_vista": {
            "valor_com_desconto": round(valor_com_desconto, 2),
            "desconto": round(valor_carro - valor_com_desconto, 2),
            "aporte_mensal": plano["aporte_mensal"],
            "meses": meses_juntando,
            "economia_vs_financiado": round(total_financiado - valor_com_desconto, 2),
        },
        "custo_posse_mensal": round(custo_posse_mensal, 2),
        "custo_posse_no_periodo": round(custo_posse_mensal * parcelas, 2),
    }

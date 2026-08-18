"""Estratégias de aporte: quanto guardar em cada mês até chegar na meta.

Guardar o mesmo valor todo mês é o método mais simples, mas não é o único e
muitas vezes não é o melhor. Quem está saindo de dívida costuma ter pouco
espaço no começo e mais espaço depois; quem está empolgado no início rende
mais numa escada decrescente. Aqui cada estratégia devolve o **cronograma
mês a mês** com valores diferentes, todos somando exatamente o que falta.

Todas as estratégias respeitam a mesma regra: a soma dos aportes fecha a
meta no prazo. O que muda é a distribuição.
"""

from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass

MESES_NOME = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


@dataclass
class Estrategia:
    chave: str
    nome: str
    resumo: str
    indicada_para: str


ESTRATEGIAS = [
    Estrategia(
        "constante",
        "Valor fixo",
        "O mesmo valor todo mês, do começo ao fim.",
        "Renda estável e previsível. É o mais fácil de manter no automático.",
    ),
    Estrategia(
        "crescente",
        "Escada crescente",
        "Começa mais leve e sobe um degrau a cada mês.",
        "Quem ainda está apertado agora mas espera folgar — saindo de dívida ou com aumento à vista.",
    ),
    Estrategia(
        "decrescente",
        "Escada decrescente",
        "Começa pesado e vai aliviando.",
        "Aproveitar o gás inicial. Também é o que paga menos juros quando há dívida junto.",
    ),
    Estrategia(
        "desafio",
        "Desafio dos degraus",
        "Cada mês tem um valor diferente, em degraus fixos que você escolhe na hora.",
        "Quem se motiva com jogo e checklist. É o desafio das 52 semanas em versão mensal.",
    ),
    Estrategia(
        "percentual",
        "Porcentagem da renda",
        "Uma fatia fixa do que entrar, então o aporte acompanha o mês.",
        "Renda variável — freela, comissão, bico. Nunca compromete mais do que você ganhou.",
    ),
]

ESTRATEGIAS_POR_CHAVE = {e.chave: e for e in ESTRATEGIAS}


def _competencia(data: dt.date) -> dt.date:
    return data.replace(day=1)


def _avanca_mes(data: dt.date, n: int = 1) -> dt.date:
    ano = data.year + (data.month - 1 + n) // 12
    mes = (data.month - 1 + n) % 12 + 1
    return dt.date(ano, mes, min(data.day, calendar.monthrange(ano, mes)[1]))


def meses_entre(inicio: dt.date, fim: dt.date) -> int:
    """Quantos aportes mensais cabem entre hoje e o prazo (mínimo 1)."""
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    return max(meses, 1)


def _distribuir_pesos(pesos: list[float], total: float) -> list[float]:
    """Reparte `total` na proporção dos pesos, sem perder centavo no arredondamento."""
    soma = sum(pesos)
    if soma <= 0:
        return [0.0] * len(pesos)

    valores = [round(total * p / soma, 2) for p in pesos]

    # O arredondamento sobra alguns centavos. Espalhar um centavo por parcela é
    # melhor que empilhar tudo na última: no plano de valor fixo, a diferença
    # de 8 centavos no fim faria a tela dizer "de R$ 1.633,33 a R$ 1.633,41".
    # Vai do fim pro começo, então o "1º mês" mostra o valor limpo e o ajuste
    # de centavo cai nas últimas parcelas, onde soa natural.
    residuo_centavos = round((total - sum(valores)) * 100)
    passo = 1 if residuo_centavos > 0 else -1
    i = len(valores) - 1
    while residuo_centavos != 0 and valores:
        valores[i] = round(valores[i] + passo / 100, 2)
        residuo_centavos -= passo
        i = i - 1 if i > 0 else len(valores) - 1

    return valores


def gerar_cronograma(
    estrategia: str,
    falta: float,
    meses: int,
    inicio: dt.date | None = None,
    intensidade: float = 0.5,
    renda_mensal: float = 0.0,
) -> dict:
    """Monta o cronograma de aportes.

    `intensidade` (0 a 1) controla o quanto a escada inclina: 0 é quase
    constante, 1 é bem inclinada. `renda_mensal` só é usada na estratégia
    percentual.
    """
    inicio = _competencia(inicio or dt.date.today())
    meses = max(int(meses), 1)
    falta = max(falta, 0.0)

    if estrategia == "constante":
        pesos = [1.0] * meses

    elif estrategia == "crescente":
        # Do menor pro maior: o último aporte é (1 + 2*intensidade) vezes o primeiro.
        fim = 1.0 + 2.0 * intensidade
        pesos = [1.0 + (fim - 1.0) * (i / (meses - 1)) for i in range(meses)] if meses > 1 else [1.0]

    elif estrategia == "decrescente":
        fim = 1.0 + 2.0 * intensidade
        pesos = [fim - (fim - 1.0) * (i / (meses - 1)) for i in range(meses)] if meses > 1 else [1.0]

    elif estrategia == "desafio":
        # Degraus inteiros crescentes: 1, 2, 3... — o clássico das 52 semanas.
        pesos = [float(i + 1) for i in range(meses)]

    elif estrategia == "percentual":
        pesos = [1.0] * meses

    else:
        raise ValueError(f"estratégia desconhecida: {estrategia}")

    valores = _distribuir_pesos(pesos, falta)

    parcelas = []
    acumulado = 0.0
    for i, valor in enumerate(valores):
        data = _avanca_mes(inicio, i)
        acumulado = round(acumulado + valor, 2)
        parcelas.append({
            "indice": i + 1,
            "data": data,
            "rotulo": f"{MESES_NOME[data.month - 1]}/{data.year}",
            "valor": valor,
            "acumulado": acumulado,
            "pct_meta": round(acumulado / falta * 100, 1) if falta > 0 else 100.0,
        })

    pct_renda = None
    if estrategia == "percentual" and renda_mensal > 0 and valores:
        pct_renda = round(valores[0] / renda_mensal * 100, 1)

    return {
        "estrategia": ESTRATEGIAS_POR_CHAVE.get(estrategia),
        "parcelas": parcelas,
        "total": round(sum(valores), 2),
        "primeiro": valores[0] if valores else 0.0,
        "ultimo": valores[-1] if valores else 0.0,
        "media": round(sum(valores) / len(valores), 2) if valores else 0.0,
        "pct_renda": pct_renda,
    }


def comparar_estrategias(
    falta: float,
    meses: int,
    inicio: dt.date | None = None,
    intensidade: float = 0.5,
    renda_mensal: float = 0.0,
) -> list[dict]:
    """Roda todas as estratégias no mesmo cenário, pra escolher olhando lado a lado."""
    return [
        gerar_cronograma(e.chave, falta, meses, inicio, intensidade, renda_mensal)
        for e in ESTRATEGIAS
    ]


# ---------------------------------------------------------------------------
# Sugestões de onde achar o dinheiro
# ---------------------------------------------------------------------------

def _moeda(valor: float) -> str:
    inteiro, decimal = f"{abs(valor):,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{decimal}"


def sugestoes_de_poupanca(
    receitas_mes: float,
    despesas_fixas: float,
    despesas_variaveis: float,
    gastos_por_categoria: dict[str, float],
    excedente: float,
    tem_divida_cara: bool,
    aporte_necessario: float = 0.0,
) -> list[dict]:
    """Sugestões calculadas em cima dos números reais, não conselho genérico.

    Cada item traz o valor que aquela mudança liberaria por mês, pra dar pra
    comparar esforço com resultado.
    """
    sugestoes: list[dict] = []

    if receitas_mes > 0:
        # Pagar-se primeiro: transferir no dia do salário, não no que sobrar.
        alvo = aporte_necessario if aporte_necessario > 0 else max(excedente * 0.8, receitas_mes * 0.1)
        sugestoes.append({
            "titulo": "Separe no dia do salário, não no fim do mês",
            "valor": alvo,
            "texto": (
                f"Agende uma transferência automática de {_moeda(alvo)} pro dia seguinte ao "
                "pagamento. O que sobra no fim do mês é resto; o que sai no começo é decisão. "
                "Essa é a única mudança da lista que não exige força de vontade nenhuma "
                "depois de configurada."
            ),
            "esforco": "baixo",
        })

    if despesas_variaveis > 0:
        corte_10 = despesas_variaveis * 0.10
        corte_20 = despesas_variaveis * 0.20
        sugestoes.append({
            "titulo": "Corte 10% do gasto variável",
            "valor": corte_10,
            "texto": (
                f"Seus gastos variáveis somam {_moeda(despesas_variaveis)} por mês. Cortar 10% "
                f"libera {_moeda(corte_10)}; 20% libera {_moeda(corte_20)}. Variável é onde a "
                "escolha existe — o fixo você só muda renegociando ou mudando de vida."
            ),
            "esforco": "médio",
        })

    if gastos_por_categoria:
        maior_cat, maior_valor = max(gastos_por_categoria.items(), key=lambda kv: kv[1])
        if receitas_mes > 0 and maior_valor / receitas_mes >= 0.12 and maior_cat not in ("moradia", "divida"):
            sugestoes.append({
                "titulo": f"Ataque a categoria '{maior_cat}' primeiro",
                "valor": maior_valor * 0.25,
                "texto": (
                    f"É seu maior gasto controlável: {_moeda(maior_valor)} no mês, "
                    f"{maior_valor / receitas_mes * 100:.0f}% da renda. Reduzir um quarto dela "
                    f"vale {_moeda(maior_valor * 0.25)}/mês — mais do que cortar cinco assinaturas."
                ),
                "esforco": "médio",
            })

    sugestoes.append({
        "titulo": "Arredonde todo gasto pra cima",
        "valor": max(despesas_variaveis * 0.03, 40.0),
        "texto": (
            "Lance cada gasto arredondado pra cima (R$ 47 vira R$ 50) e transfira a diferença "
            "no fim da semana. É indolor porque o dinheiro já estava contabilizado como gasto — "
            f"costuma render algo perto de {_moeda(max(despesas_variaveis * 0.03, 40.0))} por mês."
        ),
        "esforco": "baixo",
    })

    if receitas_mes > 0:
        dez_pct = receitas_mes * 0.10
        sugestoes.append({
            "titulo": "Trave uma porcentagem, não um valor",
            "valor": dez_pct,
            "texto": (
                f"Guardar 10% de tudo que entra ({_moeda(dez_pct)} com a renda de hoje) faz o "
                "aporte crescer junto com você. Quando a renda subir, a poupança sobe sozinha "
                "em vez de virar aumento de padrão de vida."
            ),
            "esforco": "baixo",
        })

    if tem_divida_cara:
        sugestoes.append({
            "titulo": "Antes de render, pare de perder",
            "valor": 0.0,
            "texto": (
                "Você ainda tem dívida cara. Nenhum investimento de baixo risco no Brasil paga "
                "o que o rotativo cobra, então cada real que abate a dívida rende mais que o "
                "mesmo real aplicado. Guarde só o antifogo e jogue o resto na dívida — o "
                "simulador de dívida × investimento mostra a diferença em números."
            ),
            "esforco": "—",
        })
    else:
        sugestoes.append({
            "titulo": "Onde deixar o dinheiro guardado",
            "valor": 0.0,
            "texto": (
                "Reserva precisa de liquidez diária e risco zero: Tesouro Selic ou CDB de "
                "liquidez diária pagando 100% do CDI ou mais. Poupança rende menos que a Selic "
                "e qualquer coisa com carência deixa de ser reserva no dia em que você precisar."
            ),
            "esforco": "—",
        })

    if receitas_mes > 0 and excedente / receitas_mes < 0.20:
        sugestoes.append({
            "titulo": "O teto do corte é baixo; o do aumento não",
            "valor": 0.0,
            "texto": (
                "Cortar gasto tem limite — no máximo você chega a zero. Aumentar renda não tem. "
                "Se a taxa de poupança está travada mesmo com disciplina, a alavanca com maior "
                "valor esperado deixou de ser o orçamento e passou a ser o próximo cargo."
            ),
            "esforco": "alto",
        })

    return sugestoes

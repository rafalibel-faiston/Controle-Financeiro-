"""Interpreta lançamento escrito em texto livre.

O objetivo é que registrar um gasto custe uma frase: "mercado 45,90". Sem
escolher tipo, sem abrir select de categoria, sem preencher data. Quanto
menor o atrito, maior a chance de os dados existirem — e sem dados o resto
do sistema não serve pra nada.

Aceita, entre outros:
    mercado 45,90
    45,90 mercado
    R$ 1.200 aluguel
    uber 23
    +900 freela            (o "+" força entrada)
    recebi 900 do freela   (verbo de entrada)
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

# Palavra-chave -> categoria. A primeira que casar vence, então termos mais
# específicos vêm antes dos genéricos.
PALAVRAS_CATEGORIA: list[tuple[tuple[str, ...], str]] = [
    (("aluguel", "condominio", "iptu", "luz", "energia", "agua", "gas", "moradia"), "moradia"),
    (("mercado", "supermercado", "feira", "padaria", "acougue", "almoco", "janta",
      "jantar", "lanche", "ifood", "restaurante", "comida", "cafe", "pizza"), "alimentacao"),
    (("uber", "99", "gasolina", "combustivel", "onibus", "metro", "passagem",
      "estacionamento", "pedagio", "transporte", "corrida"), "transporte"),
    (("farmacia", "remedio", "medico", "dentista", "consulta", "exame", "plano de saude",
      "academia", "psicologo", "terapia", "saude"), "saude"),
    (("cinema", "bar", "cerveja", "show", "viagem", "jogo", "role", "lazer", "festa"), "lazer"),
    (("netflix", "spotify", "assinatura", "internet", "celular", "telefone", "plano",
      "streaming", "nuvem", "cloud"), "assinaturas"),
    (("curso", "faculdade", "livro", "certificacao", "estudo", "educacao"), "educacao"),
    (("fatura", "cartao"), "cartao"),
    (("emprestimo", "divida", "parcela", "financiamento"), "divida"),
]

PALAVRAS_RECEITA = (
    "salario", "recebi", "recebido", "freela", "freelance", "pagamento recebido",
    "renda", "bonus", "bônus", "plr", "reembolso", "vendi", "venda", "pix recebido",
    "entrada", "rendimento", "dividendo", "restituicao", "decimo",
)

CATEGORIA_RECEITA_PADRAO = {
    "salario": "salario",
    "freela": "freela",
    "freelance": "freela",
}


class TextoSemValor(ValueError):
    """O texto não tinha nenhum número que pudesse ser um valor."""


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    ).lower()


def _extrair_valor(texto: str) -> tuple[float, str]:
    """Acha o valor no texto e devolve (valor, texto sem o valor).

    Trata os dois formatos que aparecem na prática: "1.234,56" (pt-BR) e
    "1234.56" (teclado numérico / colado de algum lugar).
    """
    limpo = re.sub(r"r\$\s*", " ", texto, flags=re.IGNORECASE)

    # Da forma mais específica pra mais genérica, pra "1.234,56" não virar "1.234".
    padroes = [
        r"\d{1,3}(?:\.\d{3})+,\d{1,2}",   # 1.234,56
        r"\d{1,3}(?:\.\d{3})+(?![\d,])",  # 1.234
        r"\d+,\d{1,2}",                   # 45,90
        r"\d+\.\d{1,2}(?![\d.])",         # 45.90
        r"\d+",                           # 45
    ]

    for padrao in padroes:
        achado = re.search(padrao, limpo)
        if not achado:
            continue
        bruto = achado.group(0)
        if "," in bruto:
            numero = bruto.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", bruto):
            numero = bruto.replace(".", "")  # separador de milhar
        else:
            numero = bruto
        try:
            valor = float(numero)
        except ValueError:
            continue
        restante = (limpo[: achado.start()] + " " + limpo[achado.end():]).strip()
        return valor, restante

    raise TextoSemValor("nenhum valor encontrado no texto")


def _adivinhar_categoria(descricao: str, tipo: str) -> str:
    normalizado = _sem_acento(descricao)

    if tipo == "receita":
        for chave, categoria in CATEGORIA_RECEITA_PADRAO.items():
            if chave in normalizado:
                return categoria
        return "outro"

    for palavras, categoria in PALAVRAS_CATEGORIA:
        for palavra in palavras:
            if re.search(rf"\b{re.escape(palavra)}\b", normalizado):
                return categoria
    return "outro"


def _detectar_tipo(texto_original: str, descricao: str) -> str:
    if texto_original.strip().startswith("+"):
        return "receita"
    if texto_original.strip().startswith("-"):
        return "despesa"

    normalizado = _sem_acento(descricao)
    for palavra in PALAVRAS_RECEITA:
        if re.search(rf"\b{re.escape(_sem_acento(palavra))}\b", normalizado):
            return "receita"
    return "despesa"


def _limpar_descricao(texto: str) -> str:
    # Tira conectivos soltos que sobram depois de remover o valor ("do", "de", "no").
    texto = re.sub(r"[+\-]", " ", texto)
    palavras = [p for p in texto.split() if p]
    while palavras and _sem_acento(palavras[0]) in {"de", "do", "da", "no", "na", "em", "com", "por", "pra", "para"}:
        palavras.pop(0)
    while palavras and _sem_acento(palavras[-1]) in {"de", "do", "da", "no", "na", "em", "com", "por", "pra", "para"}:
        palavras.pop()
    return " ".join(palavras).strip()


def interpretar(texto: str, hoje: dt.date | None = None) -> dict:
    """Converte texto livre nos campos de uma transação.

    Levanta `TextoSemValor` se não houver número no texto.
    """
    hoje = hoje or dt.date.today()
    if not texto or not texto.strip():
        raise TextoSemValor("texto vazio")

    valor, restante = _extrair_valor(texto)
    if valor <= 0:
        raise TextoSemValor("valor precisa ser maior que zero")

    descricao = _limpar_descricao(restante)
    tipo = _detectar_tipo(texto, descricao)
    categoria = _adivinhar_categoria(descricao, tipo)

    return {
        "tipo": tipo,
        "categoria": categoria,
        "descricao": descricao.capitalize() if descricao else ("Entrada" if tipo == "receita" else "Gasto"),
        "valor": round(valor, 2),
        "data": hoje,
    }

"""Gráficos em SVG gerados no servidor.

Sem biblioteca de charts e sem CDN: o HTML já chega com o desenho pronto, o
que mantém o app rápido, funcionando offline e sem dependência que quebra
sozinha. O JavaScript da página só cuida do tooltip no hover.

Todas as cores saem de custom properties (`--series-1`, `--grid`, ...), então
o tema claro/escuro troca num lugar só. A paleta foi validada com o
verificador de acessibilidade da skill de dataviz (separação sob daltonismo e
contraste contra as superfícies reais deste tema).
"""

from __future__ import annotations

import datetime as dt
from html import escape

MESES_ABREV = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _fmt_brl(valor: float) -> str:
    inteiro, decimal = f"{abs(valor):,.2f}".split(".")
    texto = f"R$ {inteiro.replace(',', '.')},{decimal}"
    return f"-{texto}" if valor < 0 else texto


def _fmt_curto(valor: float) -> str:
    """Rótulo de eixo: 12500 vira '12,5 mil'.

    Só mostra a casa decimal quando ela existe de verdade — arredondar 2.500
    pra "2 mil" e 7.500 pra "8 mil" faria dois passos iguais da escala
    parecerem diferentes.
    """
    sinal = "-" if valor < 0 else ""
    v = abs(valor)

    def _num(x: float) -> str:
        return (f"{x:.1f}".rstrip("0").rstrip(".") or "0").replace(".", ",")

    if v >= 1_000_000:
        return f"{sinal}{_num(v / 1_000_000)}M"
    if v >= 1_000:
        return f"{sinal}{_num(v / 1_000)} mil"
    return f"{sinal}{v:.0f}"


def _rotulo_mes(data: dt.date) -> str:
    return MESES_ABREV[data.month - 1]


def _escala_agradavel(minimo: float, maximo: float, alvo_passos: int = 4) -> tuple[float, float, float]:
    """Arredonda o domínio pra números redondos (0, 2.500, 5.000...)."""
    if maximo - minimo < 1e-9:
        maximo = minimo + 1
    bruto = (maximo - minimo) / alvo_passos
    magnitude = 10 ** (len(str(int(abs(bruto)))) - 1) if abs(bruto) >= 1 else 1
    for mult in (1, 2, 2.5, 5, 10):
        passo = magnitude * mult
        if passo >= bruto:
            break
    lo = passo * (int(minimo / passo) - (1 if minimo % passo else 0)) if minimo < 0 else passo * int(minimo / passo)
    hi = passo * (int(maximo / passo) + (1 if maximo % passo else 0))
    return lo, hi, passo


def _vazio(mensagem: str, altura: int = 200) -> str:
    return (
        f'<div class="chart-empty" style="min-height:{altura}px">'
        f'<span>{escape(mensagem)}</span></div>'
    )


def area_patrimonio(snapshots: list, altura: int = 240) -> str:
    """Evolução do patrimônio líquido. Cruza o zero, então é linha contra a
    linha-base: acima do zero pinta positivo, abaixo pinta negativo."""
    if len(snapshots) < 2:
        return _vazio(
            "A curva de evolução começa a ser desenhada no seu segundo mês de uso — "
            "o histórico é gravado automaticamente todo mês.",
            120,
        )

    largura, alt = 760, altura
    pad_e, pad_d, pad_t, pad_b = 62, 16, 18, 30
    plot_l = largura - pad_e - pad_d
    plot_a = alt - pad_t - pad_b

    valores = [s.patrimonio_liquido for s in snapshots]
    lo, hi, passo = _escala_agradavel(min(min(valores), 0), max(max(valores), 0))

    def x(i: int) -> float:
        return pad_e + (plot_l * i / (len(snapshots) - 1))

    def y(v: float) -> float:
        return pad_t + plot_a - ((v - lo) / (hi - lo) * plot_a)

    y_zero = y(0)
    pontos = [(x(i), y(v)) for i, v in enumerate(valores)]
    linha = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pontos))
    area = f"{linha} L{pontos[-1][0]:.1f},{y_zero:.1f} L{pontos[0][0]:.1f},{y_zero:.1f} Z"

    grade = []
    v = lo
    while v <= hi + 1e-6:
        gy = y(v)
        grade.append(
            f'<line class="grid" x1="{pad_e}" y1="{gy:.1f}" x2="{largura - pad_d}" y2="{gy:.1f}"/>'
            f'<text class="axis" x="{pad_e - 10}" y="{gy + 4:.1f}" text-anchor="end">{_fmt_curto(v)}</text>'
        )
        v += passo

    marcas, rotulos_x = [], []
    for i, (snap, (px, py)) in enumerate(zip(snapshots, pontos)):
        tip = f"{_rotulo_mes(snap.competencia)}/{snap.competencia.year} · {_fmt_brl(snap.patrimonio_liquido)}"
        ultimo = i == len(snapshots) - 1
        marcas.append(
            f'<circle class="dot{" dot-last" if ultimo else ""}" cx="{px:.1f}" cy="{py:.1f}" r="{5 if ultimo else 4}"'
            f' data-tip="{escape(tip)}"/>'
        )
        if len(snapshots) <= 12 or i % max(1, len(snapshots) // 8) == 0 or ultimo:
            rotulos_x.append(
                f'<text class="axis" x="{px:.1f}" y="{alt - 10}" text-anchor="middle">{_rotulo_mes(snap.competencia)}</text>'
            )

    return f"""<svg class="chart" viewBox="0 0 {largura} {alt}" role="img"
     aria-label="Evolução do patrimônio líquido mês a mês">
  <defs>
    <clipPath id="acima-zero"><rect x="0" y="0" width="{largura}" height="{y_zero:.1f}"/></clipPath>
    <clipPath id="abaixo-zero"><rect x="0" y="{y_zero:.1f}" width="{largura}" height="{alt}"/></clipPath>
    <linearGradient id="fill-pos" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="var(--series-1)" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="var(--series-1)" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="fill-neg" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0%" stop-color="var(--series-2)" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="var(--series-2)" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  {"".join(grade)}
  <path d="{area}" fill="url(#fill-pos)" clip-path="url(#acima-zero)"/>
  <path d="{area}" fill="url(#fill-neg)" clip-path="url(#abaixo-zero)"/>
  <line class="baseline-zero" x1="{pad_e}" y1="{y_zero:.1f}" x2="{largura - pad_d}" y2="{y_zero:.1f}"/>
  <path class="line line-pos" d="{linha}" clip-path="url(#acima-zero)"/>
  <path class="line line-neg" d="{linha}" clip-path="url(#abaixo-zero)"/>
  {"".join(marcas)}
  {"".join(rotulos_x)}
</svg>"""


def linha_projecao(historico: list[dict], altura: int = 200) -> str:
    """Curva de quitação da dívida: uma série só, caindo até zero."""
    if len(historico) < 2:
        return _vazio("Informe um excedente mensal pra ver a projeção de quitação.", altura)

    largura, alt = 760, altura
    pad_e, pad_d, pad_t, pad_b = 62, 16, 18, 30
    plot_l = largura - pad_e - pad_d
    plot_a = alt - pad_t - pad_b

    saldos = [h["saldo_total"] for h in historico]
    lo, hi, passo = _escala_agradavel(0, max(saldos))

    def x(i: int) -> float:
        return pad_e + (plot_l * i / (len(historico) - 1))

    def y(v: float) -> float:
        return pad_t + plot_a - ((v - lo) / (hi - lo) * plot_a)

    pontos = [(x(i), y(v)) for i, v in enumerate(saldos)]
    linha = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pontos))
    area = f"{linha} L{pontos[-1][0]:.1f},{y(lo):.1f} L{pontos[0][0]:.1f},{y(lo):.1f} Z"

    grade = []
    v = lo
    while v <= hi + 1e-6:
        gy = y(v)
        grade.append(
            f'<line class="grid" x1="{pad_e}" y1="{gy:.1f}" x2="{largura - pad_d}" y2="{gy:.1f}"/>'
            f'<text class="axis" x="{pad_e - 10}" y="{gy + 4:.1f}" text-anchor="end">{_fmt_curto(v)}</text>'
        )
        v += passo

    marcas, rotulos = [], []
    passo_rotulo = max(1, len(historico) // 8)
    for i, (h, (px, py)) in enumerate(zip(historico, pontos)):
        tip = f"mês {h['mes']} · saldo {_fmt_brl(h['saldo_total'])} · juros {_fmt_brl(h['juros_mes'])}"
        marcas.append(f'<circle class="dot dot-quiet" cx="{px:.1f}" cy="{py:.1f}" r="8" data-tip="{escape(tip)}"/>')
        if i % passo_rotulo == 0 or i == len(historico) - 1:
            rotulos.append(f'<text class="axis" x="{px:.1f}" y="{alt - 10}" text-anchor="middle">{h["mes"]}</text>')

    return f"""<svg class="chart" viewBox="0 0 {largura} {alt}" role="img"
     aria-label="Projeção do saldo da dívida até a quitação">
  <defs>
    <linearGradient id="fill-divida" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="var(--series-2)" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="var(--series-2)" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  {"".join(grade)}
  <path d="{area}" fill="url(#fill-divida)"/>
  <path class="line line-neg" d="{linha}"/>
  {"".join(marcas)}
  {"".join(rotulos)}
</svg>"""


def barras_receita_despesa(snapshots: list, altura: int = 230) -> str:
    """Receitas contra despesas, mês a mês. Duas séries — legenda obrigatória."""
    if not snapshots:
        return _vazio("Sem histórico ainda. Lance receitas e despesas pra começar.", altura)

    largura, alt = 760, altura
    pad_e, pad_d, pad_t, pad_b = 62, 16, 18, 34
    plot_l = largura - pad_e - pad_d
    plot_a = alt - pad_t - pad_b

    maximo = max([max(s.receitas, s.despesas) for s in snapshots] + [1])
    lo, hi, passo = _escala_agradavel(0, maximo)

    def y(v: float) -> float:
        return pad_t + plot_a - ((v - lo) / (hi - lo) * plot_a)

    grade = []
    v = lo
    while v <= hi + 1e-6:
        gy = y(v)
        grade.append(
            f'<line class="grid" x1="{pad_e}" y1="{gy:.1f}" x2="{largura - pad_d}" y2="{gy:.1f}"/>'
            f'<text class="axis" x="{pad_e - 10}" y="{gy + 4:.1f}" text-anchor="end">{_fmt_curto(v)}</text>'
        )
        v += passo

    # Com poucos meses, dividir a largura toda deixaria duas barras finas perdidas
    # no meio do vazio. O grupo tem largura máxima e o conjunto fica centralizado.
    largura_grupo = min(plot_l / len(snapshots), 96)
    largura_barra = min(20, (largura_grupo - 12) / 2)
    offset = pad_e + (plot_l - largura_grupo * len(snapshots)) / 2
    base = y(lo)
    barras, rotulos = [], []

    for i, s in enumerate(snapshots):
        centro = offset + largura_grupo * (i + 0.5)
        # 2px de respiro entre as duas barras do grupo, como manda a spec de marcas.
        x_rec = centro - largura_barra - 1
        x_des = centro + 1
        mes = f"{_rotulo_mes(s.competencia)}/{str(s.competencia.year)[2:]}"

        for x_pos, valor, classe, nome in (
            (x_rec, s.receitas, "bar-1", "Receitas"),
            (x_des, s.despesas, "bar-2", "Despesas"),
        ):
            altura_barra = max(base - y(valor), 0)
            if altura_barra < 0.5:
                continue
            raio = min(4, largura_barra / 2, altura_barra)
            barras.append(
                f'<rect class="bar {classe}" x="{x_pos:.1f}" y="{y(valor):.1f}" width="{largura_barra:.1f}"'
                f' height="{altura_barra:.1f}" rx="{raio:.1f}"'
                f' data-tip="{escape(f"{nome} · {mes} · {_fmt_brl(valor)}")}"/>'
            )
        rotulos.append(f'<text class="axis" x="{centro:.1f}" y="{alt - 12}" text-anchor="middle">{mes}</text>')

    return f"""<svg class="chart" viewBox="0 0 {largura} {alt}" role="img"
     aria-label="Receitas e despesas por mês">
  {"".join(grade)}
  <line class="baseline" x1="{pad_e}" y1="{base:.1f}" x2="{largura - pad_d}" y2="{base:.1f}"/>
  {"".join(barras)}
  {"".join(rotulos)}
</svg>"""


def area_projecao_aportes(evolucao: list[dict], altura: int = 220) -> str:
    """Projeção de acúmulo: quanto é dinheiro seu e quanto é juro.

    Duas séries empilhadas — o investido embaixo, o rendimento por cima —
    porque a pergunta que o gráfico responde é "quanto disso o juro fez".
    """
    if len(evolucao) < 2:
        return _vazio("Informe um aporte e um prazo pra ver a projeção.", 140)

    largura, alt = 760, altura
    pad_e, pad_d, pad_t, pad_b = 66, 16, 18, 30
    plot_l = largura - pad_e - pad_d
    plot_a = alt - pad_t - pad_b

    saldos = [p["saldo"] for p in evolucao]
    lo, hi, passo = _escala_agradavel(0, max(saldos))

    def x(i: int) -> float:
        return pad_e + (plot_l * i / (len(evolucao) - 1))

    def y(v: float) -> float:
        return pad_t + plot_a - ((v - lo) / (hi - lo) * plot_a)

    base = y(lo)
    p_saldo = [(x(i), y(p["saldo"])) for i, p in enumerate(evolucao)]
    p_investido = [(x(i), y(p["investido"])) for i, p in enumerate(evolucao)]

    def _traco(pontos):
        return " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pontos))

    area_saldo = f"{_traco(p_saldo)} L{p_saldo[-1][0]:.1f},{base:.1f} L{p_saldo[0][0]:.1f},{base:.1f} Z"
    area_investido = f"{_traco(p_investido)} L{p_investido[-1][0]:.1f},{base:.1f} L{p_investido[0][0]:.1f},{base:.1f} Z"

    grade = []
    v = lo
    while v <= hi + 1e-6:
        gy = y(v)
        grade.append(
            f'<line class="grid" x1="{pad_e}" y1="{gy:.1f}" x2="{largura - pad_d}" y2="{gy:.1f}"/>'
            f'<text class="axis" x="{pad_e - 10}" y="{gy + 4:.1f}" text-anchor="end">{_fmt_curto(v)}</text>'
        )
        v += passo

    marcas, rotulos = [], []
    passo_rotulo = max(1, len(evolucao) // 8)
    for i, (p, (px, py)) in enumerate(zip(evolucao, p_saldo)):
        rendimento = p["saldo"] - p["investido"]
        tip = (f"mês {p['mes']} · total {_fmt_brl(p['saldo'])} · "
               f"seu {_fmt_brl(p['investido'])} · juro {_fmt_brl(rendimento)}")
        marcas.append(f'<circle class="dot dot-quiet" cx="{px:.1f}" cy="{py:.1f}" r="8" data-tip="{escape(tip)}"/>')
        if i % passo_rotulo == 0 or i == len(evolucao) - 1:
            rotulos.append(f'<text class="axis" x="{px:.1f}" y="{alt - 10}" text-anchor="middle">{p["mes"]}</text>')

    return f"""<svg class="chart" viewBox="0 0 {largura} {alt}" role="img"
     aria-label="Projeção do valor acumulado, separando aportes de rendimento">
  <defs>
    <linearGradient id="fill-total" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="var(--series-3)" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="var(--series-3)" stop-opacity="0.04"/>
    </linearGradient>
    <linearGradient id="fill-aporte" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="var(--series-1)" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="var(--series-1)" stop-opacity="0.08"/>
    </linearGradient>
  </defs>
  {"".join(grade)}
  <path d="{area_saldo}" fill="url(#fill-total)"/>
  <path d="{area_investido}" fill="url(#fill-aporte)"/>
  <line class="baseline" x1="{pad_e}" y1="{base:.1f}" x2="{largura - pad_d}" y2="{base:.1f}"/>
  <path class="line line-terceira" d="{_traco(p_saldo)}"/>
  <path class="line line-pos" d="{_traco(p_investido)}"/>
  {"".join(marcas)}
  {"".join(rotulos)}
</svg>"""


def barras_cronograma(parcelas: list[dict], altura: int = 200) -> str:
    """Cronograma de aportes: uma barra por mês, mostrando o valor variando."""
    if not parcelas:
        return _vazio("Defina um prazo pra gerar o cronograma.", 140)

    largura, alt = 760, altura
    pad_e, pad_d, pad_t, pad_b = 66, 16, 18, 34
    plot_l = largura - pad_e - pad_d
    plot_a = alt - pad_t - pad_b

    valores = [p["valor"] for p in parcelas]
    lo, hi, passo = _escala_agradavel(0, max(valores))

    def y(v: float) -> float:
        return pad_t + plot_a - ((v - lo) / (hi - lo) * plot_a)

    grade = []
    v = lo
    while v <= hi + 1e-6:
        gy = y(v)
        grade.append(
            f'<line class="grid" x1="{pad_e}" y1="{gy:.1f}" x2="{largura - pad_d}" y2="{gy:.1f}"/>'
            f'<text class="axis" x="{pad_e - 10}" y="{gy + 4:.1f}" text-anchor="end">{_fmt_curto(v)}</text>'
        )
        v += passo

    base = y(lo)
    largura_col = plot_l / len(parcelas)
    largura_barra = min(largura_col - 4, 30)
    barras, rotulos = [], []
    passo_rotulo = max(1, len(parcelas) // 10)

    for i, p in enumerate(parcelas):
        centro = pad_e + largura_col * (i + 0.5)
        altura_barra = max(base - y(p["valor"]), 0)
        raio = min(4, largura_barra / 2, altura_barra) if altura_barra > 0 else 0
        tip = f"{p['rotulo']} · {_fmt_brl(p['valor'])} · acumulado {_fmt_brl(p['acumulado'])} ({p['pct_meta']:.0f}%)"
        barras.append(
            f'<rect class="bar bar-ouro" x="{centro - largura_barra / 2:.1f}" y="{y(p["valor"]):.1f}"'
            f' width="{largura_barra:.1f}" height="{altura_barra:.1f}" rx="{raio:.1f}"'
            f' data-tip="{escape(tip)}"/>'
        )
        if i % passo_rotulo == 0 or i == len(parcelas) - 1:
            rotulos.append(
                f'<text class="axis" x="{centro:.1f}" y="{alt - 12}" text-anchor="middle">{_rotulo_mes(p["data"])}</text>'
            )

    return f"""<svg class="chart" viewBox="0 0 {largura} {alt}" role="img"
     aria-label="Valor do aporte em cada mês do plano">
  {"".join(grade)}
  <line class="baseline" x1="{pad_e}" y1="{base:.1f}" x2="{largura - pad_d}" y2="{base:.1f}"/>
  {"".join(barras)}
  {"".join(rotulos)}
</svg>"""


def barras_categorias(categorias: list[tuple[str, float]], altura_linha: int = 34) -> str:
    """Gastos por categoria: magnitude numa série só, então uma cor só."""
    if not categorias:
        return _vazio("Nenhuma despesa lançada neste mês.", 160)

    categorias = sorted(categorias, key=lambda c: -c[1])[:8]
    maximo = max(v for _, v in categorias) or 1
    total = sum(v for _, v in categorias)

    linhas = []
    for nome, valor in categorias:
        pct = valor / maximo * 100
        share = valor / total * 100 if total else 0
        linhas.append(f"""<div class="cat-row" data-tip="{escape(f'{nome} · {_fmt_brl(valor)} · {share:.0f}% do mês')}">
      <span class="cat-nome">{escape(nome)}</span>
      <span class="cat-track"><span class="cat-fill" style="width:{pct:.1f}%"></span></span>
      <span class="cat-valor">{_fmt_brl(valor)}</span>
    </div>""")

    return f'<div class="cat-chart">{"".join(linhas)}</div>'


def sparkline(
    valores: list[float],
    largura: int = 132,
    altura: int = 34,
    subir_e_bom: bool = True,
) -> str:
    """Micro-tendência pro cartão de KPI. Sem eixo, sem rótulo — só a forma.

    `subir_e_bom=False` inverte a cor: numa série de dívida, cair é o
    resultado desejado, então a curva descendo tem que ficar verde.
    """
    if len(valores) < 2:
        return ""

    lo, hi = min(valores), max(valores)
    if hi - lo < 1e-9:
        hi = lo + 1

    passo_x = largura / (len(valores) - 1)
    pontos = [
        (i * passo_x, altura - 3 - ((v - lo) / (hi - lo) * (altura - 6)))
        for i, v in enumerate(valores)
    ]
    linha = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pontos))
    subindo = valores[-1] >= valores[0]
    favoravel = subindo if subir_e_bom else not subindo

    return f"""<svg class="spark {'spark-up' if favoravel else 'spark-down'}" viewBox="0 0 {largura} {altura}"
     preserveAspectRatio="none" aria-hidden="true">
  <path d="{linha}"/>
  <circle cx="{pontos[-1][0]:.1f}" cy="{pontos[-1][1]:.1f}" r="2.5"/>
</svg>"""

"""Automações que rodam sozinhas, sem você precisar clicar em nada.

Três coisas que o sistema faz por conta própria a cada acesso:

1. **Capitaliza os juros** de cada dívida ativa, um mês por vez, do último mês
   já aplicado até o mês corrente. É o que faz a dívida crescer sozinha na
   tela como cresce na vida real — inclusive nos casos de amortização
   negativa, em que ela cresce mesmo você pagando o mínimo.
2. **Lança as recorrências** (salário, aluguel, assinaturas) do mês, pra você
   não redigitar as mesmas linhas todo dia 5.
3. **Grava o snapshot** do patrimônio do mês, que é o que alimenta o gráfico
   de evolução.

Tudo é idempotente por competência mensal: rodar dez vezes no mesmo dia tem o
mesmo efeito que rodar uma.
"""

from __future__ import annotations

import calendar
import datetime as dt

from sqlalchemy.orm import Session

from app.models import Divida, OutroAtivo, Recorrencia, ReservaConta, Snapshot, Transacao


def competencia(data: dt.date) -> dt.date:
    """Normaliza uma data pro dia 1 do seu mês."""
    return data.replace(day=1)


def proxima_competencia(data: dt.date) -> dt.date:
    return competencia(data) + dt.timedelta(days=32)


def _avanca_mes(data: dt.date) -> dt.date:
    return competencia(competencia(data) + dt.timedelta(days=32))


def range_do_mes(data: dt.date) -> tuple[dt.date, dt.date]:
    inicio = competencia(data)
    ultimo_dia = calendar.monthrange(inicio.year, inicio.month)[1]
    return inicio, inicio.replace(day=ultimo_dia)


def _dia_valido(ano: int, mes: int, dia: int) -> dt.date:
    """Ajusta dia 31 pra meses curtos (fevereiro não tem dia 31)."""
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return dt.date(ano, mes, min(dia, ultimo_dia))


def aplicar_juros(db: Session, hoje: dt.date) -> int:
    """Capitaliza juros mês a mês até o mês corrente. Retorna quantos meses aplicou."""
    mes_atual = competencia(hoje)
    meses_aplicados = 0

    for divida in db.query(Divida).filter(Divida.ativa.is_(True)).all():
        if divida.taxa_mensal <= 0:
            divida.juros_aplicados_ate = mes_atual
            continue

        # Dívida recém-cadastrada: o saldo informado já é o de hoje, então o
        # mês corrente conta como aplicado — não retroagimos juros.
        if divida.juros_aplicados_ate is None:
            divida.juros_aplicados_ate = mes_atual
            continue

        cursor = competencia(divida.juros_aplicados_ate)
        while cursor < mes_atual and divida.saldo_devedor > 0.01:
            cursor = _avanca_mes(cursor)
            divida.saldo_devedor += divida.saldo_devedor * divida.taxa_mensal
            meses_aplicados += 1
        divida.juros_aplicados_ate = mes_atual

    if meses_aplicados:
        db.commit()
    return meses_aplicados


def lancar_recorrencias(db: Session, hoje: dt.date) -> int:
    """Materializa as transações recorrentes de cada mês pendente. Retorna quantas criou."""
    mes_atual = competencia(hoje)
    criadas = 0

    for rec in db.query(Recorrencia).filter(Recorrencia.ativa.is_(True)).all():
        # Sem histórico, começa no mês corrente (não inventa passado).
        cursor = competencia(rec.ultimo_lancamento) if rec.ultimo_lancamento else None

        if cursor is None:
            alvo = mes_atual
            data = _dia_valido(alvo.year, alvo.month, rec.dia_do_mes)
            db.add(Transacao(
                tipo=rec.tipo,
                categoria=rec.categoria,
                descricao=rec.descricao,
                valor=rec.valor,
                data=data,
                is_fixo=rec.is_fixo,
            ))
            rec.ultimo_lancamento = alvo
            criadas += 1
            continue

        while cursor < mes_atual:
            cursor = _avanca_mes(cursor)
            data = _dia_valido(cursor.year, cursor.month, rec.dia_do_mes)
            db.add(Transacao(
                tipo=rec.tipo,
                categoria=rec.categoria,
                descricao=rec.descricao,
                valor=rec.valor,
                data=data,
                is_fixo=rec.is_fixo,
            ))
            rec.ultimo_lancamento = cursor
            criadas += 1

    if criadas:
        db.commit()
    return criadas


def gravar_snapshot(db: Session, hoje: dt.date) -> Snapshot:
    """Cria (ou atualiza) a foto do patrimônio do mês corrente."""
    mes_atual = competencia(hoje)
    inicio, fim = range_do_mes(hoje)

    total_reservas = sum(r.saldo for r in db.query(ReservaConta).all())
    outros = sum(a.valor for a in db.query(OutroAtivo).all())
    dividas = db.query(Divida).filter(Divida.ativa.is_(True)).all()
    total_dividas = sum(d.saldo_devedor for d in dividas)
    custo_divida = sum(d.saldo_devedor * d.taxa_mensal for d in dividas)

    transacoes = db.query(Transacao).filter(Transacao.data >= inicio, Transacao.data <= fim).all()
    receitas = sum(t.valor for t in transacoes if t.tipo == "receita")
    despesas = sum(t.valor for t in transacoes if t.tipo == "despesa")

    snapshot = db.query(Snapshot).filter(Snapshot.competencia == mes_atual).first()
    if snapshot is None:
        snapshot = Snapshot(competencia=mes_atual)
        db.add(snapshot)

    snapshot.patrimonio_liquido = round(total_reservas + outros - total_dividas, 2)
    snapshot.total_reservas = round(total_reservas, 2)
    snapshot.total_dividas = round(total_dividas, 2)
    snapshot.custo_divida = round(custo_divida, 2)
    snapshot.receitas = round(receitas, 2)
    snapshot.despesas = round(despesas, 2)
    snapshot.atualizado_em = dt.datetime.utcnow()

    db.commit()
    return snapshot


def rodar_automacoes(db: Session, hoje: dt.date | None = None) -> dict:
    """Ponto de entrada único, chamado no carregamento das telas."""
    hoje = hoje or dt.date.today()
    meses_juros = aplicar_juros(db, hoje)
    recorrencias = lancar_recorrencias(db, hoje)
    gravar_snapshot(db, hoje)
    return {"meses_juros_aplicados": meses_juros, "recorrencias_lancadas": recorrencias}

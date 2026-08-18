import datetime as dt

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)


class Divida(Base):
    __tablename__ = "dividas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    credor: Mapped[str] = mapped_column(String(120), default="")
    saldo_devedor: Mapped[float] = mapped_column(Float, default=0.0)
    taxa_mensal: Mapped[float] = mapped_column(Float, default=0.0)  # decimal, ex 0.045 = 4,5% a.m.
    parcela_minima: Mapped[float] = mapped_column(Float, default=0.0)
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=1)
    tipo: Mapped[str] = mapped_column(String(30), default="outro")  # rotativo, parcelado, emprestimo, consignado, outro
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    # Competência (dia 1 do mês) até a qual os juros já foram capitalizados.
    # A automação usa isso pra nunca cobrar o mesmo mês duas vezes.
    juros_aplicados_ate: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow)

    pagamentos: Mapped[list["PagamentoDivida"]] = relationship(back_populates="divida", cascade="all, delete-orphan")


class PagamentoDivida(Base):
    __tablename__ = "pagamentos_divida"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    divida_id: Mapped[int] = mapped_column(ForeignKey("dividas.id"))
    valor: Mapped[float] = mapped_column(Float)
    data: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    observacao: Mapped[str] = mapped_column(String(255), default="")

    divida: Mapped["Divida"] = relationship(back_populates="pagamentos")


class ReservaConta(Base):
    __tablename__ = "reservas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(30), unique=True)  # antifogo, emergencia, carro, outro
    nome: Mapped[str] = mapped_column(String(120))
    saldo: Mapped[float] = mapped_column(Float, default=0.0)
    meta_valor: Mapped[float] = mapped_column(Float, default=0.0)

    movimentos: Mapped[list["MovimentoReserva"]] = relationship(back_populates="reserva", cascade="all, delete-orphan")


class MovimentoReserva(Base):
    __tablename__ = "movimentos_reserva"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserva_id: Mapped[int] = mapped_column(ForeignKey("reservas.id"))
    tipo: Mapped[str] = mapped_column(String(10))  # aporte, resgate
    valor: Mapped[float] = mapped_column(Float)
    data: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    observacao: Mapped[str] = mapped_column(String(255), default="")

    reserva: Mapped["ReservaConta"] = relationship(back_populates="movimentos")


class CartaoCredito(Base):
    __tablename__ = "cartoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    banco: Mapped[str] = mapped_column(String(120), default="")
    limite: Mapped[float] = mapped_column(Float, default=0.0)
    dia_fechamento: Mapped[int] = mapped_column(Integer, default=1)
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=10)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Transacao(Base):
    __tablename__ = "transacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10))  # receita, despesa
    categoria: Mapped[str] = mapped_column(String(60))
    descricao: Mapped[str] = mapped_column(String(255), default="")
    valor: Mapped[float] = mapped_column(Float)
    data: Mapped[dt.date] = mapped_column(Date, default=dt.date.today)
    is_fixo: Mapped[bool] = mapped_column(Boolean, default=False)
    cartao_id: Mapped[int | None] = mapped_column(ForeignKey("cartoes.id"), nullable=True)
    parcela_atual: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parcela_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compra_grupo_id: Mapped[str | None] = mapped_column(String(40), nullable=True)

    cartao: Mapped["CartaoCredito | None"] = relationship()


class Meta(Base):
    __tablename__ = "metas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(30), default="outro")  # reserva_emergencia, carro, outro
    valor_alvo: Mapped[float] = mapped_column(Float, default=0.0)
    data_alvo: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    reserva_vinculada_id: Mapped[int | None] = mapped_column(ForeignKey("reservas.id"), nullable=True)
    concluida: Mapped[bool] = mapped_column(Boolean, default=False)
    # Como distribuir os aportes até o prazo (ver app/planos.py).
    estrategia_aporte: Mapped[str] = mapped_column(String(20), default="constante")
    intensidade: Mapped[float] = mapped_column(Float, default=0.5)

    reserva_vinculada: Mapped["ReservaConta | None"] = relationship()


class OutroAtivo(Base):
    """Ativos fora das reservas (ex: investimentos, saldo em conta) contados no patrimônio líquido."""

    __tablename__ = "outros_ativos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    valor: Mapped[float] = mapped_column(Float, default=0.0)


class Recorrencia(Base):
    """Receita ou despesa que se repete todo mês.

    Cadastra uma vez; a automação lança a transação do mês sozinha, então o
    salário e as contas fixas não precisam ser digitados de novo toda vez.
    """

    __tablename__ = "recorrencias"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10))  # receita, despesa
    categoria: Mapped[str] = mapped_column(String(60))
    descricao: Mapped[str] = mapped_column(String(255), default="")
    valor: Mapped[float] = mapped_column(Float, default=0.0)
    dia_do_mes: Mapped[int] = mapped_column(Integer, default=1)
    is_fixo: Mapped[bool] = mapped_column(Boolean, default=True)
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    # Competência (dia 1) do último mês já lançado.
    ultimo_lancamento: Mapped[dt.date | None] = mapped_column(Date, nullable=True)


class Snapshot(Base):
    """Foto mensal do patrimônio, gravada automaticamente.

    É o que alimenta o gráfico de evolução — sem isso o sistema só saberia
    dizer onde você está hoje, nunca se a curva está subindo.
    """

    __tablename__ = "snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    competencia: Mapped[dt.date] = mapped_column(Date, unique=True, index=True)  # sempre dia 1
    patrimonio_liquido: Mapped[float] = mapped_column(Float, default=0.0)
    total_reservas: Mapped[float] = mapped_column(Float, default=0.0)
    total_dividas: Mapped[float] = mapped_column(Float, default=0.0)
    custo_divida: Mapped[float] = mapped_column(Float, default=0.0)
    receitas: Mapped[float] = mapped_column(Float, default=0.0)
    despesas: Mapped[float] = mapped_column(Float, default=0.0)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow)

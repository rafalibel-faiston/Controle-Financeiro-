# Controle Financeiro — dívida + reserva em paralelo

Sistema pessoal de controle financeiro baseado no método **dívida + reserva em
paralelo**: detecta automaticamente em qual fase você está (antifogo →
matando dívida cara → reserva de emergência → meta carro) e sugere como
dividir o excedente do mês, sem você precisar decidir isso no impulso.

Stack: FastAPI + SQLAlchemy + PostgreSQL (SQLite em desenvolvimento local),
templates server-side (Jinja2), zero build de frontend — um único serviço
pra rodar no Railway.

## O que o sistema controla

- **Dashboard** com os 4 números que importam: patrimônio líquido, taxa de
  poupança, custo da dívida por mês e meses de pista (reserva ÷ custo fixo).
- **Dívidas**: cadastro com taxa mensal, parcela mínima, tipo (rotativo,
  empréstimo, consignado...); alerta automático de **amortização negativa**;
  simulador de quitação pelo **método avalanche** (maior taxa primeiro).
- **Transações**: receitas e despesas por categoria, mês a mês, com flag de
  "gasto fixo" (usado pro cálculo de meses de pista).
- **Reservas**: antifogo (R$ 1.000), reserva de emergência, meta carro e
  outras — com aportes, resgates e meta de valor.
- **Metas**: prazo e valor alvo, vinculadas a uma reserva.
- **Cartões de crédito**: limite, fechamento/vencimento, compras parceladas
  (gera as parcelas futuras automaticamente), fatura do mês e comprometido
  futuro.

A fase e a sugestão de alocação (% do excedente pra dívida vs. reserva) são
recalculadas a cada carregamento do dashboard, direto dos dados cadastrados —
não é um valor que você define manualmente.

## Rodando localmente

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edite ADMIN_USERNAME / ADMIN_PASSWORD / SECRET_KEY
uvicorn app.main:app --reload
```

Abre em `http://localhost:8000`. Sem `DATABASE_URL` definido, o app usa
SQLite (`controle_financeiro.db`, ignorado pelo git). No primeiro start, um
usuário admin é criado com as credenciais de `ADMIN_USERNAME`/`ADMIN_PASSWORD`
do `.env` (ou `admin` / `mudeisso123` se você não configurar nada — troque
isso antes de colocar o sistema online).

## Deploy no Railway

1. Crie um novo projeto no Railway e conecte este repositório.
2. Adicione o plugin **PostgreSQL** ao projeto — o Railway injeta a variável
   `DATABASE_URL` automaticamente no serviço da aplicação.
3. Configure as variáveis de ambiente do serviço (Settings → Variables):
   - `SECRET_KEY` — valor aleatório (`openssl rand -hex 32`)
   - `ADMIN_USERNAME` / `ADMIN_PASSWORD` — suas credenciais de login
   - `MESES_ALVO_EMERGENCIA` — opcional, padrão `4`
4. O Railway detecta o `Dockerfile` (ou `railway.json`) e faz o build/deploy
   automaticamente. O app sobe escutando na porta de `$PORT`, como o Railway
   exige.
5. Na primeira subida, as tabelas são criadas automaticamente e o usuário
   admin é semeado no banco Postgres.

Não há ferramenta de migração (Alembic) configurada — o schema é criado via
`create_all` no startup. Se você alterar `app/models.py` depois de já ter
dados em produção, vai precisar migrar manualmente (adicionar Alembic é o
próximo passo natural se o schema começar a mudar com frequência).

## Estrutura

```
app/
  main.py         # monta o FastAPI, middleware de sessão, filtros Jinja, seed
  config.py       # variáveis de ambiente
  database.py     # engine/sessão SQLAlchemy
  models.py       # tabelas: dívidas, transações, reservas, metas, cartões...
  engine.py       # motor de cálculo: fases, avalanche, KPIs
  security.py     # hash de senha, autenticação, seed do usuário admin
  deps.py         # dependency de login obrigatório
  routers/        # uma rota por domínio (dividas, transacoes, reservas...)
  templates/       # HTML server-side (Jinja2)
  static/          # CSS
```

## O método, resumido

Veja o documento original (`método-dívida-reserva-paralelo.md`, se mantido
no repo, ou a conversa que originou este projeto) para o racional completo:
diagnóstico de dívidas, avalanche vs. bola de neve, amortização negativa,
portabilidade/consignado, e a lógica de alocação por fase.

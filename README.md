# Cofre — controle financeiro

Sistema pessoal de controle financeiro baseado no método **dívida + reserva em
paralelo**: em vez de você decidir todo mês no impulso, ele detecta em qual fase
você está (antifogo → matar dívida cara → reserva de emergência → carro) e diz
exatamente quanto do que sobrou vai pra cada lado — com um botão pra executar.

Stack: FastAPI + SQLAlchemy + PostgreSQL (SQLite em desenvolvimento), páginas
renderizadas no servidor com Jinja2, gráficos em SVG gerados em Python. Um
serviço só, sem build de frontend e sem dependência de CDN — sobe no Railway
com um `git push`.

## O que ele faz sozinho

Esta é a parte que importa: o sistema trabalha entre os seus acessos.

- **Capitaliza os juros** de cada dívida, um mês por vez, sem você lançar nada.
  A dívida cresce na tela como cresce na vida real — inclusive quando os juros
  superam a parcela mínima e ela aumenta mesmo com você pagando em dia.
- **Lança as recorrências** (salário, aluguel, assinaturas). Cadastra uma vez;
  o lançamento do mês aparece sozinho na virada.
- **Grava o histórico do patrimônio** todo mês, que é o que alimenta a curva de
  evolução — sem isso o sistema só saberia dizer onde você está hoje, nunca se
  a curva está subindo.
- **Detecta a fase** pelo estado real dos dados e calcula o split do excedente.
- **Gera os alertas** por conta própria: dívida em amortização negativa, mês no
  vermelho, fatura de cartão comendo a renda, reserva abaixo do alvo.
- **Aplica o plano do mês num clique**: registra o pagamento na dívida mais cara
  e o aporte na reserva certa de uma vez. Se o alvo da fase já foi atingido, o
  excedente transborda pra dívida em vez de encher demais o colchão.

## Registrar um gasto custa uma frase

Uma barra fixa em todas as telas aceita texto livre e monta o lançamento
sozinha — sem escolher tipo, sem abrir select de categoria, sem preencher data:

```
mercado 45,90        → despesa · alimentação · R$ 45,90 · hoje
R$ 1.200 aluguel     → despesa · moradia · R$ 1.200,00
uber 23              → despesa · transporte · R$ 23,00
+900 freela          → receita · freela · R$ 900,00
recebi 900 do freela → receita · freela · R$ 900,00
```

A tecla `/` põe o cursor no campo de qualquer lugar do app. Gastos que se
repetem viram botão de um toque na tela de lançamentos, com o último valor
usado. O formulário completo continua ali para quando você precisar de data
diferente, gasto fixo ou vínculo com cartão.

## Metas que calculam o quanto

Cada meta responde sozinha "quanto preciso guardar por mês": pega o valor
alvo, desconta o que já existe na reserva vinculada, divide pelos meses até o
prazo e compara com o **ritmo real** dos seus aportes dos últimos 3 meses.
Daí sai o status — no ritmo, abaixo do ritmo, prazo vencido — e o déficit
mensal exato quando você está atrás. Sem prazo definido, ele inverte a conta e
estima a data de chegada pelo ritmo atual.

### Plano de aporte com valor diferente por mês

Guardar o mesmo valor todo mês é o mais simples, mas não serve pra todo mundo.
Cada meta pode seguir uma de cinco estratégias, e todas somam exatamente o que
falta — o que muda é onde o esforço pesa:

| Estratégia | Como distribui | Pra quem |
|---|---|---|
| **Valor fixo** | o mesmo todo mês | renda estável |
| **Escada crescente** | começa leve e sobe | quem está apertado agora e espera folgar |
| **Escada decrescente** | começa pesado e alivia | aproveitar o gás inicial |
| **Desafio dos degraus** | 1, 2, 3… em degraus | quem se motiva com jogo (as 52 semanas em versão mensal) |
| **Porcentagem da renda** | fatia fixa do que entrar | renda variável |

A inclinação da escada é ajustável, e a tela mostra o cronograma mês a mês com
valor, acumulado e % da meta, além de uma tabela comparando as cinco lado a lado.

### De onde tirar o dinheiro

Junto das metas, o sistema gera sugestões calculadas nos seus números — não
conselho genérico. Cada uma vem com quanto libera por mês: separar no dia do
salário, cortar 10% do variável, atacar a maior categoria controlável,
arredondar gastos pra cima, travar uma porcentagem em vez de um valor, e onde
deixar a reserva guardada.

## Simuladores

Cinco simulações, todas com os parâmetros na URL — cada cenário vira um link
que dá pra salvar:

1. **Quanto meu dinheiro vira** — aportes ao longo do tempo, separando o que é
   seu do que o juro fez, já **descontando o IR** pela tabela regressiva.
2. **Quanto guardar por mês** — valor alvo e prazo viram aporte mensal, com e
   sem rendimento.
3. **Quanto tempo até lá** — o inverso: aporte e alvo viram prazo.
4. **Abater dívida ou investir** — abater dívida é um investimento que rende a
   taxa da dívida, livre de imposto e risco. A conta mostra quem ganha e por quanto.
5. **Carro: à vista × financiado × consórcio** — inclui o **custo de posse**
   (IPVA, seguro, manutenção, combustível), que quase ninguém soma.

As taxas convertem de ano pra mês com juro composto, não dividindo por 12 — é o
erro que faz 440% a.a. virar "36,7% a.m." e subestimar o rotativo pela metade.

## O que você controla

- **Painel** — patrimônio líquido em destaque com a variação do mês, os 4
  números do método (patrimônio, taxa de poupança, custo da dívida, meses de
  pista), curva de evolução, entradas × saídas e gastos por categoria.
- **Dívidas** — cadastro com taxa e parcela mínima, ordem de ataque por taxa,
  alerta de amortização negativa, simulador de quitação pelo método avalanche e
  uma tabela de sensibilidade mostrando o que cada R$ 300 a mais por mês economiza.
- **Lançamentos** — receitas e despesas por categoria, marcação de gasto fixo.
- **Recorrências** — o que se repete todo mês, lançado automaticamente.
- **Reservas** — antifogo, emergência, carro e outras, com aportes e resgates.
- **Metas** — valor alvo e prazo, com progresso vindo da reserva vinculada.
- **Cartões** — limite, fatura do mês, comprometido futuro e compra parcelada
  que gera todas as parcelas de uma vez.

## Rodando local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # ajuste ADMIN_USERNAME, ADMIN_PASSWORD e SECRET_KEY
uvicorn app.main:app --reload
```

Abre em `http://localhost:8000`. Sem `DATABASE_URL`, usa SQLite
(`controle_financeiro.db`, fora do git). No primeiro start o usuário admin é
criado com as credenciais do `.env`.

## Deploy no Railway

1. Crie o projeto e conecte este repositório.
2. Adicione o plugin **PostgreSQL** — o Railway injeta `DATABASE_URL` sozinho.
3. Configure as variáveis do serviço:
   - `SECRET_KEY` — valor aleatório (`openssl rand -hex 32`)
   - `ADMIN_USERNAME` / `ADMIN_PASSWORD` — seu login
   - `MESES_ALVO_EMERGENCIA` — opcional, padrão `4`
4. O `Dockerfile` é detectado automaticamente; o app escuta em `$PORT`.
5. Na primeira subida as tabelas são criadas e o admin é semeado.

Healthcheck em `/health`.

### Sobre migrações

Não há Alembic. O schema é criado com `create_all` e o módulo
`app/schema_sync.py` adiciona colunas novas que apareçam no modelo depois que o
banco já existe (só adiciona — não renomeia, não muda tipo, não remove). Isso
cobre a evolução normal do projeto; se o schema começar a mudar de forma
destrutiva, aí vale adotar Alembic.

## Estrutura

```
app/
  main.py         # monta o FastAPI, sessão, filtros de formatação, seed
  config.py       # variáveis de ambiente
  database.py     # engine e sessão do SQLAlchemy
  schema_sync.py  # adiciona colunas faltantes sem ferramenta de migração
  models.py       # dívidas, transações, reservas, metas, cartões, recorrências, snapshots
  engine.py       # o método: fases, avalanche, KPIs, insights, alocação
  automation.py   # juros, recorrências e snapshots que rodam sozinhos
  charts.py       # gráficos SVG gerados no servidor
  security.py     # hash de senha e autenticação
  deps.py         # dependency de login obrigatório
  routers/        # uma rota por domínio
  templates/      # HTML (Jinja2)
  static/         # CSS e o JS de tooltip/tema
```

## Design

Tema "Cofre": fundo tinta-café quente, papel creme, acento dourado, serifa
(Fraunces) nos números que importam e grotesca (Archivo) nos dados. Modo claro
e escuro com alternância persistida no navegador.

A paleta dos gráficos foi validada com o verificador da skill de dataviz —
separação sob daltonismo (ΔE ≥ 8 em deuteranopia) e contraste ≥ 3:1 contra as
superfícies reais de cada tema, nos dois modos.

## O método

O documento completo — diagnóstico, avalanche vs. bola de neve, amortização
negativa, portabilidade e consignado, a regra de alocação por fase e os 4
números — está em [`docs/metodo.md`](docs/metodo.md).

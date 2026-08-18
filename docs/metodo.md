# Método — dívida + reserva em paralelo

> Contexto: 22 anos, algumas dívidas, meta de reserva e carro. Estratégia escolhida:
> quitar dívida e construir reserva **ao mesmo tempo**, sem zerar uma pra fazer a outra.
>
> Não sou consultor financeiro. Isso aqui é estrutura de decisão e matemática, não
> recomendação de investimento. As taxas que você tem no seu contrato mandam mais que
> qualquer regra geral abaixo.

---

## Primeiro: você não está atrasado

Aos 22, com emprego formal, stack técnica e projeto de IA rodando, você está à frente
da maioria. "Atrasado" comparado a quem? A referência que circula (casa aos 25, carro
quitado aos 27) é de uma geração com outro custo de moradia e outra taxa de juros.
O que importa é a **direção da curva**, não o ponto onde ela está hoje.

Dito isso, dívida cara é uma emergência real e merece pressa. As duas coisas convivem.

---

## As 5 fases, em ordem

### Fase 0 — Diagnóstico (1 dia, faz antes de tudo)

Lista tudo numa tabela. Sem isso o resto é chute:

| Dívida | Credor | Saldo devedor | Taxa % a.m. | Parcela mínima | Vencimento |
|---|---|---|---|---|---|

Onde achar a taxa real:
- **Fatura do cartão** — o rotativo aparece como "juros rotativo % a.m." na fatura.
- **Contrato de empréstimo** — procure o **CET** (Custo Efetivo Total), não a "taxa
  nominal". CET inclui IOF, tarifa e seguro.
- **Registrato do Banco Central** (registrato.bcb.gov.br) — relatório gratuito com
  **todas** as dívidas em seu nome, inclusive as que você esqueceu. Faz esse relatório.

### Fase 1 — Reserva mínima de segurança: R$ 1.000

Antes de acelerar dívida. Motivo: sem nenhum colchão, o primeiro imprevisto (pneu,
dentista, celular) volta pro cartão a 15% a.m. e desfaz meses de esforço. R$ 1.000 não
é reserva de emergência de verdade — é **antifogo**, só pra não recair.

Onde: conta com liquidez diária rendendo CDI (Selic hoje em 14,00% a.a.). Tesouro Selic
ou CDB de liquidez diária a 100%+ do CDI. Nunca em poupança, nunca em investimento com
carência.

### Fase 2 — Matar a dívida cara (método avalanche)

**Ordena por taxa de juros, da maior pra menor.** Paga o mínimo de todas e joga todo o
excedente na de maior taxa. Quando ela zera, a parcela dela vira excedente pra próxima
(efeito bola de neve automático).

Rodei a simulação num cenário-exemplo (rotativo R$ 3.500 a 14% a.m. + empréstimo
R$ 6.000 a 4,5% a.m. + parcelado R$ 1.200 sem juros, excedente de R$ 600/mês):

| Método | Meses até zerar | Juros pagos |
|---|---|---|
| Avalanche (maior taxa primeiro) | 10 | R$ 3.774 |
| Bola de neve (menor saldo primeiro) | 10 | R$ 4.390 |

**Diferença: R$ 616 no bolso, mesmo prazo.** Avalanche ganha. Bola de neve só vale se
você precisa da vitória psicológica de zerar uma linha rápido — e você não precisa, você
vai ter um dashboard mostrando a curva caindo.

**Sensibilidade do excedente** (mesmo cenário, avalanche):

| Excedente/mês | Prazo | Juros pagos |
|---|---|---|
| R$ 300 | 14 meses | R$ 6.013 |
| R$ 600 | 10 meses | R$ 3.774 |
| R$ 900 | 8 meses | R$ 2.838 |
| R$ 1.200 | 7 meses | R$ 2.302 |

Cada R$ 300 a mais por mês corta ~R$ 1.000–2.000 de juros. É o número mais alavancado
da sua vida financeira agora — mais do que qualquer escolha de investimento.

### Fase 2b — O alerta de amortização negativa (crítico)

Se **os juros do mês são maiores que a parcela mínima**, a dívida cresce mesmo você
pagando em dia. No cenário acima, o rotativo tinha juros de R$ 490/mês contra mínimo de
R$ 350 → **crescia R$ 140/mês pagando certinho**.

Pra dimensionar o tamanho disso, rodei o caso extremo: **R$ 5.000 no rotativo a 15% a.m.,
pagando R$ 200 todo mês religiosamente, vira R$ 106.292 em 24 meses.** Não é exagero
retórico, é o resultado da simulação. Dívida nessa condição não se paga, se **renegocia**.

Ordem de ataque:

1. **Sair do rotativo** — o rotativo do cartão está entre 428% e 447% a.a., o que dá
   **15,1% a.m.** em juros compostos. (Cuidado: 440% ÷ 12 = 36,7% está errado; a
   conversão correta é `(1 + 4,405)^(1/12) − 1`.) Aceitar o parcelamento da fatura
   oferecido pelo banco, mesmo a 8% a.m.,
   já corta o custo pela metade. Por regra do BC, o rotativo dura no máximo 1 fatura e
   depois vira parcelamento obrigatório — mas o parcelamento também é caro.
2. **Portabilidade de crédito** — você pode transferir a dívida pra outro banco com taxa
   menor. É direito garantido, o banco atual não pode recusar. Cotar em 3 bancos.
3. **Consignado** (se a Faiston tem convênio) ou **crédito com garantia** — taxas de
   1,5–2,5% a.m. contra 15%. Trocar dívida de 15% por dívida de 2% é o maior ganho
   isolado possível. **Só faz sentido se você quitar a cara de fato** — se pegar o
   consignado e manter o cartão girando, dobrou a dívida.
4. **Feirões de renegociação** (Serasa Limpa Nome, mutirões do Procon/Febraban) — para
   dívida já vencida, descontos de 50–90% são comuns.

**Regra de ouro:** nunca pegue crédito novo antes de ter o comprovante de quitação do
antigo em mãos.

### Fase 3 — Reserva de emergência de verdade: 3 a 6 meses de custo fixo

Só depois que a dívida cara morreu. Com CLT estável, 3 meses já resolve; 6 se você
quiser folga pra trocar de emprego sem pressa. Baseia no **custo fixo mensal**, não na
renda.

Mesmo veículo da Fase 1: liquidez diária, 100%+ do CDI, zero risco.

Essa reserva é o que te dá poder de negociação salarial. Quem tem 6 meses de caixa
recusa proposta ruim.

### Fase 4 — O carro

Aqui a matemática é dura e vale ser honesto:

- **Financiamento de carro em 2026 está entre 1,5% e 2,5% a.m.** (~20–34% a.a.). Num
  carro de R$ 50.000 em 48x, você paga de R$ 20.000 a R$ 30.000 só de juros.
- **Consórcio** não tem juros mas tem taxa de administração (15–25% do valor) e você não
  controla quando é contemplado. Serve pra quem não tem pressa.
- **À vista** economiza os juros inteiros e ainda te dá poder de barganha (5–10% de
  desconto no seminovo).

Recomendação estrutural: **carro é a última fase, e de preferência à vista ou com
entrada grande.** Um seminovo de R$ 35–45k pago à vista aos 24 anos vale mais que um
carro de R$ 70k financiado aos 22 que trava R$ 1.500/mês do seu orçamento por 4 anos.

E some o **custo de posse**, que quase ninguém calcula: IPVA + seguro + manutenção +
combustível + estacionamento roda entre R$ 800 e R$ 1.500/mês. O carro não custa a
parcela, custa a parcela mais isso.

Se o carro for **ferramenta de trabalho** (deslocamento pra cliente, transporte de
equipamento), a conta muda e pode antecipar a fase. Se for conforto/status, não.

---

## A regra de alocação mensal

Depois de pagar custo fixo e os mínimos das dívidas, o que sobra é seu **excedente**.
Divide assim, e o sistema calcula automaticamente:

| Fase | Excedente pra dívida | Excedente pra reserva |
|---|---|---|
| Fase 1 (sem colchão) | 20% | 80% (até bater R$ 1.000) |
| Fase 2 (matando dívida) | 80% | 20% |
| Fase 3 (sem dívida cara) | 0% | 100% |
| Fase 4 (reserva ok) | 0% | 100% (agora é meta carro) |

O sistema deve **detectar a fase automaticamente** pelo estado dos dados e sugerir o
split, não deixar você decidir no impulso todo mês.

---

## Os 4 números que você acompanha (e mais nenhum)

1. **Patrimônio líquido** = tudo que você tem − tudo que você deve. Só esse número
   precisa subir. É o placar do jogo.
2. **Taxa de poupança** = (renda − gastos) / renda. Meta: 20%+ na Fase 2, 30%+ depois.
3. **Custo da dívida** = quanto de juros você paga por mês. Tem que cair até zerar.
4. **Meses de pista** = reserva / custo fixo mensal. De 0 até 6.

Ignora o resto. Rastrear 40 categorias de gasto é como monitorar 40 métricas de infra:
você olha uma semana e abandona.

---

## O que a renda muda mais que o orçamento

Você tem 22 anos, é dev, e está entrando em IA numa empresa que está te dando espaço.
Cortar R$ 200 de streaming e delivery é real, mas é limitado — o teto é o que você gasta.
**Aumentar renda não tem teto.**

O movimento com maior valor esperado nos próximos 24 meses não é economizar melhor, é
consolidar a transição pra engenharia de IA: um pleno de IA/dados no mercado brasileiro
paga substancialmente mais que a operação logística, e o NEXO + os projetos que você já
entregou (Giro, dashboards, skills) são exatamente o portfólio que sustenta essa
conversa. **Esse sistema financeiro que você vai construir entra no mesmo portfólio** —
FastAPI + Postgres + motor de cálculo + deploy é um projeto redondo pra mostrar.

Tratamento sugerido: 12 meses de disciplina no orçamento **enquanto** você fecha a
transição de cargo. As duas alavancas juntas.

---

## Fontes

- [Juro médio do rotativo do cartão sobe a 440,5% ao ano, diz BC — CNN Brasil](https://www.cnnbrasil.com.br/economia/macroeconomia/juro-medio-do-rotativo-do-cartao-de-credito-sobe-a-4405-ao-ano-diz-bc/)
- [Juro do rotativo sobe a 447,7% em abril — Mais Retorno](https://maisretorno.com/portal/juro-do-rotativo-sobe-a-447-7-em-abril-e-o-do-parcelado-e-o-maior-desde-marco-de-2011)
- [Copom reduz a taxa Selic para 14,00% a.a. — Banco Central](https://www.bcb.gov.br/en)
- [Juros do cartão de crédito pesam mais para famílias — Agência Brasil](https://agenciabrasil.ebc.com.br/economia/noticia/2026-03/juros-do-cartao-de-credito-pesam-mais-para-familias-em-fevereiro)

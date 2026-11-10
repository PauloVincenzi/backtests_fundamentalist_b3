# Estudo G — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md`. Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 simulação por cenário.
- **Abordagem**: quant/fatorial (fator valor) — **estudo quant de
  comparação**, não o caminho final do projeto (nº195).
- **Mecanismo**: rotativo, com venda lenta — só vende o que está fora do top
  2N e tem pelo menos 12 meses desde a 1ª compra; paga imposto de ganho de
  capital.
- **Pergunta**: dar tempo à posição (banda de 2N e permanência mínima de 12
  meses) melhora o F, na mesma métrica, no mesmo cenário e no mesmo aporte? E
  isso vem do sinal ou só de girar menos (contra a rotação sorteada com a
  mesma regra)?

## 2. Universo

O mesmo do F: investível pelo critério do NEFIN (nº191), com preço nas três
séries no mês, 1 classe por empresa (nº150), e só as empresas com a métrica
calculável no mês (ver o `METODO.md` do E, seção 2).

## 3. Sinal / regra de decisão

O mesmo do E e do F, sem nenhuma diferença: as 8 métricas na forma de
rendimento (ver o `METODO.md` do E, seção 3); DCF e NAV fora do estudo (o DCF
está no H; o NAV não tem dado — nº222). Do ranking do mês saem dois
conjuntos: o **top N** (N = 10) e a **banda**, o top 2N (= 20); o top N são os
N primeiros da banda. A única diferença para o F é a regra de venda (seção 5).

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Janela 1997-01 a
  2025-12, medida a partir do 1º mês de rodada.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000, 12.000 (o principal),
  36.000 ou 60.000 por ano, dividido pelas rodadas (no `Q`, um quarto por
  rodada; no `M`, um doze avos).
- **Alvo da rodada** = as posições da carteira que estão na banda (top 2N),
  em ordem de ranking, + as melhores do top N que não estão na carteira, até o
  alvo ter N empresas. Se as mantidas na banda já forem N ou mais, o alvo são
  elas, sem nenhuma nova.
- **Caixa da rodada** = aporte + provento creditado (só no `carteira`) + o
  valor das vendas da rodada, já sem corretagem e sem imposto + caixa parado.
- **Peso**: o caixa é dividido em partes iguais entre as empresas do alvo,
  como no F; sem rebalanceamento. Posição fora da banda que ficou na carteira
  (travada ou sem negócio) **não recebe caixa**.
- **Alvo vazio**: nada é comprado e o caixa espera, rendendo CDI.
- **Momento**: sinal e compra no fechamento do mesmo mês.

## 5. Regra de venda

- **Por regra** (`portfolio.RegraVenda(banda=2, permanencia_meses=12)`): na
  rodada, uma posição é vendida **por inteiro**, ao preço do mês, só quando
  as **duas** condições valem:
  1. a empresa está fora do top 2N do ranking do mês;
  2. já se passaram pelo menos 12 meses desde a 1ª compra da posição atual.
  Sem negócio no mês, a venda espera a próxima rodada (nº167).
- **Prazo**: conta do mês da 1ª compra. Aporte adicional ou recompra com a
  posição aberta não reinicia o prazo. Depois de uma venda por inteiro (por
  regra ou por fim de série) ou de uma perda total, uma nova compra reinicia.
  A migração do mesmo papel renomeado (nº180 (a)) não é venda, e o prazo
  segue com o sucessor.
- **Travada**: a posição fora da banda com menos de 12 meses fica na
  carteira, sem caixa novo, e a carteira pode passar de N empresas por causa
  dela. É vendida na 1ª rodada em que as duas condições valerem.
- **Fim da série de preço** (nº180) ignora a trava, como no F: (a) migra; (b)
  vende ao último preço; (c) perda total, com o dinheiro que a base registra (nº298).
- Com o ranking vazio, toda posição está fora da banda: vendem-se as
  destravadas com negócio; as travadas esperam.
- **1997–2000**: o universo tem 14 a 31 empresas por mês, e menos ainda com a
  métrica; o top 20 cobre quase todas, e quase não há venda por regra.

## 6. Dividendos

Os 3 tratamentos do A, como no F: `nenhum` (série `EX_DIVIDENDO`, provento
retirado), `acao` (série `AJUSTADO`, reinvestido na própria ação) e `carteira`
(série `EX_DIVIDENDO`, provento creditado no mês da data-ex e aplicado na 1ª
rodada a partir desse mês, no alvo). Dividendo isento; JCP líquido do IR
retido na fonte (nº188).

## 7. Custos e imposto

- **Imposto de ganho de capital**, como no F (nº48, nº187): 15% sobre o
  resultado líquido das vendas do mês, depois de abater o prejuízo acumulado;
  custo do mês na quota, medido contra o capital do instante da rodada, carteira + aporte (nº227), como a corretagem.
- **`bruto`**: sem custo de transação; **`corretagem`** (nº189/nº190): cada
  venda e cada compra de um ticker na rodada é 1 ordem, inclusive o aporte numa
  posição que já está na carteira; tabela da Bovespa até 1999, R$ 20 em
  2000–2009, R$ 10 em 2010–2018/08, zero depois, mais 5% de ISS. A corretagem
  de compra entra no custo de aquisição, e a de venda reduz o valor de venda.
- O cenário com corretagem roda nos 4 aportes (nº219): com a parte fixa, o
  resultado não é proporcional ao aporte. No bruto, a quota não depende do
  aporte, e o R$ é reescalado.
- Fora do modelo: emolumentos, spread, impacto e custódia.

## 8. Réguas e inferência

- **F na mesma métrica** (`F_<métrica>`): o ranking rotativo com a regra de
  venda do F, rodado dentro do próprio estudo (mesmo dado, cenário e aporte),
  fora da família de testes do G. **G − F** mede o efeito da regra de venda.
- **`ROT_ref` com a regra do G**: o mesmo motor, N, imposto, corretagem e a
  mesma regra de venda, com a ordem do ranking sorteada a cada rodada (o top
  2N de uma ordem aleatória é um sorteio de 2N empresas, e os N primeiros são o
  top N); 500 simulações. Sem ela, o G pareceria melhor só por girar menos.
- **E** (nunca vende), lido de `results/E_ranking_valuation/resumo_cenarios.csv`:
  **G − E**.
- **`A_ref`** (500 simulações), **CDI** e **Ibovespa**; no cenário com
  corretagem, as réguas investíveis, com o custo que a pessoa física pagava
  para ter cada uma (nº219).
- **Inferência** (nº192): o excesso de cada métrica sobre o A, a rotação
  sorteada com a regra do G, o CDI e o F na mesma métrica (o Ibovespa fica como régua descritiva) —
  bootstrap estacionário studentizado, Romano-Wolf entre as 8 métricas do
  cenário e na família global (uma família por aporte), aleatorização contra
  as réguas aleatórias.
- **Cenário principal** (nº219): `Q_carteira_corretagem_a12000`, N = 10 —
  trimestral, dividendo na carteira, com corretagem, R$ 12.000 por ano. O
  resto é robustez.
- **Métricas operacionais**, também para o F: giro anual, negócios, ordens,
  corretagem e imposto pagos, número médio de posições e prazo médio de
  permanência (`operacional.csv`).

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `regra_venda.banda` | k da banda: mantém a posição no top k·N (2) |
| `regra_venda.permanencia_meses` | permanência mínima desde a 1ª compra (12) |
| `regua_f` | roda o F na mesma métrica como régua (`true`) |
| `aliquota_ganho_capital` | alíquota do imposto (0,15) |
| `metricas` | as métricas rodadas |
| `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual` | como no F (o aporte do config é o do nome sem sufixo; a grade está em `config.APORTES`) |
| `seed_base`, `n_sims` | semente e simulações (das réguas; o ranking roda 1) |
| `dedupe_empresa`, `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no A |

A regra está em `portfolio.RegraVenda` e em `simular_carteira_rotativa`; a
escolha da regra por variante, em `estudo.regra_venda_da_variante`.

## 10. Limitações próprias do estudo

- **Uma regra de venda só**: a opção (d) da nº200, com k = 2 e 12 meses
  fixados antes de rodar. Outra regra exige decisão nova, declarada como
  posterior aos resultados.
- **Carteira maior que N**: com posições travadas, a carteira passa de N, e o
  sinal se dilui; a rotação sorteada tem a mesma trava.
- **1997–2000**: com o universo pequeno, o G quase não vende e fica perto do
  E.
- A régua F é a mesma regra do estudo F, e a régua E vem do resultado
  exportado do E (mesma base final).
- As do F: a régua sorteada é uma só para as 8 métricas, no universo do A;
  imposto simplificado; a venda espera o negócio; ranking relativo, sem
  limiar absoluto.
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº200 (as opções do G e a medição
diagnóstica), nº220 (a regra escolhida, as réguas e as hipóteses), nº219 (o
aporte como dimensão de cenário, as réguas investíveis e o cenário
principal), nº218 (auditoria); as do F (nº48–nº49, nº167, nº181, nº187,
nº190) e as do E (nº42–nº47, nº143, nº147, nº161, nº172, nº176, nº179); nº150,
nº180, nº188–nº192, nº195–nº196, nº199.

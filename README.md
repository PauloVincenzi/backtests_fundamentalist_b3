# backtests_fundamentalist_b3

Motor de backtest para estratégias de seleção de carteira no mercado acionário
brasileiro (B3), construído sobre dado fundamentalista point-in-time (sem
viés de antecipação), da Economatica.

## Objetivo

O projeto testa, com dado point-in-time da B3, uma visão de investimento
**fundamentalista**: cada empresa tem um valor justo, estimado individualmente
a partir dos fundamentos dela; compra-se quando o preço está abaixo do valor
justo, com margem de segurança (entre as candidatas, a maior margem, com um
teto contra margens exageradas); vende-se quando a tese se realiza — o preço
alcança o valor justo, ou ele mais um prêmio fixado antes — ou quando ela
quebra (o fundamento piora); e a tese precisa de tempo para amadurecer.

O objetivo é o **fundamentalista sistemático**: essa hipótese executada por
regras fixas e testáveis, medida contra a seleção aleatória, o CDI e o
Ibovespa. A diferença para um estudo quant está na natureza da hipótese, não
nas ferramentas:

| | Hipótese | Decisão |
|---|---|---|
| Quant/fatorial | uma característica prevê o retorno médio de muitas ações | ranking relativo; sempre há um top N |
| Fundamentalista | esta empresa vale V > P; o preço converge para o valor | absoluta, empresa a empresa; pode ficar em caixa |
| **Fundamentalista sistemático** | a hipótese fundamentalista, por regras fixas e testáveis | absoluta, por regra escrita antes — **o objetivo do projeto** |

Quando o "valor justo" é só uma métrica vezes uma constante, o ranking pela
margem é o ranking pela métrica, e o estudo continua quant. Ele só diverge com
múltiplo justificado pelos fundamentos da empresa, fundamento normalizado,
combinação dos métodos aplicáveis a ela e limiar absoluto, com caixa quando
nada passa (`DECISOES.md`, nº195).

O projeto sobe uma escada de estudos, isolando **uma variável por vez**, sempre
contra o mesmo chão: o excesso sobre a seleção aleatória (Estudo A) **na mesma
janela e no mesmo cenário**, ao lado do CDI e do Ibovespa. Estudos que giram a
carteira (o F) têm uma régua a mais: a mesma rotação, com o ranking sorteado.

| Fase | Etapa | O que testa | Natureza |
|---|---|---|---|
| 1 — réguas | A | Aleatório puro, universo elegível inteiro | régua: o baseline |
| 1 — réguas | B | Aleatório dentro de 1 setor macro por vez (10 variantes) | régua condicionada: efeito setorial |
| 1 — réguas | C | Aleatório dentro de 1 bucket de dividend yield por vez (Dividendos; "Crescimento" = DY zero ou abaixo da mediana das pagadoras, nenhum crescimento medido) | régua condicionada: estilo de dividendo |
| 1 — réguas | D | Aleatório, mas só compra quando o mercado está "barato" (earnings yield − CDI); caixa rende CDI nos meses "caros" | condicionamento: timing de mercado |
| 1 — quant | E | Ranking por 1 métrica de valuation por vez, top-N sem sorteio, nunca vende (8 métricas) | quant de comparação: "ser barato prevê retorno?" |
| 1 — quant | F | Igual a E, mas vende ao sair do top-N e paga imposto; régua própria: a **rotação sorteada** | quant de comparação: rotação × nunca vender |
| 1 — quant | G | Igual a F, mudando só a regra de venda: mantém a posição enquanto ela está no top 2N e só a vende 12 meses depois da 1ª compra, para dar tempo à tese; réguas: o F na mesma métrica e a rotação sorteada com a mesma regra | quant de comparação |
| 2 | H | Valor justo por método individual (lucro residual, Gordon e DCF por value drivers no núcleo; EPV, Bazin e Graham reportados), em 3 cenários (conservador, base, otimista), só onde a matriz de aplicabilidade permite; compra abaixo do valor conservador (margem até 90%), pela maior margem, até N empresas com peso máximo de 1/N, caixa quando nada passa; venda no valor base (ou otimista, na variante 2) ou pela tese quebrada, esta após 12 meses; réguas próprias: o aleatório com a mesma regra de caixa e o E, o F e o G rodados na mesma janela | fundamentalista sistemático |
| 2b | I | Valor justo combinado: em cada cenário, a mediana dos métodos do núcleo aplicáveis (pelo menos 2, todos com os cenários em ordem); compra e venda as do H sobre o valor combinado; variante principal só entre as empresas em que os métodos concordam (máximo ÷ mínimo dos valores base ≤ 3) e a faixa entre cenários não passa do valor base, e uma variante sem esse filtro; réguas: o aleatório com a mesma regra de caixa de cada variante, o núcleo do H e o H_ord (o H exigindo a ordem dos cenários na compra) na mesma janela | fundamentalista sistemático |
| 3 | J | Qualidade absoluta, sem olhar preço: o F-score de Piotroski (aprovada com 8/9 dos sinais calculáveis, com pelo menos 7: F ≥ 8 com os 9) e o QMJ de Asness, Frazzini & Pedersen traduzido em sinais binários contra limites econômicos (aprovado com a média acima de metade), nos 4 componentes isolados e no completo; sorteia até N empresas entre as aprovadas, com caixa quando nenhuma passa, e vende ao perder a aprovação (variante: nunca vende, como o A); réguas: o aleatório com a mesma agenda entre as avaliáveis, o A, o núcleo do H e o I na mesma janela | fundamentalista sistemático |
| 4 | K | Valor justo combinado do I (com confiança, venda no valor base) só entre as empresas aprovadas no QMJ do J, sem bancos e seguradoras; perder a aprovação vira tese quebrada, após 12 meses; réguas: o aleatório com a mesma agenda no mesmo grupo, o I e o J principais na mesma janela | fundamentalista sistemático |
| 5 | P | Proprietário permanente (a tese do usuário, decidida depois dos resultados de A–K): a entrada do K (aprovadas no QMJ, preço abaixo do valor conservador do I; variante: até o valor base), **nunca vende por regra**, e o caixa de cada rodada vai às candidatas pela alocação 1/n (primeiro as que estão abaixo de patrimônio ÷ n, depois o resto entre todas), sem N e sem peso máximo; a deslistagem sai ao último preço; réguas: o aleatório no mesmo grupo e a qualidade sem preço, as duas com a mesma agenda, o K e o A na mesma janela | proprietário: fundamentalista na entrada, sem venda |
| 6 | S | Poder do sinal (o último estudo): os 15 sinais já congelados — as 8 métricas do E, as margens do núcleo do H, as do I sobre o valor conservador e o base, a nota do QMJ e a fração do F-score do J — no universo inteiro, como a literatura mede: todo mês, 5 quintis de peso igual pelo sinal (robustez: peso por valor de mercado), Q5 − Q1 e a correlação de postos com o retorno dos 1, 12 e 36 meses seguintes; sem custo, sem aporte e sem os 12 cenários; inferência da nº192 com Romano-Wolf por família e o mínimo detectável por placebo, registrado antes do resultado | teste de sinal, não estratégia |

A–D são réguas e condicionamentos; E, F e G são estudos quant de fator valor —
a base de comparação, não o caminho final do projeto. Árvore de decisão e
aprendizado de máquina não fazem parte do projeto: aprendem padrões gerais do
passado, sem avaliar cada empresa individualmente (nº195). Os métodos de valor
justo e os insumos de custo de capital pesquisados estão em
`references/VALOR_JUSTO_METODOS.md`; os parâmetros do H, congelados antes de
qualquer resultado, em `DECISOES.md` (nº224).

Cada estudo roda em **12 cenários** — três dimensões do mesmo config, nunca
estudos separados — e, nos com corretagem, em **4 aportes anuais** (a quarta
dimensão, nº219):

| | `nenhum` | `acao` | `carteira` |
|---|---|---|---|
| série de preço | `EX_DIVIDENDO` | `AJUSTADO` | `EX_DIVIDENDO` |
| provento em dinheiro | retirado | reinvestido na própria ação, na data-ex | creditado no mês da data-ex e reinvestido pelo critério do estudo na rodada seguinte |

× frequência das rodadas (compra e aporte): **Q** (trimestral, um quarto do
aporte anual por rodada) ou **M** (mensal, um doze avos); a marcação é sempre
mensal.
× custo: **bruto** (sem custo de transação) ou **corretagem** (a corretagem
histórica de pessoa física em cada compra e venda; o CDI e o Ibovespa de
referência viram os investíveis, com o custo que a pessoa física pagava na
época — fundo DI e Tesouro Selic, fundo indexado e BOVA11).
× aporte anual: **R$ 4.000, 12.000, 36.000 ou 60.000**. No bruto a quota não
depende do aporte, e o R$ é reescalado; com corretagem, a parte fixa pesa mais
nos aportes pequenos, e cada aporte é um cenário.
Os resultados de um cenário ficam em
`results/<estudo>/<frequência>_<tratamento>[_corretagem][_a<aporte>]/` (ex.:
`Q_carteira`, `Q_carteira_corretagem`, `Q_carteira_corretagem_a12000`; o aporte
de R$ 4.000 fica sem sufixo). **Cenário principal**: trimestral, dividendo na
carteira, com corretagem, R$ 12.000 por ano e N = 10
(`Q_carteira_corretagem_a12000`); o resto é robustez. Janela comum:
**1997-01 a 2025-12** (o D simula de 1999-01, por precisar de 24 meses de
histórico do sinal; o H, de 2001-01, por precisar de 3 exercícios anuais
para normalizar os fundamentos; o I, o J, o K, o P e o S, na janela do H).

Cada etapa vive em `cases/<letra>_<nome>/`: o notebook (a fonte), o
`config.yaml` e o `METODO.md` — a especificação do método atual do estudo,
escrita a partir do código (nº196). O histórico completo de como a tabela
acima evoluiu está em `DECISOES.md`.

## Meios

- **Dado point-in-time da Economatica** (`data/base_final/`): 1 linha por
  ticker × mês do universo investível, cada balanço só a partir de quando
  ficou público.
- **Universo investível pelo critério do NEFIN**: no ano t, as ações com
  volume diário acima de R$ 500 mil em mais de 80% dos pregões de t−1
  (listadas antes de dezembro de t−1), medido no COTAHIST — a lista do ano só
  usa o ano anterior. As extrações cobrem um superconjunto (o universo de
  extração, com o filtro de liquidez mensal), e o universo investível é
  filtrado dele.
- **A unidade é a empresa**: no máximo 1 ticker por empresa por rodada, a
  classe mais líquida em 12 meses (com histerese), no sorteio e no ranking.
- **Monte Carlo como baseline**: toda variante com sorteio roda como
  distribuição (500 simulações), nunca como um único resultado; o ranking,
  determinístico, roda 1.
- **Ranking na forma de rendimento**: toda métrica de valuation é ranqueada
  como rendimento, maior = melhor (E/P, EBITDA/EV, VPA/P, Receita/EV, FCF/VM);
  numerador negativo vai para o fim do ranking, e denominador não positivo
  (EV, valor de mercado ou PL ≤ 0) tira a empresa do ranking — definição da
  estratégia, que deixa de fora empresas com caixa líquido maior que o valor de
  mercado.
- **Um motor, muitos estudos**: cada regra de seleção é só uma função de
  "quais tickers, que peso, em que período" — o resto (avançar no tempo,
  aplicar retorno, comparar com benchmark, os 12 cenários) é compartilhado,
  vive em `src/engine/` e não é duplicado por estudo (ver `CLAUDE.md`).
- **Premissas de valuation** (fase fundamentalista, nº204): de mercado (iguais
  para todas as empresas na data — juro real, g de longo prazo pelo PIB
  esperado do Focus, sempre nacionais), da empresa (regra fixa sobre o
  histórico dela) ou de método (fixas, da literatura); point-in-time,
  escritas antes e nunca escolhidas pelo retorno do backtest.
- **Inferência para série temporal**: o excesso sobre cada referência é
  testado por bootstrap estacionário studentizado (erro de Newey-West, hipótese
  nula imposta), com Romano-Wolf para as comparações múltiplas e, nas
  estratégias determinísticas, teste de aleatorização contra as simulações do
  aleatório.

### As 8 decisões de design que evitam viés implícito no motor

Fechadas em 09/09/2026, revistas na refatoração de 01/10/2026; qualquer
mudança futura é registrada em `DECISOES.md`, não só no código.

1. **N empresas por rodada = aporte novo, não alvo total.** A carteira nunca
   vende — cresce a cada rodada (regra de A a E e do J "nunca vende"; o F e o
   G vendem pela rotação, e H–K pela tese, em que N é o máximo de posições,
   com peso máximo de 1/N; o P nunca vende e não tem N, alocando por 1/n).
   As N são empresas distintas (1 ticker por empresa).
2. **Fim da série de preço: perda total só sem sucessor.** No mês seguinte
   ao último preço, a posição migra para o ticker novo se for o mesmo papel
   renomeado; é vendida ao último preço (e o caixa volta à regra de seleção)
   se outra classe da mesma empresa continua negociando; e é perda total se
   não há sucessor — a premissa conservadora contra viés de sobrevivência,
   que vale também para incorporação por outra empresa (a base não traz o
   tipo do evento), com o dinheiro que a base registra no fim da série (o
   resgate de OPA e de fechamento de capital) creditado. No P e no S, a
   deslistagem de verdade sai ao último preço. `DECISOES.md`, nº180, nº272,
   nº288, nº298.
3. **O dividendo é uma dimensão do cenário**, não uma escolha fixa:
   retirado (`nenhum`), reinvestido na própria ação (`acao`) ou reinvestido
   pelo critério do estudo (`carteira`, o desenho original). O JCP entra
   líquido do IR retido na fonte nos três (no `acao`, a série ajustada é
   corrigida pelo fator do evento); dividendo é isento. Todo caixa parado
   rende CDI; no cenário com corretagem, menos o carregamento do CDI
   investível, a mesma régua.
4. **Baseline aleatório = 500 simulações Monte Carlo**; reportar
   distribuição (mediana + percentil 10/90), nunca um sorteio só.
5. **Janelas móveis sobrepostas não são observações independentes** — a
   robustez usa blocos não sobrepostos de 1 ano e o bootstrap estacionário.
6. **Disciplina point-in-time é do código de seleção**, não só do dado —
   em cada mês, usa só o que era conhecido até aquela data.
7. **O custo é uma dimensão do cenário**: `bruto` (sem custo de transação)
   ou `corretagem` (a corretagem histórica de pessoa física por ordem —
   tabela da Bovespa até 1999, taxa fixa de home broker até 2018/08, zero
   depois, com ISS), calculada em cada aporte da grade; com ela, CDI e
   Ibovespa pagam o custo de investir neles na época. Corretagem e, no motor
   rotativo (F, G) e no de tese (H–K, P), o imposto de ganho de capital são custo do mês em que são pagos,
   também no índice de quota, medidos contra o capital do instante em que
   são pagos (a carteira + o aporte da rodada, nº227). Emolumentos, spread e impacto de mercado ficam
   fora.
8. **Garimpo de hipótese**: antes de rodar cada etapa, registrar por
   escrito a expectativa — evita reescrever a narrativa depois do
   resultado.

## Estrutura do repositório

```
backtests_fundamentalist_b3/
├── interface.html                      # interface interativa única (abre com duplo clique, offline): os 12 estudos de carteira (A–K e P),
│                                        # os cenários (frequência, dividendo, custo, aporte) como controles, o comparador
│                                        # e a aba "Poder do sinal" (o S); lê results/dados/*.js
├── cases/                              # fonte de cada estudo (o notebook é a fonte, nunca gerado por script)
│   ├── A_aleatorio_universo/           # Estudo A — régua: seleção aleatória, universo inteiro
│   │   ├── A_backtests.ipynb           # monta o config, roda o runner (ou lê o resultado gravado) e o lê
│   │   ├── config.yaml                 # parâmetros do estudo
│   │   └── METODO.md                   # o método atual, escrito a partir do código (rótulo, universo, sinal,
│   │                                    #   compra, venda, dividendos, custos, réguas, parâmetros, limitações)
│   ├── B_aleatorio_setorial/           # Estudo B — régua condicionada: aleatório restrito a 1 setor por vez
│   ├── C_crescimento_vs_dividendos/    # Estudo C — régua condicionada: bucket de DY (Dividendos × "Crescimento")
│   ├── D_aleatorio_timing_valuation/   # Estudo D — condicionamento: aleatório + timing de mercado (earnings yield vs. CDI)
│   ├── E_ranking_valuation/            # Estudo E — quant de comparação: ranking por métrica de valuation, top-N
│   ├── F_rotacao_valuation/            # Estudo F — quant de comparação: igual a E, com rotação (vende ao sair do top-N)
│   ├── G_rotacao_venda_lenta/          # Estudo G — quant de comparação: o F com venda só fora do top 2N e após 12 meses
│   ├── H_valor_justo/                  # Estudo H — fundamentalista sistemático: valor justo por método, motor de tese
│   ├── I_valor_justo_combinado/        # Estudo I — fundamentalista sistemático: valor justo combinado (mediana dos métodos)
│   ├── J_qualidade/                    # Estudo J — fundamentalista sistemático: qualidade absoluta (F-score e QMJ), sem preço
│   ├── K_qualidade_valor/              # Estudo K — fundamentalista sistemático: valor justo do I entre as aprovadas no QMJ
│   ├── P_proprietario/                 # Estudo P — proprietário permanente: a entrada do K, nunca vende, alocação 1/n
│   └── S_poder_do_sinal/               # Estudo S — poder do sinal: os sinais congelados em quintis e IC no universo inteiro
│                                        # (B–S com a mesma estrutura do A: <L>_backtests.ipynb, config.yaml, METODO.md)
│
├── results/                            # saída gerada (read-only, regerável a partir de cases/ + src/)
│   ├── <estudo>/                       # tabelas do estudo, graficos/ e uma pasta por cenário (ver abaixo); as robustezes
│   │                                    #   posteriores numa subpasta (robustez_*/, sem hipóteses, com robustez_posterior.json)
│   ├── diagnostico_projeto/            # diagnóstico do conjunto de estudos (exposição, venda, concentração, consistência
│   │                                    #   contra o CDI, PBO, Sharpe deflacionado, mínimo detectável), descritivo
│   ├── diagnostico_p/                  # acumulação e concentração do P proposto e as saídas forçadas dele, sem retorno
│   ├── leitura_grade_n/                # N = 10, 15 e 20 de A–K, leitura descritiva
│   ├── sensibilidade_inicio_p/         # o P com início em cada ano de 2001 a 2015, descritivo
│   ├── vies_perda_total/               # a deslistagem de verdade (c) em A, E e J "nunca vende", sem retorno
│   └── dados/                          # dado da interface: <L>_<cenário>.js, <L>_estudo.js, S_sinal.js (a aba do S)
│                                        #   e indice.js (schema 3)
│
├── src/
│   ├── engine/                         # motor compartilhado, importável — nunca duplicado por estudo
│   │   ├── data_io.py                  # leitura da base final, Cotações, Proventos, cadastro, demonstrativos, séries de
│   │   │                                #   mercado, premissas de mercado mensais e beta
│   │   ├── universe.py                 # universo elegível por mês; 1 classe por empresa (liquidez, histerese); buckets de C
│   │   ├── setores.py                  # setor da Economatica → 10 setores macro (NAICS só dentro de "Outros")
│   │   ├── selection.py                # regras de seleção (aleatória; ranking top-N por métrica)
│   │   ├── portfolio.py                # simulação: as 3 séries de preço, proventos (JCP líquido, data-ex pelo calendário da B3),
│   │   │                                #   rodadas Q/M, fim de série, rotação com imposto e regra de venda (F e G), motor de
│   │   │                                #   tese com peso máximo (H–K) ou alocação 1/n (P), corretagem por ordem, caixa no CDI
│   │   ├── units.py                    # ações por unit (o k de cada unit, derivado do P/E da Economatica)
│   │   ├── valor_justo.py              # valor justo por ação (H): 6 métodos × 3 cenários, premissas, matriz de aplicabilidade;
│   │   │                                #   o valor combinado do I
│   │   ├── qualidade.py                # qualidade por empresa (J): sinais do F-score e do QMJ traduzido, aprovação, início
│   │   ├── tese.py                     # regras do motor de tese: compra pela margem, venda pela tese (H, I, K); a régua com a
│   │   │                                #   mesma regra de caixa; o sorteio entre as aprovadas e a régua por simulação (J); o
│   │   │                                #   proprietário que nunca vende e as réguas com a mesma agenda (P)
│   │   ├── sinal.py                    # o S: forma de ordenação, quintis, retorno da posição com o fim de série, IC,
│   │   │                                #   inferência com meses faltando, placebo do mínimo detectável, tabelas
│   │   ├── custos.py                   # corretagem histórica de pessoa física por período; custo do CDI e do Ibovespa investíveis
│   │   ├── deslistagem.py              # classifica cada fim de série: mesmo papel renomeado, outra classe, deslistagem
│   │   ├── valuation.py                # as 8 métricas de valuation (na forma de rendimento) sobre a base final, pisos/tetos
│   │   ├── timing.py                   # sinal de timing de mercado (earnings yield vs. CDI) do Estudo D
│   │   ├── monte_carlo.py              # repete o motor N vezes com seeds independentes, agrega a distribuição
│   │   ├── benchmarks.py               # CDI, Selic, IPCA, Ibovespa por frequência (Economatica); deflator IPCA
│   │   ├── metrics.py                  # índice de quota, CAGR, volatilidade, drawdown, Sharpe/Sortino/Calmar, blocos
│   │   ├── robustez.py                 # bootstrap estacionário studentizado, Newey-West, Romano-Wolf, Holm, aleatorização, poder
│   │   ├── estudo.py                   # runner: variantes × cenários × N, réguas (A_ref, ROT_ref, o F no G, o caixa espelhado, o
│   │   │                                #   E/F/G no H, o H e o I no I–K, a qualidade sem preço e o K no P), tabelas, exportação e
│   │   │                                #   o cache do resultado que o notebook lê
│   │   ├── config.py                   # schema do config e gravação do config_usado.json
│   │   ├── viz.py                      # paleta de cores e gráficos padrão (matplotlib) dos estudos
│   │   └── interface/                  # interface v2: payload.py (dado, schema 3), render.py (monta o interface.html),
│   │                                    # tokens.py (css/tokens.css gerado do viz.py), templates/, css/, js/ (módulos
│   │                                    # sob window.B3) e vendor/ (ECharts 6, Apache-2.0, embutido no HTML)
│   │
│   ├── scripts/                        # utilitários que rodam localmente, fora do motor importável
│   │   ├── exportar_estudo.py                             # exportador genérico: --estudo X [--freq] [--dividendo] [--aporte] [--saida];
│   │   │                                                  # grava results/<estudo>/, results/dados/ e o interface.html;
│   │   │                                                  # --deslistagem/--eventos-societarios --subpasta: robustez posterior
│   │   ├── conferir_exportacao.py                         # conferência de uma exportação (cenários, sha da base, robustez posterior)
│   │   ├── p_calibrado_s.py                               # robustez posterior do S: o p do IC calibrado pelo placebo
│   │   │                                                  # → results/S_poder_do_sinal/robustez_p_calibrado/
│   │   ├── auditoria_point_in_time.py                     # auditoria sob demanda: nenhum insumo usado antes de ficar público
│   │   ├── auditoria_metricas_cegas.py                    # auditoria sob demanda: as 8 métricas refeitas das extrações brutas × motor
│   │   ├── auditoria_simulacao.py                         # auditoria sob demanda: carteira de 1 ação e carteira em caixa × cálculo à mão
│   │   ├── diagnostico_projeto.py                         # diagnóstico sob demanda do conjunto de estudos → results/diagnostico_projeto/
│   │   ├── diagnostico_acumulacao_p.py                    # acumulação e concentração do P, sem retorno → results/diagnostico_p/
│   │   ├── medir_saidas_forcadas_p.py                     # as saídas forçadas do P: o evento, o que a base tem e o peso a custo
│   │   │                                                  # → results/diagnostico_p/
│   │   ├── leitura_grade_n.py                             # leitura descritiva de N = 10, 15 e 20 de A–K → results/leitura_grade_n/
│   │   ├── sensibilidade_inicio_p.py                      # o P com cada ano de início, descritivo → results/sensibilidade_inicio_p/
│   │   ├── vies_perda_total.py                            # a (c) em A, E e J "nunca vende", a custo e sem retorno
│   │   │                                                  # → results/vies_perda_total/
│   │   ├── _construir_universo_investivel_cotahist.ipynb  # 1º a rodar: universo (COTAHIST → identidade na Economatica → auditoria)
│   │   ├── _extrair_cotacoes_economatica.ipynb            # extrai Cotações (preço/volume) via Excel Add-in da Economatica
│   │   ├── _extrair_proventos_economatica.ipynb           # extrai Proventos via Excel Add-in e os estrutura (tipo, R$/ação, fator)
│   │   ├── _extrair_quantidade_acoes_economatica.ipynb    # extrai Quantidade de Ações (série trimestral) via Excel Add-in
│   │   ├── _extrair_dados_cadastrais_economatica.ipynb    # extrai Dados Cadastrais (CNPJ, setor, ISIN, situação...) via Add-in
│   │   ├── _extrair_demonstrativos_financeiros_economatica.ipynb  # extrai os 115 atributos de demonstrativos
│   │   │                                                  # (DRE, balanço, DFC, DOAR, banco, seguradora, controle) via Add-in,
│   │   │                                                  # com a data em que cada balanço ficou público
│   │   ├── _extrair_indicadores_financeiros_economatica.ipynb  # extrai os 67 indicadores financeiros (série trimestral)
│   │   ├── _extrair_indicadores_mercado_economatica.ipynb # extrai os 15 indicadores de mercado (série mensal) e audita
│   │   │                                                  # o point-in-time (data de divulgação × data do balanço)
│   │   ├── _extrair_series_macro_economatica.ipynb        # sonda + extrai NTN-B, CDI, Selic, Ibovespa, IPCA e beta; lê o Focus
│   │   │                                                  # do BCB (2 CSV); monta as premissas de mercado mensais, point-in-time
│   │   ├── _consolidar_dados.ipynb                        # consolidação: junta as 7 extrações no universo mensal, point-in-time
│   │   │                                                  # → data/base_final/
│   │   ├── _opcionais_economatica.py                      # texto do 12º argumento consolidado/individual das fórmulas
│   │   ├── _zeros_estruturais_economatica.py              # troca por ausência o zero de item inexistente no plano de contas
│   │   ├── _variantes_economatica.py                      # consolidado por linha; individual só no trimestre sem consolidado
│   │   ├── _individual_economatica.py                     # executor da extração da variante individual (sonda, geração, consolidação)
│   │   └── _calcular_excels_economatica.py                # automatiza o cálculo dos .xlsx no Excel (pywin32/pyautogui)
│   │
│   └── tests/                          # pytest: caracterização do núcleo, motor com dado sintético, interface e,
│                                        # marcados `dados`, conferências contra a base real (pulam sem data/)
│
├── data/                                # não versionado (.gitignore) — grande, binário e/ou reproduzível da origem
│   ├── README.md                       # versionado: o que fica aqui e como reobter
│   ├── eventos_societarios.csv         # versionado: as trocas documentadas (razão e fonte) da opção eventos_societarios
│   ├── B3_COTAHIST/                    # arquivos anuais da B3 (entrada do universo investível)
│   ├── universo_investivel/            # saída de _construir_universo_investivel_cotahist.ipynb: etapas A/B, universo de
│   │   │                                # extração, elegibilidade anual do NEFIN (Etapa D), funil, manifest e histórico
│   │   └── identidade/                 # .xlsx das 2 rodadas de identidade
│   ├── cotacoes_economatica/           # Cotações (as 3 séries de fechamento e o volume); atributos/ com os .xlsx
│   ├── proventos_economatica/          # Proventos extraídos + proventos_estruturados.parquet
│   ├── quantidade_acoes_economatica/   # Quantidade de Ações
│   ├── dados_cadastrais_economatica/   # Dados Cadastrais, 1 linha por ticker
│   ├── demonstrativos_financeiros_economatica/  # bases longa/larga, controles, relatórios, manifest; atributos/ (.xlsx)
│   ├── indicadores_financeiros_economatica/     # bases longa/larga, relatórios, manifest; teste_validacao/, atributos/
│   ├── indicadores_mercado_economatica/         # bases longa/larga, auditoria point-in-time, manifest; atributos/
│   ├── series_macro_economatica/       # sonda/, atributos/, bcb_focus/ (Focus do BCB), séries macro longas (CDI, Selic,
│   │                                    # IPCA e Ibovespa que o motor lê), premissas de mercado mensais, beta mensal, manifest
│   ├── base_final/                     # saída de _consolidar_dados.ipynb: base_final (.parquet/.csv), dicionário de
│   │                                    # colunas, relatório de auditoria, manifest.json (versão/hash de cada fonte)
│   ├── cache/                          # o resultado de cada estudo gravado com a chave (config, base, motor, dado), lido
│   │                                    # pelo notebook
│   ├── raw_cvm_fca/                    # valor_mobiliario da CVM, lido pelo notebook do universo
│   └── setor_mapping.csv               # mapa setorial da era CVM (o motor atual usa src/engine/setores.py)
│
├── references/                         # material de apoio e relatórios datados com fontes
│   ├── BacktestingEfeitoValor.pdf
│   ├── catalogo_dados_disponiveis_via_add_in_economatica.md  # catálogo de todas as extrações via Add-in
│   ├── ANALISE_MIGRACAO_ARQUITETURA.md # levantamento de 01/10/2026 antes da refatoração (interface, CDI 1986–1994)
│   ├── VALIDACAO_METODOLOGICA.md       # relatório de validação de 02/10/2026: auditorias, literatura e fontes
│   ├── VALOR_JUSTO_METODOS.md          # pesquisa de 07/10/2026: métodos de valor justo, matriz de aplicabilidade,
│   │                                    #   insumos de custo de capital e crescimento, fontes
│   └── LITERATURA_ESTUDOS.md           # literatura dos estudos H e I (valor justo prevendo retorno, combinação,
│                                        #   custos, decaimento, sobreajuste), com as fontes conferidas
│
├── pytest.ini                          # `python -m pytest -q` (tudo) ou `-m "not dados"` (sem a base real)
├── DECISOES.md                         # log cronológico de tudo: prompts, decisões, bugs, resultados (append-only)
├── CLAUDE.md                           # regras de conduta para qualquer sessão de IA que trabalhe neste repositório
└── README.md                           # este arquivo
```

### O que cada `results/<estudo>/` contém

- `<frequência>_<tratamento>[_corretagem][_a<aporte>]/` (30 pastas: os 12
  cenários e os 6 com corretagem em cada outro aporte): `config_usado.json`
  (o config exato, com as dimensões do cenário e o sha da base final),
  `metrics_resumo` (CAGR, volatilidade, drawdown, Sharpe, Sortino, Calmar,
  excesso sobre CDI e sobre o aleatório A, valor final e aporte nominal e
  corrigido pelo IPCA), `equity_curve` (quota e valor em R$ por mês, mediana
  e p10/p90, com CDI e Ibovespa) e `auditoria_ilustrativa.csv` (a simulação
  ilustrativa mês a mês).
- Tabelas do estudo: `resumo_cenarios.csv`, `vitorias_blocos.csv`,
  `robustez_vs_cdi.csv`, `robustez_vs_aleatorio.csv` (e, no F e no G,
  `robustez_vs_rotacao.csv`; no G, `robustez_vs_f.csv`: excesso, IC, p bruto,
  Romano-Wolf no cenário e global, Holm, mínimo detectável e, nas
  determinísticas, aleatorização) — uma família de testes por aporte, os
  outros aportes com o sufixo `_a<aporte>`; `perda_corretagem_por_aporte.csv`;
  no F e no G, `operacional.csv` (giro, ordens, imposto, corretagem,
  permanência) e `diagnostico_vendas.csv`; `variantes.json`.
- `graficos/*.png` — rentabilidade e vitórias por cenário, e cada variante
  nos cenários.

O S não tem cenários: `results/S_poder_do_sinal/` traz as tabelas do teste de sinal (cobertura, mínimo detectável,
quintis e IC mensais, as famílias, as hipóteses, monotonicidade, giro e as leituras descritivas) e o `config_usado.json`.

O notebook do estudo (`cases/`) grava essa pasta; o
`src/scripts/exportar_estudo.py` chama as mesmas funções do motor e grava
também o dado da interface (`results/dados/`) e o `interface.html`.

## Dados da Economatica — ordem de execução (fixa)

1. `_construir_universo_investivel_cotahist.ipynb` — Etapa A (só COTAHIST:
   tipo do papel pelo ISIN da B3, BDI de empresa em crise aceito e marcado,
   ações ao portador/endossáveis de 1986–1991 somadas à nominativa,
   unificação de ticker antigo, liquidez) → rodada 1 no Excel (ISIN) →
   rodada 2 no Excel (série bruta dos candidatos e dos confirmados, para
   provar identidade de ticker sem ISIN ou renomeado — inclusive pela busca
   reversa) → Etapa C (universo de extração + auditoria de cada passo) →
   Etapa D (universo investível pelo critério do NEFIN, sem Excel).
2. `_extrair_dados_cadastrais_economatica.ipynb`
3. `_extrair_cotacoes_economatica.ipynb`
4. `_extrair_proventos_economatica.ipynb` (usa `cotacoes_mensais.parquet`)
5. `_extrair_quantidade_acoes_economatica.ipynb`
6. `_extrair_demonstrativos_financeiros_economatica.ipynb` — os 115
   atributos da seção 6.3 de
   `references/catalogo_dados_disponiveis_via_add_in_economatica.md` (178
   séries por ticker), em 2 variantes (consolidado preferido, individual
   onde o consolidado é nulo).
7. `_extrair_indicadores_financeiros_economatica.ipynb` — os 67 indicadores
   da seção 7 do catálogo: primeiro o teste de validação do período, depois
   só as combinações que ele aprovar.
8. `_extrair_indicadores_mercado_economatica.ipynb` — os 15 indicadores da
   seção 8, série mensal; a auditoria point-in-time usa a data de divulgação
   extraída em 6.
9. `_consolidar_dados.ipynb` — base final, com as linhas do universo
   investível (NEFIN): recusa rodar se alguma das 7 extrações, ou a
   elegibilidade do NEFIN, não foi gerada no universo atual.
10. `_extrair_series_macro_economatica.ipynb` — séries macro e de juros
    (NTN-B, CDI, Selic, Ibovespa, IPCA e beta pela Economatica; IPCA
    esperado e PIB esperado do Focus pelo BCB) → `data/series_macro_economatica/`
    (`series_macro_longo`, `premissas_mercado_mensal`, `beta_mensal`);
    independe da base final; termos da seção 9.9 do catálogo. Execução:
    1. sonda já calculada em `sonda/` (para recalcular:
       `python src/scripts/_calcular_excels_economatica.py --pasta "data/series_macro_economatica/sonda" --espera 180 --refazer`);
    2. etapa 0 (lê a sonda);
    3. etapa 1 (gera os `.xlsx` que faltam);
    4. calcular:
       `python src/scripts/_calcular_excels_economatica.py --pasta "data/series_macro_economatica/atributos"`;
    5. etapa 2 (lê os `.xlsx`);
    6. baixar os 2 CSV do Focus em `bcb_focus/` (links no `LEIA-ME.md` da
       pasta), quando faltarem ou para atualizar;
    7. etapa 2b (lê o Focus do BCB e confere com a sonda);
    8. etapa 2c (grava as bases; o motor lê CDI, Selic, IPCA e Ibovespa de
       `series_macro_longo`).

O cálculo dos `.xlsx` no Excel pode ser feito por
`_calcular_excels_economatica.py --pasta <pasta de .xlsx>`. O texto que pede o
balanço individual (variante dos passos 6–8) é definido em
`_opcionais_economatica.py`; a variante individual entra só no trimestre sem
nenhum valor consolidado (`_variantes_economatica.py`).

Todas as extrações leem `data/universo_investivel/universo_final.parquet` —
o universo de extração, um superconjunto do universo investível.
Quando o universo muda, cada uma percebe sozinha que seus `.xlsx` foram
gerados para outra lista de tickers e os regera por inteiro; a consolidação
recusa arquivo de outro universo. Detalhes nas decisões nº118 e nº119 de
`DECISOES.md`.

## Status

O motor lê a base Economatica (`data/base_final/`), roda os 30 cenários por
estudo (os 12 e os 6 com corretagem em cada outro aporte) e tem suíte de
testes em `src/tests/`. Os estudos de carteira A–K e P rodam ponta a ponta
(A–G na janela 1997-01 a 2025-12, o D desde 1999-01; H–K e P desde 2001-01), e
o S, teste de sinal, na janela 2001-01 a 2025-12, com resultado em `results/` e
na interface única da raiz. A data de decisão
de todo estudo é o fechamento do último pregão da B3 no mês, na base final
e nas premissas de mercado. DCF e NAV ficam fora do E, do F e do
G (nº222): o DCF por value drivers é um método de valor justo do H (nº205), e o
NAV não tem dado de participações (nº216).

Para o estado exato de cada módulo, cada estudo e cada decisão — e
para os resultados — ver `DECISOES.md`, que é o único lugar deste projeto
onde esse histórico é mantido.

## Ressalvas para citar os resultados

O motor foi validado de forma independente (`DECISOES.md`, nº176–nº178): as
contas, o point-in-time e a reprodutibilidade conferem. O que fica de pé, e
acompanha qualquer número citado deste projeto:

1. **Custo de transação parcial**: a corretagem histórica entra só nos
   cenários `corretagem` e é calculada em 4 aportes (R$ 4.000 a 60.000 por
   ano) — com a parte fixa, o resultado não é proporcional ao aporte. Com
   corretagem, as réguas CDI e Ibovespa pagam o custo da época, e o caixa
   parado das estratégias, o mesmo carregamento do CDI investível.
   Emolumentos e taxa de liquidação da B3, spread, impacto de mercado e
   custódia não são modelados; pesam mais no mensal e na rotação (F), que gira
   boa parte da carteira a cada rodada.
2. **Data de divulgação estimada antes de 2010**: sem a data observada, cada
   balanço entra 90 dias (ITR) ou 140 dias (DFP) depois da data do balanço, e
   a base não guarda a versão original dos balanços reapresentados.
3. **O resultado depende da janela e do dividendo reinvestido**: as leituras
   por subperíodo e por cenário estão em `DECISOES.md`.
4. **No `nenhum`, a quota mede só preço**, e CDI e Ibovespa são de retorno
   total: a comparação contra eles nesse cenário é desigual por construção.
5. **Setor e empresa pelo cadastro de hoje**, não da época; holding e controlada
   contam como empresas distintas.
6. **Consolidado × individual**: onde não há balanço consolidado, a Economatica
   serve o individual.
7. **Universo do NEFIN**: o limiar de R$ 500 mil por dia é nominal, muito
   mais restritivo em 1997 que em 2025 — em 1997–2000 o universo tem menos de
   30 empresas por mês, e N = 10 cobre boa parte dele; a classe de cada empresa
   segue a regra do motor (a mais líquida em 12 meses), não a do NEFIN; e o
   filtro de identidade na Economatica de hoje tira parte dos candidatos de
   1997–2000.
8. **Incorporação por outra empresa é perda total em A–K** quando a base não
   registra o pagamento (sem o tipo do evento na base; o resgate em dinheiro
   registrado é creditado); só a troca de classe da mesma empresa é tratada
   como venda. A classificação (b) × (c) olha a classe irmã até 3 meses depois
   da saída. No P e no S a (c) sai ao último preço; a versão de A–K com a (c)
   ao último preço é robustez posterior, sem veredito.
9. **No F e no G, a régua é a rotação sorteada** (com a regra de venda do
   estudo), que é uma só para as 8 métricas e gira mais que o ranking.
10. **Imposto assimétrico**: o imposto de ganho de capital é pago pelo motor
    rotativo e pelo de tese, e não pelo CDI, pelo Ibovespa nem pelas carteiras
    que nunca vendem; o arrasto joga contra as estratégias que vendem.
11. **Inferência aproximada**: com caudas grossas, o teste do excesso rejeita
    um pouco mais que o nominal (6–7% a 5%) e o excesso mínimo detectável
    publicado é alguns por cento otimista; no S, o IC sobreposto de 12 e 36
    meses é liberal, e o p calibrado sai ao lado.
12. **Fundamento sem limite de idade**: o balanço vigente é o último
    divulgado; com reapresentação, a base guarda só a versão nova, e o último
    balanço já divulgado pode ter anos.

Os números de cada ressalva e os relatórios completos estão em `DECISOES.md`
(nº176–nº193, a validação; nº297–nº298, a auditoria final) e em
`references/VALIDACAO_METODOLOGICA.md`.

## Literatura de referência

- UFU (repositório institucional) — *Backtesting do Efeito Valor em
  Portfólios no Mercado Acionário Brasileiro, 2007–2022*.
- Congresso Even3 — Piotroski F-Score, filtros de Graham, Fórmula Mágica
  de Greenblatt em ações brasileiras (2006–2019).
- NEFIN/FEA-USP — fatores de risco brasileiros estilo Fama-French:
  https://nefin.com.br/data/risk-factors/
- arXiv (2025) — *AlphaX*, value investing com IA para o mercado
  brasileiro.
- LuxAlgo — *Top 7 Metrics for Backtesting Results*.
- Quantt — *Sharpe Ratio: Formula, Calculation & How to Use It*.
- Swan Global Investments — *Trailing vs. Rolling Returns*.
- Métodos de valor justo (Ohlson, Gordon, Graham, Bazin, Greenwald,
  Damodaran) e fontes dos insumos de custo de capital:
  `references/VALOR_JUSTO_METODOS.md`.
- Valor justo prevendo retorno, combinação de valuations, margem de segurança,
  valor no Brasil, custos de anomalias, decaimento pós-publicação,
  sobreajuste de backtest e os consensos da literatura (prêmios e secas,
  gestão ativa, concentração do retorno, regra de venda, prêmio de ações no
  Brasil): `references/LITERATURA_ESTUDOS.md`.

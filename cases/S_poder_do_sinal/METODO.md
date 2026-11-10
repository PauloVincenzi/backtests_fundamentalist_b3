# Estudo S — método

> O método do estudo, **congelado na nº288** (a proposta da nº287 confirmada) antes de qualquer código e de qualquer
> retorno do S. Mede se os sinais já congelados nos estudos E, H, I e J ordenam o retorno futuro do universo inteiro,
> com portfólios por quintil e correlação de informação, como a literatura (Frankel & Lee, 1998; Piotroski, 2000;
> Asness, Frazzini & Pedersen, 2019). Nenhum sinal novo: os sinais são lidos do `Contexto`, sem cópia de fórmula. A
> implementação (`src/engine/sinal.py`) e o `config.yaml` seguem este texto. Sem resultados; o histórico de cada
> escolha está em `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — o universo inteiro, sem sorteio.
- **Abordagem**: teste de sinal, não estratégia investível. Portfólios teóricos de peso igual, rebalanceados todo
  mês, sem custo, sem imposto, sem aporte e sem caixa; o giro é reportado.
- **Mecanismo**: em cada mês, as empresas com o sinal calculável são divididas em 5 quintis pelo sinal; mede-se o
  retorno de cada quintil no mês seguinte e a correlação de postos entre o sinal e o retorno dos 1, 12 e 36 meses
  seguintes.
- **Pergunta**: os sinais que o projeto usou para escolher carteiras de ~10 ações carregam informação sobre o retorno
  futuro no universo inteiro da B3?
- **Exceção registrada**: o S não roda os 12 cenários nem a grade de N e de aporte (nº288): custo, aporte e tratamento
  do dividendo são dimensões de uma carteira investível, não de um teste de sinal.

## 2. Universo

- **Universo NEFIN** (nº191), **1 classe por empresa**, a mais líquida (`Contexto.mascara(apenas_escolhidos=True)`,
  nº150), com preço no mês da formação.
- **Empresas do sinal no mês**: as do universo com o sinal calculável (seção 3). Bancos, seguradoras e holdings entram
  onde o sinal existe: o QMJ e o F-score não avaliam bancos e seguradoras (nº244, nº247); o DCF não avalia bancos,
  seguradoras e holdings (a matriz de aplicabilidade do H); as métricas do E e as outras margens, onde calculáveis,
  avaliam todos.
- **Mínimo**: o mês entra para um sinal com **pelo menos 25 empresas** com o sinal (5 por quintil); abaixo disso o mês
  fica fora daquele sinal, e isso é contado. A cobertura por mês é medida sem retorno e registrada antes da execução.
- **Janela**: formação de **2001-01 a 2025-11**, retornos até 2025-12 (com os horizontes de 12 e 36 meses, até a
  última formação com o horizonte completo). Os 8 sinais do E também de 1997-01, como leitura descritiva à parte, num
  contexto que começa em 1997-01 só com as métricas do E.
- **Financeiras** (leitura descritiva): banco ou seguradora pelo `Format` do último exercício já divulgado no mês (a
  regra do J, nº247); não financeira = o resto das empresas com exercício divulgado.

## 3. Sinal

Quinze sinais, todos já congelados, cada um na forma "maior = melhor":

| Família | Sinal | Fonte no motor | Forma de ordenação |
|---|---|---|---|
| quant | P/L, EV/EBITDA, P/VPA, Dividend Yield, EV/Receita, FCF Yield, PEG, Lucro Residual | `Contexto.metricas()`, `valor_<MÉTRICA>` (nº179) | a forma de ranking da nº179: E/P, EBITDA/EV, VPA/P, D/P, Receita/EV, FCF/VM, 100·g·E/P e o LR em R$, com os gates, pisos e tetos de lá |
| fundamentalista | margem do LR, do Gordon e do DCF (núcleo do H) | `Contexto.valor_justo()`, V_cons de cada método, onde o método se aplica (nº224) | V_cons ÷ P |
| fundamentalista | margem do I sobre o V_cons,I e sobre o V_base,I | `Contexto.valor_combinado()`, onde k ≥ 2 (nº230) | V_cons,I ÷ P e V_base,I ÷ P |
| fundamentalista | nota do QMJ | `Contexto.qualidade().score["QMJ"]`: a média dos componentes calculáveis (nº247) | a nota |
| fundamentalista | fração do F-score | `Contexto.qualidade().score["FSCORE"]`: sinais aprovados ÷ calculáveis, com pelo menos 7 (nº247) | a fração |

- **Margem como V/P**: a margem 1 − P/V e V/P têm a mesma ordem onde V > 0; com V ≤ 0 a margem passa de 1 e iria para
  o topo, e V/P vai para o fim, como o numerador ≤ 0 da nº179. É a forma do Frankel & Lee (1998).
- **Sem os filtros de entrada**: a ordem dos cenários, a divergência D ≤ 3, a largura L ≤ 1 do I e o teto de margem de
  90% são regras de entrada das carteiras, não parte do sinal; o S testa o sinal contínuo.
- **Lucro residual do E em R$**: é o sinal congelado; ele ordena também por tamanho (limitação, seção 10).
- **Point-in-time**: o sinal de cada mês é o que os estudos usam na decisão do fechamento do último pregão do mês
  (nº235, nº239), com o dado já divulgado.

## 4. Portfólios e correlação de informação

- **Quintis**: em cada mês de formação t, com n empresas do sinal, quintil q = ⌈5 · posto ÷ n⌉, com o posto médio nos
  empates (empresas com o mesmo sinal ficam no mesmo quintil). Q5 é o de maior sinal.
- **Pesos**: iguais dentro do quintil (o principal); **robustez**: pelo valor de mercado em t (preço bruto × quantidade
  vigente, nº159).
- **Retorno do quintil**: a média (ou a média ponderada) dos retornos das empresas no mês t + 1 (seção 6).
- **Spreads**: **Q5 − Q1** e **Q5 − universo**, em que o universo é a média de peso igual das empresas do sinal no mês
  (na robustez por valor, o universo também é ponderado pelo valor de mercado, como os quintis).
  Estatística: d = log(1 + r₅) − log(1 + r_ref) (nº192), anualizada × 12; a diferença aritmética fica ao lado.
- **Giro** de cada quintil: ½ Σ |w_t − w̃_{t−1}|, com w̃ o peso do mês anterior depois do retorno; anualizado × 12.
- **Correlação de informação (IC)**: em cada mês de formação, o Spearman entre o sinal e o retorno acumulado das
  empresas de t a t + h, **h = 1, 12 e 36 meses**; a média no tempo.

## 5. Fim de série

O retorno da posição segue o motor (`portfolio.simular_carteira`, `portfolio.separar_saidas`). Seja u o último mês com
preço do papel e u + 1 o mês da saída:
- **(a)** papel renomeado com o sucessor cotado em u + 1: o valor passa ao sucessor pelo preço dele em u + 1 (retorno 0
  nesse mês) e segue o retorno do sucessor (nº180); sem o sucessor cotado, vira (b).
- **(b)** e **(c)**: a posição sai **ao último preço** (a regra do P, nº272): retorno 0 em u + 1, e o valor rende o
  CDI nos meses seguintes do horizonte.
- **Sensibilidade (a única)**: a (c) com perda total (−100% em u + 1), a regra de A–K (nº180).
- **Retorno do mês com a posição viva**: `fator_continuidade[t] × preço[t] ÷ preço[t − 1] − 1`, a conta do motor no
  tratamento `acao`.

## 6. Dividendos

- Reinvestidos na própria ação: o retorno é o do tratamento `acao` do motor (`Contexto.dados("acao")`): a série
  `AJUSTADO` (nº159), com o JCP líquido (nº188) e a guarda de ajuste inconsistente (nº172).

## 7. Custos e imposto

- Nenhum: o S é bruto (teste de sinal). O giro de cada quintil é reportado para dizer quanto custaria investir nele.

## 8. Inferência e hipóteses

- **Teste**: o bootstrap da nº192 — estacionário, studentizado pelo erro HAC de Newey-West, H0 imposta por
  centragem, B = 10.000, p unilateral (H1: > 0) —, com **defasagem e bloco médio = máx(12, h)** meses. Em amostra
  finita, essa defasagem e esse bloco não cobrem a sobreposição dos horizontes longos: num painel nulo com a forma do
  S, o teste do IC de 12 meses rejeita mais que o nominal (FWER da família perto de 7% a 5%) e o do IC de 36 meses
  também (7–8% a 5%, sem controle de tamanho: é leitura descritiva). Os vereditos ficam pelo teste registrado; o p
  calibrado pelo placebo "fixo" (`sinal.p_calibrado_placebo`) sai ao lado como robustez posterior (nº298).
- **Romano-Wolf** (max-t, os mesmos índices de reamostragem para todas as séries) em duas famílias: **fundamentalista**
  (as 7 margens e notas do H, do I e do J) e **quant** (as 8 métricas do E), separadamente para o Q5 − Q1 e para o IC
  de cada horizonte. Cada série usa os meses que tem dentro dos índices sorteados; o erro HAC de uma série com meses
  faltando usa a série modulada (desvio zero no mês faltante, divisão pelo número de meses presentes), igual ao
  `robustez.erro_padrao_hac` quando não falta nenhum mês.
- **Mínimo detectável**, calculado antes de abrir qualquer resultado: por sinal, com um placebo que troca o sinal por
  um sorteio entre as mesmas empresas cobertas, (i) novo a cada mês e (ii) fixo por papel na janela inteira; 200
  sementes; (z₀,₉₅ + z₀,₈₀) × o erro HAC (× 12 no spread), resumido pela mediana entre as sementes; vale o maior dos
  dois modos. Gravado em `results/S_poder_do_sinal/pre_registro/` (`exportar_estudo.py --estudo S --pre-registro`) e
  registrado na nº289 antes da exportação; a exportação regrava as mesmas tabelas, e a conferência exige que sejam
  iguais. Lido ao lado do mínimo de 3–6 pp das
  carteiras de 10 ações (nº264).
- **Hipóteses** (janela principal, peso igual; p de Romano-Wolf unicaudal na família):
  - **S1** — margem do I sobre o V_cons,I: IC de 12 meses > 0 com p < 5% e Q5 − Q1 > 0 com p < 5%. Confirmada se as
    duas valem, parcial se uma, refutada se nenhuma.
  - **S2** — o mesmo para a nota do QMJ.
  - **S3** — o mesmo para a fração do F-score.
  - **S4** — o mesmo para cada métrica do E, na família quant.
  - **S5** (descritiva) — a monotonicidade dos 5 quintis: a contagem de sinais com o retorno médio crescente de Q1 a
    Q5 e o Spearman entre o número do quintil e o retorno médio.
- **Leituras descritivas pré-registradas** (sem teste e sem critério): os subperíodos 2001–07, 2008–15 e 2016–25; as
  não financeiras sozinhas (quintis e IC); bancos e seguradoras sozinhos (só o IC, nos meses com pelo menos 10, pelo
  `Format` do último exercício divulgado, a regra da nº247); a correlação entre os sinais (o Spearman transversal
  médio e a correlação dos spreads mensais); os 8 sinais do E em 1997–2025; o peso por valor de mercado; a (c) com
  perda total.
- **Por que este teste enxerga mais** que as carteiras de 10 ações: a razão de informação cresce com a raiz da
  amplitude (Grinold, 1989; Consenso 8). O Q5 − Q1 usa todas as empresas com o sinal, todo mês, e cancela o mercado
  entre as pontas; o IC usa a ordem inteira do universo.

## 8.1 Saída

`exportar_estudo.py --estudo S` grava em `results/S_poder_do_sinal/`: `cobertura.csv` (empresas com o sinal por mês,
sem retorno), `minimo_detectavel.csv` (o placebo), `quintis_mensal.csv` e `ic_mensal.csv` (as séries), `spreads.csv` e
`ic.csv` (as famílias, com o p bruto, o de Romano-Wolf e o de Holm), `hipoteses.csv` (S1–S4), `monotonicidade.csv`
(S5), `giro.csv`, `subperiodos.csv`, `nao_financeiras.csv`, `financeiras.csv`, `correlacao.csv`, `quant_1997.csv`,
`config_usado.json` e `diagnostico.json`; o dado da aba "Poder do sinal" em `results/dados/S_sinal.js`. O notebook lê
o resultado gravado com a mesma chave (`sinal.rodar_ou_ler`).

## 9. Parâmetros e onde mudar

| Parâmetro | Valor | Onde |
|---|---|---|
| Número de grupos | 5 | `config.yaml` |
| Mínimo de empresas por mês | 25 | `config.yaml` |
| Horizontes do IC | 1, 12, 36 meses | `config.yaml` |
| Defasagem e bloco médio | máx(12, h) | `sinal.defasagem` (fixo, nº192) |
| B (bootstrap) | 10.000 | `config.yaml` |
| Sementes do placebo | 200 | `config.yaml` |
| Mínimo de financeiras no IC | 10 | `config.yaml` |

## 10. Limitações próprias do estudo

- **Não é investível**: peso igual, rebalanceamento mensal, sem custo; o Q5 − Q1 exige venda a descoberto.
- **Universo pequeno no começo**: com ~40 empresas em 2001, cada quintil tem ~8; os sinais de cobertura baixa ficam
  fora de parte da janela.
- **Sobreposição** nos horizontes de 12 e 36 meses: com 36 meses, a janela tem poucas observações independentes, e o
  IC de 36 meses tem pouco poder.
- **Lucro residual em R$**: ordena também por tamanho.
- **A classificação (b)/(c)** vem da série inteira da Economatica (nº180): a (b) exige que outra classe da mesma
  empresa continue cotada depois da saída. No principal, (b) e (c) saem igual (ao último preço); só na sensibilidade
  da perda total essa classificação, que olha meses à frente, separa as duas.
- **O placebo "fixo"** sorteia um número por papel, não por empresa: a empresa que troca de classe escolhida recebe
  outro sorteio (raro; nº150).
- **Sinais discretos ou concentrados num valor** (a fração do F-score, a nota do QMJ, o DY das não pagadoras em
  zero): com o posto médio, os empates ficam no mesmo quintil, que pode crescer além de 1/5 (o Q1 do DY é o grupo das
  não pagadoras) e esvaziar um quintil vizinho em alguns meses; o retorno do quintil vazio fica sem número nesse mês, e
  a média de cada quintil (S5) e o giro usam os meses que ele tem. O tamanho médio de cada quintil e os meses com
  quintil vazio ficam no `diagnostico.json`.
- **Os sinais não são cegos no nível de carteira**: os resultados das carteiras de 10 ações de E, H, I, J e K foram
  vistos antes desta especificação; o comportamento no universo inteiro nunca foi calculado.
- **Ajuste a fatores**: não há regressão em fatores locais; o S mede a ordem do retorno bruto.

## 11. Decisões que definem o estudo

- nº287 — a especificação proposta; nº288 — a confirmação, o congelamento e as precisões de implementação (o mês da
  saída, os dois contextos, as financeiras, a série modulada).
- Herdadas: nº159 (séries), nº172 (guarda), nº179 (forma de ranking), nº180 e nº272 (fim de série), nº188 (JCP), nº191
  (universo), nº192 (inferência), nº224 (H), nº230 (I), nº244 e nº247 (J), nº264 (o poder das carteiras de 10).

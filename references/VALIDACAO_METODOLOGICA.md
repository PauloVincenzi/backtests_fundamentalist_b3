# Validação metodológica — motor, simulação, métricas e resultados

> **Relatório datado de 02/10/2026** (movido da raiz para `references/` na decisão nº182, 03/10/2026). Veredito e
> evidências em `DECISOES.md` nº176–nº178 e nº184. Depois deste relatório, as nº179–nº181 mudaram três pontos da
> seção 6: a métrica negativa (item 1: ranking na forma de rendimento, EV ≤ 0 fora), a deslistagem (item 5:
> troca de classe da mesma empresa vira venda ao último preço) e a régua do F (item 6: rotação sorteada). Os
> números depois dessas mudanças estão na nº183; as ressalvas vigentes, no `README.md`.

Sessão de 02/10/2026. Oito auditorias independentes em paralelo (A1–A8), síntese
cruzada com teste de cada achado, correção só de bug inequívoco de
implementação (com teste de regressão) e reexportação de tudo. Registro
completo em `DECISOES.md`, decisões nº176 e nº177.

## 1. Veredito

**Sim, com ressalvas.**

- **As contas estão certas e foram verificadas de forma independente.**
  - Três auditores reproduziram exatamente as simulações publicadas (diferença ≤ 6e-11).
  - A reimplementação às cegas das métricas de valuation bate 100% em 6 de 8.
  - As métricas de desempenho e os benchmarks batem até a precisão de máquina.
  - Tudo se reproduz bit a bit, e a interface mostra exatamente o que está em `results/`.
  - A regra point-in-time não deixa vazar dado futuro: 0 violações em 121.109 linhas e 44 de 44 decisões sorteadas com todos os insumos já públicos.
- **Oito bugs foram corrigidos e tudo foi reexportado.** Nenhum mudou A–E em mais de 0,3 pp de CAGR; o F mudou até 5,3 pp numa métrica.
- **O que não se sustenta sem ressalva:**
  1. "As métricas batem CDI e Ibovespa" só vale com dividendo reinvestido. O excesso nasce em 1997–2006, quando a data de divulgação é estimada. No E, nenhuma métrica é significativa contra o CDI.
  2. O F está 3 a 5 vezes acima do prêmio de valor da literatura. Pelos fatores do NEFIN, é tamanho/iliquidez, régua fraca e ausência de custo, não valor.
  3. EV/EBITDA e EV/Receita põem EV negativo no topo como "o mais barato": 19% e 31% das posições do top-10.
  4. A perda total na deslistagem deprime o A.
- **Para novos estudos o motor serve.** Para citar resultado, use as ressalvas da seção 5 e decida antes os pontos da seção 6.

## 2. Aspectos auditados

Legenda: **OK CONFIRMADO** (testado, sem defeito) · **BUG CORRIGIDO** (com teste
de regressão em `src/tests/test_validacao_metodologica.py`) · **BUG ABERTO** ·
**LIMITAÇÃO DOCUMENTADA** (premissa ou escolha de método, com o efeito medido;
decisão sua) · **NÃO TESTADO**.

| Aspecto | Veredito | Evidência (quem, o quê) |
|---|---|---|
| Índice de quota com aportes; provento reinvestido como retorno | OK CONFIRMADO | A3: carteira de 1 ação reproduz a série do papel em 130 de 132 casos (6 cenários × 11 tickers × 2 máscaras) com diferença ≤ 3e-15; os 2 restantes são o caso de preço 0 (corrigido abaixo); a quota é invariante ao aporte (≤ 5,8e-15) |
| Caixa ocioso rende CDI | OK CONFIRMADO | A3: carteira 100% em caixa = CDI recalculado da série do BCB (quota Q 37,1789075875 nos dois); A5: FCF Yield em caixa até 2006 tem razão quota/CDI = 1,0000000000 |
| Os 3 tratamentos de dividendo e a guarda contra dividendo contado duas vezes | OK CONFIRMADO | A3 (teste a e `ValueError` da guarda) |
| Motor rotativo (venda ao sair do top-N, venda adiada sem negócio, custo-base, 15%, compensação de prejuízo) | OK CONFIRMADO | A3: caso sintético com imposto calculado à mão, diferença 0 em todas as colunas |
| Isenção de R$ 20 mil/mês | LIMITAÇÃO DOCUMENTADA | A3: não implementada; efeito −0,011 a +0,077 pp no CAGR |
| Custo-base do rotativo no cenário `acao` | LIMITAÇÃO DOCUMENTADA | A3: o provento reinvestido pela série AJUSTADO não entra no custo-base, o imposto sai maior (M_acao DY: R$ 2,16 mi × 0,87 mi), CAGR +0,003 a +0,064 pp |
| Ticker com preço 0 sorteado | BUG CORRIGIDO | A3: o caixa destinado a ele sumia (sintético: aporte 100 → valor 50); 0 casos no universo real; agora preço ≤ 0 não é sorteável |
| Valor em R$ do CDI e do Ibovespa | BUG CORRIGIDO | A7 e A3, independentes: o aporte do benchmark rendia o próprio mês, o da carteira só o seguinte; valor final do CDI inflado 1,28–1,49%, do Ibovespa 1,09–1,54% |
| Blocos de 12 meses | BUG CORRIGIDO | A7: o 1º bloco tinha 11 retornos (174 de 174 linhas) |
| Mistura de `cfg` e `ctx.cfg` em `rodar_estudo` | BUG CORRIGIDO (latente) | A8: com cfg diferente do contexto, a carteira aportava R$ 1.000 e o benchmark R$ 2.000, sem erro; não afetava o publicado; agora levanta erro |
| CAGR, volatilidade, drawdown, Sharpe, Sortino, Calmar, excessos | OK CONFIRMADO | A7: recálculo independente de 282 linhas, max\|Δ\| ≤ 5e-15 |
| CDI e Ibovespa mensais | OK CONFIRMADO | A7: CDI (série 4389, % a.a. base 252) e Ibovespa (último fechamento do mês) reconstruídos, diferença 0 / 1,1e-16; a série do Ibovespa (yfinance) não foi conferida contra a oficial da B3 (NÃO TESTADO) |
| Bootstrap, IC 90%, teste pareado e Bonferroni | OK CONFIRMADO na implementação; LIMITAÇÃO DOCUMENTADA na construção do p | A7: reproduzido exatamente (384 linhas); o p publicado é P*(diferença* ≤ 0), não centrado sob H0 — com p centrado, 5 de 13 linhas com p ajustado < 0,05 perdem a significância |
| Janelas sobrepostas tratadas como independentes | OK CONFIRMADO | A7: nenhuma estatística publicada as usa |
| Reprodutibilidade | OK CONFIRMADO | A8: A, E e F reexecutados 2× no mesmo processo e 1× em outro, bit a bit iguais a `results/` (até os bytes do parquet); 0 empates no corte do top-N |
| Interface × results × notebooks | OK CONFIRMADO | A8: 502.428 valores da interface conferidos, 0 divergências; notebooks × results em todas as células conferidas |
| Proveniência no `config_usado.json` | LIMITAÇÃO DOCUMENTADA | A8: cita o sha da base final e do universo, não o commit do código, as versões dos pacotes nem o sha do CDI/IPCA/Ibovespa |
| P/L, EV/EBITDA, P/VPA, EV/Receita, FCF Yield, PEG (cálculo) | OK CONFIRMADO | A1: reimplementação cega bate 100% (diferença < 1%) nas linhas comparáveis; caso inteiro conferido à mão (WEGE3 2015-06, 8 de 8) |
| P/L com lucro dos controladores ≤ 0 | BUG CORRIGIDO | A1: a cascata caía no lucro consolidado (582 linhas, 21 posições no top-10), contra a especificação (nº167: consolidado só onde falta) |
| P/VPA com PL dos controladores ≤ 0 | BUG CORRIGIDO | A1: caía no PL total (89 linhas, 33 posições no top-10), contra a nº42 |
| Valor de mercado das units | BUG CORRIGIDO | A5 e a síntese: preço da unit (pacote de k ações) × quantidade por ação → valor k vezes maior; o P/L do motor dava k × o P/E da Economatica nas 26 units com P/E (k = 2 a 7); 2.001 ticker-mês |
| Provento com evento estrutural no mesmo mês | BUG CORRIGIDO | A1: o portão do provento trocava o texto pelo implícito no fator calculado sobre preço de outra base (RSID3 2008-03: DY 3,27% × 1,77% correto); 324 linhas de DY |
| PEG: balanço do ano anterior ainda não público | BUG CORRIGIDO | A2: 121 linhas (35 PEG válidos) usavam um balanço reapresentado antes de ele ser público |
| PEG: busca do balanço de um ano antes pela data | OK CONFIRMADO | A1 (37.369/37.369) e A2 |
| EV ≤ 0 (caixa líquido maior que o valor de mercado) | LIMITAÇÃO DOCUMENTADA — grave | A1 e síntese: múltiplo negativo é ordenado como "o mais barato"; nas rodadas trimestrais ocupa 217 de 1.160 posições do top-10 de EV/EBITDA (19%) e 359 de 1.160 de EV/Receita (31%), medido depois das correções, e entre negativos a ordem se inverte (menos EBITDA = "melhor") |
| EV sem participação de não-controladores | LIMITAÇÃO DOCUMENTADA | A1: a Economatica soma `MinInt` (100% das linhas); `MinInt` > 5% do EV em 15.756 de 100.518 linhas; 513 posições do top-10 de EV/EBITDA trocariam |
| Cascata EV/EBITDA → EV/EBIT | LIMITAÇÃO DOCUMENTADA | A1: 54% das linhas de 1997–2009 são EV/EBIT, que é ~1,33× o EV/EBITDA — dois múltiplos no mesmo ranking |
| Lucro Residual em R$ absolutos | LIMITAÇÃO DOCUMENTADA | A1, A4: ranqueia por tamanho (82% das posições no decil superior de valor de mercado); com PL ≤ 0 o PL negativo aumenta o LR (37 posições no top-10) |
| FCF: sinal (CFO − capex) e denominador | OK CONFIRMADO | A5, A1: FCF = CFO + `Net Pu Per Ast` em 100%; `FCF/Mkt Cap` da Economatica reproduzido em 99,93% |
| Disponibilidade do fundamento (regra `DATA_DISPONIVEL < DATA_DECISAO`) | OK CONFIRMADO | A2: 0 violações em 121.109 linhas; 44 de 44 decisões sorteadas com todos os insumos já públicos |
| Disponibilidade estimada 1997–2010 (fallback +90/+140 dias) | LIMITAÇÃO DOCUMENTADA | A2: 100% das linhas até 2010; medido em 2010+, 4,7–4,8% dos balanços saem depois do fallback, e esses são mais de prejuízo (45,6% × 27,4%); efeito no retorno não medido |
| Versões originais dos balanços | LIMITAÇÃO DOCUMENTADA | A2: 92,3% dos balanços anteriores a 2010 foram alterados pela Economatica em 2010+; não há versão "como entregue" |
| Universo: filtro mensal de liquidez | OK CONFIRMADO (sem antecipação) | A2: dias ≥ 3 e volume ≥ R$ 10 mil no próprio mês, 229.323/229.323 |
| Universo: filtro de identidade na Economatica de hoje | LIMITAÇÃO DOCUMENTADA | A2: exclui 5–10% dos candidatos-mês em 1997–2000 (0,4–1,2% do volume), e os excluídos param de negociar mais (50,6% × 14,0% em 24 meses) — sobrevivência ex post; retorno dos excluídos não medido |
| Universo: tamanho, uma classe por empresa, sobrevivência na seleção | OK CONFIRMADO | A4: mínimo 163 empresas; 93.190 empresa-mês com uma classe cada; deslistadas presentes enquanto negociavam |
| Deslistagem = perda total | LIMITAÇÃO DOCUMENTADA — grave | A3, A4, A5: só 6 de 635 deslistagens têm colapso de preço; troca de classe da mesma empresa (VALE5→VALE3, PCAR4→PCAR3...) também vira perda total; converter a classe extinta na continuação muda o A em +1,17 pp e o excesso do E sobre o A em −0,7 a −0,9 pp; sair pelo último preço (limite superior) muda o A em +6 pp |
| Rodada com menos de N elegíveis | LIMITAÇÃO DOCUMENTADA | A4: o aporte inteiro vai para os que houver (B Saúde 2003: R$ 48 mil numa ação); depois de meses sem elegível, o caixa acumulado entra de uma vez (FCF 2006: R$ 96 mil em 10 nomes) |
| Dedupe não junta grupo econômico | LIMITAÇÃO DOCUMENTADA | A5: holding e controlada entram juntas (TNLP4 + TMAR5, GOAU4 + GGBR4) |
| Setor e empresa pelo cadastro de hoje | LIMITAÇÃO DOCUMENTADA | A2: não point-in-time; efeito não medido |
| Data de decisão sem calendário de feriados | LIMITAÇÃO DOCUMENTADA | A2: 8 meses; 115 linhas usam balanço divulgado no próprio dia |
| Quantidade de ações na data-com do evento | LIMITAÇÃO DOCUMENTADA | A2: na consolidação, o evento entra pela data-com; 162 linhas do universo com preço pré-evento × quantidade pós-evento (19 em mês de rodada Q) |
| Conversão do provento em mês sem negócio | LIMITAÇÃO DOCUMENTADA | A3: a razão EX/BRUTO é a do último mês com negócio; casos isolados grandes (CGRA3 2004-12), efeito agregado ≤ 0,024 pp |
| Régua do F (aleatório que nunca vende) | LIMITAÇÃO DOCUMENTADA | A3: rodar o motor rotativo com ranking sorteado já rende mais que o A (Q 12,73% × 11,89%; M 15,62% × 12,22%); o F publicado fica acima do p90 dessa rotação sem sinal |
| Quota do `nenhum` (só preço) contra benchmarks de retorno total | LIMITAÇÃO DOCUMENTADA | A7, A6: o CDI e o Ibovespa (índice de retorno total) incluem a renda; a quota do `nenhum` não inclui o provento retirado |
| Custo de transação, spread, impacto e liquidez na ponta | LIMITAÇÃO DOCUMENTADA (premissa deliberada) | A6: giro do top-10 de 33–57% por trimestre; com o custo médio de 2009 (1,22%), −1,6 a −2,8 pp/ano; com o de 1999 (2,95%), −3,9 a −6,7 |

## 3. FCF Yield: resposta fechada

**Não é bug. É artefato de cobertura até 2006 e, depois disso, resultado real fraco.**

**Verificado sem defeito:**
- O mecanismo de caixa: no trecho sem nenhuma empresa elegível, a quota do FCF Yield é igual à do CDI (razão 1,0000000000 nos 6 cenários).
- O sinal: FCF = fluxo de caixa operacional − capex (`IFIN__FCF__12m` = CFO + `Net Pu Per Ast` em 100% das linhas).
- O denominador: o `FCF/Mkt Cap` da própria Economatica é reproduzido em 99,93% de 65.272 linhas.
- O ranking: nenhuma das 790 escolhas trimestrais tem yield ≤ 0 ou ausente.

**Cobertura.** O 1º balanço com FCF de 12 meses na Economatica é 2004-12, com 2 empresas. Em 2005-12 já são 149, e a DFC ampla vem em 2008-12. Na base point-in-time, o 1º mês com FCF Yield entre as classes escolhidas é **2006-05**. Os 112 meses anteriores (1997-01 a 2006-04) têm universo vazio, e o aporte fica no CDI. Depois disso nunca há menos de 47 empresas com a métrica. A nº173 dizia "sem dado de 1997 a 2004"; isso está corrigido na nº176.

**Decomposição temporal** (Estudo E, CAGR % a.a. da quota mediana, depois das correções da nº176; "outras 7" é a faixa das demais métricas; "> CDI" conta quantas delas batem o CDI no trecho):

| Cenário | Trecho | FCF Yield | CDI | Aleatório A | Ibovespa | Outras 7 | > CDI |
|---|---|---|---|---|---|---|---|
| Q_carteira | janela 1997-03→2025-12 | 11,71 | 13,40 | 11,69 | 10,54 | 13,84–19,70 | 7 |
| Q_carteira | caixa 1997-03→2006-05 | **20,84** | **20,84** | 22,52 | 16,45 | 25,33–42,55 | 7 |
| Q_carteira | 2006-05→2025-12 | 7,68 | 10,08 | 6,95 | 7,87 | 7,57–11,74 | 4 |
| Q_carteira | 2009-12→2025-12 | 6,59 | 9,70 | 5,80 | 5,48 | 6,04–12,24 | 2 |
| Q_acao | janela | 10,86 | 13,40 | 12,80 | 10,54 | 13,11–18,69 | 5 |
| Q_acao | 2006-05→2025-12 | 6,48 | 10,08 | 6,70 | 7,87 | 4,49–9,23 | 0 |
| Q_nenhum | janela | 7,69 | 13,40 | 6,27 | 10,54 | 6,89–12,77 | 0 |
| Q_nenhum | 2006-05→2025-12 | 2,04 | 10,08 | 2,16 | 7,87 | 1,24–5,98 | 0 |
| M_carteira | janela 1997-01→2025-12 | 9,98 | 13,45 | 12,10 | 10,96 | 13,73–18,71 | 7 |
| M_carteira | 2006-04→2025-12 | 5,19 | 10,10 | 6,76 | 7,29 | 7,05–11,62 | 4 |
| M_acao | 2006-04→2025-12 | 2,16 | 10,10 | 6,11 | 7,29 | 4,68–9,74 | 0 |
| M_nenhum | 2006-04→2025-12 | −1,49 | 10,10 | 2,04 | 7,29 | 1,11–6,01 | 0 |

**Leitura.**
- No trecho em caixa o FCF Yield **não perde do CDI**: empata, como tem de ser. Quem ganha do CDI ali são as outras métricas, que fazem 25% a 43% ao ano em 1997–2006.
- O FCF fica abaixo do CDI na janela inteira por dois motivos:
  - passou em caixa justamente o período em que as ações de valor dispararam;
  - depois de 2006 rende pouco.
- **Efeito de safra.** Na 1ª seleção entram de uma vez R$ 96–97 mil de caixa acumulado em 10 nomes. No mensal, 4 dos 10 eram do grupo Telemar/Brasil Telecom; 6 dos 10 foram a zero, e o lote vale 0,60× em 2025-12. Isso explica por que o mensal fica pior que o trimestral.
- **Resíduo real** (A5, contrafactual T2): com todas as métricas partindo do zero em 2006-05, o FCF Yield faz 8,0–8,5% em `acao`/`carteira`.
  - Fica em 7º ou 8º lugar entre as 8 métricas.
  - Fica de 0,4 a 1,8 pp abaixo do aleatório A. O CDI do trecho é 10,1%, e P/L, P/VPA, EV/Receita e EV/EBITDA fazem 13,7–17,7%.
  - Isso foi medido antes das correções, mas o CDI e o FCF do E mudaram menos de 0,05 pp com elas.
  - Continua assim com capex bruto, com o valor de mercado da Economatica, com teto de 100% e com outra regra de deslistagem.
- **O que a métrica escolhe na prática:** microcaps em reestruturação (55% das escolhas no quintil inferior de valor de mercado; MGEL4, CTKA4, PDGR3 em recuperação judicial) e a ITSA4. A ITSA4 é holding de banco e passa pela regra "FCF de banco = ausente" porque o setor dela é "Não Classificado".

**A sua intuição sobre o FCF não é fato estabelecido** (A6):
- **A favor:** o TCC de De Paula (2024, UFU, `references/`) põe o P/FCL em 1º lugar (18,79% a.a. em 2008–2022), praticamente empatado com o P/EBITDA (18,72%). Mas a ordem entre os quintis é fraca: até o pior quintil bate a carteira neutra. Hou, Karolyi & Kho (2011) acham fluxo de caixa/preço forte no mundo, mas não no Brasil especificamente, e com outra definição.
- **Contra:** Cordeiro & Machado (2013) acham fluxo de caixa/preço **invertido** no Brasil em 1995–2008. Rocha Santos & Montezano (2011) e Noda, Martelanc & Kayo (2016) apontam P/L (ou lucro/preço) como o melhor critério.
- **Conclusão:** na literatura brasileira o FCF Yield não é superior às outras métricas. Neste projeto ele é o último na janela comum.

## 4. Plausibilidade contra a literatura

Fontes levantadas pelo auditor A6. Os números da literatura vêm com a fonte; os do projeto vêm de `results/`, depois das correções.

**E (compra e nunca vende): compatível com a literatura.**
- **Excesso sobre o aleatório A** em `Q_carteira`: P/L +2,8 pp, EV/EBITDA +6,0, P/VPA +8,0, DY +6,1, EV/Receita +5,7, FCF 0,0, PEG +2,2 e LR +2,2.
- **Comparações:**
  - O P/VPA do E rende 16,6% a.a. em 2001-01..2023-08 (medido antes das correções, que o mudaram em +0,06 pp). O terço mais barato por book-to-market do NEFIN (pesos iguais) rende 17,1% no mesmo período.
  - O HML do NEFIN rende 8,5% a.a. em 2001–2025 (t = 2,9).
  - Nos quintis de De Paula (2024), o mais barato fica +4,5 a +10 pp acima da carteira neutra.
  - Em Rocha Santos & Montezano (2011, RCF), o quartil de P/L mais barato fica +12,8 pp reais acima em 1989–2008.
- **Fatores:** regredido nos 5 fatores do NEFIN, nenhum alfa do E é significativo (|t| < 1,2).

**F (rotação): acima do prêmio de valor e só comparável aos backtests mais otimistas.**
- **Excesso sobre o A** (`Q_carteira`, depois das correções): P/L +22,0 pp, EV/EBITDA +18,7, P/VPA +17,0, DY +16,1, PEG +14,1, EV/Receita +12,6, LR +6,6, FCF +0,8.
- **Fatores (A6, antes das correções):** regredido nos fatores do NEFIN, o F tem alfa de 10 a 23% a.a. (t de 2,0 a 3,6), com exposição a valor (HML) praticamente nula. O excesso do P/L do F correlaciona 0,54 com o fator de tamanho, 0,51 com o de iliquidez e −0,01 com o de valor.
- **Em que literatura ele cabe:** só nos backtests concentrados, com pesos iguais, small caps e sem custo.
  - Graham em Domingues et al. (2022, BBR): 36% a.a. em 2006–2019, mas com alfa de só 4,8% nos 5 fatores.
  - Fórmula Mágica só com empresas abaixo de R$ 1 bi, em Barbon et al. (2025): 30,4% a.a., contra 12,8% das acima de R$ 1 bi.
- **Por métrica:**
  - P/L: o excesso aparece nos 5 subperíodos.
  - P/VPA: vem quase todo de 2002–2007 (+0,5 pp de 2010 em diante).
  - EV/EBITDA: dependia de um mês extremo de dado (1999-03, LIPR3 ×13,9; sem os 5 melhores meses, 27,4% → 17,6% antes das correções).

**"7 de 8 métricas vencem CDI e Ibovespa", tratado como anomalia** (depois das correções):

| | Q_carteira | Q_acao | Q_nenhum | M_carteira | M_acao | M_nenhum |
|---|---|---|---|---|---|---|
| E: métricas que vencem os dois | 7 de 8 | 5 de 8 | 0 de 8 | 7 de 8 | 5 de 8 | 0 de 8 |
| F: métricas que vencem os dois | 7 de 8 | 7 de 8 | 5 de 8 | 7 de 8 | 7 de 8 | 6 de 8 |

O que explica a anomalia no E:
1. Só vale com o dividendo reinvestido.
2. Nasce em 1997–2006. Depois de 2006-05, em `Q_carteira`, só 4 de 8 batem o CDI; em `Q_acao`, nenhuma.
3. Nenhuma métrica é significativa contra o CDI (menor p ajustado 0,49).

O que explica a anomalia no F:
1. O mecanismo: uma rotação com ranking sorteado já supera o A.
2. Tamanho e iliquidez: o universo aceita ações com R$ 10 mil de volume no mês, contra mais de R$ 500 mil por dia no NEFIN.
3. A ausência de custo: com giro de 33–57% por trimestre, um custo de 1,22–2,95% por operação tira 1,6 a 6,7 pp por ano.

Nada disso aparece como viés de antecipação: em 2010+, com data de divulgação observada, o P/L do F mantém +14 pp.

**Fontes:**
- De Paula, E. E. (2024), *Backtesting do efeito valor…*, TCC UFU (`references/BacktestingEfeitoValor.pdf`, Tab. 2 e 5–8).
- NEFIN/FEA-USP, *Risk Factors* e *Portfolios* (nefin.com.br/data/risk-factors/), cálculo do A6 em 02/10/2026.
- Rocha Santos & Montezano (2011), *Revista Contabilidade & Finanças* 22(56).
- Domingues et al. (2022), *Brazilian Business Review* 19(5).
- Conceição (2021), *Revista Produção Online* 21(4).
- Barbon, Aguiar, Gaio & Pimenta Jr. (2025), anais Even3.
- Silva, Faria & Vieira (2021), RCMCC-UERJ.
- Noda, Martelanc & Kayo (2016), RCF 27(70), só o resumo.
- Cordeiro & Machado (2013), RBGN 15(46).
- Machado & Medeiros, BBR 9(4), só o resumo.
- Sanvicente (2012), RBFin 10(2), custo de transação.
- Hou, Karolyi & Kho (2011), *Review of Financial Studies* 24(8).

**Não encontrado:** literatura brasileira sobre EV/Receita e PEG, e estudo brasileiro que meça custo de transação em estratégias top-N.

## 5. Ressalvas para citar ao reportar resultado

Para citar junto de qualquer resultado deste projeto:

1. **Sem custo de transação, spread nem impacto de mercado.** Só o F paga imposto (15% sobre ganho, sem a isenção de R$ 20 mil/mês, que pesaria até 0,08 pp). A rotação gira 33–57% da carteira por trimestre. Com o custo médio estimado do mercado brasileiro (1,22% em 2009; 2,95% em 1999; Sanvicente 2012), o F perderia 1,6 a 6,7 pp por ano. Em ações pouco líquidas o custo tende a ser maior.
2. **Data de divulgação estimada antes de 2010.** De 1997 a 2010, cada balanço entra 90 dias (ITR) ou 140 dias (DFP) depois da data do balanço. Medido em 2010+, 4,7–4,8% dos balanços saem depois desse prazo, e esses são mais de prejuízo. A base também não guarda a versão original dos balanços: 92% dos anteriores a 2010 foram alterados pela Economatica depois de 2010.
3. **O excesso das métricas de valor está concentrado em 1997–2006.** Nesse período, em `Q_carteira`, as métricas fazem 25–43% a.a. contra 20,8% do CDI. Depois de 2006 o quadro é bem mais modesto.
4. **Deslistagem = perda total.** É premissa conservadora e inclui troca de classe da mesma empresa (ex.: VALE5 → VALE3). Converter a classe na continuação daria +1,2 pp ao A; sair pelo último preço, cerca de +6 pp (limite superior).
5. **Universo amplo e ilíquido.** Basta negociar em 3 dias e somar R$ 10 mil no mês, e são pesos iguais. O filtro de identidade (ticker que existe na Economatica de hoje) tira 5–10% dos candidatos de 1997–2000, que tendem a parar de negociar (sobrevivência ex post; retorno dos excluídos não medido).
6. **Setor e empresa pelo cadastro de hoje**, não da época. Holding e controlada contam como empresas distintas.
7. **Consolidado × individual:** a Economatica serve o balanço individual onde não há consolidado. Os casos ambíguos vão de 8,2% (1997) a 4,3% (média 2004–2025) (nº162).
8. **Definições de métrica:**
   - EV/EBITDA e EV/Receita aceitam EV ≤ 0, que entra como "o mais barato".
   - O EV não soma a participação dos não-controladores.
   - Antes de 2010, o EV/EBITDA cai para EV/EBIT em metade das linhas.
   - O Lucro Residual é absoluto em R$ (ranqueia por tamanho).
   - O FCF usa capex líquido de venda de ativos.
9. **Cenário `nenhum`:** a quota mede só preço; o CDI e o Ibovespa são de retorno total.
10. **Significância:** o p-valor do bootstrap não é centrado sob a hipótese nula, e o Bonferroni corrige só dentro de cada cenário. Com o p centrado, 5 de 13 linhas significativas a 5% deixam de ser.
11. **A régua do F é o aleatório que nunca vende.** Uma rotação com ranking sorteado já rende mais que ele.
12. **Units:** o número de ações de cada unit vem do P/E da própria Economatica. A BBTG11 fica sem valor de mercado.
13. **Valores nominais.** O aporte total também aparece em R$ de dez/2025 (IPCA). Na interface, os N diferentes de 10 rodam 100 simulações, não 500.

## 6. O que precisa de decisão sua

Nada disso foi alterado, porque muda metodologia. A recomendação vem por item.

1. **EV ≤ 0 em EV/EBITDA e EV/Receita** (o mais urgente). Recomendo excluir EV ≤ 0 dessas duas métricas. Alternativa: ranquear pelo rendimento (EBITDA/EV, receita/EV) só com EV > 0.
2. **EV com participação de não-controladores.** Recomendo somar `MinInt`, como a própria Economatica faz.
3. **Cascata EV/EBITDA → EV/EBIT.** Recomendo não misturar: sem EBITDA, a métrica fica ausente.
4. **Lucro Residual.** Recomendo normalizar (LR ÷ valor de mercado) e excluir PL ≤ 0.
5. **Deslistagem.** Recomendo pelo menos tratar a troca de classe da mesma empresa como conversão a preço de mercado (já medido: +1,2 pp no A). OPA e incorporação entre empresas pedem uma fonte do tipo de evento, que a base não tem.
6. **Régua do F.** Recomendo acrescentar a "rotação aleatória" (mesmo motor rotativo, ranking sorteado, 500 simulações) como referência de primeira classe para o F.
7. **Teste de significância.** Recomendo p centrado (ou permutação) e mais réplicas como coluna principal.
8. **Cenário `nenhum`.** Recomendo contar o provento retirado como distribuição na quota (retorno total de quem saca o dividendo) ou rotular "retorno de preço".
9. **Sensibilidades que faltam:** liquidez mínima no padrão do NEFIN e custo de transação para E/F e para o mensal.
10. **Pipeline de dado** (CLAUDE.md pede alinhar com você):
    - quantidade de ações aplicada na data-com do evento;
    - data de decisão sem calendário de feriados;
    - dicionário de `base_final` dizendo "data-ex" onde é data-com;
    - filtro de identidade do universo.
11. **Proveniência.** Recomendo gravar no `config_usado.json` o commit do código, as versões dos pacotes e o sha do CDI/IPCA/Ibovespa (barato, não muda resultado).
12. **Arquivos de processo:** `ANALISE_MIGRACAO_ARQUITETURA.md` e `ESTADO_REFATORACAO.md` (seção 8).
13. **Código morto:** 7 funções do motor sem nenhuma referência (seção 8).
14. **Pendente de antes:** NAICS dentro de "Outros" (Saúde do Estudo B).

## 7. O que mudou com as correções (antes → depois)

Os 6 notebooks e a exportação da interface rodaram de novo com o motor corrigido (`3636e5f`, `bfdc305`). Antes = resultados publicados até a sessão 14; depois = os de agora.

| O que | Antes | Depois |
|---|---|---|
| Maior mudança de CAGR no A / B / C / D | — | 0,01 / 0,04 / 0,03 / 0,06 pp |
| Maior mudança de CAGR no E | — | 0,29 pp (EV/Receita `M_carteira`: 18,27% → 17,98%) |
| F, EV/EBITDA `Q_carteira` / `M_carteira` | 27,38% / 27,20% | 30,36% / 32,49% |
| F, P/VPA `Q_carteira` | 31,08% | 28,65% |
| F, EV/Receita `Q_carteira` | 26,45% | 24,33% |
| F, Dividend Yield `Q_carteira` / `M_carteira` | 26,96% / 33,43% | 27,77% / 34,63% |
| F, P/L `Q_carteira` | 33,13% | 33,70% |
| Valor final do CDI, A `Q_carteira` | R$ 862.309 | R$ 849.622 (−1,47%) |
| Valor final do Ibovespa, A `Q_carteira` | R$ 632.319 | R$ 625.483 (−1,08%) |
| Blocos de 1 ano no mensal | 29 (o 1º com 11 meses) | 28 (todos com 12) |
| E, P/VPA `Q_carteira`: p ajustado contra o A | 0,044 | 0,052 (deixa de ser significativo a 5%) |
| Posições do top-10 trimestral com EV ≤ 0 (EV/EBITDA / EV/Receita) | 173 / 311 de 1.160 | 217 / 359 de 1.160 |

**Por que o F muda tanto e o E quase nada.** O F guarda só as 10 primeiras do ranking de cada rodada. Por isso qualquer mudança no ranking troca a carteira inteira:
- units com o valor de mercado certo;
- P/L e P/VPA sem a porta lateral do consolidado;
- DY sem o provento errado nos meses de desdobramento.

O E nunca vende e acumula de 44 a 179 posições, então a mesma mudança se dilui. Os textos de leitura dos 6 notebooks foram atualizados com os números novos.

## 8. Limpeza de arquivos

**Apagado nesta sessão** (sobra de processo ou arquivo gerado, sem leitor):
- `.pytest_cache/` e os `__pycache__/` de `src/` (gerados, ignorados pelo git);
- `commits_pendentes.md`, uma nota não versionada de 16/09 cujo conteúdo inteiro era "nada a comitar" (transcrito aqui e na nº177).

Também atualizei o comentário do `.gitignore`, que ainda falava de `data/snapshot_painel/`.

**Conferido e sem sobra:**
- `results/` só tem o formato novo. Os 6 `interface.html` por estudo e os arquivos da era CVM saíram na refatoração (nº174).
- Nenhum script ou módulo órfão: todo módulo de `src/engine/` e todo script de `src/scripts/` tem quem o importe ou cite.
- Nenhum artefato de teste versionado.
- Nada em `data/` foi apagado.

**Para você decidir:**
- `ANALISE_MIGRACAO_ARQUITETURA.md` (61 KB). As decisões D1–D14 já estão em `DECISOES.md` (nº149–nº175), mas as seções 5 (pesquisa da interface) e 6 (CDI na hiperinflação de 1986–1994) só existem lá. Recomendo movê-lo para `references/` como material de pesquisa, em vez de apagar.
- `ESTADO_REFATORACAO.md` (5 KB). É o handoff da refatoração, já fechado, e tudo nele está em `DECISOES.md` (nº148–nº175). Recomendo apagar.
- `data/setor_mapping.csv`: mapa setorial da era CVM, sem leitor no motor atual.
- **7 funções do motor sem nenhuma referência:**
  - `benchmarks.retorno_trimestral_ipca`
  - `benchmarks.retorno_trimestral_ibovespa`
  - `data_io.load_indicadores_mercado`
  - `data_io.load_quantidade`
  - `portfolio.mascara_de_eventos`
  - `portfolio.neutralizar_preco_marcacao`
  - `universe.filtro_setor`
- Mais 3 usadas só por testes: `metrics.janelas_moveis`, `metrics.tabela_janelas_todas` e `metrics.taxa_retorno_anualizada_aportes`. A última assume aporte igual em todo período, o que daria errado no trimestral.

**Onde está o trabalho dos auditores.** Os scripts ficaram na pasta temporária da sessão, fora do repositório e não versionada. O que eles provaram está registrado aqui, em `DECISOES.md` (nº176) e, para os bugs corrigidos, em testes de regressão (`src/tests/test_validacao_metodologica.py`).

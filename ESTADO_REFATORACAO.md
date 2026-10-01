# Estado da refatoração geral (motor, estudos, interface, dados)

Handoff vivo da sessão de 01/10/2026. Atualizado ao fim de cada camada.
Base factual: `ANALISE_MIGRACAO_ARQUITETURA.md`. Decisões: `DECISOES.md`,
Sessão 14 (nº148 em diante).

## 1. Estado por camada

| Camada | Status | Portão | Arquivos tocados |
|---|---|---|---|
| 0 — plano, registro, handoff | CONCLUÍDA | passou | `ESTADO_REFATORACAO.md`, `DECISOES.md` (nº148–nº165) |
| 1 — testes de caracterização | CONCLUÍDA | passou (41/41) | `src/tests/` (conftest, sintetico, 5 arquivos), `pytest.ini`, `DECISOES.md` nº166 |
| 2 — camada de dados nova | CONCLUÍDA | passou (suíte 63/63, universo confere, oráculo 79,9%) | `src/engine/{data_io,universe,setores,portfolio,valuation,timing,benchmarks,metrics,config,selection}.py`, `src/tests/test_motor_economatica.py`, `src/tests/test_dados_economatica.py`, `DECISOES.md` nº167 |
| 3 — runner e matriz de 6 cenários | CONCLUÍDA | passou (desvio do A antigo decomposto: fonte × universo × dedupe × janela) | `src/engine/estudo.py` (novo), `src/scripts/exportar_estudo.py` (novo), `src/engine/{portfolio,metrics,config,viz}.py`, `src/tests/{test_portfolio,test_motor_economatica,test_dados_economatica}.py`, `DECISOES.md` nº168–nº169 |
| 4 — estudos A–F | NÃO INICIADA | — | — |
| 5 — interface v2 | NÃO INICIADA | — | — |
| 6 — limpeza | NÃO INICIADA | — | — |
| 7 — documentação | NÃO INICIADA | — | — |

## 2. O que foi feito

- Commits de proteção do trabalho pendente da sessão anterior, antes de
  qualquer alteração: `3be9952`, `a2b8c90`, `61e976f`, `c493909`.
- `DECISOES.md`, Sessão 14: nº148 (exceção de commit), nº149–nº158 (D1–D14),
  nº159 (B.1 séries), nº160 (B.3 cenários), nº161 (B.4 dedupe), nº162 (B.2
  medição; decisão final pendente da sensibilidade), nº163–nº164 (achados
  independentes), nº165 (nº7 com o peso do mensal), nº166 (camada 1), nº167
  (camada 2).
- Camada 1: `src/tests/` com 41 testes de caracterização do núcleo, verdes no
  motor ainda na fonte CVM (nº166); pytest instalado (`pip install --user pytest`).
- Camada 2 (nº167):
  - `data_io.py`: leitura da base final, Cotações, Proventos, cadastro,
    demonstrativos, indicadores de mercado (conferência); CVM apagado.
  - `universe.py`: elegível = linha na base + 3 séries com preço; 1 ticker por
    empresa (volume de 12 meses, histerese 1,5×); setor macro.
  - `setores.py` (novo): mapa Economatica → 10 setores; NAICS só em "Outros".
  - `portfolio.py`: `Mercado`/`carregar_mercado`, `construir_dados_vetorizados`
    por tratamento de dividendo, `calendario_rodadas`, `rebalancear` nos dois
    motores, rotativo sem venda em mês sem negócio, guarda de dupla contagem,
    guarda de ajuste inconsistente; remédios CVM apagados.
  - `valuation.py`: 8 métricas sobre a base, pisos/tetos remedidos (mantidos
    como design), PEG pelo balanço de um ano antes, DY por Proventos, oráculo.
  - `timing.py` (P/L do motor), `benchmarks.py` (frequência), `metrics.py`
    (`periodos_por_ano`, aporte por período), `config.py` (6 cenários),
    `selection.py` (dedupe depois do ranking, opção).
- Camada 3 (nº168–nº169):
  - `estudo.py`: `Contexto`, `Variante`, `variantes_do_estudo` (por `tipo` do
    `config.yaml`), `rodar_estudo` (variantes × 6 cenários × N, `A_ref`
    automático fora do A), tabelas (resumo, vitórias em blocos, robustez com
    Bonferroni, excesso sobre A, eventos em posições), `exportar_resultados`.
  - `exportar_estudo.py --estudo X [--freq] [--dividendo] [--n-sims]
    [--sem-graficos]`.
  - `viz.py`: gráficos de rentabilidade, cenários, excesso sobre A, vitórias.
  - Bugs corrigidos com teste: quota sem o dividendo reinvestido (herdado),
    quota NaN no Q antes da 1ª rodada, provento com unidade errada no texto
    (495 trocados pelo valor do fator), guarda de ajuste inconsistente
    refinada (8 transições na EX, 6 na AJUSTADO, 1997–2025).
  - Portão 3: 15,88% (A antigo) → 6,30% (`Q_carteira` novo, 2010–2025)
    decomposto passo a passo (nº168).
  - B.2 decidido: início único 1997-01 (D simula de 1999-01, por causa dos 24
    meses de histórico do spread); custo de 2 anos para os estudos de preço.

## 3. O que NÃO foi feito

- Contagem de cisões/subscrições em posições simuladas: a função existe
  (`estudo.eventos_em_posicoes`); a contagem sai dos resultados finais de A
  na camada 4.
- `exportar_interface` (citado no plano da camada 3) fica para a camada 5,
  junto com a interface v2 (o formato do payload é decidido lá).
- `interface_export.py` ainda chama funções CVM apagadas de `data_io` (quebra se
  chamada): é substituído na camada 5.
- Os notebooks de `cases/` e os 18 scripts de `src/scripts/{A..F}_*` ainda usam
  a API antiga e **não rodam** desde a camada 2 (esperado: reescritos/apagados
  nas camadas 4 e 6).

## 4. Problemas encontrados

- Provento na base de ações da época: sem conversão, creditado 10× após
  desdobramento 1:10 (nº159); conversão verificada (89,0% × 67,9%, nº167).
- A `EX_DIVIDENDO` deixa fora do ajuste também amortização e restituição, não
  só dividendo/JCP: entram como dinheiro (nº167).
- Buracos de negócio dentro da vida: 9.432 desde 1995 (mediana 2 meses) —
  rotativo não vende sem negócio (nº167).
- `VSPT3` 2016-11 parecia erro (EX 2,3 milhões → 5) e é diluição real com
  evento registrado; a guarda de ajuste inconsistente achou 0 casos na janela.
- O "vale vazio" que justificava os pisos/tetos da nº44 não existe na base
  nova; mantidos como escolha de design (RJ com ganho não recorrente).
- `construir_universo` leva ~20 s (laço da histerese + pivot do volume).
- O índice de quota do motor (herdado do motor CVM) não contava o dividendo
  reinvestido: o 15,88% do A antigo é quota só de preço (nº168).
- Resultados antigos de A inconsistentes entre si (parquet 13,47% × csv e
  notebook 15,88%); o motor antigo rodado de novo dá 15,88%.
- O texto de Proventos tem valores em unidade errada (`AELP3` 2008: 23× o
  preço); o valor do fator substitui o do texto quando discordam >2× (nº168).
- `AJUSTE_GENERICO` encobria saltos falsos da série (`GSHP3` 2019-03 ×74);
  deixou de contar como explicação na guarda (nº168).

## 5. Decisões que ficaram abertas para mim

1. **NAICS em "Outros" (Estudo B)**: a instrução D6 dizia "NAICS sem uso em
   estudo". A Economatica põe saúde, saneamento, educação, shoppings e holdings
   em "Outros" (17% dos ticker-mês); sem o NAICS, o setor Saúde fica vazio.
   Implementado: NAICS **só** onde a Economatica diz "Outros", marcado em
   `ORIGEM_SETOR`. **Recomendação**: manter. Alternativa: "Outros" inteiro →
   "Não Classificado" (trocar `NAICS_EM_OUTROS_PARA_MACRO` por um mapa vazio
   em `src/engine/setores.py`).

## 6. Números medidos nesta sessão

- Oráculo do P/E (1996–2025, n = 109.577): bruto × `QTD_ACOES_VIGENTE` 79,9% a
  <1%; `EX_DIVIDENDO` 40,0%; `AJUSTADO` 10,7%. `MarketCapitaliz` (1 ticker):
  96,3%. P/BV com `Stock Eq Par` 89,2%. `FCF/Mkt Cap` = `IFIN__FCF__12m` 100%.
- Provento × fator: `valor ÷ BRUTO` mediana 1,002 (88% a ±20%); conversão para
  a base EX: 89,0% a <1% (sem conversão 67,9%).
- Classe mais líquida: 43,4% dos ticker-mês elegíveis em empresas
  multi-classe; trocas 2,02% sem histerese, 0,98% com 1,5×.
- Universo 1995-01–2025-12: 127.663 elegíveis, 98.437 escolhidos = empresa-mês.
- Setor (1995+): 106.214 Economatica, 13.441 NAICS em "Outros", 8.008 não
  classificados; Saúde 19 empresas.
- B.2 por ano: tabela da nº162 (fundamento 45% em 1995 → 88% em 2004+; balanço
  da era da correção monetária 100%/72%/0% em 1995/96/97).
- B.4: top-10 com empresas diferentes em 1,6%–6,6% dos empresa-mês (tabela nº167).
- Monte Carlo (348 × 1.051, N = 10): 10,9 ms/sim (Q), 15,4 ms/sim (M);
  rotativo 0,02–0,03 s. Grade de N: `[1, 2, 3, 5, 7, 10, 15, 20, 30, 40]`.
- Saltos de 3× na `EX_DIVIDENDO` 1997–2025: 1.116 = 635 deslistagens + 245
  retomadas após buraco + 236 outros (200 elegíveis, reais).
- Janela: 1995-01 = 372 meses; 1996-01 = 360; 1997-01 = 348.
- Cisões/subscrições no universo elegível desde 1995-01: 74 / 807.
- Portão 3 (A, N = 10, 2010–2025): motor CVM 15,88% (500 sim.) / 16,03% (300);
  sem detector 12,44%; preço CVM × Economatica nas mesmas células 12,00% ×
  4,84%; motor novo no universo CVM 3,23% (`nenhum`); universo novo 2,04% →
  1,86% com dedupe; `Q_carteira` 6,30%, `Q_acao` 7,07%; CDI 9,72%, Ibov 5,40%.
  Janela 1997-01: 6,23% / 11,66% / 12,79%; CDI 13,40%, Ibov 10,54%.
- Proventos (tickers do universo 1997–2025): 32.115 em dinheiro, 27.526
  conferíveis, 495 trocados (102 acima de 2×, 393 abaixo da metade).
- B.2 (E e A, `*_carteira`): tabela da nº169; DY significativo nos 6 casos,
  P/VPA só em 1997, P/L nunca; A perde do CDI sempre; A × Ibovespa troca de
  sinal com início em 1995.
- Teste do runner (E, 2019–2020, 5 sim.): 216 s.

## 7. PRÓXIMO PROMPT

```
Continue a refatoração geral do backtests_fundamentalist_b3 a partir da
camada 4. Leia primeiro ESTADO_REFATORACAO.md (raiz), CLAUDE.md e
DECISOES.md da decisão nº148 à última (Sessão 14). Camadas 0–3 concluídas e
commitadas: motor na base Economatica, runner src/engine/estudo.py
(rodar_estudo, tabelas, exportar_resultados), exportador
src/scripts/exportar_estudo.py, janela única 1997-01 a 2025-12 (nº169; D
simula de 1999-01). Suíte: `python -m pytest -q` (`-m "not dados"` rápida).

Agora: camada 4 do prompt original — config.yaml novo e notebook reescrito
para A–F (um notebook por estudo, 6 cenários, hipótese registrada antes,
diagnósticos próprios, comparação entre cenários), cada um rodando de ponta
a ponta e gravando results/<estudo>/<freq>_<dividendo>/ com config_usado.json.
Se o orçamento apertar, A completo como piloto. Contar cisões/subscrições
em posições (estudo.eventos_em_posicoes) com o resultado de A. Depois
camadas 5–7. Commits pré-autorizados (nº148), handoff a cada camada, número
só de comando rodado.
```

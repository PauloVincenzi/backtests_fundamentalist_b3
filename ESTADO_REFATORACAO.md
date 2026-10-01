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
| 3 — runner e matriz de 6 cenários | NÃO INICIADA | — | — |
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

## 3. O que NÃO foi feito

- B.2 ainda sem decisão final: depende da sensibilidade 1995/1996/1997 com o
  runner (camada 3).
- Contagem de cisões/subscrições em posições simuladas: depende da camada 3.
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

## 7. PRÓXIMO PROMPT

```
Continue a refatoração geral do backtests_fundamentalist_b3 a partir da
camada 3. Leia primeiro ESTADO_REFATORACAO.md (raiz), CLAUDE.md e
DECISOES.md da decisão nº148 à última (Sessão 14). As camadas 0, 1 e 2 estão
concluídas e commitadas: decisões D1–D14 e B.1/B.3/B.4 registradas
(nº148–nº167), suíte pytest em src/tests/ (rodar `python -m pytest -q`;
`-m "not dados"` para a parte rápida), motor lendo a base Economatica
(data_io, universe, setores, portfolio, valuation, timing, benchmarks,
metrics, config, selection).

Agora: camada 3 do prompt original da refatoração — criar
src/engine/estudo.py (Variante, rodar_estudo(cfg, variantes) ->
ResultadoEstudo com os 6 cenários frequência × tratamento_dividendo,
tabela_resumo, tabela_vitorias_blocos, tabela_robustez, gráficos padrão em
viz, exportar_resultados, exportar_interface) e src/scripts/exportar_estudo.py
(--estudo X [--freq M|Q] [--dividendo nenhum|acao|carteira]). Portão 3:
reproduzir o Estudo A antigo em 2010–2025 no cenário Q_carteira, isolando
efeito de fonte × janela × dedupe por empresa. Depois: sensibilidade de
início 1995-01/1996-01/1997-01 em A e num estudo de fundamento (E, P/L) e
decisão final de B.2 (nº162) em DECISOES.md. Seguir com as camadas 4–7 do
prompt original. Commits pré-autorizados (nº148), handoff atualizado a cada
camada, número só de comando rodado.
```

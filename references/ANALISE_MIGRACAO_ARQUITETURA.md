# Análise de arquitetura antes da reconexão do motor à base Economatica

> **Material de referência** (movido da raiz para `references/` na decisão nº182, 03/10/2026): levantamento de
> 01/10/2026 com fontes. As decisões D1–D14 foram fechadas nas nº149–nº158 e revistas até a nº175 de
> `DECISOES.md`; as seções 5 (interface) e 6 (CDI na hiperinflação) são pesquisa que só existe aqui.

> **Situação (01/10/2026, depois da refatoração geral):** as decisões D1–D14
> da seção 7 foram fechadas e executadas — registro em `DECISOES.md`,
> Sessão 14. D1 frequência M/Q → nº149 (`portfolio.calendario_rodadas`,
> `config.frequencia`); D2 1 ticker por empresa → nº150
> (`universe.escolher_classe_por_empresa`); D3/D4 início da base e sem apêndice
> 1986–1994 → nº151 e nº169 (janela 1997-01); D5 dividendo como parâmetro →
> nº152 e nº160 (`config.tratamento_dividendo`); D6 setor → nº153
> (`src/engine/setores.py`; NAICS só em "Outros", ponto aberto ao usuário);
> D7 notebook como fonte → nº154 (`cases/*/`, geradores apagados); D8 métricas
> nominais e R$ de dez/2025 → nº155 (aporte corrigido pelo IPCA); D9 testes →
> nº156 (`src/tests/`); D10–D13 interface ECharts 6 embutido, comparação com o
> aleatório A, grade de N → nº157 e nº171 (`interface.html`,
> `src/engine/interface/`); D14 limpeza de `data/` → nº158 e a entrada da
> camada 6. **Revisto pela B.2 (nº162, nº169):** a seção 6.7 propunha 1995-01
> para estudos de preço e 1996-01 para os de fundamento; a medição mostrou que
> 1996 ainda usa balanço da era da correção monetária em 72% das linhas (TTM
> dela em 100%), e a decisão final foi um início único, 1997-01, para todos.
> O texto abaixo é o levantamento original, mantido como estava.

Documento de trabalho (01/10/2026). Não substitui `README.md`, `CLAUDE.md`
nem `DECISOES.md`. É a base para decidir, item por item e notebook por
notebook, o que mudar. Cada decisão confirmada a partir daqui vira entrada
nova em `DECISOES.md` quando for executada (lista na seção 7).

**Método.** Só leitura. Li o código inteiro de `src/engine/`, as 6 notebooks
de `cases/` (código e markdown), os geradores de `src/scripts/`, os
manifests e `historico.jsonl` de `data/`, e `DECISOES.md` (nº51, nº58,
nº109, nº130–nº147). Os números abaixo vêm de scripts de leitura rodados
sobre os arquivos reais (séries de `data/external/`, manifests, contagem de
linhas). Nenhum arquivo de código ou de dado foi alterado; o único arquivo
criado é este.

---

## Resumo executivo

1. **Motor (`src/engine/`): adaptar, não recomeçar.** Cerca de 65% das
   ~4.100 linhas de Python do motor não dependem da fonte de dado:
   simulação, Monte Carlo, métricas, robustez, seleção, benchmarks e a
   orquestração da interface. Cerca de 15% precisa de adaptação (nomes de
   coluna, chave ticker em vez de `codigo_cvm`, frequência mensal). Os
   ~20% restantes são a camada de leitura da CVM e os remendos para
   defeitos do painel CVM. Essa parte fica obsoleta e é substituída por um
   leitor de `base_final` + Cotações + Proventos.
2. **Estudos (`cases/` + `src/scripts/`): recomeçar a orquestração e
   reaproveitar o conteúdo.** As notebooks não reimplementam lógica de
   negócio, mas ~80% do código delas é pipeline repetido 6 vezes. O mesmo
   pipeline vive ainda em mais 3 cópias por estudo (gerador da notebook,
   export, interface), e essas cópias já divergiram: os 6
   `*_build_notebook.py` não têm a correção nº56–nº58. Recomendo criar uma
   camada "runner de estudo" no motor, trocar os 12 scripts de export e
   de interface por 1 genérico, aposentar os 6 geradores de notebook e
   reescrever cada notebook em cima do runner durante a revisão
   individual que você já planeja.
3. **Pré-requisito: testes.** Não existe nenhum teste automatizado no
   motor; toda validação até hoje foi rodar notebook e comparar CSV.
   Testes de caracterização do núcleo vêm antes de trocar a camada de
   dados.
4. **Interface:** ECharts 6 vendorizado e embutido no HTML, JS em módulos
   sem framework, tokens CSS gerados a partir de `viz.py` e payload com
   schema versionado. A comparação entre estudos fica numa página
   separada (`results/comparador.html`), gerada por script, que embute os
   resumos de todos os estudos. `fetch()` não funciona em `file://`, então
   carregar JSON solto não serve.
5. **CDI na hiperinflação:** o problema não está no CDI em si; está em
   medir qualquer coisa em moeda nominal nesse regime, e principalmente no
   sinal de valuation. Com a defasagem de divulgação de +140 dias, a
   inflação de 1989–1994 infla o preço ÷ fundamento de 2,4× a 5,2×, contra
   ~1,02× depois de 2000. **Recomendação: cortar.** Começar em 1995-01 os
   estudos só de preço e em 1996-01 os estudos com fundamento. O trecho
   1986–1994 serve no máximo como apêndice separado, em termos reais e só
   relativo ao aleatório. Mesmo assim a janela vai de 14–16 anos para 30–31
   anos.

---

## 1. Auditoria de `src/engine/`

### 1.1 Legenda e números globais

- **[I] Independente da fonte**: continua servindo sem mudança, ou só com
  um parâmetro de frequência.
- **[A] Acoplado à CVM, mesma lógica de negócio**: troca nome de coluna,
  chave ou granularidade; o conceito fica.
- **[O] Específico da CVM**: obsoleto, com o motivo dito na linha.

| Módulo | Linhas | [I] | [A] | [O] |
|---|---|---|---|---|
| `data_io.py` | 349 | séries BCB/Ibovespa (~60) | `setor_mapping` | painel, alinhamento `DT_RECEB`, mapeamentos `codigo_cvm` (~260) |
| `universe.py` | 214 | constantes, `construir_universos` | universo, setor, bucket C | flags CVM, chamada ao alinhamento |
| `selection.py` | 81 | tudo | — | — |
| `portfolio.py` | 956 | máscaras, os 2 loops de simulação, imposto (~690) | limiar de preço obsoleto | construção das matrizes a partir do painel, desdobramento por `ACOES_CIRCULACAO`, saneamento de dividendo (~290) |
| `valuation.py` | 729 | metadados, `_cascata`, ranking, diagnóstico de descontinuidade (~250) | fórmulas das 8 métricas, pisos/tetos, `Ke` | `preparar_derivadas`, `identificar_acoes_circulacao_implausivel` (~190) |
| `timing.py` | 134 | `classificar_mercado_barato` | EY mediano, série de spread | — |
| `monte_carlo.py` | 95 | tudo | — | — |
| `benchmarks.py` | 57 | lógica | frequência fixa em trimestre | — |
| `metrics.py` | 407 | tudo | constante `TRIMESTRES_POR_ANO` | — |
| `robustez.py` | 303 | tudo | bloco de 4 = 1 ano em trimestres | — |
| `config.py` | 46 | estrutura | campos novos (frequência, versão da base) | — |
| `viz.py` | 194 | tudo | — | — |
| `interface_export.py` + HTML/CSS/JS | 551 + 1.151 | orquestração, payload, render | universo "disponível" e mapa ticker/setor via CVM; textos fixos | — |

Somando por função (docstrings incluídas): **≈65% [I], ≈15% [A], ≈20%
[O]** das 4.132 linhas de Python.

### 1.2 Por função

**`data_io.py`**

| Função/objeto | Classe | Observação |
|---|---|---|
| `REPO_ROOT`, `DATA_DIR`, `EXTERNAL_DIR`, caminhos CDI/Selic/IPCA/Ibovespa | [I] | — |
| `SNAPSHOT_DIR`, `PAINEL_PATH`, `REGISTRO_EMPRESAS_PATH`, `TICKER_MAPPING_PATH`, `INVESTABLE_UNIVERSE_PATH` | [O] | Origem CVM. |
| `load_painel` | [O] | Vira `load_base_final()`. Para a mecânica de retorno de uma posição mantida num mês em que o ticker não está na base, vira também um leitor de Cotações/Proventos (nº147, limite 1). |
| `COLUNAS_MERCADO_NAO_DESLOCAR`, `_COLUNAS_HIBRIDAS_PRECO_FUNDAMENTO`, `_periodo_para_ordinal`, `alinhar_fundamentos_point_in_time` (+ cache e `_impl`) | [O] | O alinhamento point-in-time já foi feito em `_consolidar_dados.ipynb`, com uma regra diferente e mais correta: o balanço de maior `DATA_BALANCO` entre os disponíveis. A regra da CVM (última divulgação) teria regredido para um balanço velho em 1.485 ticker-mês (nº147). `DT_RECEB_estimada`/`PERIODO_DISPONIBILIDADE` não existem na Economatica; o equivalente é `FiAODa` + fallback (nº143). Os princípios ("nunca deslocar preço", "invalidar coluna híbrida") sobrevivem, mas já estão aplicados na base (prefixo `CONF__`). |
| `load_registro_empresas`, `load_ticker_mapping`, `build_codigo_cvm_to_setor_macro`, `load_universo_investivel_por_ticker`, `load_universo_investivel_por_codigo_cvm`, `build_codigo_cvm_to_ticker` | [O] | A identidade passa a ser o ticker. O universo vem de `universo_final.parquet` e o setor de `CAD__`. |
| `load_setor_mapping` | [A] | Hoje mapeia as 53 categorias de atividade da CVM para 10 setores macro. Precisa de um mapa equivalente para o campo de setor da Economatica (decisão pendente D6). |
| `_load_bcb_series`, `load_cdi_diario`, `load_selic_diaria`, `load_ipca_mensal`, `load_ibovespa_diario` | [I] | Ficam. Atenção: o CDI começa em 1986-03-06; o Ibovespa local começa em **1993-04-27**, tem buracos em 1993 (172 pregões no ano) e valor repetido em 1993-08-27. É contínuo nas divisões de pontos da B3 de 1993, 1994 e 1997 (conferido). Antes de 1993-04 não há Ibovespa no projeto. |

**`universe.py`**

| Função | Classe | Observação |
|---|---|---|
| `SETORES_B`, `BUCKETS_C` | [I] | — |
| `universo_elegivel` | [A] | Mesmo conceito: negociável e com dado utilizável. Vira um filtro da `base_final`: a linha existe (elegível pelo universo B3) e `COT__SITUACAO_PRECO` = com preço (nº139). As flags `VALOR_MERCADO_SUSPEITO`/`MULTIPLO_BAIXA_CONFIANCA` são [O]. |
| `anexar_setor_macro`, `universo_elegivel_por_setor`, `universo_investivel_por_setor` | [A] | Fonte do setor muda. O setor é estático (o de hoje), a mesma limitação do cadastro da CVM: classificação atual aplicada para trás. Registrar como ressalva de B. |
| `classificar_crescimento_dividendos` | [A] | Regra genérica (mediana entre pagadores; ausente = não classificável). Insumo novo: DY = soma de 12 meses de proventos em dinheiro por ação (`PROV__`) ÷ preço bruto (nº142). Na base, "mês sem evento = 0 dentro da vida de preço" (nº147), então `NaN` e 0 têm significado diferente do painel CVM. |
| `universo_elegivel_por_bucket` | [I] | Depende só da anterior. |
| `construir_universos` | [I] | — |

**`selection.py`**: `selecionar_aleatorio` e `selecionar_top_n_ranking`
são [I] e operam sobre índices.

**`portfolio.py`**

| Função/objeto | Classe | Observação |
|---|---|---|
| `SelecionarIndices`, `DadosPainelVetorizado`, `ResultadoSimulacao` | [I] | Só o comentário "codigo_cvm_norm" muda para ticker. |
| `construir_dados_vetorizados` | [O], reescrever | Os insumos são CVM: `PRECO_FECHAMENTO` trimestral, `_DIVIDENDOS_PAGOS_TRIMESTRE ÷ ACOES_CIRCULACAO` e presença = "tem linha no painel". O construtor novo usa o preço `EX_DIVIDENDO` (nº109), os proventos em dinheiro por ação na data-ex, sem deduplicar (nº138/nº142), e a regra de deslistagem da nº139: perda total só depois do último preço da série; buraco de preço dentro da vida não é deslistagem. **A saída tem o mesmo formato (matrizes T×K), então os dois loops de simulação não mudam.** |
| `LIMIAR_TRIMESTRES_PRECO_OBSOLETO` | [A] | O conceito (preço que para de existir = deslistagem) tem de ser redecidido sob a nº139 e em meses. |
| `LIMIAR_DIVIDENDO_SOBRE_PRECO`, `sanear_dividendo_por_acao` | [O] como correção | Existiam por causa de `ACOES_CIRCULACAO` errado em até 1000× no painel CVM (nº29/nº31). Podem ficar como checagem que deve dar ~0 casos. |
| `detectar_fator_continuidade_desdobramento` + `LIMIAR_RATIO_*` | [O] como correção | A série `EX_DIVIDENDO` já absorve desdobramento, grupamento, bonificação e ajuste de capital. Fica no máximo como auditoria de saltos residuais. Cisão e subscrição não são absorvidas; a decisão de modelagem continua aberta desde a nº109 (D5). |
| `construir_mascara_universo`, `mascara_de_eventos` | [I] | — |
| `neutralizar_preco_marcacao` | [I] | O mecanismo é genérico; a motivação (descontinuidade do painel CVM) pode sumir. Fica como opção. |
| `simular_carteira` | [I] | Núcleo. Docstrings dizem "trimestre". `remunerar_caixa_cdi` espera a taxa do período, então só precisa do parâmetro de frequência. |
| `_liquidar_imposto_periodo`, `ALIQUOTA_GANHO_CAPITAL_PADRAO`, `simular_carteira_rotativa` | [I] | Núcleo. Com grade mensal dá para modelar a isenção de R$ 20 mil/mês que a nº48 deixou de fora por falta de granularidade (opcional). |

**`valuation.py`**

| Função/objeto | Classe | Observação |
|---|---|---|
| `METRICAS_COMPUTAVEIS`, `METADADOS_METRICA`, `METRICAS_PENDENTES` | [I] | Os motivos de DCF/NAV continuam valendo: a Economatica não traz WACC nem consenso. |
| `_pivot`, `_empilhar`, `preparar_derivadas` | [O] | A nº147 diz explicitamente que aplicar isso à base mensal é errado: `rolling(4)` somaria 4 meses do mesmo balanço. Os `__12m` já vêm prontos. |
| `_COLUNAS_EXPOSTAS_A_ACOES_CIRCULACAO`, `identificar_acoes_circulacao_implausivel` | [O] | Defeito do painel CVM; substituído pela nº137 e por `QTD_ACOES_VIGENTE`. |
| `_cascata` | [I] | A proteção `inf → NaN` é genérica. |
| `_PISO_P_L`, `_PISO_P_VPA`, `_TETO_DIVIDEND_YIELD`, `_TETO_FCF_YIELD` | [A] | Foram calibrados no "vale vazio" causado por `ACOES_CIRCULACAO` errado no painel CVM (nº44). Têm de ser remedidos na Economatica; podem deixar de ser necessários. `_TETO_G_PEG` é escolha de design (nº46) e fica. |
| `calcular_p_l`, `calcular_ev_ebitda`, `calcular_p_vpa`, `calcular_dividend_yield`, `calcular_ev_receita`, `calcular_fcf_yield`, `calcular_peg` | [A] | As fórmulas ficam. As variantes `v1_coluna_painel` são [O]. Insumos: `DEM__*__12m`, valor de mercado = preço **bruto** × `QTD__QTD_ACOES_VIGENTE` (nº142/nº147), EV com dívida e caixa da Economatica. **Atenção no PEG:** "lucro 12m de 4 trimestres atrás" tem de ser buscado pelo balanço de um ano antes, na base de demonstrativos. `shift(12)` na base mensal erra quando a idade do balanço varia. |
| `custo_capital_proprio`, `calcular_lucro_residual`, `CALCULADORAS`, `calcular_todas_as_metricas` | [A] | Índice `["periodo","codigo_cvm_norm"]` vira `["mes","ticker"]`. |
| `orientar_para_ranking` | [I] | — |
| `universo_elegivel_com_metrica`, `construir_ranking_por_periodo` | [A] | Só nomes de índice. |
| `LIMIAR_RATIO_DESCONTINUIDADE_PRECO`, `diagnosticar_descontinuidades_preco` | [I] | Funciona sobre qualquer `DadosPainelVetorizado`. Fica como auditoria; remedir a contagem (espera-se bem menos que os ~250–370 casos da CVM). |

**`timing.py`**: `earnings_yield_mediano` [A]: reconstrói o P/L com
colunas CVM e duplica a fórmula de `valuation`; deve reaproveitar
`calcular_p_l`. `construir_serie_spread` [A]: anualização `^4` fixa e
compara E/P (quase real) com CDI nominal; ver seção 6, porque isso é fatal
antes de 1995. `classificar_mercado_barato` [I].

**`monte_carlo.py`** ([I]): sem mudança. Custo: o loop é O(T×K) por
simulação. Passar de 64 trimestres para 372 meses (1995–2025), com ~1.083
tickers, deixa cada simulação na ordem de 6 a 9× mais lenta. A grade de
N exportada para a interface (40 valores × 500 simulações) precisa ser
medida antes de fixar.

**`benchmarks.py`**: lógica [I]; `periodo_para_datas` e
`_retorno_trimestral_*` usam `to_period("Q")` → generalizar para
`retorno_por_periodo(freq)` e acrescentar as versões reais (deflacionadas).

**`metrics.py`** e **`robustez.py`** ([I]): só as constantes
`TRIMESTRES_POR_ANO`, `JANELAS_ANOS` e `tamanho_bloco=4` viram parâmetro.
Sharpe e Sortino usam excesso aritmético `r − rf`, correto depois de 1995
e errado na hiperinflação (seção 6).

**`config.py`** ([A] leve): acrescentar `frequencia`,
`versao_base_final` (sha do `manifest.json`), `unidade` (nominal/real) e
início em mês. Os scripts de export gravam hoje o hash de
`snapshot_painel/manifest.json`; isso vira o da `base_final`.

**`viz.py`** ([I]): fica. Recomendo que vire a fonte única das cores da
interface (seção 5). `CORES_ESTUDOS` só cobre A–F; G precisa de cor
validada (comentário no fim do arquivo).

**`interface_export.py`**: `mascara_de_conjunto`, `_serie_para_lista`,
`_ns_checkpoint_composicao`, `n_maximo_sensato`, `montar_pacote_interface`,
`salvar_json` e `renderizar_html` são [I]. `_estados_disponibilidade` [A]:
o padrão usa o universo investível da CVM. `exportar_dados_interface` [A]:
usa `build_codigo_cvm_to_setor_macro`/`_ticker` e não escala para a
janela nova (seção 5.1).

### 1.3 Cobertura de teste

**Nenhuma função do motor tem teste automatizado.** Não há `tests/`,
`assert` nem autoteste em `src/engine/`. O padrão de autoteste sintético
existe só nos notebooks de extração e em
`_zeros_estruturais_economatica.py`. Toda validação do motor foi feita de
ponta a ponta: rodar a notebook e comparar com o CSV exportado (ex.:
nº58). Para a migração isso é um risco concreto, porque não há como provar
que trocar a camada de dados não mexeu no núcleo.

| O que é reaproveitado | Teste necessário antes da troca (caracterização, dado sintético com resposta conhecida) |
|---|---|
| `simular_carteira` | aporte, reinvestimento de dividendo, deslistagem, caixa ocioso com e sem CDI, `preco_marcacao` |
| `simular_carteira_rotativa` | venda total, imposto com prejuízo acumulado, saída neutra |
| `selecionar_*` | `min(N, universo)`, `NaN` nunca selecionável, desempate estável |
| `rodar_monte_carlo`, `agregar_distribuicao` | seeds, mediana, p10 e p90 |
| `metrics` | índice de quota, CAGR, TIR com aportes, drawdown, Sharpe, Sortino, Calmar, janelas e blocos |
| `robustez` | bootstrap determinístico por seed, Bonferroni |
| `interface_export` | linearidade em M (o motor da interface depende dela) |

| O que é novo | Teste depois da troca |
|---|---|
| Construtor de matrizes (`EX_DIVIDENDO` + proventos na data-ex + deslistagem da nº139) | caso sintético + 3–4 tickers reais conferidos à mão (desdobramento, grupamento, JCP, buraco de preço) |
| Universo a partir da base | contagem por mês igual a `universo_final` com preço |
| Métricas de valuation | **oráculo pronto:** recalcular o P/L usando deliberadamente o alinhamento pela data do balanço tem de bater com `CONF__IMERC__` (a nº142 mostrou que é assim que a Economatica monta o indicador). Depois, a versão point-in-time difere só pela defasagem. |

**Recomendação (seção 1).** Manter o motor. Reescrever só
`data_io` (leitor da base), `construir_dados_vetorizados` e as fórmulas de
`valuation`; apagar os remendos CVM; parametrizar a frequência. Antes de
tudo, escrever os testes de caracterização da primeira tabela.

**Falta decidir com você:** D1 (frequência), D2 (ticker × empresa), D5
(cisão/subscrição e reinvestimento parametrizável), D6 (mapa de setor) e
D9 (onde vivem os testes: `src/tests/` com pytest ou funções
`rodar_autoteste_*` no estilo das extrações). Ver seção 7.

---

## 2. Auditoria de `cases/A..F`

### 2.1 Tamanho

| Notebook | Células código / md | Linhas de código | Linhas de markdown |
|---|---|---|---|
| A | 17 / 22 | 370 | 466 |
| B | 9 / 14 | 201 | 184 |
| C | 8 / 13 | 195 | 159 |
| D | 9 / 13 | 224 | 166 |
| E | 9 / 14 | 203 | 208 |
| F | 9 / 15 | 256 | 210 |
| **Total** | | **1.449** | 1.393 |

### 2.2 Blocos comuns (✔ = presente, com o mesmo código ou quase)

| Bloco | A | B | C | D | E | F | Já no motor? |
|---|---|---|---|---|---|---|---|
| 1. `sys.path`, imports, `config.yaml` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | não |
| 2. Painel → períodos → `construir_dados_vetorizados` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | só as chamadas |
| 3. Trinca de descontinuidade (`diagnosticar` → `mascara_de_eventos` → `neutralizar_preco_marcacao`) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | só as chamadas |
| 4. `construir_universos` → `construir_mascara_universo(mascara_excluir=…)` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | só as chamadas |
| 5. Monte Carlo → `indice_quota_monte_carlo` → agregação → simulação ilustrativa | ✔ | ✔ laço | ✔ laço | ✔ 2× | ✔ laço | ✔ laço | só as chamadas |
| 6. Benchmarks (`cdi_ret`, `quota_cdi`, `try` Ibovespa) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | não |
| 7. Gráfico de rentabilidade acumulada (log, faixa, benchmarks, rótulos) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | só `rotular_extremidades` |
| 8. Taxa de vitória em blocos de 1 ano (tabela + barras) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | não |
| 9. Tabela-resumo (CAGR, vol., DD, Sharpe, Sortino, Calmar + linhas CDI e Ibovespa; ~35 linhas idênticas) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | não |
| 10. Pequenos múltiplos | | ✔ | | | ✔ | ✔ | não |
| 11. Robustez (IC, bootstrap, Bonferroni, metades) | | | | | script à parte | ✔ | só as primitivas |

**O que é genuinamente de cada estudo** (≈20% do código):

| Estudo | Específico | Vira, em cima do runner |
|---|---|---|
| A | cobertura investível × elegível; tabela de evolução; boxplot de janelas móveis; funções de leitura do Sharpe | 1 variante (universo inteiro, aleatório). O boxplot e a leitura vão para o motor (servem a todos). |
| B | tamanho do universo por setor; checagem N > universo | 10 variantes (`obter_universo` por setor). |
| C | cobertura de DY; composição dos buckets | 2 variantes + diagnóstico de cobertura. |
| D | série de spread; classificação; cobertura de P/L; fração investida | 2 variantes (A na mesma janela e D) + o sinal de timing. |
| E | `calcular_todas_as_metricas`; rankings; cobertura por métrica; checagem de dispersão zero | 8 variantes (ranking por métrica, determinístico). |
| F | motor rotativo; comparação com "nunca vende"; giro e imposto | 8 variantes rotativas + 8 de referência. |

### 2.3 A mesma lógica em 3–4 lugares por estudo, e já divergente

Cada estudo tem 4 artefatos que repetem os blocos 2–9:

| Artefato | Linhas (6 estudos) |
|---|---|
| `cases/*/?_backtests.ipynb` | 1.449 (código) |
| `src/scripts/?_build_notebook.py` (a notebook inteira como string, via `nbformat`) | 3.376 |
| `src/scripts/?_export_resultados.py` | 2.305 |
| `src/scripts/?_build_interface.py` | 682 |
| `EF_sensibilidade_n.py`, `E_analisar_robustez.py` | 250 |

A trinca de descontinuidade, por exemplo, está escrita em **19
lugares**: 6 notebooks, 6 exports, 6 interfaces e
`EF_sensibilidade_n.py`.

**Divergência real, medida agora:** `grep diagnosticar_descontinuidades_preco`
nos 6 `*_build_notebook.py` dá **0 ocorrências**. Os commits
"`fix: apply price-discontinuity correction to Estudo X notebook
generator`" não contêm a correção. No de A (`9eaed7c`) o diff é uma
linha de prosa (o caminho `v1/`). Ou seja, os "geradores determinísticos"
que o `CLAUDE.md` manda manter **regerariam hoje notebooks sem a correção
nº56–nº58**. É a mesma classe de erro da nº58 (notebook rodando código
desatualizado), agora do lado do gerador.

### 2.4 A notebook é fina ou pesada?

- **Fina em lógica de negócio.** Nenhuma notebook reimplementa simulação,
  métrica ou seleção; todas chamam o motor. Trocar `data_io` por baixo
  não exige reescrever fórmula dentro delas.
- **Pesada em orquestração e relatório.** Cerca de 80% das 1.449 linhas
  é pipeline repetido. O pipeline existe em 4 cópias por estudo (24
  artefatos, ~8.000 linhas) e as cópias já divergiram.
- **A prosa também precisa ser revista de qualquer jeito.** A janela
  muda (2010–2025 vira 1995/1996–2025), a frequência pode mudar, o
  número de ativos e a chave mudam. Textos como "entre 2010 e 2025", "16
  blocos de 1 ano" e "64 trimestres" estão nos markdowns e nos títulos
  dos gráficos.

**Recomendação (seção 2).** Não migrar as 6 notebooks em massa. Primeiro,
puxar para o motor um módulo `estudo.py` (nome a decidir) com:

- `Variante`: nome, `obter_universo`, `selecionar`, `motor`, kwargs e
  remuneração do caixa;
- `rodar_estudo(cfg, variantes) -> ResultadoEstudo`: dados vetorizados,
  máscaras, Monte Carlo, ilustrativas, benchmarks e distribuições;
- `tabela_resumo`, `tabela_vitorias_blocos`, `tabela_robustez`;
- gráficos padrão em `viz`: rentabilidade acumulada, pequenos múltiplos,
  barras de vitória, boxplot de janelas;
- `exportar_resultados(resultado, dir)` e `exportar_interface(resultado, dir)`.

Depois, um único `src/scripts/exportar_estudo.py --estudo E` substitui os
12 scripts de export e de interface. Cada notebook é então reescrita
durante a sua revisão individual, sobre o runner. Fica com: config,
definição das variantes, hipótese registrada antes (decisão de design nº8),
diagnósticos específicos e narrativa. A prosa atual é reaproveitada como
rascunho.

**Falta decidir com você (D7):** o que acontece com os
`*_build_notebook.py`. Duas opções:

- (a) A notebook vira a fonte e o gerador é aposentado (fica no histórico
  do git). É a minha recomendação, porque você vai editar notebook por
  notebook e manter string Python sincronizada já falhou uma vez.
- (b) O gerador vira a única fonte e a notebook nunca é editada à mão.

As duas mudam uma regra do `CLAUDE.md` ("geradores são mantidos, não
descartados"), então exigem decisão sua e entrada em `DECISOES.md`.

---

## 3. Auditoria de `data/` (6,3 GB)

### 3.1 Inventário

| Pasta/arquivo | Tamanho | Classe | Quem lê |
|---|---|---|---|
| `snapshot_painel/` | 12 MB | (a) em uso hoje (CVM) | `data_io.py`, os 6 `*_export_resultados.py` (hash do manifest) |
| `external/` | 0,5 MB | (a) e (b) | `data_io.py` |
| `setor_mapping.csv` | 4 KB | (a) | `data_io.py`; citado em `_extrair_dados_cadastrais` |
| `B3_COTAHIST/` (40 `.TXT`, 1986–2025) | **5,0 GB** | (b) | `_construir_universo_investivel_cotahist.ipynb` |
| `raw_cvm_fca/fca_cia_aberta_valor_mobiliario_*` | 2,1 MB | (b) | idem (`glob` só deste padrão) |
| `raw_cvm_fca/fca_cia_aberta_geral_*` | 4,1 MB | (c) | ninguém |
| `cad_cia_aberta.csv` | 1,5 MB | (c) | ninguém (nº64/nº65: "não são mais lidos") |
| `universo_investivel/` (+ `identidade/`: 6 `.xlsx`, `revisao_manual.csv`; `mapa_manual.csv` na raiz da pasta, que o notebook aceita) | 8,5 MB | (b) | universo; as 7 extrações e a base final leem `universo_final.parquet` |
| `*_economatica/` — parquets consolidados | ~150 MB | (b) | `_consolidar_dados.ipynb` (manifest da base final, com sha) |
| `*_economatica/atributos/` (677 `.xlsx` + 6 do teste de validação) | ~405 MB | (b) | consolidação de cada extração |
| `*_longo.parquet` (3) + `leitura_por_bloco.parquet` (3) | ~80 MB | (b), auditoria | as próprias extrações (nº140/nº145 usaram para provar "nenhum valor alterado") |
| Cópias `.csv` dos parquets (base final, largos, cotações, quantidade, proventos, cadastrais) | **~650 MB** | (c) opcional | ninguém (só gravadas) |
| `base_final/` (parquet 97 MB, csv 390 MB, dicionário, manifest, histórico) | 465 MB | (b) | será a entrada do motor |

### 3.2 Candidatos a remoção (nada foi apagado)

Para cada um conferi que nenhum manifest ou hash em uso aponta para ele.
O `manifest.json` da base final registra sha só dos 8 parquets de
entrada. A trava de versão (`conferir_fontes`) lê o número de linhas do
parquet. Os 3 manifests de extração não citam `.csv`.

| # | Item | Espaço | Motivo | Risco |
|---|---|---|---|---|
| C1 | `data/cad_cia_aberta.csv` | 1,5 MB | Nenhum código lê desde a nº63–nº65. | Nenhum. |
| C2 | `data/raw_cvm_fca/fca_cia_aberta_geral_*.csv` (16) | 4,1 MB | O notebook do universo só faz `glob` de `valor_mobiliario`. | Baixo: só se quiser repetir investigação de CNPJ/nome à mão, como na nº139. |
| C3 | Cópias `.csv` dos parquets | ~650 MB (`base_final.csv` sozinho tem 390 MB) | Nunca lidas por código; cada notebook as regrava ao rodar. | Nenhum técnico. Mas a nº147 gerou o `.csv` da base final **a seu pedido** (Excel?), então é decisão sua. O manifest da base final continuaria listando o nome `base_final.csv`. |

**Não recomendo remover (e por quê):**

- **`.xlsx` de `atributos/` (~405 MB)** são a resposta bruta da
  Economatica, a única cópia do que foi extraído. Apagá-los obriga a
  recalcular no Excel com o Add-in se a extração for reaberta (nº146
  permite reabrir; a nº141 estimou ~40 s por arquivo).
- **`*_longo.parquet` e `leitura_por_bloco.parquet`** são artefatos de
  auditoria que já serviram de prova (nº140, nº145).
- **`snapshot_painel/`** está em uso até A–F serem reconectados. Depois
  disso, recomendo arquivar (zip), não apagar: é a proveniência de tudo o
  que está publicado em `results/` (o `config_usado.json` cita o hash).
- **As 2 linhas "Temp" no `historico.jsonl` de Quantidade** são do bug do
  autoteste, já corrigido (nº134). O log é append-only (nº87) e a nº134
  decidiu mantê-las. Não há o que limpar.
- **Universos antigos `6668d6cbf801`/`c2cd89301ef4`** não deixaram nenhum
  arquivo em disco referenciado por manifest; só linhas de log. Os
  `R2_ISIN_parte2.xlsx`/`R2_CLOSE_BRUTO_parte4.xlsx` da nº133 já não
  existem: a rodada das 14:42–14:46 de 26/09 regerou tudo. Não há o que
  limpar.
- **`results/` (48 MB, versionado)** fica obsoleto depois da reconexão,
  mas deve ser regerado pelo script, não apagado à mão.

**Opção de espaço sem remover (C4):** `B3_COTAHIST/` em ZIP. Medido no
arquivo de 2015: 102 MB → 14 MB (13,8%). Os 5,0 GB cairiam para ~0,7 GB
(−4,3 GB). Exige que o notebook do universo leia de `.zip` (mudança de
código pequena) ou que você guarde os ZIPs originais da B3 fora de
`data/`.

**Recomendação (seção 3).** Remover C1 e C2 (5,6 MB, sem risco). C3 e C4
são decisão sua: juntos liberam ~5 GB dos 6,3 GB. Arquivar
`snapshot_painel/` só depois da reconexão.

---

## 4. Veredito: adaptar ou recomeçar?

**Motor: adaptar.** O que importa para a decisão:

- O núcleo caro de acertar não depende da fonte: a simulação nunca-vende
  e a rotativa com imposto, o Monte Carlo, o índice de quota, as métricas
  ajustadas a risco, o bootstrap e a linearidade em M da interface.
- A interface entre a camada de dados e o núcleo já é estreita: o núcleo
  só consome `DadosPainelVetorizado` (matrizes T×K) e a máscara de
  universo. Trocar a fonte é reescrever quem produz essas duas coisas.
  São ~2.700 linhas que já passaram por correções documentadas nas
  sessões 2–9 (nº32, nº35, nº36, nº42, nº48, nº49, nº52, nº53…).
- O que fica obsoleto (~20%) não é "lógica a portar": são os remendos para
  defeitos do painel CVM (nº29, nº44, nº50, nº51, nº56–nº57) que a
  Economatica resolve na origem, com eventos explícitos, `EX_DIVIDENDO` e
  `FiAODa`.
- Recomeçar do zero violaria a regra "reaproveitar, não reimplementar" do
  `CLAUDE.md`, justamente na parte que já está correta.

**Estudos: recomeçar a orquestração, reaproveitar o conteúdo.** A
reconexão das notebooks não é "trocar `data_io` por baixo". A janela, a
frequência, a chave e o número de variantes mudam, e o pipeline repetido
em 4 cópias por estudo já divergiu. Como cada notebook vai ser revisada
individualmente de qualquer jeito, o custo marginal de reescrevê-la sobre
um runner é baixo. O custo de migrar 24 artefatos e mantê-los
sincronizados é alto e já provou falhar.

**Ordem recomendada:**

1. Testes de caracterização do núcleo (1.3).
2. Leitor da base + novo `construir_dados_vetorizados` + universo, com
   frequência parametrizada.
3. Runner de estudo + `exportar_estudo.py` genérico.
4. Estudo A reescrito como piloto (comparar com o A atual em 2010–2025,
   para isolar o efeito da fonte do efeito da janela).
5. B..F um por um, na sua revisão.
6. Interface v2 (seção 5) a partir do runner.

---

## 5. Pesquisa: reforma da interface interativa

### 5.1 Diagnóstico do que existe

Parte da premissa já está atendida, e vale dizer:

- Os dados **já** estão num `<script type="application/json">`
  separado (`interface_template.html`, linha 116).
- O CSS **já** usa tokens (variáveis CSS), com tema claro e escuro.
- HTML (117 linhas), CSS (294) e JS (740) **já** são arquivos separados,
  reinlinados no HTML final (nº52/nº54).

Os limites reais estão em outro lugar:

1. **A camada de gráfico é feita à mão e incompleta.** São
   `desenharGrafico` e `desenharGraficoN` com SVG manual. Os gráficos de
   tempo não têm rótulos no eixo Y nem no eixo X (só linhas de grade), não
   têm tooltip, zoom nem escala log. A escala log é usada em todas as
   notebooks, e com 30 anos de dado mensal a escala linear fica ilegível.
2. **O JS é um IIFE único com estado global.** Construção de DOM, SVG,
   formatação e controle se misturam; um segundo tipo de página
   (comparador) não reaproveita nada.
3. **Uma página = um estudo**, e o payload não tem schema versionado nem
   texto independente do estudo. "2010Q1–2025Q4", "500 simulações" e
   "trimestre" estão fixos no template.
4. **Tamanho.** Hoje o payload vai de 0,9 MB (D) a 7,6 MB (E) com 48–64
   trimestres. Em 1995–2025 mensal (372 períodos, ~1.083 tickers), a
   matriz `estados` e os 40 cenários de N crescem na ordem de 6 a 10×. O
   E passaria de dezenas de MB, inviável.
5. **A fonte vem do Google Fonts por `@import`.** Sem internet cai para a
   fonte do sistema.

### 5.2 Combinações comparadas

Restrição: arquivo único gerado por Python, aberto localmente, sem
servidor, sem npm e sem build.

| Combinação | Peso (a embutir) | O que ganha | O que custa |
|---|---|---|---|
| **1. JS puro + SVG próprio** (hoje, evoluído) | 0 | Controle total, nenhuma dependência. | Eixos, ticks, log, tooltip, zoom, legenda clicável, boxplot e heatmap feitos à mão. 740 linhas hoje ainda não têm nem rótulo de eixo. |
| **2. JS puro + uPlot** | ~50 KB min (~22 KB gzip) | Muito rápido em séries longas; escala log; faixa entre séries (p10–p90); cursor sincronizado entre gráficos. | Só séries XY: sem boxplot, heatmap ou barra agrupada boa. Tooltip e legenda são DIY; visual mais cru. |
| **3. JS puro + Apache ECharts 6** (lançado em 30/07/2025) | ~1 MB min no bundle completo (~150–175 KB gzip; build sob medida menor) | Log, `dataZoom`, tooltip de eixo, legenda que liga/desliga série, boxplot, heatmap, barras, `echarts.connect()` para sincronizar gráficos, render SVG ou canvas. A v6 traz tema novo e modo escuro que segue o sistema. | Peso (pequeno perto do payload). A API é um objeto de opções verboso. O tema é passado por JS, então é preciso ler as variáveis CSS e registrar o tema. |
| **4. JS puro + Plotly.js** | ~1,1 MB (parcial "basic") a ~3,6 MB (completo) | Zoom e hover muito bons, visual científico. | Mais pesado que o ECharts para o mesmo conjunto de gráficos; menos controle de tema; lento com muitas séries. |
| **5. D3 / Observable Plot** | ~90 KB gzip (d3) | Gramática expressiva, ótimo para gráfico estático. | Interação (zoom, tooltip, sincronização) volta a ser trabalho manual. |
| **6. Framework** (React/Vue/Svelte com build; ou Preact+htm/Alpine sem build) | 5–15 KB (sem build) a build completo | Componentes e estado declarativo. | Com build: viola a restrição. Sem build: resolve estado de UI, não gráfico. Não é o gargalo aqui. |

**Recomendação: combinação 3 (ECharts 6, vendorizado e embutido).** O
critério decisivo é o conjunto de gráficos:

- os que as notebooks já usam: linha log com faixa p10–p90, barras de
  vitória, boxplot de janelas móveis, pequenos múltiplos;
- os que a comparação exige: heatmap de retorno por ano × variante, zoom
  sobre 30+ anos mensais, tooltip sincronizado entre 3–4 gráficos,
  legenda clicável com 8–10 séries.

No ECharts tudo isso é nativo; no uPlot só a primeira linha. Se o peso
for restrição dura, o plano B é uPlot para séries + barras simples em SVG
próprio.

### 5.3 Separação dado / lógica / apresentação

- **Dado:** mantém o JSON no `<script type="application/json">` (é a
  forma certa para arquivo único) e dá a ele um **schema versionado**
  (`"schema": 2`). As métricas-resumo (CAGR, Sharpe, blocos) passam a ser
  **calculadas em Python** e gravadas no JSON. Hoje a interface não as
  recalcula, mas o comparador precisaria; ter uma fonte só (o motor)
  evita duas fórmulas.
- **Lógica:** o JS é dividido em módulos simples (sem `import`; scripts
  concatenados em ordem fixa sob um namespace `window.B3`):
  - `nucleo.js`: estado, `render()` e formatadores pt-BR;
  - `graficos.js`: funções sobre o ECharts;
  - `componentes.js`: abas, slider, tabela ordenável;
  - um controlador por página.
- **Apresentação:** `tokens.css` **gerado a partir de `viz.py`** (cor de
  cada estudo, do CDI e do Ibovespa, paleta larga). É a mesma fonte para
  os gráficos matplotlib e a interface; é isso que garante comparação
  visual consistente entre estudos. `base.css` fica com layout e
  componentes. O tema do ECharts é montado lendo esses tokens.

### 5.4 Comparação entre estudos sem servidor

- Carregar `results/<estudo>/*.json` dentro de um HTML aberto por
  `file://` **não funciona**: navegador baseado em Chromium recusa
  `fetch()` de `file://`, e o Firefox bloqueia por padrão. Só
  `<script src>` ou um seletor de arquivo (`FileReader`) funcionam.
- **Recomendado:** cada `interface.html` continua sendo de 1 estudo (o
  mergulho: grade de tickers, composição, slider de N). Uma página nova,
  `results/comparador.html`, é **gerada por script** e **embute o resumo
  de todos os estudos**: só séries mediana/p10/p90, valor por M=1,
  blocos, métricas e config, sem tickers nem composição. Uns 100–300 KB
  por estudo, arquivo único, offline, determinístico.
- **O comparador:**
  - escolhe 2+ variantes de qualquer estudo (A total, B/Saúde, E/P/L…);
  - rebaseia todas para 1,0 no maior início comum;
  - escolhe a referência (CDI, Ibovespa, **A na mesma janela** ou outra
    variante);
  - mostra: excesso acumulado (razão entre índices), drawdown, retorno
    móvel de 12 e 36 meses, heatmap de retorno anual, tabela de métricas
    ordenável e taxa de vitória.
  - Recusa misturar frequência ou unidade (nominal × real) diferentes.

  O gráfico de "excesso sobre o aleatório A, mesma janela" é a pergunta
  central do projeto e hoje não existe em lugar nenhum.

### 5.5 Arquitetura proposta

```
src/engine/interface/
├── payload.py          # monta o JSON v2 (estudo e resumo) a partir do ResultadoEstudo do runner
├── render.py           # inlina template + CSS + vendor + JS + JSON → 1 HTML (substitui renderizar_html)
├── tokens.py           # gera css/tokens.css a partir de viz.py
├── templates/
│   ├── estudo.html     # página de 1 estudo (o que existe hoje, reorganizado)
│   └── comparador.html # página de N estudos
├── css/
│   ├── tokens.css      # gerado: --cor-estudo-A…F, --cor-cdi, --cor-ibov, paleta larga, tipografia, claro/escuro
│   └── base.css        # layout, cartões, abas, tabelas, controles
├── js/
│   ├── nucleo.js       # estado + render(), leitura do JSON, rebase, formatadores pt-BR
│   ├── graficos.js     # quota log com faixa, drawdown, barras de vitória, boxplot de janelas, heatmap anual; tema dos tokens
│   ├── componentes.js  # abas, slider N, entrada M, tira de períodos, grade de tickers, tabela ordenável
│   ├── estudo.js       # controlador da página de 1 estudo
│   └── comparador.js   # controlador do comparador
└── vendor/
    └── echarts.min.js  # versão fixa (6.x), licença Apache-2.0; versão gravada no payload
```

Schema v2 do estudo (resumido):

```json
{
  "schema": 2,
  "estudo": {"letra": "E", "nome": "…", "descricao": "…"},
  "config": {"…": "ConfigBacktest"},
  "proveniencia": {"base_final_sha": "eb7093a70e5c", "versao_universo": "58d161d190aa", "gerado_em": "…"},
  "eixo": {"frequencia": "M", "periodos": ["1996-01", "…"], "unidade": "nominal"},
  "benchmarks": {"cdi": {"quota": [], "valor_m1": []}, "ibovespa": {"quota": [], "valor_m1": []}},
  "variantes": [
    {"chave": "P_L", "rotulo": "P/L", "pendente": null, "n_padrao": 10,
     "cenarios": {"10": {"quota": {"p10": [], "p50": [], "p90": []}, "valor_m1": {"p10": [], "p50": [], "p90": []}}},
     "resumo": {"cagr": 0, "vol": 0, "dd": 0, "sharpe": 0, "sortino": 0, "calmar": 0},
     "blocos_1a": [], "janelas_moveis": {},
     "composicao": {"ns": [1, 10, 40], "por_n": {}},
     "universo": {"estados_rle": [[0, 0, 37, 2]]}}
  ],
  "tickers": [{"ticker": "PETR4", "setor": "…"}]
}
```

Reduções de tamanho, necessárias para a janela nova:

- `estados` codificado por intervalo (RLE) em vez de matriz T×K;
- grade de N reduzida, por exemplo {1, 2, 3, 5, 7, 10, 15, 20, 30, 40};
- 4–5 algarismos significativos;
- composição só nos checkpoints.

Fica do que já existe: o truque de M linear (cenário calculado com M=1;
continua valendo com M indexado à inflação), as abas pendentes, a tira de
períodos e a grade de tickers.

**Recomendação (seção 5).** ECharts 6 embutido, JS em módulos sem
framework, tokens gerados de `viz.py`, schema v2, interface por estudo +
comparador gerado. Implementar depois do runner (seção 2), porque o
payload sai dele.

**Falta decidir com você:** D10 (ECharts × uPlot), D11 (embutir a
biblioteca no HTML ou usar CDN; recomendo embutir, porque funciona
offline e a versão fica fixa), D12 (quais comparações são de primeira
classe; minha sugestão é excesso sobre A) e D13 (grade de N reduzida).

---

## 6. Pesquisa: CDI como benchmark na hiperinflação (1986–1994)

### 6.1 O que as séries do próprio projeto mostram

CDI (SGS 4389, a partir de 06/03/1986) e IPCA do `data/external/`,
compostos por mês:

| Ano | CDI | IPCA | CDI real | Desvio-padrão do CDI real/mês |
|---|---|---|---|---|
| 1986 (10 meses) | 37,5% | 39,4% | −1,3% | 1,5% |
| 1987 | 422% | 363% | +12,7% | 3,0% |
| 1988 | 1.056% | 980% | +7,0% | 1,5% |
| 1989 | 2.414% | 1.973% | +21,3% | 5,9% |
| 1990 | 1.360% | 1.621% | **−15,2%** | **8,9%** |
| 1991 | 609% | 473% | +23,7% | 4,6% |
| 1992 | 1.544% | 1.119% | +34,9% | 1,6% |
| 1993 | 3.065% | 2.477% | +22,8% | 1,2% |
| 1994 | 1.136% | 916% | +21,6% | 1,0% |
| 1995 | 53% | 22% | +25,0% | 0,5% |
| 2000–2025 (referência) | — | 0,50%/mês | — | **0,50%** |

- Desvio-padrão mensal do CDI real: **4,1% em 1986–1994**, 0,6% em
  1995–1999 e 0,5% em 2000–2025.
- Pior mês: março de 1990 (Plano Collor): CDI +36%, IPCA +82%, real
  **−25%**.
- O CDI anualizado chega a 1.826.019% a.a. (11/02/1994).
- **81,6% do crescimento log nominal do CDI entre 1986Q2 e 2025Q4
  acontece em 33 de 162 trimestres** (antes de 1994Q3).
- Desvio do retorno trimestral nominal do CDI: 0,708 antes do Real contra
  0,021 depois de 1995.

### 6.2 O problema está no CDI ou na comparação nominal?

Nos dois, mas o CDI é o menor dos problemas:

1. **O CDI nominal acompanhava a inflação.** Era o juro do overnight,
   base da "moeda indexada". O juro real foi positivo e alto em quase
   todo ano. Como taxa nominal de referência, não é absurdo.
2. **O CDI não era investível em 1990–1991.** No Plano Collor, todo ativo
   financeiro acima de NCz$ 50 mil ficou bloqueado por 18 meses,
   corrigido pelo BTN Fiscal e devolvido em 12 parcelas. A série do CDI
   registra a taxa interbancária, não o que um poupador recebeu. "CDI
   investido" nesse trecho é ficção.
3. **Qualquer medida nominal na janela inteira é dominada pela
   inflação.** O CAGR nominal de 1986–2025 de qualquer série, carteira ou
   CDI, é basicamente a inflação de 1986–1994. A volatilidade trimestral
   nominal da janela inteira é a desse trecho.
4. **O Sharpe e o Sortino do motor (excesso aritmético `r − rf`) ficam
   distorcidos.** Um trimestre de 1993 com ação +150% e CDI +135% dá
   excesso aritmético de 15 pp; o excesso real (geométrico) é 6,4%. Com o
   mesmo excesso real de 2% por trimestre, o excesso aritmético médio
   sai 3,97% antes do Real e 2,07% depois. Numerador e denominador do
   Sharpe passam a refletir o nível da inflação, não o prêmio.
5. **O drawdown nominal some.** Preço nominal quase nunca cai com 30% de
   inflação ao mês, mesmo quando o preço real despenca.
6. **O aporte nominal fixo (decisão de design nº1, M = R$ 1.000) quebra
   as métricas com aporte.** O IPCA acumulado de 1986 a 2025 é
   **4,27 × 10⁹**. R$ 1.000 em 1986 equivalem a ~R$ 4 trilhões de 2025.
   Os primeiros aportes dominam todo o "valor em R$", a TIR com aportes e
   o gráfico de valor; os aportes de 1995 em diante viram arredondamento.
7. **O mais grave: o sinal de valuation fica contaminado, não só o
   benchmark.**
   - Antes de 2010 não há `FiAODa`; a disponibilidade é balanço + 90 ou
     140 dias (nº143).
   - O múltiplo é preço da data de decisão ÷ fundamento da data do
     balanço. A justificativa da seção 6.5.5 do catálogo para não pedir
     "Inflation adjusted" ("múltiplo é razão entre valores do mesmo
     período") vale para razões dentro do mesmo balanço, como já dizia a
     nº130. **Não vale para preço ÷ balanço com defasagem.**
   - Inflação acumulada na defasagem: 140 dias inflam o P/L em
     **×3,1–5,2 em 1993–1994**, ×2,4–3,5 em 1989–1993, ×1,14 em 1994S2,
     ×1,09 em 1995S1, ×1,05 em 1996S1 e ×1,02 em 2000–2025.
   - A inflação de cada empresa varia com a idade do balanço dela (ITR ×
     DFP, mês de encerramento), então **o ranking entre empresas** de
     E/F/G reflete a idade do balanço vezes a inflação, não valuation.
   - No D é pior: o spread E/P (quase real) − CDI nominal (milhares de %)
     dá "caro" sempre. O D vira 100% CDI até 1994.
8. **Outros vieses do regime, que deflacionar não resolve:**
   - **Preço velho.** Com 30% de inflação ao mês, o último negócio de uma
     ação ilíquida a uma semana do fim do mês erra ~6% nominal. A nº139
     achou 65 meses dentro da vida de tickers sem preço, quase todos de
     1989–1996, com mediana de 4–5 pregões no mês.
   - **Provento creditado na data-ex pelo valor de face, pago semanas
     depois.** Perde valor real na mesma proporção, e não verifiquei se
     Proventos traz a data de pagamento.
   - **Mais buracos de cobertura.** 5.199 dos 5.668 ticker-mês sem preço
     estão em 1986–1994 (nº139). O volume coberto pelo universo é de 83%
     em 1986 contra ≥99% de 2001 em diante (nº133).
   - **Consolidado × individual.** Exposição de 13,2% em 1986–1995 contra
     ~5% depois (nº141).
   - **Contabilidade.** A correção monetária de balanço vigorou até
     31/12/1995 (Lei 9.249/95) e mudou o lucro contábil.

### 6.3 O CDI real (deflacionado) resolve?

Deflacionar acerta a ordem de grandeza, mas o índice de preço da época
tem problemas de medição concentrados exatamente nos meses que importam:

- **O índice oficial mudou.** O IPCA (IBGE, desde dez/1979) foi o
  indexador oficial de nov/1985 até mar/1986, quando o Plano Cruzado o
  trocou pelo IPC. Os pesos vieram da ENDEF 1974–75 até maio de 1989 e da
  POF 1987–88 a partir de junho de 1989.
- **Congelamentos.** Cruzado (1986), Bresser (1987), Verão (1989) e
  Collor (1990/91) produziram inflação reprimida: o índice medido fica
  abaixo do aumento real de preço e depois salta.
- **Expurgos.** O IPC de janeiro de 1989 (42,72%) e o de março de 1990
  (84,32%) são os casos em que o índice usado para indexar ficou longe do
  medido.
- **Janela de coleta.** O IPCA coleta do dia 1 ao 30 e mede nível médio
  do mês contra nível médio do mês anterior, não fim de mês contra fim de
  mês como o retorno da ação. Com inflação constante o erro some; nas
  trocas bruscas de regime (congelamentos, o Real: IPCA de 47,4% em junho
  de 1994 e 6,84% em julho) o erro de um mês é da ordem de dezenas de %.
  Esses são justamente os meses de maior movimento de preço das ações.
- **Alternativas de índice.** O IGP-M só existe a partir de junho de
  1989 (criado a pedido do mercado justamente pela desconfiança nos
  índices oficiais). O IGP-DI cobre o período todo, mas também é média
  do mês.
- **Dólar como unidade.** O câmbio é diário (sem janela de coleta), mas
  havia controle cambial e ágio no paralelo. A conversão importa os
  ciclos do câmbio real; na série do Finaeon, o índice ficou quase parado
  em dólar de 1971 a 1993 e "bear markets" aparecem só pelo
  desalinhamento.

### 6.4 Literatura

- **Pimentel & Choudhry (2014)**, *Emerging Markets Finance and Trade*
  50(1). Analisam mai/1986–mai/2011 **separando** alta inflação
  (1986–jun/1994) e estabilidade. "O resultado no período total é
  dominado pela volatilidade da alta inflação."
- **Gonçalves Jr., Rochman, Eid Jr. & Chalela (2011)**, *RAC*. Estimam o
  prêmio de mercado brasileiro a partir de **jan/1996**, explicitamente
  para pegar só valores posteriores ao Real, "evento que encerrou um
  período de realidade hiperinflacionária". Usam o CDI como livre de
  risco (Ibovespa, IBrX, FGV-100).
- **Estudo do prêmio de valor no Brasil (1994–2012).** Escolhe a janela
  pela estabilidade pós-Real. É o padrão da literatura de anomalias
  brasileira, assim como a série de fatores do NEFIN (a partir de 2001).
- **Finaeon (B. Taylor, 2019).** O prêmio de risco não é calculável na
  hiperinflação porque "não existia instrumento livre de risco no
  ambiente hiperinflacionário". Em dólar, o índice quase não andou de
  1971 a 1993, e o desalinhamento índice/câmbio cria quedas que não
  existiram em moeda local.
- **Leal (2002).** Atravessou o período medindo o prêmio **em dólares**
  (8,2% a.a., 1974–2001).
- **Costa & Vasconcelos (2003).** O expoente de Hurst do Ibovespa fica
  bem acima de 1/2 antes do Plano Collor e perto de 1/2 depois: o regime
  anterior não é estacionário em relação ao posterior.
- Uma revisão de anomalias brasileiras (Redalyc) cita Bonomo & Dall'Agnol
  (2003) para o aumento de eficiência depois do Real, e estudos com
  padrão claro de reversão de retornos só na amostra anterior a 1994.

### 6.5 Alternativas

| Alternativa | Resolve | Não resolve | Uso |
|---|---|---|---|
| a) CDI nominal como hoje | — | tudo da 6.2 | Rejeitar para 1986–1994. |
| b) Tudo em termos reais (ações e CDI deflacionados pelo IPCA ou IGP-DI) | Ordem de grandeza; Sharpe, drawdown e CAGR comparáveis | Medição do índice (6.3); Collor; preço velho; sinal de valuation | Necessário se o trecho for usado. Não suficiente. |
| c) Dólar como unidade de conta | Janela de coleta | Controle cambial, ágio, ciclos do câmbio real | Só como robustez. |
| d) Só comparação relativa dentro do período (estratégia ÷ aleatório A, mesmas datas e universo) | A inflação se cancela na razão; preço velho e buracos afetam os dois lados | Sinal de valuation contaminado (E/F/G/C/D); proventos | A única forma defensável de usar o trecho, e só para estudos de preço. |
| e) Ibovespa (nominal ou real) como benchmark | — | Não existe no projeto antes de 1993-04-27; buracos em 1993 | Não serve para 1986–1992. |
| f) Cesta de ativos reais / ouro / imóveis | — | Sem série no projeto; outro projeto | Não. |
| g) **Cortar o início da janela** | Tudo, com critério numérico | Perde o trecho | **Recomendado.** |

### 6.6 O que o motor tolera

Confronto com as 8 decisões de design, o Monte Carlo e `robustez.py`:

- **nº1 (aporte nominal fixo):** quebra (6.2, item 6). Só funciona com M
  indexado.
- **nº2 (deslistagem = perda total):** os buracos de preço se concentram
  em 1986–1994, e a regra da nº139 depende de série contínua.
- **nº4 (Monte Carlo):** o aleatório como piso é o que mais tolera o
  regime (alternativa d).
- **nº6 (point-in-time):** a disponibilidade antes de 2010 é hipótese não
  verificável (nº143). Multiplicada por 30% de inflação ao mês, a
  hipótese vira erro de 3–5× no sinal.
- **`robustez.py`:** o bootstrap de blocos supõe estacionariedade. Com
  1986–1994 na amostra, cada história reamostrada costura blocos de
  hiperinflação em 2010–2020. O IC do CAGR e o "p-valor" passam a medir a
  mistura de regimes. `dividir_periodos_meio` jogaria o regime inteiro na
  metade "treino".
- **`metrics.py`:** Sharpe e Sortino aritméticos e drawdown nominal
  (6.2, itens 4 e 5).

### 6.7 Veredito

**Para o resultado principal do projeto, 1986–1994 é cortado, não "usado
com ressalvas".** Não é um ajuste de cosmética:

- deflacionar não conserta o sinal de valuation, a investibilidade do CDI
  em 1990 nem o preço velho;
- o motor (aporte, métricas, bootstrap) não tolera a mistura de regimes;
- a literatura que trata do assunto corta ou separa o período.

Usar o trecho exigiria correção monetária do fundamento até a data de
decisão, M indexado, todas as métricas em termos reais, um benchmark que
não existe para 1990, e ainda assim ficaria a incerteza de medição do
índice. É muito trabalho para um trecho que continuaria sendo o mais
ruidoso da amostra.

**Data de corte, com critério numérico** (não só "Plano Real por
convenção"): o primeiro semestre em que (i) o desvio mensal do CDI real
volta ao nível de 2000–2025 (≈0,5%) e (ii) a distorção da defasagem de
140 dias sobre preço ÷ fundamento fica abaixo de ~10%.

| Semestre | IPCA/mês | Desvio do CDI real/mês | Distorção 140 dias |
|---|---|---|---|
| 1994S1 | 43,1% | 1,00% | ×5,19 |
| 1994S2 | 2,9% | 0,95% | ×1,14 |
| **1995S1** | 1,9% | **0,47%** | **×1,09** |
| 1995S2 | 1,5% | 0,61% | ×1,07 |
| **1996S1** | 1,1% | 0,43% | **×1,05** |
| 1996S2 | 0,5% | 0,32% | ×1,02 |
| 2000–2025 | 0,5% | 0,50% | ×1,02 |

- **Estudos só de preço (A, B; e o piso aleatório usado por todos):
  início em 1995-01.** É o primeiro semestre que passa nos dois critérios.
  O segundo semestre de 1994 ainda tem volatilidade real 2× a de
  referência e IPCA de 6,84% em julho.
- **Estudos com fundamento (C, D, E, F, G): decisões a partir de
  1996-01.** É quando a distorção cai para ~5% e coincide com o fim da
  correção monetária de balanço (Lei 9.249/95) e com a queda da exposição
  consolidado × individual (nº141). Rodar sensibilidade com 1997-01 para
  confirmar que os TTM que ainda carregam trimestres de 1995 não mudam a
  conclusão.
- **Ganho de janela:** A/B passam de 16 para 31 anos; E/F de 14 para 30.
- Para o comparador (seção 5), os estudos de preço precisam ter também
  uma versão iniciando em 1996-01, para comparar na mesma janela.
- **Opcional, só se quiser documentar o regime:** um estudo-apêndice
  separado, "A em alta inflação (1986–1994)", em termos reais (IPCA), só
  relativo ao aleatório, rotulado como tal e nunca agregado ao resultado
  principal.
- Mesmo depois de 1995 continua valendo uma ressalva menor: a
  disponibilidade de 1995–2009 é o fallback +90/+140 dias (nº143),
  distorção de 2–9%. Registrar, não corrigir.

**Falta decidir com você:** D3 (as datas de corte acima), D4 (apêndice
1986–1994 ou não) e D8 (reportar também em termos reais depois de 1995;
recomendo o "valor em R$" em R$ de dez/2025, porque deixa o gráfico com
aportes legível em 30 anos).

---

## 7. Decisões que dependem de você

Cada uma vira entrada em `DECISOES.md` quando executada.

| # | Decisão | Recomendação |
|---|---|---|
| D1 | Frequência do motor | Grade mensal para marcação a mercado e métricas; rebalanceamento configurável, padrão trimestral (mantém a decisão nº1 sem gerar 120 compras por ano); aporte só no mês de rebalanceamento. |
| D2 | Unidade de ativo: ticker ou empresa | Ticker (é a chave da base), com regra opcional "1 classe por empresa por período" para não comprar ON e PN da mesma empresa no mesmo sorteio. |
| D3 | Início da janela | 1995-01 (preço) / 1996-01 (fundamento), sensibilidade 1997-01. |
| D4 | Apêndice 1986–1994 | Opcional; só real e relativo ao aleatório. |
| D5 | Pendências da nº109: reinvestimento parametrizável; cisão e subscrição | Parametrizar o reinvestimento no runner (as duas variantes saem da mesma série `EX_DIVIDENDO`); cisão e subscrição: medir quantos eventos caem em posições simuladas antes de modelar. |
| D6 | Mapa setor Economatica → 10 setores macro | Novo `setor_mapping` a partir de `CAD__`; ressalva do setor estático. |
| D7 | Destino dos `*_build_notebook.py` (muda regra do `CLAUDE.md`) | Notebook vira a fonte; geradores aposentados (ficam no histórico do git). |
| D8 | Termos reais depois de 1995 | Métricas nominais contra CDI; "valor em R$" também em R$ constantes. |
| D9 | Onde vivem os testes do motor | `src/tests/` com pytest, ou funções `rodar_autoteste_*` no estilo das extrações. |
| D10 | Biblioteca de gráfico | ECharts 6 (plano B: uPlot). |
| D11 | Embutir a biblioteca ou CDN | Embutir (offline, versão fixa). |
| D12 | Comparações de primeira classe no comparador | Excesso sobre A na mesma janela; contra CDI e Ibovespa. |
| D13 | Grade de N exportada | Reduzida, depois de medir o custo do Monte Carlo na janela nova. |
| D14 | Remoções em `data/` | C1 e C2 sim; C3 (CSVs) e C4 (ZIP do COTAHIST) a seu critério. |

Achado a registrar como decisão nova, independente das acima: os 6
`*_build_notebook.py` não têm a correção nº56–nº58, apesar dos commits
`fix:` dizerem que têm (seção 2.3). Também: a justificativa da seção
6.5.5 do catálogo sobre moeda não cobre preço ÷ fundamento com defasagem
(seção 6.2, item 7).

---

## Fontes

- Pimentel, R. C.; Choudhry, T. (2014). *Stock Returns Under High Inflation and Interest Rates: Evidence from the Brazilian Market*. Emerging Markets Finance and Trade 50(1), 71–92. https://ideas.repec.org/a/mes/emfitr/v50y2014i1p71-92.html
- Gonçalves Jr., W.; Rochman, R. R.; Eid Jr., W.; Chalela, L. R. (2011). *Estimando o prêmio de mercado brasileiro*. RAC. https://www.scielo.br/j/rac/a/nw7bnLXnyB7BFYfYh3rjy3m/?lang=pt
- Taylor, B. (Finaeon, 2019). *Brazilian Stocks' Wild Ride Through Time*. https://finaeon.com/brazilian-stocks-wild-ride-through-time/
- Costa, R. L.; Vasconcelos, G. L. (2003). *Long-range correlations and nonstationarity in the Brazilian stock market*. https://arxiv.org/abs/cond-mat/0302342
- Estudo do prêmio de valor 1994–2012 (escolha da janela pela estabilidade pós-Real). https://www.researchgate.net/publication/277328366_Value_Premium_and_Country_Risk_as_Dimensions_to_Estimate_Conditional_Returns_a_Study_of_the_Brazilian_Market
- Revisão de anomalias pós-Real (Bonomo & Dall'Agnol; reversão antes de 1994). https://www.redalyc.org/journal/3372/337260223006/html/
- Prêmio de risco brasileiro: Leal (2002), em dólares, 1974–2001; faixas com CDI. https://downloads.fipe.org.br/publicacoes/bif/bif44537-44.pdf
- IBGE, *40 anos IPCA/INPC* (IPCA oficial nov/1985–mar/1986, troca pelo IPC, pesos ENDEF e POF). https://agenciadenoticias.ibge.gov.br/lentes-doc/26571-40-anos-ip-ca-inpc.html
- Índices de inflação do Brasil (IGP-M a partir de jun/1989). https://pt.wikipedia.org/wiki/%C3%8Dndices_de_infla%C3%A7%C3%A3o_do_Brasil
- Expurgos inflacionários (IPC jan/1989 42,72%; mar/1990 84,32%). https://gilbertomelo.com.br/expurgos-inflacionarios-nos-debitos-judiciais/
- Plano Collor (bloqueio acima de NCz$ 50 mil, 18 meses, BTNF, 12 parcelas). https://www.politize.com.br/plano-collor/ ; https://www.redalyc.org/pdf/4004/400437541003.pdf
- B3, *Histórico das adequações metodológicas do Ibovespa* (divisões de pontos 1983–1997). https://www.b3.com.br/data/files/6A/D6/BE/66/AC2238101E311E28AC094EA8/PT%20Historico-das-Adequacoes-Metodologicas%20Port%20Ago172022.pdf
- TanStack, *Chart library comparison* (tamanhos: uPlot, Chart.js, ECharts, Plotly, D3). https://tanstack.com/charts/latest/docs/comparison
- Apache ECharts, *ECharts 6 New Features*. https://echarts.apache.org/handbook/en/basics/release-note/v6-feature
- Plotly.js, *dist README* (tamanhos dos bundles parciais). https://unpkg.com/plotly.js@3.7.0/dist/README.md

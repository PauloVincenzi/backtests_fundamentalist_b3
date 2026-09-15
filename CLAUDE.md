# CLAUDE.md — backtests_fundamentalist_b3

Contexto para qualquer sessão futura (Claude ou humana) que trabalhe neste
repositório. Ler antes de escrever código.

## O que este repositório é

Motor de backtest para testar se estratégias de seleção de carteira baseadas
em fundamentos batem uma seleção aleatória, no mercado acionário brasileiro,
usando dados **point-in-time** (sem viés de antecipação).

Consome, sem reimplementar, o painel gerado pelo repositório
`brazilian_financial_database` (`painel_fundamentalista_wide.parquet`),
copiado como snapshot versionado em `data/snapshot_painel/` — sempre anotar
hash e data de origem do snapshot, nunca referenciar por path relativo ao
outro repositório. **A correção da qualidade do dado em si (ex.: erros de
escala em `ACOES_CIRCULACAO`) é responsabilidade exclusiva do repositório de
origem** — este repositório só consome, ressincronizando o snapshot quando a
origem publica uma correção, e mantendo qualquer saneamento defensivo do
lado do motor enquanto o problema não estiver resolvido na origem (ver
DECISOES.md, decisão nº31).

## Regra de ouro: um motor, muitos estudos

Não criar um repositório/notebook isolado por variação de estratégia. Cada
regra de seleção (aleatório, por setor, por cesta, por valuation, por árvore
de decisão) é uma função de "quais tickers, que peso, em que período" — o
resto (avançar no tempo, aplicar retorno, comparar com benchmark, métricas
de janela móvel) é compartilhado e vive em `src/engine/`. Cada
`cases/<estudo>/` referencia esse motor via `config.yaml`, não duplica
lógica. Todo código Python do projeto vive dentro de `src/` — o motor
importável em `src/engine/`, e scripts auxiliares (que rodam localmente,
fora do motor, incluindo os geradores de `cases/`/`results/` de cada
estudo) direto em `src/scripts/` — nunca em pastas soltas na raiz, e sem
subpasta própria para os geradores (ver DECISOES.md, decisões nº13, nº33
e nº35). Convenção de nome dos geradores:
`src/scripts/{Letra}_{ação}_{alvo}.py`, com `ação` ∈ {`build`, `export`}
e `alvo` ∈ {`notebook`, `interface`, `resultados`} — ex.
`A_build_notebook.py`, `A_export_resultados.py`, `A_build_interface.py`
(decisão nº35). Esses geradores não são código que se roda no dia a dia:
são a fonte determinística que regenera `cases/*.ipynb` e `results/*` a
partir de `src/engine/` sempre que o motor, o dado ou o template da
interface mudam — mantidos deliberadamente (ver decisão nº35 para o
racional completo de manter vs. descartar). **Desde a sessão de F**
(decisão nº49), essa regra de ouro passou pelo seu primeiro teste real com
um *mecanismo* de carteira novo (não só um critério de seleção novo): em
vez de duplicar o laço de Monte Carlo ou a exportação de interface para o
mecanismo de rotação (compra-e-venda) de F, `monte_carlo.rodar_monte_carlo`
e `interface_export.exportar_dados_interface` ganharam um par de
parâmetros `motor`/`motor_kwargs` — o motor de simulação em si
(`portfolio.simular_carteira` ou `portfolio.simular_carteira_rotativa`)
passa a ser injetável, mantendo A-E rodando no motor padrão sem nenhuma
mudança de comportamento. Ver a seção "Estudo F" abaixo e DECISOES.md,
decisão nº49. **Na sessão 7 (continuação)**, a mesma regra se aplicou de
novo a uma correção transversal ao motor (não a um estudo novo): o
realinhamento point-in-time de dado fundamentalista (decisão nº51) vive
num único lugar (`data_io.alinhar_fundamentos_point_in_time`), chamado
pelos dois pontos de entrada compartilhados por todo estudo
fundamentalista (`universe.universo_elegivel`,
`valuation.preparar_derivadas`) — nenhum `config.yaml` ou script de
`src/scripts/` precisou mudar para o motor ganhar essa correção. Ver a
seção "Point-in-time real" abaixo.

`cases/<estudo>/` é a fonte de um estudo (notebook + `config.yaml`);
`results/<estudo>/<versão>/` é a saída gerada e versionada a partir dela
(gráficos, tabelas, `config_usado.json`, interface — nunca o notebook em
si). Ver DECISOES.md, decisão nº33, para o schema completo de
`results/`.

## As 8 decisões de design já fechadas (09/09/2026)

Ver `README.md` para a versão completa e o racional de cada uma. Resumo
operacional para quem for escrever código:

1. N por período = **aporte novo**, carteira acumula e cresce ao longo do
   tempo (nunca vende) — **regra de A a E**; F introduz a primeira
   exceção deliberada (vende ao sair do top-N, ver decisão nº49), mantida
   como mecanismo alternativo explícito (`mecanismo_carteira`), não como
   substituição da regra original.
2. Deslistagem = **perda total** na data do evento (zera a posição).
3. Dividendos = **reinvestidos** automaticamente, seguindo o critério de
   seleção do estudo em curso.
4. Baseline aleatório = **500 simulações Monte Carlo** por período como
   padrão; sempre reportar distribuição (mediana + percentil 10/90), nunca
   um único sorteio.
5. Janelas móveis sobrepostas **não são independentes** — relatórios não
   podem tratar "N janelas testadas" como N observações independentes.
6. **Disciplina point-in-time é do código de seleção**, não só do dado: em
   cada período, filtrar o universo elegível para o que era conhecido até
   aquela data. **Desde a decisão nº51 (sessão 7, continuação)**, essa
   disciplina passou a valer também para o próprio *valor* de cada
   indicador fundamentalista, não só para "o ticker existia/tinha preço
   naquele trimestre": o painel agora expõe a data real de disponibilidade
   pública de cada linha (`PERIODO_DISPONIBILIDADE`), e o motor realinha
   os fundamentos a essa data antes de qualquer seleção — ver a seção
   "Point-in-time real" abaixo.
7. **Sem custo de transação na v1** — simplificação explícita, documentada
   em cada `config.yaml`, não omissão. F é a primeira exceção documentada:
   como o próprio estudo mede o efeito de vender (imposto de ganho de
   capital), `custo_transacao: true` no seu `config.yaml`, mas ainda sem
   corretagem/emolumentos — só o imposto, que é o custo relevante ao
   comparar rotação vs. nunca vender (ver decisão nº49).
8. Antes de rodar cada etapa (especialmente F em diante), registrar por
   escrito a hipótese esperada, para não reescrever a narrativa depois de
   ver o resultado (proteção contra garimpo de hipótese / p-hacking).

## Escada de estudos (A → H)

A ordem importa: cada etapa isola exatamente uma variável nova em relação à
anterior, sempre comparada contra o baseline aleatório (A). Ver tabela
completa no README — F passou a ser "rotação vs. nunca vender" (não mais
"combinação de métricas", reatribuída a G após a decisão nº49). Não pular
etapas — se um estudo de seleção fundamentalista não bate A/CDI com
significância depois de corrigir por múltiplas comparações, o próximo da
escada provavelmente também não vai, e isso por si só é um resultado
válido a reportar.

## Convenções de código (herdadas do repositório de dados)

- Funções utilitárias reaproveitáveis vivem em `src/`, nunca duplicadas
  dentro de um notebook de `cases/`.
- Todo resultado salvo em `results/<estudo>/<versão>/` vem acompanhado do
  `config_usado.json` exato que o gerou (seed, N, frequência de
  rebalanceamento, período, versão do snapshot do painel).
- Qualquer nova decisão de design que não estava prevista aqui deve ser
  adicionada a este arquivo e ao README antes do estudo que a motivou ser
  considerado concluído.

## DECISOES.md

A partir da sessão 2 (09/09/2026), decisões de design incrementais (que não
cabem no resumo fixo acima) vivem em `DECISOES.md`, em ordem cronológica.
Ler antes de mudar qualquer coisa em `src/engine/` — várias decisões ali
não são intuitivas (ex.: caixa ocioso quando o universo elegível de um
período está vazio; motor reescrito para numpy vetorizado depois que a
primeira versão baseada em dict Python levou ~12 min para 500 simulações
Monte Carlo).

`DECISOES.md` é o **único lugar** onde a história do projeto pode
aparecer — é o repositório central de tudo que for pertinente e relevante
sobre as escolhas do projeto: qual indicador foi escolhido e por quê,
fórmulas adotadas (e as descartadas, com o motivo), toda alteração,
adição ou remoção de métrica/gráfico/coluna, todo bug encontrado e como
foi corrigido, toda resposta a uma pergunta de metodologia que o usuário
fizer. Antes de tomar qualquer decisão de design nova (adicionar uma
métrica, mudar uma fórmula, trocar uma cor padrão, remover uma série de
um gráfico), verificar primeiro se `DECISOES.md` já não decidiu isso
antes — não contradizer uma decisão registrada sem escrever uma nova
entrada explicando por que ela mudou.

## Como escrever markdown em notebooks (`cases/*/*.ipynb`)

As células de markdown de um notebook explicam **o que está sendo feito,
o que vai ser feito a seguir, e por quê** — em tom afirmativo, como um
relatório técnico que descreve o método atual, não como um diário de
revisões. Frases do tipo "eu tinha calculado X, mas percebi que Y, então
mudei para Z" **não pertencem ao notebook** — esse tipo de narrativa de
mudança (o que existia antes, por que mudou, o que foi tentado e
descartado) é exatamente o conteúdo de `DECISOES.md`, e só lá. O notebook
pode e deve *referenciar* `DECISOES.md` quando o leitor precisar do
histórico completo ("ver DECISOES.md, decisão nº17, para a discussão
completa"), mas o texto do notebook em si descreve o estado atual como se
fosse a primeira e única versão — direto, no presente, explicando o
raciocínio do método (por que este cálculo, por que esta visualização),
não a trajetória de como se chegou até ele.

Prática ao editar um notebook já existente: se uma célula de markdown
tiver sido escrita no estilo errado (comparando com uma versão anterior,
"consertando" algo em voz alta), reescrevê-la no tom afirmativo em vez de
só adicionar a explicação nova por cima — e, se a mudança em si for
relevante o bastante para alguém querer saber depois, registrar essa
mudança em `DECISOES.md`, não deixar como está no notebook.

## Estado atual (atualizado na sessão 7, continuação — point-in-time real e correções de continuidade no motor)

`src/engine/` implementado e testado ponta a ponta com os dados reais:

- `data_io.py` — leitura do painel, `registro_empresas_consolidado.csv`,
  `final_ticker_mapping.csv`, e (desde a sessão 3)
  `investable_tickers_per_period_validated.json` +
  `excluded_tickers.csv` (todos copiados para `data/snapshot_painel/`
  junto do parquet, com hash rastreado em `manifest.json`), e CDI/Selic/
  IPCA/Ibovespa de `data/external/`. **Novo na sessão 7, continuação**
  (decisão nº51): `alinhar_fundamentos_point_in_time(painel)` — usa as
  colunas `DT_RECEB_estimada`/`PERIODO_DISPONIBILIDADE` (novas no painel
  desde a Rodada 40 da origem, 0% nulos, mediana de 56 dias de atraso
  entre o fim do trimestre de referência e a disponibilidade pública
  real) para realinhar, via `merge_asof` backward por `codigo_cvm_norm`,
  todo dado fundamentalista à data em que ele de fato ficou público —
  nunca a `PRECO_FECHAMENTO` nem às colunas de identificação/proveniência
  (`COLUNAS_MERCADO_NAO_DESLOCAR`), que são observáveis em tempo real por
  natureza. Colunas "híbridas" que já misturam preço com fundamento
  defasado num único número pré-calculado pela origem (`VALOR_MERCADO`,
  `EV`, `P_L`, `EV_EBITDA`, `P_VPA`, `DIVIDEND_YIELD`, `P_L_TRIMESTRAL`,
  `VALOR_MERCADO_DESVIO_LOG10`) são invalidadas (`NaN`) em vez de
  deslocadas — deslocar teria o efeito colateral de casar um preço
  obsoleto com o fundamento; `VALOR_MERCADO` é reconstruído logo em
  seguida (`PRECO_FECHAMENTO × ACOES_CIRCULACAO`, fórmula exata,
  verificada por amostragem), as demais ficam para a cascata de fallback
  que `valuation.py` já tinha (agora operando point-in-time
  automaticamente). Tem cache de 1 slot por identidade de objeto
  (`_cache_alinhamento_point_in_time`) para não recalcular o realinhamento
  do painel inteiro a cada uma das até ~500 chamadas por estudo (sem
  cache: +50s por estudo; com cache: tempo igual ao motor sem
  realinhamento). `load_painel(point_in_time: bool = False)` — o default
  **tem que continuar `False`**: `universe.py`/`valuation.py` já chamam
  `alinhar_fundamentos_point_in_time` internamente em todo estudo
  fundamentalista, então passar `True` aqui na carga dobraria o
  deslocamento (documentado como risco explícito no docstring). Ver
  DECISOES.md, decisão nº51, para a tabela de validação completa (CAGR
  das 8 métricas de E antes/depois) e a leitura honesta do resultado.
- `universe.py` — universo elegível por período: desde a sessão 3, exige
  negociabilidade real (via universo investível validado) **e** dado
  fundamentalista utilizável (não só "tem preço no painel", como era até
  a sessão 2) — ver DECISOES.md, decisão nº10. Também: setor macro (10
  setores, via `data/setor_mapping.csv`); classificação
  crescimento/dividendos. **Desde a sessão 7, continuação** (decisão
  nº51): `universo_elegivel` chama `data_io.alinhar_fundamentos_point_in_time`
  como primeira linha, antes de qualquer filtro — todo estudo que passa
  pelo universo elegível (B, C, D, E, F) herda point-in-time automaticamente.
  `classificar_crescimento_dividendos` (usado por C) foi reescrito para
  reconstruir `DIVIDEND_YIELD` a partir de `DIVIDENDOS_PAGOS_TTM`/
  `_DIVIDENDOS_PAGOS_TRIMESTRE` sobre `VALOR_MERCADO`, em vez de ler a
  coluna `DIVIDEND_YIELD` bruta do painel (que o realinhamento agora
  sempre deixa `NaN`, por ser uma coluna híbrida). O filtro por flag de
  qualidade (`VALOR_MERCADO_SUSPEITO`, `MULTIPLO_BAIXA_CONFIANCA`) também
  precisou de um `.astype(bool)` explícito depois do `.fillna(False)` —
  depois do `merge_asof`, uma coluna booleana com linhas sem match vira
  `object` (bool misturado com `NaN`), e `~` em escalares Python
  `True`/`False` via dispatch elemento-a-elemento devolve `-2`/`-1` (bool
  é subclasse de int em Python), que o pandas então interpreta como
  seleção de colunas — erro real encontrado e corrigido nesta sessão, ver
  DECISOES.md, decisão nº51, para o traceback completo.
- `valuation.py` — cascata de fallback para as 8 métricas de E/F (v2/v3,
  ver decisão nº42/nº44). **Desde a sessão 7, continuação** (decisão
  nº51): `preparar_derivadas` chama `data_io.alinhar_fundamentos_point_in_time`
  como primeira linha, antes de qualquer pivot/rolling — a cascata de
  fallback já existente (que reconstrói cada métrica a partir de
  componentes brutos quando a coluna pré-calculada da origem falta) passa
  a operar sobre dado point-in-time automaticamente, sem precisar mudar
  nenhuma fórmula individual.
- `timing.py` — usado por D (earnings yield mediano vs. CDI, ver decisão
  nº40). **Desde a sessão 7, continuação** (decisão nº51):
  `earnings_yield_mediano` foi reescrito para reconstruir `P_L` a partir
  de `VALOR_MERCADO / LUCRO_LIQUIDO_CONTROLADORES_TTM` (com fallback para
  `LUCRO_LIQUIDO_TTM`), em vez de ler a coluna `P_L` bruta do painel
  (agora sempre `NaN` depois do realinhamento, mesma razão do
  `DIVIDEND_YIELD` de `universe.py` acima) — espelha a mesma cascata v2/v3
  de `valuation.calcular_p_l`, sem importar `valuation` de dentro de
  `timing` (criaria import circular).
- `selection.py` — seleção aleatória sobre índices inteiros (não
  DataFrames — ver motor vetorizado); `selecionar_top_n_ranking` (desde
  E) para seleção determinística por métrica de valuation.
- `portfolio.py` — motor de simulação vetorizado (numpy): matrizes
  `[período x ativo]` pré-calculadas 1x por estudo; cada simulação é
  multiplicação de vetores. 500 simulações Monte Carlo do estudo A: ~3,5s
  com dados reais. **Continua recebendo o painel bruto/não realinhado**
  em `construir_dados_vetorizados` — mecânica de ações/dividendos/eventos
  societários é observação de mercado em tempo real, não sujeita ao atraso
  de disclosure fundamentalista; só `universe.universo_elegivel` e
  `valuation.preparar_derivadas` (seleção/ranking) aplicam o realinhamento
  (decisão nº51). **Desde a sessão 6**, `construir_dados_vetorizados`
  saneia `dividendo_por_acao` (`sanear_dividendo_por_acao`): zera
  dividendo trimestral por ação maior que o preço da própria ação --
  originalmente ~40 tickers do painel tinham `ACOES_CIRCULACAO` errado
  (às vezes ~1.000x menor que o correto), o que inflava dividendo
  reinvestido a valores impossíveis e distorcia `valor_carteira` (e,
  indiretamente, o índice de quota) — ver DECISOES.md, decisão nº29, bug
  real encontrado a partir de um número implausível na interface
  interativa. **Ainda na sessão 6**, o painel de origem foi
  ressincronizado (`data/snapshot_painel/manifest.json` com novo hash) --
  a correção upstream é parcial por desenho da própria origem (LEIA-ME.md
  documenta que tickers com mais de 40% da série sinalizada ficam sem
  correção automática), então `sanear_dividendo_por_acao` continua ativo:
  212 linhas / 34 tickers ainda excedem o limiar, contra 242/~40 antes
  (47 corrigidas na origem, 17 novas) -- ver DECISOES.md, decisão nº31.
  **Na sessão de F** (decisão nº49), ganhou `simular_carteira_rotativa`
  como segundo mecanismo de simulação, ao lado do original
  `simular_carteira` (nunca vende): vende integralmente uma posição
  quando o ticker sai do conjunto-alvo do período (top-N do ranking),
  realiza ganho/perda contra o custo médio ponderado, aplica 15% de
  imposto sobre o ganho líquido (compensando prejuízo acumulado de
  períodos anteriores, sem corretagem/emolumentos) e reinveste o líquido
  já dentro do próprio motor de rebalanceamento — usado por F. Ganhou
  também `remunerar_caixa_cdi` (portado de `simular_carteira` para
  paridade entre os dois mecanismos, mesma assinatura e mesmo
  comportamento quando `None`). **Na sessão 7, continuação** (decisão
  nº50), dois bugs reais de continuidade encontrados ao investigar
  retornos implausíveis em P/VPA, EV/Receita e FCF Yield, ambos
  corrigidos dentro de `construir_dados_vetorizados`: (1)
  `detectar_fator_continuidade_desdobramento` — detecta desdobramento/
  grupamento/bonificação reais via salto de `ACOES_CIRCULACAO` (>1,5x ou
  <1/1,5x) combinado com continuidade de valor de mercado implícito
  (ratio_preço × ratio_ações dentro de [0,4, 2,5]) e reescala `holdings`
  para preservar valor na transição — caso real: MNPR3 (Minupar),
  2025Q4, salto de 10x em `ACOES_CIRCULACAO`, preço 39,71→4,60,
  continuidade de valor de mercado ~+15,8%; (2) corte de preço obsoleto
  (`LIMIAR_TRIMESTRES_PRECO_OBSOLETO = 4`) — só a lacuna **à direita**
  (fim) de um bloco contíguo "presente" (nunca resolvida antes do fim do
  bloco) aciona um corte estilo deslistagem; uma lacuna no meio do bloco
  que depois volta a ter preço fica intocada — caso real: EEEL3
  (Eletrobras/CEEE-D), 13 trimestres seguidos sem `PRECO_FECHAMENTO` até
  2025Q4, antes carregada indefinidamente a R$410, inflando seu peso a
  18-24% de carteiras simuladas em P/VPA e FCF Yield. Uma segunda classe
  de ~123 candidatos a descontinuidade de preço (preço sozinho move >3x
  ou <1/3x com `ACOES_CIRCULACAO` praticamente estável) foi
  deliberadamente **não** corrigida automaticamente — mistura
  desdobramentos reais não registrados (LREN3, MGLU3, TOTS3, KLBN3,
  CPLE3, UGPA3, AMBV3, GOLL4, SMTO3, MULT3) com colapsos genuínos de
  negócio (OGXP3, PDGR3) — documentado como limitação aberta na decisão
  nº50; `diagnosticar_descontinuidades_preco` (para formalizar/exportar
  essa lista) ainda não foi implementada.
- `monte_carlo.py`, `benchmarks.py`, `config.py` — completos. `config.py`
  aceita `n` de 1 a 40 (era 1 a 20 -- ver DECISOES.md, decisão nº32).
  `ConfigBacktest` ganhou `mecanismo_carteira: str = "nunca_vende"` e
  `aliquota_ganho_capital: float | None = None` como campos de primeira
  classe (não dentro do dict genérico `extra`) -- paridade com os demais
  campos estruturais existentes (decisão nº49). `monte_carlo.
  rodar_monte_carlo` ganhou os parâmetros `motor`/`motor_kwargs` (motor de
  simulação injetável, padrão `portfolio.simular_carteira`) --
  generalização que evita duplicar o laço de Monte Carlo para cada
  mecanismo novo de carteira, seguindo a "regra de ouro" do topo deste
  arquivo.
- `metrics.py` — **reescrito na sessão 3**: toda métrica de rentabilidade
  (CAGR, volatilidade, drawdown, janelas) agora opera sobre
  `indice_quota` (performance isenta do efeito do aporte contínuo), não
  sobre `valor_carteira` diretamente -- a versão da sessão 2 tinha esse
  viés (ver DECISOES.md, decisão nº11, é a decisão mais importante para
  entender antes de tocar neste módulo). Também ganhou
  `retornos_por_bloco` (janelas não sobrepostas, ano-calendário) ao lado
  de `janelas_moveis` (sobrepostas) — ver decisão nº12. **Na sessão 4**,
  ganhou `sharpe_ratio`, `sortino_ratio` e `calmar_ratio` (retorno
  ajustado ao risco, CDI como ativo livre de risco) e
  `resumo_distribuicao_janela_movel` (apoio ao novo gráfico de
  janela móvel) — ver DECISOES.md, decisão nº15.
- `robustez.py` — bateria de robustez estatística pensada especificamente
  para estudos de seleção **determinística** (E, F -- dispersão Monte
  Carlo ≈0, então "rodar de novo com outra seed" não produz incerteza
  nenhuma, ao contrário de A-D). `bootstrap_bloco_indices` reamostra
  blocos contíguos de 4 trimestres (1 ano) da série de retornos,
  preservando a autocorrelação de curto prazo que uma reamostragem i.i.d.
  de trimestres destruiria; `intervalo_confianca_cagr` devolve um IC90 do
  CAGR a partir disso; `teste_bootstrap_vs_benchmark` reamostra os
  **mesmos** índices de bloco simultaneamente para a estratégia e o
  benchmark (preserva a correlação temporal entre os dois) e devolve um
  p-valor unilateral -- documentado explicitamente, no docstring e em
  DECISOES.md, como uma medida de precisão baseada em intervalo de
  confiança bootstrap, **não** um teste de hipótese nula clássico (não
  simula uma distribuição nula via permutação); `correcao_bonferroni`
  corrige por múltiplas comparações entre as 8 métricas de valuation,
  tratando CDI e Ibovespa como duas famílias de teste separadas (não 16
  testes juntos, para não ser excessivamente conservador);
  `dividir_periodos_meio` parte os trimestres em duas metades cronológicas
  para checar estabilidade temporal do resultado qualitativo --
  reinterpretação de "fora da amostra" apropriada aqui, já que E/F não
  têm nenhum parâmetro ajustado para overfit (ao contrário de um modelo
  de ML), então a pergunta não é "generaliza para dados não vistos no
  treino" e sim "o resultado qualitativo é o mesmo nas duas metades do
  histórico".
- `src/scripts/baixar_ibovespa.py` — movido de `scripts/` (raiz) na
  sessão 3; todo código do projeto vive dentro de `src/` (decisão nº13).
  Na sessão 4, passou a salvar direto em `data/external/` via
  `REPO_ROOT` calculado a partir do próprio arquivo, sem precisar mover
  nada manualmente (decisão nº14).
- `src/scripts/{Letra}_build_notebook.py` / `{Letra}_export_resultados.py`
  / `{Letra}_build_interface.py` — geradores determinísticos de
  `cases/<estudo>/{Letra}_backtests.ipynb` e
  `results/<estudo>/v1/*` (números/gráficos e interface, respectivamente)
  a partir de `src/engine/` + `config.yaml`. Viviam em
  `src/scripts/build/` até a sessão 6, continuação; movidos direto para
  `src/scripts/` (sem subpasta) e renomeados nesse mesmo momento — ver
  DECISOES.md, decisão nº35, para o racional completo (por que manter,
  por que essa convenção de nome).
- `src/scripts/E_analisar_robustez.py` — aplica a bateria de `robustez.py`
  ao Estudo E lendo o `equity_curve_por_metrica.csv` já publicado (sem
  reexecutar as 8×500 simulações), escrevendo
  `robustez_metricas.parquet/csv` em `results/E_ranking_valuation/v1/` --
  ver a seção "Estudo F" abaixo para por que o notebook de E em si não
  foi reescrito com essa seção embutida. **Ainda reflete o motor
  pré-decisões nº50/nº51** — pendente de reexecução (ver seção
  "Point-in-time real" abaixo).
- `src/scripts/EF_sensibilidade_n.py` — recalcula as 8 métricas de E e F
  com N=5, 10 e 15 (1 simulação por combinação, já que a seleção é
  determinística -- não uma aproximação, o resultado é exato), escrevendo
  `sensibilidade_n.parquet/csv` nos `results/` dos dois estudos. Mesma
  pendência de reexecução.
- `viz.py` — **novo na sessão 5**: paleta de cores padronizada do
  projeto (`cor_estudo("A")`, `COR_CDI`, `COR_IBOVESPA`, fixas e
  reservadas) e `rotular_extremidades` (rótulo de valor final ao lado de
  cada linha, com resolução de colisão vertical) — ver DECISOES.md,
  decisão nº20 e nº21. Todo notebook novo deve importar cores daqui, não
  usar cores soltas (`tab:blue` etc.) escolhidas ad-hoc. A interface
  (abaixo) tem sua própria cor reservada adicional, `--cor-n-sweep`, para
  o gráfico de N -- não faz parte da paleta de `viz.py` porque não
  representa um estudo nem um benchmark (decisão nº32).

Estudos A, B (10 setores) e C (2 buckets: crescimento/dividendos) rodam
sem erro com os dados reais e o universo investível real.
`cases/A_aleatorio_universo/A_backtests.ipynb` (renomeado de
`01_backtest_A.ipynb` na sessão 6, continuação — decisão nº35, o `01_`
não tinha função já que cada `cases/<estudo>/` só guarda um notebook)
está bem mais completo desde a sessão 3, ganhou mais uma camada na
sessão 4 (narrativa
explicando cada etapa, gráfico de rentabilidade acumulada como principal,
valor em R$ como contexto complementar, blocos de ano-calendário com
valor na barra e contagem de vitórias, box-plot de janela móvel, tabela
de CAGR/volatilidade/drawdown/Sharpe/Sortino/Calmar), e recebeu uma
passada de refinamento na sessão 5: análise quantificada de cobertura de
dado fundamentalista (seção 3.1, decisão nº19), paleta de cores
padronizada e rótulo de valor final nas linhas dos gráficos de
rentabilidade e de R$ (decisões nº20-21), Selic removida dos gráficos e
da tabela-resumo (decisão nº20), hierarquia explícita entre blocos
(evidência primária) e janelas móveis (contexto secundário — decisão
nº22), outliers extremos do box-plot omitidos do desenho sem alterar o
cálculo (decisão nº23), e um glossário com faixas de referência de
bom/ruim para cada métrica da tabela-resumo (decisão nº24). Na **sessão
6**, ganhou a seção 4.1 (tabela de auditoria com os 64 trimestres da
simulação ilustrativa: valor no início, aporte, dividendo reinvestido,
valor no fim, aporte acumulado, quota) e foi reexecutado do zero depois
da correção do bug de dividendo (decisão nº29) -- os números atuais de
CAGR/Sharpe/Sortino/Calmar/drawdown e os dois gráficos principais (quota
e R$) já refletem o motor corrigido (CAGR mediana caiu de ~17% para 13%
a.a., valor final em R$ de uma leitura impossível para R$ 278 mil,
mesmos N/M do `config.yaml`). O notebook foi reexecutado de novo, ainda
na sessão 6, depois da ressincronização do painel (decisão nº31) -- os
números mudaram pouco (CAGR mediana continua em 13% a.a.), consistente
com a correção upstream sendo incremental (47 de 242 linhas). **A e B
não usam fundamentos para seleção, então não são afetados pela decisão
nº51 (point-in-time)**; ainda não foi verificado se algum ticker do
universo mais amplo de A/B tem um padrão de preço obsoleto tipo EEEL3
que a decisão nº50 (corte de preço obsoleto) mudaria — pendente.

**Estudo B completo na sessão 6, continuação** (decisão nº35):
`cases/B_aleatorio_setorial/B_backtests.ipynb`, gerado por
`src/scripts/B_build_notebook.py` e reexecutado ponta a ponta (0 erros),
repete o procedimento de A restringindo o universo a cada um dos 10
setores macro — 10 sub-backtests, 500 simulações Monte Carlo cada,
**no mesmo notebook**, iterando em laço sobre `SETORES` (nunca um
notebook por setor — mesma "regra de ouro" de não duplicar código,
aplicada também à estrutura de notebook). Estrutura: tamanho de cada
universo setorial ao longo do tempo (grade 5×2 de pequenos múltiplos,
min/max/distintos por setor); demonstração do mecanismo `min(N,
disponível)` do motor usando o menor setor (Petróleo, Gás e
Biocombustíveis — 2 a 8 ativos elegíveis por trimestre, 11 distintos no
período todo) como exemplo; hipótese pré-registrada (decisão nº8) antes
do Monte Carlo dos 10 setores; comparação sobreposta (10 medianas + CDI +
Ibovespa); pequenos múltiplos por setor (grade 5×2, cada um com sua
faixa p10-p90); taxa de vitória por bloco de 1 ano (1 gráfico de barras,
não 10); tabela de métricas-resumo por setor, deliberadamente não
ordenada por CAGR. `src/scripts/B_export_resultados.py` exporta
`results/B_aleatorio_setorial/v1/` em **formato longo** (1 tabela +
coluna `setor`, não 1 subpasta por setor — `resumo_setores.parquet/csv`,
`equity_curve_por_setor.parquet/csv`,
`auditoria_trimestral_por_setor.csv`, `graficos/*.png`,
`config_usado.json`) — ver decisão nº35 para o racional completo do
formato longo e o resultado da hipótese pré-registrada (as 3 previsões
se confirmaram: sem outperformance sistemática de setor, dispersão bem
maior nos setores pequenos, ranking de CAGR sem padrão causal óbvio).

**Estudo C completo na sessão 6, continuação** (decisões nº37-38):
`cases/C_crescimento_vs_dividendos/C_backtests.ipynb`, gerado por
`src/scripts/C_build_notebook.py` e reexecutado ponta a ponta (0 erros),
repete o procedimento de A restringindo o universo a 2 buckets de
estilo — Crescimento vs. Dividendos — classificados pelo
`DIVIDEND_YIELD` (TTM) do próprio período via **corte pela mediana entre
as empresas pagadoras daquele trimestre** (`universe.
classificar_crescimento_dividendos`), não um valor de referência fixo:
já era a decisão da sessão 2, confirmada e não alterada nesta sessão.
O que mudou (decisão nº37): (a) a cobertura de `DIVIDEND_YIELD` foi
remedida diretamente nos dados reais e é bem pior do que a decisão nº19
estimava (">80% desde 2012") — na prática 0% em 2010Q1–2011Q3, ~33-45%
em 2011Q4–2019, ~60-71% em 2020-2025; (b) por isso `periodo_inicio` de C
passou de `2010Q1` para `2011Q4` (primeiro trimestre em que o dado
existe); (c) empresa com `DIVIDEND_YIELD` ausente no trimestre agora
fica **fora dos dois buckets** (não classificável) — antes
(`fillna(0)`) caía por omissão em "Crescimento", o que contradizia a
filosofia já estabelecida do projeto (decisões nº10/nº19: excluir dado
ausente, nunca imputar). **Pendente de reexecução com as decisões
nº50/nº51** (ver seção "Point-in-time real" abaixo) — `classificar_
crescimento_dividendos` já foi corrigida para funcionar corretamente
sob realinhamento point-in-time (reconstrução de `DIVIDEND_YIELD` a
partir de componentes brutos), mas o notebook/resultados publicados
ainda são do motor anterior.

**Estudo D completo na sessão 6, continuação** (decisões nº39-41):
`cases/D_aleatorio_timing_valuation/D_backtests.ipynb`, gerado por
`src/scripts/D_build_notebook.py` e reexecutado ponta a ponta (0 erros).
D repete A (seleção aleatória) com uma condição de **timing de mercado**
sobreposta: só compra N ativos no trimestre se o mercado estiver
classificado "barato"; nos trimestres "caro", o valor que seria
investido fica em caixa, rendendo CDI. "Barato" não usa Ibovespa (índice
de preço, sem informação de lucro) nem Selic isolada (só custo de
oportunidade) -- usa `src/engine/timing.py` (módulo novo): earnings
yield mediano (`1/P_L`) do universo elegível do próprio painel menos CDI
anualizado do trimestre (spread de prêmio de risco de ações, estilo Fed
Model), comparado à sua própria **mediana expansível e estritamente
anterior** (nunca um valor de referência fixo -- mesma filosofia do
corte por mediana de C, decisão nº37, agora aplicada no tempo).
`periodo_inicio` de D é `2014Q1` (dá 8 trimestres prévios,
2012Q1-2013Q4, de aquecimento ao corte expansível). Resultado real,
comparado a A recalculado na mesma janela (2014Q1-2025Q4, decisão nº41):
D **não bateu** A nem em CAGR (19% vs. 7% a.a.) nem em risco-ajustado
(Sharpe 0,44 vs. -0,03) nesta janela -- volatilidade de D é de fato
menor (18% vs. 29%), como esperado por construção, mas não o bastante
para compensar o retorno abdicado nos ~48% dos trimestres "caro". Ver
DECISOES.md, decisão nº41, para a ressalva sobre poder estatístico (só
um punhado de regimes de juros independentes em 12 anos) e a hipótese
pré-registrada (decisão nº8) que motivou esperar isso. **Pendente de
reexecução com as decisões nº50/nº51** — `timing.
earnings_yield_mediano` já foi corrigida para point-in-time (reconstrói
`P_L` a partir de componentes brutos), mas o notebook/resultados
publicados ainda são do motor anterior.

**Estudo E completo na sessão anterior** (decisões nº42-44): primeira
regra de **seleção** fundamentalista de verdade da escada (não mais um
filtro de universo ou timing por cima do sorteio, como A-D) --
`cases/E_ranking_valuation/E_backtests.ipynb`, gerado por
`src/scripts/E_build_notebook.py` e reexecutado ponta a ponta (0 erros).
Das dez métricas de valuation pedidas pelo usuário (fórmulas, variantes
hierárquicas e cascata de fallback documentadas na decisão nº42), 8 rodam
como sub-backtests reais: a cada trimestre, rankeia todo o universo
elegível de mercado (o de A) por uma métrica e compra o top-10 do
ranking, sem sorteio (`selection.selecionar_top_n_ranking`, sobre
`ranking_por_periodo` pré-calculado por `valuation.
construir_ranking_por_periodo`) -- **e nunca vende** (mesmo mecanismo de
A-D; F introduz a alternativa de venda). DCF e NAV ficam
como abas "pendentes" -- sem simulação nem aproximação de baixa
confiança -- porque dependem de dado externo que o painel não tem
(WACC/crescimento futuro para DCF; valor justo de ativos para NAV).
`periodo_inicio` de E é `2012Q1` (não `2010Q1` como A/B/C), porque a
cobertura das 8 métricas no universo elegível, medida diretamente nos
dados reais, é próxima de 0% antes disso (médias 2012Q1-2025Q4: de 28,9%
no PEG -- a métrica com cobertura estruturalmente mais baixa, por exigir
dois pontos de lucro 4 trimestres apartados -- a 97,5% no Lucro
Residual).

**Bug real encontrado pelo usuário e corrigido na sessão anterior, ainda
antes de E ser considerado concluído** (decisão nº44 -- ler antes de
confiar em qualquer número deste estudo, ou de tocar em `valuation.py`):
`ACOES_CIRCULACAO` do painel tem um defeito sistêmico (1.217 linhas-
ticker-trimestre em 365 tickers com desvio implausível do próprio
histórico, ~64-79 tickers com o valor **cronicamente** errado, não só
picos isolados) que inflava/esvaziava `VALOR_MERCADO` e, por tabela, `P_L`,
`EV`, `EV_EBITDA`, `P_VPA`, `DIVIDEND_YIELD` e `FCF_YIELD` -- descoberto
porque o usuário notou uma inconsistência entre o gráfico de quota e o
de valor em R$ da aba de P/L na interface (carteira muito à frente do
CDI num, atrás no outro). Rastreado a BRPR3, comprada 28 vezes no top-10
de P/L por parecer "quase de graça" (P/L artificialmente perto de zero),
nunca vendida (mecanismo de A-E), com uma marcação implausível pouco
antes de sumir do painel (deslistagem real, via OPA de fechamento de
capital em 2023). Corrigido em `valuation.py`:
`identificar_acoes_circulacao_implausivel` (combina o sinal
`VALOR_MERCADO_SUSPEITO` já fornecido pela origem com um desvio robusto
próprio, mediana móvel centrada de 9 trimestres) mais pisos/tetos
absolutos calibrados no vale real da distribuição de cada métrica (P_L
exclui <1,0; P_VPA exclui <0,1; Dividend Yield exclui >=1,0; FCF Yield
exclui >=5,0), mais um saneamento de `inf`/`-inf` dentro de `_cascata`
(pega qualquer denominador quase-zero, não só os casos que motivaram o
achado). Estudo E inteiro (notebook, export, interface) foi
**reexecutado do zero** depois da correção -- números abaixo já são os
corrigidos, mas **ainda refletem o motor anterior às decisões nº50/nº51**
(ver seção "Point-in-time real" abaixo para a validação honesta feita
nesta sessão comparando os três estados).

Resultado real corrigido (56 trimestres, N=10, M=R$1.000): **P/VPA (28%
CAGR, melhor Sharpe 0,58) e FCF Yield (28% CAGR, Sharpe 0,55) lideram** --
os dois eram, na versão com o bug, os piores/quase-piores resultados do
estudo (P/VPA 8%, FCF Yield 9% e pior que o CDI), o oposto exato do que a
literatura de value investing (UFU, decisão nº44) levaria a esperar --
forte confirmação de que a correção resolveu o problema certo, já que o
bug distorcia especificamente as duas métricas que "deveriam" vencer,
fazendo-as parecer perdedoras. EV/EBITDA e EV/Receita seguem próximas
(26%), P/L um pouco atrás (22%). Lucro Residual continua o único CAGR
negativo (-3%) e pior Sharpe (-0,35) do grupo -- não mudou com a
correção, consistente com não depender de `VALOR_MERCADO` isolado (usa
PL contábil e Ke, não preço de mercado) -- achado mantido sem
suavização, seguindo a decisão nº8. Volatilidades (23%-63%) mais altas
que o ~29% de A, esperado -- top-N por um único fator é uma aposta
concentrada, ao contrário do sorteio diversificador de A. Decisão nº44
também registra a comparação completa com a literatura brasileira e
internacional (pedida pelo usuário) e uma avaliação de se "rankear e
comprar top-N" é a forma metodologicamente correta (é -- mais parecida
com Greenblatt/Dogs of the Dow do que com Fama-French, com duas
diferenças deliberadas e já justificadas: rebalanceamento trimestral em
vez de anual, métrica isolada em vez de combinada).

`src/scripts/E_export_resultados.py` exporta
`results/E_ranking_valuation/v1/` no mesmo formato longo de B/C (1
tabela + coluna `metrica` -- `resumo_metricas.parquet/csv`,
`equity_curve_por_metrica.parquet/csv`,
`auditoria_trimestral_por_metrica.csv`, 4 `graficos/*.png`,
`config_usado.json` com cobertura por métrica e métricas pendentes
incluídas em `extra`), mais `robustez_metricas.parquet/csv` (via
`E_analisar_robustez.py`) e `sensibilidade_n.parquet/csv` (via
`EF_sensibilidade_n.py`).

Duas mudanças de engine para viabilizar E (mínimas, sem impacto em
A/B/C/D): (1) toda função de seleção ganhou um quarto parâmetro
`periodo: str` (`SelecionarIndices` em `portfolio.py`, call site em
`simular_carteira`) -- `selecionar_aleatorio` aceita e ignora,
`selecionar_top_n_ranking` usa para saber qual ranking daquele trimestre
consultar; verificado que A/B/C/D continuam idênticos depois da mudança.
(2) `interface_template.html`/`interface_export.py` ganharam o mecanismo
genérico de aba "pendente" (`montar_pacote_interface` aceita
`{"pendente": {"motivo": str}}` no lugar de `{"payload": ...}`) -- a
interface esconde os 3 blocos de conteúdo normal e mostra só o motivo em
texto, reaproveitável por qualquer estudo futuro com um sub-caso ainda
não implementável, não uma gambiarra específica de DCF/NAV.

- `src/scripts/E_build_interface.py` — análogo a B/C, mas itera sobre as
  8 métricas computáveis (todas sobre o **mesmo** universo de mercado
  inteiro de A) mais 2 abas "pendentes" (DCF, NAV) sem simulação.
  `n_maximo_sensato` retornou o teto global (40) para as 8 métricas,
  então o tempo total de geração (827s, ~14 min) excedeu o teto de uma
  única chamada de ferramenta -- rodado em background (`nohup ... &`)
  com polling periódico do log (ver decisão nº43; F repetiu exatamente
  esse padrão -- 822s, ver abaixo). Gera
  `results/E_ranking_valuation/v1/interface.html` (10 abas -- 8 reais, 2
  pendentes), publicada via Artifact separado das outras.

## Estudo F completo como 6º Artifact separado (decisão nº49)

F responde à pergunta que E deixou em aberto: o resultado de E vem do
**critério de seleção** (a métrica de valuation escolhe boas empresas) ou
depende de nunca vender (efeito buy-and-hold puro)? F usa exatamente as
mesmas 8 métricas, o mesmo universo e o mesmo ranking de E, mudando só o
mecanismo de carteira: em vez de acumular para sempre, F **vende** uma
posição no trimestre em que o ticker sai do top-10 do ranking daquela
métrica, realiza o ganho/perda contra o custo médio, paga 15% de imposto
sobre o ganho líquido (compensando prejuízo acumulado -- sem
corretagem/emolumentos) e reinveste o capital líquido resultante, junto
com o aporte novo do período, na nova composição do top-10 --
`portfolio.simular_carteira_rotativa` (motor novo, ver seção `robustez.py`
acima). `cases/F_rotacao_valuation/F_backtests.ipynb`, gerado por
`src/scripts/F_build_notebook.py`, reexecutado ponta a ponta (0 erros,
~33s). Hipótese pré-registrada (decisão nº8, seção 5 do notebook): sem
previsão direcional entre "rotação ganha" ou "nunca vender ganha" no
agregado (nenhum dos dois domina teoricamente -- rotação evita carregar
empresas que pioraram no ranking, mas paga imposto a cada troca), mas com
a previsão específica de que métricas de maior giro de carteira (P/L,
PEG -- mais sensíveis a mudanças trimestrais de preço/lucro) mostrariam a
maior diferença F−E em qualquer direção; essa previsão específica **não
se confirmou integralmente** (registrado sem suavizar, decisão nº8):
EV/Receita e FCF Yield tiveram diferenças tão grandes quanto P/L/PEG.

Resultado real (mesmos 56 trimestres, N=10, M=R$1.000, alíquota 15%): F
bate E (nunca vende) em 5 das 8 métricas -- P/L, P/VPA, EV/Receita, FCF
Yield e PEG -- e perde para E em 3 -- EV/EBITDA, Dividend Yield e Lucro
Residual --, e essas 3 perdedoras são justamente as de **menor giro de
carteira** medido (seção 6.2 do notebook, tabela giro/imposto nova):
rotacionar só ajuda quando a composição do top-N de fato muda bastante
de um trimestre para o outro -- quando o ranking é mais estável, vender
só acrescenta imposto sem ganho de qualidade de carteira. `resumo_metricas`
de F ganhou as colunas `"Imposto total pago (R$)"` e
`"CAGR F − CAGR E"` para essa comparação direta (seção 9 do notebook, 4×2
pequenos múltiplos F vs. E na seção 7, taxa de vitória de F vs. CDI/
Ibovespa/E na seção 8).

**Robustez estatística aplicada nativamente a F (seção 10 do notebook) e
retroativamente a E** (via `E_analisar_robustez.py`, decisão explícita de
escopo: reexecutar as 8×500 simulações de E inteiras só para acrescentar
esta tabela seria refazer trabalho já correto e publicado -- o notebook
`E_backtests.ipynb` em si não foi reescrito com a seção embutida, só o
arquivo de resultado `robustez_metricas.parquet/csv` foi adicionado).
Achado mais importante desta bateria, e a validação direta da
preocupação original do usuário (decisão nº48) de que CAGRs de ~28% a.a.
eram fortes demais para aceitar sem corrigir por estar testando 8
métricas ao mesmo tempo: **depois da correção de Bonferroni, só P/VPA
(em E e em F) e FCF Yield (só em F) continuam com p-valor < 0,05 contra o
Ibovespa** -- as demais 6 métricas, incluindo EV/EBITDA e P/L que também
pareciam vencedoras robustas antes da correção, não sobrevivem ao ajuste
por múltiplas comparações. O teste é um bootstrap pareado de blocos (ver
`robustez.py` acima) e está documentado, em código e em DECISOES.md, como
uma medida de precisão via IC, não um teste de hipótese nula clássico
--limite que qualquer leitura futura da tabela `robustez_metricas` deve
respeitar. A divisão em duas metades cronológicas (2012Q1-2018Q4 vs.
2019Q1-2025Q4) mostra P/VPA estável (bate CDI nas duas metades, em E e em
F) -- a métrica mais robusta de toda a escada até aqui, por qualquer um
dos três critérios (CAGR bruto, Bonferroni, estabilidade temporal).
**Esta bateria de robustez ainda não foi reaplicada depois das decisões
nº50/nº51** — pendente junto com a reexecução completa de E/F (ver seção
"Point-in-time real" abaixo).

**Sensibilidade a N=5/10/15** (`EF_sensibilidade_n.py`, 1 simulação por
combinação já que a seleção é determinística, não uma aproximação):
nenhuma das 8 métricas é insensível a N dentro dessa faixa, e não há um
padrão universal de "N menor é melhor" ou "N maior é melhor" que valha
para todas -- o efeito de N é específico de cada métrica, o que é
esperado (métricas com universo elegível pequeno concentram mais ao subir
N; métricas com universo grande diluem). Ver DECISOES.md, decisão nº49,
para a tabela completa por métrica e estudo.

**Esclarecimento explícito registrado** (pedido do usuário): o comentário
do usuário de que "5<N<15" é algo em que ele acredita como filosofia
pessoal de investimento **não** é uma instrução para restringir os
valores de N selecionáveis na interface interativa -- o slider de N em
`interface_template.html` continua de 1 até `n_maximo_sensato` (teto
global 40), sem nenhuma alteração. `F_build_interface.py` documenta essa
decisão no próprio docstring, para qualquer sessão futura que tocar no
slider não reintroduzir por engano uma restrição que o usuário
explicitamente não pediu.

`src/scripts/F_export_resultados.py` exporta
`results/F_rotacao_valuation/v1/` no mesmo formato longo de E, mais os
arquivos novos deste mecanismo: colunas de auditoria extras
(`valor_vendido_bruto_periodo`, `ganho_liquido_realizado_periodo`,
`imposto_pago_periodo`, `prejuizo_acumulado_fim_periodo`,
`perda_delistagem_periodo`), `giro_carteira_por_metrica.parquet/csv`
(diagnóstico de giro/imposto por métrica) e `robustez_metricas.parquet/csv`
(mesma bateria aplicada a E). `src/scripts/F_build_interface.py` gerou
`results/F_rotacao_valuation/v1/interface.html` (8 abas, mesmo teto de N
de 40 por métrica que E) em background (822s, mesmo padrão de E),
publicada via Artifact separado. `README.md`, tabela "Escada de estudos":
F foi reatribuída de "combinação de métricas" para "rotação vs. nunca
vender" (decisão nº49) -- a etapa de combinação simples de métricas passa
a ser G, e a antiga etapa G (árvore de decisão / ML) passa a H.

## Point-in-time real (DT_RECEB) e correções de continuidade no motor (decisões nº50-51, sessão 7, continuação)

A origem (`brazilian_financial_database`) publicou, na Rodada 40, duas
colunas novas no painel wide: `DT_RECEB_estimada` e
`PERIODO_DISPONIBILIDADE` — a data (e o trimestre) em que cada linha de
dado fundamentalista de fato ficou publicamente disponível, distinta do
`periodo` a que ela se refere. Medido diretamente nos 42.084 registros do
painel real: **100% das linhas têm `PERIODO_DISPONIBILIDADE != periodo`**,
com mediana de 56 dias de atraso entre o fim do trimestre de referência e
a disponibilidade pública real (p10=37, p90=92 dias), às vezes atravessando
mais de um trimestre (ex.: `codigo_cvm_norm=1023`, os dados de 2010Q4 e de
2011Q1 só ficam disponíveis em 2011Q2). Até esta sessão, o motor tratava
"dado do trimestre T" como conhecido a partir do próprio T — um viés de
antecipação (look-ahead bias) real em todo estudo que seleciona por
fundamentos (C, D, E, F), exatamente o tipo de erro que a decisão nº6 (do
resumo fixo no topo deste arquivo) sempre pretendeu evitar, mas que só
ficou corrigível quando a origem passou a expor a data real de
disponibilidade.

Implementado em `data_io.alinhar_fundamentos_point_in_time` (detalhe
técnico completo na entrada de `data_io.py` acima, seção "Estado atual"):
realinha todo dado fundamentalista à sua data real de disclosure via
`merge_asof` backward por `codigo_cvm_norm`, mantendo `PRECO_FECHAMENTO`
e colunas de identificação intocadas, e invalidando (NaN) em vez de
deslocar as colunas híbridas preço+fundamento pré-calculadas pela origem
(a cascata de fallback de `valuation.py` reconstrói o necessário a
partir de componentes brutos, agora point-in-time). Chamado de dentro de
`universe.universo_elegivel` e `valuation.preparar_derivadas` — os dois
pontos de entrada compartilhados por todo estudo fundamentalista — e
**nunca** de `portfolio.construir_dados_vetorizados`, que continua
recebendo o painel bruto porque ações/dividendos/eventos societários são
observação de mercado em tempo real, não sujeitos a atraso de disclosure
contábil. `load_painel(point_in_time=False)` continua com esse default
por segurança: os dois pontos de entrada acima já realinham
internamente, então `True` na carga dobraria o deslocamento (risco
documentado no docstring). Efeito colateral corrigido nesta mesma sessão:
`universe.classificar_crescimento_dividendos` (usado por C) e
`timing.earnings_yield_mediano` (usado por D) liam as colunas híbridas
brutas (`DIVIDEND_YIELD`, `P_L`) diretamente do painel — que o
realinhamento agora sempre deixa `NaN` — e foram reescritas para
reconstruir o indicador a partir de componentes brutos sobre
`VALOR_MERCADO`, espelhando a cascata que `valuation.py` já tinha para
E/F. Um cache de 1 slot por identidade de objeto evita recalcular o
realinhamento do painel inteiro a cada uma das até ~500 chamadas por
estudo (sem cache: +50s por estudo Estudo E; com cache: tempo igual ao
motor sem realinhamento, ~7,7s).

**Validação honesta feita nesta sessão** (`valida_pit.py`, comparando as
8 métricas de valuation do Estudo E em três estados: números publicados
antes de qualquer correção desta sessão, com só a decisão nº50 aplicada,
e com as decisões nº50+nº51 combinadas): o realinhamento point-in-time
**não explica integralmente** a "alta estranha" que motivou a
investigação original do usuário — em particular, o CAGR de EV/Receita
**aumentou** ainda mais (de 36,56% para 42,51%) em vez de cair, e P/VPA e
FCF Yield caíram apenas moderadamente (~28% para ~24% cada) com a decisão
nº50 isolada, sem mudança adicional relevante ao somar a nº51. Isso é
registrado sem suavização (decisão nº8): a explicação mais provável para
o que resta é a segunda classe, ainda não formalizada, de ~123
descontinuidades de preço ambíguas (ver `portfolio.py` acima, decisão
nº50) — que inclui pelo menos parte de EV/Receita, P/VPA e FCF Yield sem
estar resolvida. O manifesto (`data/snapshot_painel/manifest.json`) foi
ressincronizado com a proveniência real (commit
`5d9f9da8ca89345da263beb9f5e59d73c89c196f` da origem, novo hash do
parquet, 81 colunas contra 79 antes — as outras 4 fontes do snapshot
ficaram byte-a-byte idênticas).

**Pendências explícitas desta rodada** (nenhuma delas foi feita ainda):
(1) reexecutar C, D, E e F por completo (notebook + `results/` +
interface) com as decisões nº50 e nº51 já dentro do motor — os
`results/{C,D,E,F}_*/v1/` publicados hoje ainda refletem o motor
anterior; (2) verificar se A/B têm algum ticker com padrão tipo EEEL3 que
a decisão nº50 mudaria (não verificado ainda, universo mais amplo que
E/F); (3) implementar `valuation.diagnosticar_descontinuidades_preco`
para formalizar/exportar a lista de ~123 candidatos ambíguos; (4) a
funcionalidade de "composição de carteira por trimestre" (tickers
mantidos + valor em R$ por posição, a cada trimestre, nos notebooks e na
interface de cada estudo) pedida pelo usuário antes desta rodada de
correções — ainda não iniciada.

## Interface interativa (arquitetura, válida para A-F)

Interface visual das 64 (ou menos, dependendo do estudo) janelas (blocos
por ticker com opacidade/seleção + gráfico sincronizado) está
**implementada na sessão 6**, atualizando a decisão de arquitetura da
sessão 2 (DECISOES.md, decisão nº8; ver decisões nº25-28 para o detalhe
completo), e **ampliada ainda na sessão 6** (decisão nº32):

- `src/engine/interface_export.py` — não duplica lógica do motor, só
  chama `portfolio`/`monte_carlo`/`metrics`/`benchmarks` e serializa o
  resultado num JSON compacto (estados de disponibilidade por
  ticker/período, cenários pré-computados de N com distribuição Monte
  Carlo completa + uma seleção ilustrativa, benchmarks). Explora duas
  propriedades verificadas do motor (decisão nº26): seleção depende só
  de N, nunca de M; o sistema é exatamente linear em M — por isso N fica
  pré-computado e M fica livre, calculado no navegador. **Desde a sessão
  6, continuação** (decisão nº35): `n_maximo_sensato(mascara_universo,
  teto_global=40)` calcula quantos valores de N vale a pena pré-computar
  para um (sub-)universo — `min(40, nº de tickers distintos que já
  estiveram elegíveis naquele universo em algum trimestre)` — em vez de
  sempre gerar até 40 fixo. `montar_pacote_interface(nome_estudo, abas)`
  empacota 1-ou-mais payloads (cada um o retorno de
  `exportar_dados_interface`, um por sub-backtest) num único objeto
  `{estudo, abas: [...]}`. **Na sessão de F** (decisão nº49): ganhou os
  parâmetros `motor`/`motor_kwargs` (mesma generalização de
  `monte_carlo.rodar_monte_carlo`), usados por `F_build_interface.py`
  para gerar os cenários de N com `simular_carteira_rotativa` em vez do
  motor padrão -- nenhuma mudança de comportamento para A-E, que
  continuam usando o motor padrão implícito.
- `src/engine/interface_template.html` — HTML/CSS/JS único e
  compartilhado por qualquer estudo (reaproveita a paleta de `viz.py`);
  nenhum estudo tem seu próprio HTML, só troca o JSON injetado. Desde a
  ampliação da sessão 6: o painel de tickers não tem mais scroll interno
  (a página inteira rola, não uma janela dentro dela); o slider de N vai
  até o teto da aba corrente; um terceiro gráfico (`#grafico-n`, cor
  `--cor-n-sweep`) mostra rentabilidade acumulada por tamanho de N no
  trimestre selecionado, fixo no tempo e progressivo em N. Suporta
  `PACOTE.abas` com múltiplas abas — a barra de abas (`#abas-estudo`) só
  aparece quando há mais de 1. **Ainda não tem** a seção de composição de
  carteira por trimestre pedida pelo usuário (ver pendência nº4 na seção
  "Point-in-time real" acima).
- `src/scripts/A_build_interface.py` / `B_build_interface.py` /
  `C_build_interface.py` / `D_build_interface.py` / `E_build_interface.py`
  / `F_build_interface.py` — fiação específica de cada estudo, cada um
  publicado como Artifact separado. B usa `mascara_disponivel` restrito
  por setor (bug real corrigido, decisão nº36); C compartilha o mesmo
  `mascara_disponivel` de A entre os 2 buckets (decisão nº38); D usa
  `rotulos_periodo` para o badge "Barato/Caro" (decisão nº40); E e F
  cobrem o universo de mercado inteiro (sem restrição por sub-universo),
  por isso ambos precisaram rodar em background (827s e 822s
  respectivamente) por excederem o teto de uma única chamada de
  ferramenta.

**Bug real corrigido na sessão 6, continuação, decisão nº39**: o
cabeçalho da tira de períodos e a descrição do painel de tickers tinham
"64 janelas trimestrais" e "2010Q1–2025Q4" **digitados fixos** em
`interface_template.html` -- verdade só para A e B; C, D, E e F têm
números de trimestres diferentes. Corrigido para calcular os dois a
partir de `DADOS.periodos` (`carregarDadosAba()`, já dinâmico).

**Consolidação de fim de sessão 6**: auditoria estrutural completa do
repositório (nomes/disposição de arquivos) e definição do schema de
`results/` — ver DECISOES.md, decisão nº33, para a lista completa de
achados e correções. `results/A_aleatorio_universo/v1/` já existe e está
populado: `config_usado.json`, `metrics_resumo.parquet`/`.csv`,
`equity_curve.parquet`/`.csv`, `auditoria_trimestral.csv`,
`graficos/*.png` (8 figuras) e `interface.html`. De quebra, gerar esses
arquivos pela primeira vez com o snapshot de dados externos completo
revelou um bug real (decisão nº34): `data/external/ibovespa_diario.csv`
nunca existia de fato — o arquivo em disco sempre se chamou
`pontos_ibovespa_diario_1993-2026.csv` — então todo gráfico/tabela vinha
rodando sem Ibovespa, silenciosamente. Corrigido em
`data_io.py`/`baixar_ibovespa.py`; os resultados de A já saem com
Ibovespa presente em tudo.

**Estudos A, B, C, D, E e F completos** com a mesma profundidade de
análise (narrativa + índice de quota + hipótese pré-registrada +
interface), publicados como 6 Artifacts separados, com uma bateria de
robustez estatística compartilhada (`robustez.py`) aplicada tanto a F
(nativamente) quanto a E (retroativamente) — mas **C, D, E e F pendentes
de reexecução** com as correções de motor desta sessão (decisões nº50 e
nº51, ver seção dedicada acima).

## Regras de Git

- **`data/` não é versionado.** O `.gitignore` da raiz ignora tudo dentro
  de `data/` exceto `data/README.md` (placeholder que explica por que a
  pasta existe vazia no GitHub). Isso é intencional — dados são grandes,
  binários e/ou reproduzíveis a partir da origem (ver `data/README.md` e
  a seção "O que este repositório é" acima). Nunca remover essa regra do
  `.gitignore` nem forçar (`git add -f`) arquivos de dado para dentro do
  repositório sem alinhar antes com o usuário.

- **Um commit por arquivo alterado.** Sempre que o usuário pedir para
  saber o que mudou e commitar, ou pedir para revisar/commitar o
  progresso, o fluxo padrão é: identificar cada arquivo modificado/novo
  individualmente (via `git status`/`git diff`) e gerar **um commit
  separado por arquivo** — nunca agrupar várias mudanças não relacionadas
  num único commit. Exceção: arquivos que só fazem sentido juntos (ex.:
  um notebook e o `config.yaml` do mesmo estudo, quando a mudança em um
  só existe por causa do outro) podem ir no mesmo commit, mas isso deve
  ser a exceção, não a regra.

- **Mensagem de commit: uma linha, em inglês, estilo Conventional
  Commits.** Formato `tipo: descrição breve no imperativo`, sempre em
  inglês, sempre uma única linha (sem corpo/rodapé, a menos que o usuário
  peça explicitamente mais detalhe). Tipos usados neste repositório:
  - `docs:` — mudanças em `README.md`, `CLAUDE.md`, `DECISOES.md` ou
    comentários/markdown de notebook.
  - `feat:` — nova funcionalidade/estudo/gráfico/métrica.
  - `fix:` — correção de bug (ex.: saneamento de dividendo, bug do
    Ibovespa).
  - `refactor:` — reorganização de código/estrutura sem mudar
    comportamento (ex.: mover `scripts/` para `src/scripts/build/`).
  - `chore:` — tarefas de manutenção (`.gitignore`, dependências,
    limpeza de arquivo gerado).
  - `data:` — atualização de snapshot/manifesto de dado (mesmo que o
    dado em si não seja versionado, `manifest.json` pode ser).

  Exemplos: `docs: update CLAUDE.md with git workflow rules`,
  `fix: correct dividend sanitization threshold in portfolio.py`,
  `refactor: move build scripts into src/scripts/build`.

- Antes de commitar, sempre mostrar ao usuário a lista de arquivos e a
  mensagem proposta para cada um, e só commitar de fato depois de
  confirmação — sem agrupar silenciosamente múltiplos arquivos por trás
  de uma mensagem genérica.

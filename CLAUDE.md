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
importável em `src/engine/`, scripts auxiliares (que rodam localmente,
fora do motor) em `src/scripts/`, e dentro deste último os geradores de
`cases/`/`results/` de cada estudo em `src/scripts/build/` — nunca em
pastas soltas na raiz (ver DECISOES.md, decisões nº13 e nº33).

`cases/<estudo>/` é a fonte de um estudo (notebook + `config.yaml`);
`results/<estudo>/<versão>/` é a saída gerada e versionada a partir dela
(gráficos, tabelas, `config_usado.json`, interface — nunca o notebook em
si). Ver DECISOES.md, decisão nº33, para o schema completo de
`results/`.

## As 8 decisões de design já fechadas (09/09/2026)

Ver `README.md` para a versão completa e o racional de cada uma. Resumo
operacional para quem for escrever código:

1. N por período = **aporte novo**, carteira acumula e cresce ao longo do
   tempo (nunca vende).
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
   aquela data.
7. **Sem custo de transação na v1** — simplificação explícita, documentada
   em cada `config.yaml`, não omissão.
8. Antes de rodar cada etapa (especialmente F em diante), registrar por
   escrito a hipótese esperada, para não reescrever a narrativa depois de
   ver o resultado (proteção contra garimpo de hipótese / p-hacking).

## Escada de estudos (A → G)

A ordem importa: cada etapa isola exatamente uma variável nova em relação à
anterior, sempre comparada contra o baseline aleatório (A). Ver tabela
completa no README. Não pular etapas — se F (valuation simples) não bater A
com significância, G (combinação de valuations / ML) provavelmente também
não vai, e isso por si só é um resultado válido a reportar.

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

## Estado atual (atualizado na sessão 6, continuação)

`src/engine/` implementado e testado ponta a ponta com os dados reais:

- `data_io.py` — leitura do painel, `registro_empresas_consolidado.csv`,
  `final_ticker_mapping.csv`, e (desde a sessão 3)
  `investable_tickers_per_period_validated.json` +
  `excluded_tickers.csv` (todos copiados para `data/snapshot_painel/`
  junto do parquet, com hash rastreado em `manifest.json`), e CDI/Selic/
  IPCA/Ibovespa de `data/external/`.
- `universe.py` — universo elegível por período: desde a sessão 3, exige
  negociabilidade real (via universo investível validado) **e** dado
  fundamentalista utilizável (não só "tem preço no painel", como era até
  a sessão 2) — ver DECISOES.md, decisão nº10. Também: setor macro (10
  setores, via `data/setor_mapping.csv`); classificação
  crescimento/dividendos.
- `selection.py` — seleção aleatória sobre índices inteiros (não
  DataFrames — ver motor vetorizado).
- `portfolio.py` — motor de simulação vetorizado (numpy): matrizes
  `[período x ativo]` pré-calculadas 1x por estudo; cada simulação é
  multiplicação de vetores. 500 simulações Monte Carlo do estudo A: ~3,5s
  com dados reais. **Desde a sessão 6**, `construir_dados_vetorizados`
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
- `monte_carlo.py`, `benchmarks.py`, `config.py` — completos. `config.py`
  aceita `n` de 1 a 40 (era 1 a 20 -- ver DECISOES.md, decisão nº32).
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
- `src/scripts/baixar_ibovespa.py` — movido de `scripts/` (raiz) na
  sessão 3; todo código do projeto vive dentro de `src/` (decisão nº13).
  Na sessão 4, passou a salvar direto em `data/external/` via
  `REPO_ROOT` calculado a partir do próprio arquivo, sem precisar mover
  nada manualmente (decisão nº14).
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
`cases/A_aleatorio_universo/01_backtest_A.ipynb` está bem mais completo
desde a sessão 3, ganhou mais uma camada na sessão 4 (narrativa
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
com a correção upstream sendo incremental (47 de 242 linhas). `cases/B_*`
e `cases/C_*` têm a estrutura montada (já com o universo investível real)
para completar incrementalmente com a mesma profundidade de A — herdando
todas as convenções acima (paleta `viz.py`, sem Selic, rótulos nas
linhas, glossário de métricas, saneamento de dividendo) quando chegar a
vez.

Interface visual das 64 janelas (blocos por ticker com opacidade/seleção +
gráfico sincronizado) está **implementada na sessão 6**, atualizando a
decisão de arquitetura da sessão 2 (DECISOES.md, decisão nº8; ver
decisões nº25-28 para o detalhe completo), e **ampliada ainda na sessão
6** (decisão nº32):

- `src/engine/interface_export.py` — não duplica lógica do motor, só
  chama `portfolio`/`monte_carlo`/`metrics`/`benchmarks` e serializa o
  resultado num JSON compacto (estados de disponibilidade por
  ticker/período, agora **40** cenários pré-computados de N com
  distribuição Monte Carlo completa + uma seleção ilustrativa,
  benchmarks -- era 20, ampliado na decisão nº32). Explora duas
  propriedades verificadas do motor (decisão nº26): seleção depende só
  de N, nunca de M; o sistema é exatamente linear em M — por isso N (40
  valores) fica pré-computado e M fica livre, calculado no navegador.
  Gerar os 40 cenários leva ~150s para o Estudo A (era ~35-70s para 20).
- `src/engine/interface_template.html` — HTML/CSS/JS único e
  compartilhado por qualquer estudo (reaproveita a paleta de `viz.py`);
  nenhum estudo tem seu próprio HTML, só troca o JSON injetado. Desde a
  ampliação da sessão 6: o painel de tickers não tem mais scroll interno
  (a página inteira rola, não uma janela dentro dela); o slider de N vai
  até 40; um terceiro gráfico (`#grafico-n`, cor `--cor-n-sweep`) mostra
  rentabilidade acumulada por tamanho de N no trimestre selecionado,
  fixo no tempo e progressivo em N -- ao contrário dos outros dois
  gráficos, que são progressivos no tempo (ver decisão nº32 para o
  detalhe completo, inclusive por que essa cor é nova e não reaproveita
  `viz.py`).
- `src/scripts/build/build_interface_A.py` — fiação específica do Estudo A
  (mesmo padrão de `build_notebook_A.py`); gera direto em
  `results/A_aleatorio_universo/v1/interface.html` (não mais em
  `cases/`, ver decisão nº33) e é publicada via Artifact a partir daí.
  B e C ganham `build_interface_B.py`/`build_interface_C.py` análogos
  quando chegar a vez.

**Consolidação de fim de sessão 6**: auditoria estrutural completa do
repositório (nomes/disposição de arquivos) e definição do schema de
`results/` — ver DECISOES.md, decisão nº33, para a lista completa de
achados e correções (`scripts/` → `src/scripts/build/`, `01_` no nome do
notebook de A, PDF de referência movido para `docs/referencias/`,
`studies/` → `cases/` no README, interface tirada de `cases/`, `cases/`
mantido como nome — ver o racional completo lá). `results/A_aleatorio_universo/v1/`
já existe e está populado: `config_usado.json`, `metrics_resumo.parquet`/
`.csv`, `equity_curve.parquet`/`.csv`, `auditoria_trimestral.csv`,
`graficos/*.png` (8 figuras) e `interface.html`, todos gerados por
`src/scripts/build/exportar_resultados_A.py` (novo) e
`build_interface_A.py`. De quebra, gerar esses arquivos pela primeira vez
com o snapshot de dados externos completo revelou um bug real (decisão
nº34): `data/external/ibovespa_diario.csv` nunca existia de fato — o
arquivo em disco sempre se chamou `pontos_ibovespa_diario_1993-2026.csv`
— então todo gráfico/tabela vinha rodando sem Ibovespa, silenciosamente.
Corrigido em `data_io.py`/`baixar_ibovespa.py`; os resultados de A já
saem com Ibovespa presente em tudo.

Próximo passo natural: levar B e C à mesma profundidade de análise de A
(narrativa + índice de quota + as duas formas de janela), e então gerar
`exportar_resultados_B.py`/`_C.py` e
`build_interface_B.py`/`build_interface_C.py` sobre a mesma estrutura já
pronta e testada em A.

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

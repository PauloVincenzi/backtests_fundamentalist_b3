# CLAUDE.md — regras para qualquer sessão de IA neste repositório

Este arquivo é uma constituição curta, não um histórico. Ele diz **como
proceder** neste projeto — o que fazer, o que não fazer, e onde procurar o
que não está aqui. Não registrar aqui bug encontrado, resultado de estudo,
decisão de metodologia ou narrativa de sessão — isso é `DECISOES.md` (regra
de documentação, abaixo). Ler este arquivo inteiro antes de escrever código.

## Governança dos 3 documentos (regra permanente do projeto)

Este projeto mantém 3 arquivos de documentação, cada um com um papel fixo
que **não muda ao longo do projeto** — só o conteúdo cresce:

- **`README.md`** — panorama geral: objetivo, metodologia (a escada de
  estudos, as decisões de design fixas), e a árvore de diretórios com uma
  frase por arquivo/pasta. É o que alguém lê no GitHub para entender o
  projeto em 5 minutos. Atualizado só quando a estrutura, o objetivo ou a
  metodologia mudam de verdade — nunca com narrativa de sessão, número de
  bug corrigido ou resultado de estudo. Fica **pequeno** — cresce devagar,
  só quando o panorama em si muda.
- **`CLAUDE.md`** (este arquivo) — regras de conduta da IA: convenções de
  código, de git, de documentação, o que verificar antes de mudar algo.
  Fica **pequeno o tempo todo** — se uma seção deste arquivo está virando
  narrativa ("na sessão X, descobri Y"), essa seção pertence a
  `DECISOES.md`, e deve ser movida para lá, não deixada aqui.
- **`DECISOES.md`** — o histórico completo e único: prompt do usuário,
  observação, decisão tomada, resultado, bug encontrado e como foi
  corrigido, o que era pendente e deixou de ser, o que era buscado e foi
  abandonado. **Nunca remove nada, só acrescenta** (log cronológico,
  append-only) — é o único lugar onde a evolução temporal do projeto vive.
  Cresce **linearmente** até o fim do projeto — esse crescimento é
  esperado e correto, ao contrário dos outros dois.

**Antes de editar `README.md` ou `CLAUDE.md`, perguntar: isso é uma regra
permanente (`CLAUDE.md`) ou um fato de panorama estável (`README.md`), ou é
a narrativa de algo que aconteceu agora (`DECISOES.md`)?** Bug corrigido,
número de resultado, decisão de metodologia tomada numa sessão específica
— sempre `DECISOES.md`, nunca os outros dois, mesmo que pareça só "uma
atualização rápida de status". Se alguma sessão passada não seguiu essa
regra (texto de sessão foi parar em `README.md`/`CLAUDE.md`), a correção é
mover esse texto para `DECISOES.md` antes de continuar — nunca deletar
sem checar primeiro se o conteúdo já está registrado lá.

Antes de tomar qualquer decisão de design nova (métrica, fórmula, cor
padrão, coluna, mudança de escopo), verificar primeiro se `DECISOES.md` já
não decidiu isso — não contradizer uma decisão registrada sem escrever uma
nova entrada lá explicando por quê.

## Reaproveitar, não reimplementar — ler `DECISOES.md` antes de qualquer execução

**Antes de escrever ou alterar código em resposta a um prompt do
usuário** — especialmente algo que pareça similar a um notebook, função ou
fluxo já existente no projeto (extração via Economatica, leitura de
Excel, geração de arquivo, etc.) — buscar em `DECISOES.md` por decisões,
bugs e correções já registrados na mesma área, e reaproveitar o
código/padrão já corrigido como ponto de partida, em vez de reescrever do
zero a partir da descrição ou da memória do que o código-modelo faz.

Copiar a **estrutura** de um notebook/módulo-modelo (config, gate,
geração, consolidação) não garante copiar as **correções de bug** já
aplicadas nele — cada bug fica documentado na decisão, mas o *código*
precisa ser efetivamente reaproveitado (idealmente lido/adaptado a partir
do arquivo real, não reescrito de memória a partir do que ele "deveria"
fazer), ou a lição reaplicada deliberadamente e conferida com um teste
antes de entregar. Isso já causou retrabalho real neste projeto: um
notebook novo reintroduziu um bug de desempenho (leitura célula-a-célula
em vez de sequencial) que já tinha sido corrigido e documentado num
notebook-modelo, e também deixou de reproduzir um passo de UX (mostrar a
lista de arquivos do passo manual logo após gerá-los) que os notebooks-
modelo já faziam de forma consistente — ver `DECISOES.md`, decisões
nº110-nº112.

Concretamente, isso significa: antes de gerar uma implementação nova (não
só notebooks de extração — qualquer código), gastar 1-2 buscas por
palavra-chave em `DECISOES.md` sobre o padrão/arquivo/mecanismo envolvido,
e usar o que já foi decidido/corrigido/descartado como ponto de partida —
principalmente antes de qualquer implementação potencialmente lenta (ex.:
leitura de arquivo grande, loop sobre milhares de linhas/tickers) ou
propensa a erro silencioso (ex.: parsing de formato numérico, detecção de
"já calculado vs. ainda não").

## Regra de ouro: um motor, muitos estudos

Não criar notebook/repositório isolado por variação de estratégia. Cada
regra de seleção (aleatório, por setor, por cesta, por valuation, por
rotação, por árvore de decisão) é uma função de "quais tickers, que peso,
em que período" — o resto (avançar no tempo, aplicar retorno, os 6 cenários,
comparar com benchmark e com o aleatório A, métricas, exportação) é
compartilhado e vive em `src/engine/` (`estudo.py` é o runner comum). Cada
`cases/<estudo>/` tem o `config.yaml` e o notebook, que **é a fonte** do estudo
(escrito e editado direto, nunca gerado por script) e só monta o config, roda
o runner e lê o resultado — nunca duplica lógica. Todo código Python do
projeto vive dentro de `src/` — o motor importável em `src/engine/`,
utilitários em `src/scripts/`, testes em `src/tests/` — nunca em pastas soltas
na raiz. Não criar gerador por estudo: `src/scripts/exportar_estudo.py
--estudo X [--freq M|Q] [--dividendo nenhum|acao|carteira]` regera
`results/<estudo>/`, `results/dados/` e o `interface.html` para qualquer estudo.

Regras fixas de todo estudo (não mudar sem entrada nova em `DECISOES.md`):

- **Unidade é a empresa**: a seleção, aleatória ou por ranking, escolhe entre
  as classes escolhidas do universo (1 ticker por empresa, a mais líquida —
  `Contexto.mascara(apenas_escolhidos=True)`), nunca entre todos os tickers.
- **Janela comum** `1997-01` a `2025-12`; exceção só por motivo técnico
  registrado (o D simula de 1999-01 pelo histórico do sinal).
- **6 cenários** (`config.CENARIOS`: frequência `Q`/`M` × dividendo
  `nenhum`/`acao`/`carteira`), sempre no mesmo estudo; cada execução grava em
  `results/<estudo>/<frequência>_<tratamento>/` (ex.: `Q_carteira`) com o
  `config_usado.json` (as duas dimensões e o sha da base final).
- **Comparação de primeira classe**: excesso sobre o aleatório A na mesma
  janela e no mesmo cenário (o runner acrescenta `A_ref` a todo estudo que não
  é o A), ao lado de CDI e Ibovespa; estudo com o motor rotativo leva também a
  rotação sorteada (`ROT_ref`, nº181), a régua do efeito mecânico de girar.

As metas metodológicas do motor (as 8 decisões de design que evitam viés
implícito) estão no `README.md` — não duplicar aqui; qualquer mudança
nelas é uma decisão nova, registrada em `DECISOES.md`.

## Dado e séries de preço

O motor lê a base Economatica (`data/base_final/` e as extrações de
`data/*_economatica/`). Antes de mexer em `data_io.py`, `universe.py`, nas
séries de preço ou nos proventos de `portfolio.py`, ler `DECISOES.md`
nº159–nº172: qual série serve a qual uso (bruta para nível e múltiplo;
`EX_DIVIDENDO`/`AJUSTADO` para retorno — nunca uma série que já embute o
provento junto do provento creditado), a conversão do provento para a base da
série e a guarda de ajuste inconsistente. Antes de mexer no fim de série
(`deslistagem.py` e a saída das posições em `portfolio.py`), ler a nº180; na
forma de ranking das métricas (`valuation.py`), a nº179. Os notebooks `_extrair_*`,
`_construir_universo_*` e `_consolidar_dados` são o pipeline de dado: não
apagar nem reescrever sem alinhar com o usuário.

## Testes

Testes em `src/tests/` (pytest, `pytest.ini` na raiz). Antes de commitar
mudança no motor: `python -m pytest -q -m "not dados"` (segundos). Mudança na
camada de dados, no runner ou na interface: a suíte inteira
(`python -m pytest -q`, minutos, precisa de `data/`). Todo bug corrigido
entra com um teste que falharia sem a correção.

## Convenções de código

- Funções utilitárias reaproveitáveis vivem em `src/`, nunca duplicadas
  dentro de um notebook de `cases/`.
- Todo resultado salvo em `results/<estudo>/<frequência>_<tratamento>/` vem
  acompanhado do `config_usado.json` exato que o gerou (seed, N, as duas
  dimensões do cenário, período, sha da base final).
- A interface é uma só (`interface.html` na raiz); mudar a interface é mudar
  `src/engine/interface/` e remontar com
  `python src/scripts/exportar_estudo.py --so-interface`. Nada de CDN nem
  recurso remoto: abre offline.
- `data/` não é versionado (`.gitignore` ignora tudo exceto
  `data/README.md`) — dados são grandes, binários e/ou reproduzíveis da
  origem. Nunca remover essa regra do `.gitignore` nem forçar
  (`git add -f`) arquivo de dado para dentro do repositório sem alinhar
  antes com o usuário.

### Markdown em notebooks (`cases/*/*.ipynb`)

Células de markdown explicam **o que está sendo feito e por quê**, em tom
afirmativo, como um relatório técnico do método atual — nunca como diário
de revisões ("eu tinha calculado X, mas percebi Y, então mudei para Z").
Esse tipo de narrativa de mudança é conteúdo de `DECISOES.md`, e só lá. O
notebook pode *referenciar* `DECISOES.md` quando o leitor precisar do
histórico completo ("ver DECISOES.md, decisão nºN"), mas descreve o estado
atual como se fosse a primeira e única versão.

Ao editar um notebook existente, se uma célula de markdown estiver no
estilo errado (comparando com versão anterior, "consertando" em voz alta),
reescrever no tom afirmativo em vez de só empilhar a explicação nova por
cima — e, se a mudança for relevante, registrá-la em `DECISOES.md`, não
deixá-la como está no notebook.

## Regras de Git

- **Um commit por arquivo alterado.** Ao revisar/commitar progresso:
  identificar cada arquivo modificado/novo individualmente e gerar **um
  commit separado por arquivo** — nunca agrupar mudanças não relacionadas
  num commit só. Exceção: arquivos que só fazem sentido juntos (ex.: um
  notebook e o `config.yaml` do mesmo estudo) podem ir juntos, mas isso é
  a exceção, não a regra.
- **Mensagem de commit: uma linha, em inglês, estilo Conventional
  Commits** — `tipo: descrição breve no imperativo`. Tipos usados aqui:
  `docs:` (README/CLAUDE/DECISOES ou markdown de notebook), `feat:` (nova
  funcionalidade/estudo/gráfico/métrica), `fix:` (correção de bug),
  `refactor:` (reorganização sem mudar comportamento), `chore:`
  (manutenção), `data:` (atualização de snapshot/manifesto de dado).
- Antes de commitar, sempre mostrar ao usuário a lista de arquivos e a
  mensagem proposta para cada um, e só commitar depois de confirmação —
  sem agrupar silenciosamente várias mudanças atrás de uma mensagem
  genérica.

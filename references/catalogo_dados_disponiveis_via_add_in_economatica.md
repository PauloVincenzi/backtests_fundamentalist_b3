# Catálogo dos dados disponíveis via Add-in da Economatica (Excel)

> **Referência do projeto `backtests_fundamentalist_b3`.** Condensa, num lugar
> só, **todas** as extrações feitas pelo Add-in da Economatica no Excel. Os
> termos de demonstrativos foram lidos na tela do Add-in em 26/09/2026
> (decisões nº122 e nº123, corrigidos na nº130) e os de indicadores em
> 28/09/2026 (decisão nº131), pelo Claude (Cowork) operando o Excel do
> usuário; os de Dados Cadastrais, Cotações, Quantidade de Ações e Proventos
> vêm do código dos notebooks de extração e das decisões que os validaram com
> dado real. **Copiar os termos deste arquivo, nunca redigitar** (há homônimos,
> `I` × `l`, espaços e símbolos que mudam o atributo).

## Como ler este arquivo

Uma seção por categoria de dado. Em cada uma:

- **(a) O que a Economatica fornece** — os atributos que o Add-in oferece
  naquela categoria;
- **(b) O que o projeto extrai, e por quê** — a seleção e o critério;
- **(c) A fórmula exata** — como o notebook a grava no `.xlsx` (separador
  vírgula, seção 1.2);
- **(d) Notebook e pasta de saída**.

| Seção | Categoria | Notebook (`src/scripts/`) | Pasta de saída (`data/`) |
|---|---|---|---|
| 1 | Sintaxe geral | — | — |
| 2 | Dados cadastrais | `_extrair_dados_cadastrais_economatica.ipynb` | `dados_cadastrais_economatica/` |
| 3 | Cotações | `_extrair_cotacoes_economatica.ipynb` | `cotacoes_economatica/` |
| 4 | Quantidade de ações | `_extrair_quantidade_acoes_economatica.ipynb` | `quantidade_acoes_economatica/` |
| 5 | Proventos | `_extrair_proventos_economatica.ipynb` | `proventos_economatica/` |
| 6 | Demonstrativos financeiros | `_extrair_demonstrativos_financeiros_economatica.ipynb` | `demonstrativos_financeiros_economatica/` |
| 7 | Indicadores financeiros | `_extrair_indicadores_financeiros_economatica.ipynb` | `indicadores_financeiros_economatica/` |
| 8 | Indicadores de mercado | `_extrair_indicadores_mercado_economatica.ipynb` | `indicadores_mercado_economatica/` |
| 9 | Séries macro, juros e índices | `_extrair_series_macro_economatica.ipynb` | `series_macro_economatica/` |

Todas as extrações leem o universo de
`data/universo_investivel/universo_final.parquet` (`TICKER_ECONOMATICA`,
decisões nº118/nº119) e seguem o mesmo fluxo de 3 passos: gerar `.xlsx` com
as fórmulas → calcular no Excel, um arquivo de cada vez (à mão ou com
`src/scripts/_calcular_excels_economatica.py`) → ler, consolidar e auditar.
Cada uma grava `historico.jsonl` (log append-only, nunca lido de volta para
decidir nada — decisões nº87/nº88).

**Tabelas lidas pelos notebooks**: as tabelas de atributos das seções 6.3,
7.3 e 8.2 ficam entre marcadores `<!-- catalogo:...:inicio -->` /
`<!-- catalogo:...:fim -->` e são conferidas, a cada execução, contra a lista
definida no notebook correspondente (qualquer divergência trava). Mudar
colunas ou o formato das linhas dessas tabelas exige ajustar o parser do
notebook.

## 1. Sintaxe geral do Add-in

### 1.1 As duas funções usadas

O guia oficial documenta 5 funções — `ECONOMATICA`, `ECODATASET`,
`ECOSECURITIES`, `ECOPORTFOLIO`, `ECOBENCHMARK` (decisões nº75 e nº100). O
projeto usa 2.

**`ECONOMATICA`** — 1 atributo de 1 ticker, valor único ou série (nº75):

```
=ECONOMATICA(ticker, atributo, periodo_do_atributo, data, data_inicio_intervalo, intervalo,
             moeda, multiplicador, mostrar_datas, mostrar_cabecalho, cabecalho_customizado, opcionais)
```

| # | Argumento | Uso no projeto |
|---|---|---|
| 1 | ticker | referência à célula do ticker no `.xlsx` (`B2`, `A2`...) |
| 2 | atributo | termo exato (este catálogo) |
| 3 | período do atributo | `"3m"`/`"12m"` em itens de resultado; vazio nos demais (1.5) |
| 4 | data | `"D-0"` (1.3) |
| 5 | início do intervalo | `"1986-01-01"` — preenchido = série |
| 6 | intervalo | periodicidade da série, `"m"` ou `"q"` (1.4) |
| 7 | moeda | omitida = moeda original (nunca `"Inflation adjusted"` — 6.5.5) |
| 8–11 | multiplicador, mostrar datas, cabeçalho | omitidos (vazios quando o 12º é usado) |
| 12 | opcionais | `AdjustByCorporateActions=...` em Cotações; texto do balanço individual (1.6) |

Atributo **estático** (1 valor por ticker, o atual) usa só os 2 primeiros
argumentos: `=ECONOMATICA(A2,"Price Series Currency")`. Pedir série de um
atributo estático dá o erro `15320: can't calculate a data range` (nº79); os
controles de texto dos demonstrativos pedidos como série devolvem `"-"` em
todo trimestre (nº124). Se um atributo é série ou estático só o teste diz —
nunca supor pelo parecido com outro (mandato da nº82).

**`ECODATASET`** — uma tabela inteira de uma vez (nº99/nº100):

```
=ECODATASET(ticker, tipo_de_dado, data_fim_intervalo, data_inicio_intervalo, moeda, multiplicador, opcionais)
```

Usada só com `tipo_de_dado = "CA"` (Corporate Actions), em Proventos
(seção 5). Para `"CA"` a documentação aceita só data final, data inicial e
moeda; o multiplicador não deve ser preenchido (nº100).

**Retorno em série (spill)**: com o 5º argumento preenchido, a fórmula se
espalha em 2 colunas (data, valor) a partir da própria célula. As 2
primeiras linhas são cabeçalho da Economatica — `"data"` + descrição (ex.
`Lucro Liquido  Em moeda orig  em milhares  de 12 meses  consolid:sim*`) e,
na linha seguinte, o ticker (nº85, nº123). A descrição documenta unidade,
período e consolidação; os notebooks a guardam (`DESCRICAO_ECONOMATICA`) e
nunca assumem linha fixa: a série começa na 1ª linha com data.

### 1.2 Separador: vírgula no arquivo, ponto e vírgula na tela

O `.xlsx` (OOXML) grava fórmula sempre com **vírgula**; o `;` que o Excel em
português mostra e aceita na digitação é conversão de exibição. `openpyxl`
grava o texto como recebe — por isso todos os notebooks geram com vírgula.
Fórmula gravada com `;` (ou editada à mão trocando `,` por `;`) faz o Excel
abrir o arquivo com "Registros Removidos: Fórmula de parte de
/xl/worksheets/sheetN.xml" e apagar a fórmula (nº78, nº113). Neste catálogo,
fórmula digitada no Excel (teste manual) aparece com `;`; fórmula do código,
com `,`. Ao salvar, o Excel reescreve a fórmula como `=_xll.ECONOMATICA(...)`
— normal (nº115).

### 1.3 `"D-0"` (4º argumento)

`"D-0"` = último pregão fechado; com o 5º argumento preenchido, é o fim da
série (1986-01-01 até hoje). Independe da periodicidade: com `"m"` as datas
saem no fim de cada mês (nº94). Também documentados: `"D-1"`, `"D-1M"`,
`"latest"`, `"yyyy-mm-dd"` (nº75).

**Exceção**: indicadores financeiros **não aceitam `"D-0"` em fórmula
pontual** — `=ECONOMATICA("PETR4";"EPS";;"D-0")` → `15411: Invalid "Date":
D-0`; em série funciona (seção 7.2). Indicadores de mercado aceitam `"D-0"`
pontual.

### 1.4 Periodicidade (6º argumento)

`"d"` (dia), `"w"` (sexta-feira), `"m"` (fim de mês), `"q"` (fim de
trimestre), `"y"` (fim de ano) — nº75.

| Categoria | Periodicidade | Por quê |
|---|---|---|
| Cotações | `"m"` | `"d"` repetia o erro 35067 e o foco do projeto é mensal/trimestral (nº94) |
| Quantidade de ações | `"q"` | cadência real do dado (nº99/nº110) |
| Demonstrativos financeiros | `"q"` | idem |
| Indicadores financeiros | `"q"` | calculados sobre os demonstrativos |
| Indicadores de mercado | `"m"` (configurável: `"d"` funciona) | mesma cadência de Cotações (nº94) |

### 1.5 Período do atributo (3º argumento)

- **Resultado/fluxo** (DRE, DFC, DOAR, indicador de resultado): `"3m"` = só o
  trimestre; `"12m"` = soma de 12 meses (TTM) calculada pela Economatica. Nos
  demonstrativos, `12m` = soma dos 4 últimos `3m` em ≥ 93% dos casos de 1995
  em diante; antes do Real o `12m` vem corrigido por índice (nº124, nº130).
- **Sem período**, um indicador financeiro de resultado vem **"no
  exercício"** (acumulado do ano, cabeçalho `RenPat(fim) no exercício
  consolid:sim*`), que **não é TTM**. Por isso nenhum indicador de resultado é
  extraído sem período (seção 7).
- **Balanço/estoque** não leva período. Nos demonstrativos, o 3º argumento
  fica vazio; num indicador financeiro que só usa balanço, pedir período dá
  `20305: "Attribute period" is ...` (não se aplica).
- **Indicadores de mercado** sem período já vêm em 12 meses (`P/L Em moeda
  orig de 12 meses consolid:sim*`).
- O guia documenta ainda `"in fiscal year"`, janelas relativas (`"21d"`,
  `"52w"`), `"YTD"` etc. (nº75) — não usados.

### 1.6 Opcionais (12º argumento)

Sintaxe `Chave=Valor`; exige preencher com vazio os argumentos 7–11 antes
dele: `...,"q",,,,,,"Chave=Valor")` (nº100). O guia chama a sintaxe de
complexa e só dá exemplos (nº125).

**`AdjustByCorporateActions`** (Cotações — nº75, nº99, nº100):

| Valor | Significado | Sufixo da coluna |
|---|---|---|
| `Yes` (padrão quando omitido) | ajustado por todos os eventos: desdobramento, grupamento, bonificação e dividendo em dinheiro | `_AJUSTADO` |
| `No` | valor original, sem ajuste | `_BRUTO` |
| `YesExceptForCashDividends` | ajustado pelos eventos estruturais, não pelo dividendo em dinheiro | `_EX_DIVIDENDO` |

Exceção confirmada com dado real (nº102): `#Trades` e `Volume$` só aceitam
`Yes` — `No` e `YesExceptForCashDividends` dão "Adjust By Corporate Actions
not supported". A quantidade de ações é **sempre** ajustada, sem opção
(nº99); os dados por ação dos indicadores também saem ajustados (seção 7.2).

**Consolidado × individual** (demonstrativos e indicadores — nº125, nº249–nº252): toda
série contábil vem com `consolid:sim*` no cabeçalho — o padrão é o
consolidado. O `*` **não** devolve o individual período a período: ele só
serve o individual à empresa que nunca consolida; o trimestre em que a
empresa só publicou o individual vem **vazio** quando ela tem consolidado em
outro trimestre (nº249). O balanço **individual** ("Consolidado = não" na
plataforma, cabeçalho `consolid:não`) se pede com a **constante de matriz**
`{"jtb.opcconscontr=3"}` no 12º argumento — entre chaves, sem aspas por fora
(resposta do suporte, nº252):

```
=ECONOMATICA(B2,"Net Income","12m","D-0","1986-01-01","q",,,,,,{"jtb.opcconscontr=3"})
```

Textos como `consolidate=N`, `consolid=nao` ou `Consolidado=Não` são
**ignorados sem erro** (nº251; o `consolidate` documentado é da `ECODATASET`,
carteira de fundos). A plataforma tem 4 opções de Consolidado (`sim*`,
`não*`, `sim`, `não`); só o código do `não` foi conferido. O opcional fica
em `OPCIONAL_INDIVIDUAL`, definido **num lugar só** —
`src/scripts/_opcionais_economatica.py`, com `argumento_opcional` (matriz
como está; texto entre aspas) — e lido pelos 3 notebooks que geram variante.

**Como descobrir a fórmula exata de qualquer termo** (atributo, período,
opcional — o método do suporte, nº252): na plataforma da Economatica, abrir
uma tela de Screening, **criar a coluna** com a configuração desejada
("Definição dos parâmetros" → "Definição avançada": data, período,
consolidado, moeda, análise...), clicar com o botão direito no cabeçalho da
coluna → **"Exportar para Excel Add-In"** e colar no Excel: a fórmula traz o
nome do atributo, o período e o opcional exatamente como a função aceita
(ex. `=ECONOMATICA(EcoRange(...);"Revenues";"IN FISCAL YEAR";"LATEST";;;
"ORIGINAL CURRENCY";"THOUSANDS";"false";"true";;{"jtb.opcconscontr=3"})`).
O "Select attribute" do Add-in só dá o nome do atributo, sem os parâmetros.
Nunca adivinhar o texto de um opcional: a função ignora o que não conhece e
devolve o padrão, sem erro.

### 1.7 Erros e valores ausentes

| O que a célula mostra | Significado | Tratamento nos notebooks |
|---|---|---|
| `#VALUE!`, `#N/A`... (o `openpyxl` lê o código em inglês mesmo com Excel em português — Sessão 11, continuação 10) | a fórmula não resolveu | `NaN`, nunca zero (nº114) |
| `"-"` | a Economatica conhece o ticker, mas não tem o dado (nº120) | `NaN` |
| célula vazia dentro da série | atributo inexistente no formato da empresa naquele trimestre (nº124) | `NaN` |
| `#GETTING_DATA` / "Obtendo dados" | ainda calculando | arquivo recusado na consolidação |
| `15320: can't calculate a data range` | série pedida de atributo estático | fórmula estática (nº79) |
| `15324: Parameters not supported` | termo errado (ex. `ItLoan` × `ltLoan`) | corrigir o termo (nº130) |
| `15411: Invalid "Date": D-0` | indicador financeiro pontual com `"D-0"` | usar série (seção 7) |
| `20305: "Attribute period" is ...` | período pedido em indicador de balanço | sem período (seção 7) |
| `35067` "Bad Gateway" | rajada de requisições ao servidor | ≤ 600 fórmulas por arquivo, 1 arquivo aberto por vez (nº90, nº95, nº118) |
| "Adjust By Corporate Actions not supported" | variante de ajuste não aceita pelo atributo | só `Yes` para `#Trades`/`Volume$` (nº102) |

Zero devolvido pela Economatica é valor e continua zero; ausência vira `NaN`.

### 1.8 Volume por arquivo

1 atributo (× período × variante) por arquivo (nº90), no máximo 600 fórmulas:
os tickers são divididos em `ceil(n_tickers / 600)` partições
(`MAX_TICKERS_POR_PARTICAO = 600` — nº95/nº118). Os arquivos estáticos de
Cotações, Quantidade de Ações e Dados Cadastrais (~1.100 fórmulas cada) não
são particionados e calcularam sem "Bad Gateway" (nº115; pendência 2 da
nº118).

## 2. Dados cadastrais

**(a) O que a Economatica fornece.** 17 atributos, todos **estáticos** (1
valor por ticker, o do cadastro de hoje — nº115). O arquivo de teste de
validação (`atributos/_TESTE_VALIDACAO.xlsx`, 5 tickers × 17 atributos)
calculado no Excel devolveu valor nos 17 (`Ratio Cedear Stock` = `"-"` nos 5
tickers, esperado: só existe para CEDEAR).

| Termo exato da fórmula | Coluna de saída | Tipo | Relevância | Extraído | Motivo |
|---|---|---|---|---|---|
| `Name` | `NOME` | texto | útil | sim | leitura humana / auditoria |
| `Employer ID number` | `CNPJ` | cnpj | essencial | sim | identificador estável da companhia; chave com o painel CVM e agrupa ON/PN/UNIT |
| `Country of Origin` | `PAIS_ORIGEM` | texto | dispensável | não | universo só doméstico |
| `Company ID` | `ID_EMPRESA` | id | essencial | sim | identificador interno da Economatica; existe mesmo sem CNPJ |
| `Sector NAICS` | `SETOR_NAICS` | texto | útil | sim | classificação internacional, custo marginal |
| `Sector Economatica` | `SETOR_ECONOMATICA` | texto | essencial | sim | substitui a origem CVM do setor (Estudo B, `setor_mapping.csv`) |
| `Class` | `CLASSE` | texto | útil | sim | ON/PN/UNIT oficial |
| `Type of Asset` | `TIPO_ATIVO` | texto | essencial | sim | informativo — **nunca exclui ticker** (nº117/nº118) |
| `ISIN` | `ISIN` | texto | útil | sim | identidade ticker × cadastro (Sessão 10; nº118) |
| `Ticker` | `CODIGO_ECONOMATICA` | texto | dispensável | não | redundante com o ticker consultado |
| `Exchange / Src` | `BOLSA_FONTE` | texto | dispensável | não | todo o universo é B3 |
| `Active / Cancelled` | `SITUACAO` | texto | essencial | sim | sobrevivência **de hoje** (ressalva abaixo) |
| `Ratio Cedear Stock` | `RATIO_CEDEAR` | número | dispensável | não | só CEDEAR argentino |
| `Registration data` | `DATA_CADASTRO` | data | dispensável | não | metadado do cadastro da Economatica |
| `Price start data` | `DATA_INICIO_PRECOS` | data | dispensável | não | redundante com o 1º preço de Cotações (mesmo motivo da nº76) |
| `Historical series update data` | `DATA_ATUALIZACAO_SERIE` | data | dispensável | não | metadado de manutenção da base |
| `Registration update data` | `DATA_ATUALIZACAO_CADASTRO` | data | dispensável | não | metadado de manutenção da base |

**(b) O que o projeto extrai.** 9 dos 17 (5 essenciais + 4 úteis); os 8
dispensados ficam no dicionário `ATRIBUTOS_CADASTRAIS` com `extrair=False` —
trocar o flag basta para incluir. **Não é point-in-time**: setor, nome,
classe e situação são os de hoje, aplicados a todo o histórico; `SITUACAO`
nunca decide elegibilidade de um período passado (isso é presença de preço,
nº50). CNPJ é gravado com 14 dígitos como texto (o Excel pode devolvê-lo
como número e apagar o zero à esquerda); `"-"` (CNPJ de 75 tickers
cancelados, ISIN de ~350) vira nulo (nº119/nº120).

**(c) Fórmula** (1 linha por ticker: coluna A = ticker, coluna B = fórmula):

```
=ECONOMATICA(A2,"Sector Economatica")
```

**(d) Notebook e saída.** `_extrair_dados_cadastrais_economatica.ipynb` →
`data/dados_cadastrais_economatica/atributos/<COLUNA>.xlsx` (1 arquivo por
atributo, sem partição) e `_TESTE_VALIDACAO.xlsx`; base
`dados_cadastrais.parquet`/`.csv` (1 linha por ticker).

## 3. Cotações

**(a) O que a Economatica fornece.** A cotação de cada pregão, obtida da
bolsa (nº99): 8 atributos de série e 4 estáticos.

| Termo exato da fórmula | Coluna de saída | Tipo | Variantes de ajuste extraídas |
|---|---|---|---|
| `Close` | `PRECO_FECHAMENTO` | série | `AJUSTADO`, `BRUTO`, `EX_DIVIDENDO` |
| `Open` | `PRECO_ABERTURA` | série | as 3 |
| `Low` | `PRECO_MINIMO` | série | as 3 |
| `High` | `PRECO_MAXIMO` | série | as 3 |
| `Average` | `PRECO_MEDIO` | série | as 3 — sem dado nenhum em 40% dos tickers (nº96) |
| `#Trades` | `QTD_NEGOCIOS` | série | só `AJUSTADO` (nº102) |
| `#Shares` | `QTD_TITULOS` | série | as 3 |
| `Volume$` | `VOLUME_FINANCEIRO` | série | só `AJUSTADO` (nº102) |
| `Price Series Currency` | `MOEDA_COTACAO` | estático (nº79) | — |
| Data do Início da Série (termo não capturado) | — | estático | não extraído (nº76) |
| Data da Última Cotação (termo não capturado) | — | estático | não extraído (nº76) |
| Data do Últ Pregão (termo não capturado) | — | estático | não extraído (nº76) |

**(b) O que o projeto extrai, e por quê.** Os 8 atributos de série e a moeda.
As 3 datas estáticas foram descartadas por redundância: o início e o fim da
série de `PRECO_FECHAMENTO` já dizem o mesmo, e o motor detecta deslistagem
pela ausência de preço (nº50, nº76). As 3 variantes de
`AdjustByCorporateActions` (seção 1.6) permitem escolher o preço do motor sem
contar dividendo duas vezes e auditar Proventos contra Cotações (nº99, nº100;
recomendação de preço para o motor: `EX_DIVIDENDO`, nº109). Para preço médio
do período, usar `VOLUME_FINANCEIRO / QTD_TITULOS` (VWAP), não `Average`
(nº96). 6 atributos × 3 variantes + 2 × 1 = 20 séries → com 2 partições,
**41 arquivos** (20 × 2 + 1 estático).

**(c) Fórmulas:**

```
série:    =ECONOMATICA(B2,"Close",,"D-0","1986-01-01","m",,,,,,"AdjustByCorporateActions=No")
estático: =ECONOMATICA(A2,"Price Series Currency")
```

**(d) Notebook e saída.** `_extrair_cotacoes_economatica.ipynb` →
`data/cotacoes_economatica/atributos/<COLUNA>_<VARIANTE>_particao<n>.xlsx` e
`MOEDA_COTACAO.xlsx`; base `cotacoes_mensais.parquet`/`.csv` (1 linha por
ticker × fim de mês, colunas `<COLUNA>_<VARIANTE>` + `MOEDA_COTACAO`).

## 4. Quantidade de ações

**(a) O que a Economatica fornece.** 4 atributos no tópico Quantidade de
Ações (nº110, confirmados com dado real na nº115). Pela documentação, a
quantidade de ações é um dos 5 demonstrativos (mesma cadência trimestral) e é
**sempre ajustada** por bonificação, desdobramento, grupamento e emissão, sem
opção de valor bruto (nº99). A árvore dos demonstrativos também tem
`Num Shares` ("Qtd acoes"), não extraído lá (seção 6.5.9). **Medido** (decisão
nº142): o ajuste **não é retroativo** — em 1.045 de 1.354 desdobramentos,
grupamentos e bonificações grandes (1996+) a quantidade salta pelo fator no
trimestre do evento. É a quantidade vigente em cada data, que combina com o
preço **bruto** (valor de mercado = preço bruto × `QTD_ACOES`, razão mediana
1,000 contra o `MarketCapitaliz` da Economatica). Quantidade negativa (2 casos,
sinal trocado na fonte) vira `NaN` (decisão nº137).

| Termo exato da fórmula | Coluna de saída | Tipo | Observação |
|---|---|---|---|
| `Num of Shares` | `QTD_ACOES` | série trimestral | denominador do valor de mercado (nº99); repete o último valor depois do fim da empresa (nº123) |
| `Avg #sh` | `QTD_ACOES_MEDIA` | série trimestral | média ponderada do período |
| `Date of last event` | `DATA_ULTIMO_EVENTO` | estático | **não** é a data do último provento (86% de divergência com Proventos, nº115); significado a confirmar antes de qualquer uso |
| `Date of last #shares` | `DATA_ULTIMA_QTD_ACOES` | estático | data da última quantidade informada (snapshot de hoje) |

**(b) O que o projeto extrai.** Os 4 (custo desprezível — nº110). `QTD_ACOES`
é o insumo principal; os 2 estáticos ficam como informação, sem uso no motor.

**(c) Fórmulas:**

```
série:    =ECONOMATICA(B2,"Num of Shares",,"D-0","1986-01-01","q")
estático: =ECONOMATICA(A2,"Date of last event")
```

**(d) Notebook e saída.** `_extrair_quantidade_acoes_economatica.ipynb` →
`data/quantidade_acoes_economatica/atributos/QTD_ACOES_particao<n>.xlsx`,
`QTD_ACOES_MEDIA_particao<n>.xlsx`, `DATA_ULTIMO_EVENTO.xlsx`,
`DATA_ULTIMA_QTD_ACOES.xlsx`; base `quantidade_acoes.parquet`/`.csv`.

## 5. Proventos

**(a) O que a Economatica fornece.** Os eventos corporativos (dividendo, JCP,
bonificação, desdobramento, grupamento, subscrição, redução de capital...)
vêm de `ECODATASET` com `tipo_de_dado = "CA"`, uma tabela por ticker com 3
colunas: **Data (EX-1)** (a data-com: último dia com direito, véspera da
data-ex — nº100), **Descrição** (tipo de evento e, no próprio texto, o valor
em R$ por ação, com sufixos `/M`, `/B`, `/T`, `/Q` = 10⁶, 10⁹, 10¹², 10¹⁵ —
nº107) e **Fator** (fator de ajuste; `"-"` quando não definido — nº105).
Nenhuma função do Add-in traz o valor em R$ num atributo próprio (nº100).

**Os 4 atributos que falharam** (nº97 → nº99): `Date of last corporate
action`, `Date Ex-1 (Record Date)`, `Date Ex` e `Payment Date`, pedidos por
`ECONOMATICA()` nua, com `"from start"` e com os parâmetros de série de
Cotações, não devolveram valor no Excel real — são rótulos da janela
interativa de Proventos, não atributos da fórmula.

**(b) O que o projeto extrai.** A tabela inteira de `ECODATASET("CA")`, desde
1986. A Parte 2 do notebook (nº108/nº116) estrutura a descrição em tipo de
evento, R$ por ação e razão de bonificação/desdobramento, com 2 auditorias
(estrutural e contra as 3 variantes de Cotações).

**(c) Fórmula** (1 por ticker; a tabela se espalha em 3 colunas e em quantas
linhas houver eventos — 0 é possível):

```
=ECODATASET(B2,"CA",,"1986-01-01")
```

**(d) Notebook e saída.** `_extrair_proventos_economatica.ipynb` →
`data/proventos_economatica/atributos/eventos_corporativos_particao<n>.xlsx`;
bases `proventos.parquet`/`.csv` (`TICKER`, `DATA_EX_1`, `DESCRICAO_EVENTO`,
`FATOR_AJUSTE`) e `proventos_estruturados.parquet`/`.csv` (usa
`cotacoes_mensais.parquet`).

## 6. Demonstrativos financeiros

**(a) O que a Economatica fornece.** Os três formatos de balanço brasileiros
(`Ind&ComBr`, `Banco Bra`, `Insur Bra`), cada um com 2 planos de contas na
mesma árvore — o atual (IFRS/CPC) e o antigo (pré-IFRS) —, mais os controles
(datas, moeda, formato, consolidação). Catálogo completo, com os nomes da
árvore em português e inglês, na 6.6.

**(b) O que o projeto extrai, e por quê.** 115 atributos (pecar por excesso,
6.3): 63 de fluxo em `"3m"` e `"12m"` + 52 de balanço/controle = **178 séries
por ticker**; os 6 controles de texto pela fórmula estática (nº124). Testado
com 6 tickers (nº124) e extraído para o universo completo (nº130: 1.083
tickers, 2 termos corrigidos — `ltLoan` e `Net Pu Per Ast`). Costura entre
planos (6.5.2) e regra de bancos/seguradoras (6.4) são do motor, não da
extração.

**(c) Fórmulas:**

```
fluxo:             =ECONOMATICA(B2,"Net Income","12m","D-0","1986-01-01","q")
                   =ECONOMATICA(B2,"Net Income","3m","D-0","1986-01-01","q")
balanço/controle:  =ECONOMATICA(B2,"Total Assets",,"D-0","1986-01-01","q")
controle estático: =ECONOMATICA(A2,"Format")
individual:        as de série + ,,,,,,"<OPCIONAL_INDIVIDUAL>" no 12º argumento (1.6)
```

**(d) Notebook e saída.** `_extrair_demonstrativos_financeiros_economatica.ipynb`
→ `data/demonstrativos_financeiros_economatica/atributos/<subpasta>/<nº>_<termo sanitizado>/<termo sanitizado>[__<período>]__<variante>_particao<n>.xlsx`
(8 subpastas, 115 pastas de atributo, 356 arquivos só com o consolidado);
bases `demonstrativos_longo.parquet`, `demonstrativos_largo.parquet`/`.csv`,
`demonstrativos_controle_estatico.parquet`/`.csv`, relatórios de cobertura,
nulos, leitura e origem, `manifest.json`, `historico.jsonl`.

As subseções 6.1–6.6 são o catálogo de demonstrativos de 26/09/2026 (antes
o arquivo `references/catalogo_demonstrativos_economatica.md`), com a
numeração trazida para dentro da seção 6 — a antiga seção *N* é a 6.*N*;
decisões até a nº130 citam a numeração antiga — e as notas de status
atualizadas pelo teste (nº124) e pela extração completa (nº130).

### 6.1 O que esta seção cobre

Esta seção consolida **todos os campos de demonstrativos financeiros que o
Add-in da Economatica consegue exportar para empresas brasileiras** — os três
formatos de balanço brasileiros (`Ind&ComBr` = indústria/comércio/serviços,
`Banco Bra` = bancos, `Insur Bra` = seguradoras) e o que existe em "Todos os
formatos de balanços" — com o nome de cada campo **em português e em inglês**,
exatamente como aparecem na árvore do Add-in.

Para os **115 campos que o projeto vai extrair** (seção 6.3), a seção traz
também o **termo exato da fórmula** — o texto que vai no 2º argumento de
`=ECONOMATICA(...)`. Esse termo **não é** o nome da árvore: foi capturado um a
um, inserindo cada atributo numa célula pelo botão "Select attribute" e
conferindo, no painel "o item selecionado pertence aos formatos abaixo", que
era a versão brasileira (há homônimos de outros países). Exemplo real: o
"Lucro líquido" da DRE vira `Net Income`, o da DFC vira `Net Inc` e o da DOAR
vira `Nei Inc` — três atributos diferentes com o mesmo rótulo na árvore.

Com isso, esta seção é a **fonte única** para o notebook
`src/scripts/_extrair_demonstrativos_financeiros_economatica.ipynb`: a lista da
seção 6.3 é o que ele extrai, a seção 6.4 diz como tratar bancos e seguradoras, e
a seção 6.5 lista o que precisa ser verificado antes de confiar no dado.

O que está e o que não está pronto:

- **Pronto**: termo de fórmula dos 115 campos selecionados (seção 6.3),
  conferido letra a letra (ambiguidade `I` × `l` resolvida no Excel com
  `SUBSTITUIR`).
- **Não pronto**: os demais campos do catálogo completo (seção 6.6) têm só o
  nome da árvore. Para usar algum deles, capturar o termo antes (mesmo
  procedimento).
- **Testado e extraído**: o teste com 6 tickers (nº124) respondeu aos itens da
  6.5.1, e a extração completa (nº130) validou os 115 termos — dois deles
  corrigidos na ocasião (`ltLoan`, `Net Pu Per Ast`).

### 6.2 Como o termo entra na fórmula

Sintaxe da função (decisão nº75), no padrão já usado pelos outros notebooks de
extração (o separador `;` × `,` é tratado por eles — decisão da Sessão 11,
continuação 2):

```
Fluxo (DRE, DFC, DOAR):  =ECONOMATICA(ticker; "<termo>"; "12m"; "D-0"; "1986-01-01"; "q")
                         =ECONOMATICA(ticker; "<termo>"; "3m";  "D-0"; "1986-01-01"; "q")
Estoque (balanço):       =ECONOMATICA(ticker; "<termo>"; ;      "D-0"; "1986-01-01"; "q")
Controle (Misc):         =ECONOMATICA(ticker; "<termo>"; ;      "D-0"; "1986-01-01"; "q")
```

- **3º argumento (período)**: `"3m"` = só o trimestre; `"12m"` = soma dos
  últimos 12 meses (TTM) calculada pela Economatica. Todo campo de fluxo é
  extraído **nos dois** (pecar por excesso): o motor usa o `12m` como TTM e o
  `3m` para auditar/reconstruir. Campos de balanço e de controle não levam
  período.
- **Moeda (7º argumento)**: omitida = moeda original do balanço. Não usar
  `"Inflation adjusted"` (o motor trabalha em valores nominais; ver 6.5.5).
- **Série trimestral** (`"q"`) desde 1986-01-01, igual a Quantidade de Ações.
- **Sufixo do formato de data e da coluna de datas**: seguir exatamente o que
  `_extrair_quantidade_acoes_economatica.ipynb` já faz (mesmo tipo de série
  trimestral contábil).

Confirmado no teste (nº124) e na extração completa (nº130): a fórmula funciona
para os atributos numéricos e de data; os 6 controles de texto
(`Fin Statement Currency`, `IndBal3And12M`, `Format`, `AccMet`, `Consol`,
`Reestat`) só existem pela fórmula estática (1 valor por ticker, o atual). No
arquivo, a fórmula vai com vírgula (seção 1.2).

### 6.3 Campos extraídos (seleção do projeto)

**Critério: pecar por excesso.** Entra tudo que (a) alimenta uma métrica já
implementada (P/L, EV/EBITDA, P/VPA, DY, EV/Receita, FCF Yield, PEG, Lucro
Residual — decisão nº43), (b) alimenta as próximas etapas (G/H+: Piotroski
F-Score, Greenblatt/ROIC, qualidade de lucro, alavancagem), (c) é a metade
antiga ou nova de uma **costura** entre planos de contas (seção 6.5.2), ou (d)
permite **auditar** o dado (datas, moeda, formato, reapresentação). Fica de
fora só o que é detalhe fino sem uso concebível (subcontas de provisões,
contas intragrupo, DVA inteira) — está no catálogo (seção 6.6) se um dia for
necessário.

Resumo: **115 atributos** em 8 subpastas — 63 de fluxo (× 2 períodos = 126
séries) + 52 de estoque/controle = **178 séries por ticker**.

Colunas da tabela:

- **Termo exato da fórmula**: vai entre aspas no 2º argumento.
- **Plano**: `IFRS` (plano atual, ~2010+; DFC ~2008+), `antigo` (pré-IFRS) ou
  `ambos` (o mesmo termo aparece nas duas árvores — série provavelmente
  contínua, a confirmar em 5.1).
- **Formatos com dado**: `Ind` = Ind&ComBr, `Banco` = Banco Bra, `Seg` =
  Insur Bra. Para empresa de um formato que não tem o campo, a Economatica
  devolve erro/`"-"`/vazio → **`NaN`**, nunca zero (seção 6.4).
- **Subpasta**: pasta em `data/demonstrativos_financeiros_economatica/atributos/`.

<!-- catalogo:demonstrativos:inicio -->
#### `00_controle/` — Controle e point-in-time (11 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 1 | `Fin Statm Date` | Financial Statement Date | Data do Balanco | ambos | Ind, Banco, Seg | — | Chave: data de referência de cada demonstração (fim do trimestre). |
| 2 | `FiAODa` | Filed as of date (this publication) | Data de divulgacao (desta apresentacao) | ambos | Ind, Banco, Seg | — | **Point-in-time**: data em que o dado ficou público. Substitui o `DT_RECEB` da CVM (decisão nº51). Sem ela, não há backtest sem viés de antecipação. |
| 3 | `DtAmmend` | Date of last ammendment made by Economatica | Ultimo processamento feito pela Economatica | ambos | Ind, Banco, Seg | — | Auditoria de reapresentação: indica se o valor servido pode ser uma versão revisada posterior. |
| 4 | `CurDat` | Currency Date | Data da Moeda | ambos | Ind, Banco, Seg | — | Auditoria monetária (1986–1994: Cz$, NCz$, Cr$, CR$, R$). |
| 5 | `Fin Statement Currency` | Fin Statement Currency | Moeda dos Balanços | ambos | Ind, Banco, Seg | — | Idem: garante que balanço e preço estão na mesma unidade. |
| 6 | `IndBal3And12M` | Index used to generate values of 3 and 12 months | Indice usado para gerar valores de 3 e 12 meses | ambos | Ind, Banco, Seg | — | Auditoria de como a Economatica deriva os valores de 3 e 12 meses (TTM). |
| 7 | `Format` | Fin statement format | Formato do balanco | ambos | Ind, Banco, Seg | — | Classifica cada empresa em industrial/banco/seguradora — define quais métricas se aplicam (seção 6.4). |
| 8 | `AccMet` | Accounting Method | Metodo Contabil | ambos | Ind, Banco, Seg | — | Identifica o plano de contas (IFRS × antigo) de cada período — base da costura da seção 6.5. |
| 9 | `Consol` | Consolidated | Consolidado | ambos | Ind, Banco, Seg | — | Diz se o valor veio consolidado ou individual. |
| 10 | `Reestat` | Reestat (inhibit subtrac) | Reclassif (inibe subtrac) | ambos | Ind, Banco, Seg | — | Auditoria de reclassificação (sinaliza valores reclassificados pela Economatica). |
| 11 | `PerTyp` | Period type (months) | Meses | ambos | Ind, Banco, Seg | — | Quantos meses cada demonstração cobre (3/6/9/12) — essencial antes de ~1995, quando nem todo trimestre tinha ITR. |

#### `01_dre/` — Demonstração de resultado (DRE) (34 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 12 | `Net Income` | Net income (Inc Stmt) | Lucro liquido | ambos | Ind, Banco, Seg | 3m e 12m | P/L, PEG, Lucro Residual (lucro dos controladores). Mesmo atributo de "Lucro liquido" em Principais itens. |
| 13 | `Consol Net Inc` | Consolidated net income (Inc Stmt) | Lucro Consolidado | IFRS | Ind, Banco, Seg | 3m e 12m | P/L v3 e PEG v2 (lucro total). No plano antigo: `Net Income` + `MinorInter`. |
| 14 | `MinorInter` | Profit loss attributable to noncontrolling interests (Inc Stmt) | Partic acion minoritar | ambos | Ind, Banco, Seg | 3m e 12m | Reconstrói o lucro consolidado no plano antigo; separa controlador × minoritário. |
| 15 | `Revenues` | Net operating revenues (Inc Stmt) | Receita liquida operac | ambos | Ind | 3m e 12m | EV/Receita; margens (F-Score). Bancos e seguradoras não têm (ver `Inc Financ Oper`, `OperRevenues`). |
| 16 | `GrOpRe` | Gross Operating Revenue (Inc Stmt) | Receita Bruta | antigo | Ind | 3m e 12m | Excesso: receita bruta do plano antigo (auditoria de receita líquida). |
| 17 | `SalesTaxes` | Sales Taxes (Inc Stmt) | Impostos sobre Vendas | antigo | Ind | 3m e 12m | Excesso: fecha receita bruta − impostos = receita líquida no plano antigo. |
| 18 | `Cost Goods Sold` | Cost of goods sold (Inc Stmt) | Custo Produtos Vendidos | ambos | Ind | 3m e 12m | Margem bruta (F-Score); ROIC. |
| 19 | `Gross Profit` | Gross profit (Inc Stmt) | Lucro Bruto | ambos | Ind, Seg | 3m e 12m | Margem bruta (F-Score, Novy-Marx gross profitability). |
| 20 | `OpEx(in)` | Oper exp (income) (Inc Stmt) | Desp (receit) operac | IFRS | Ind | 3m e 12m | Excesso: total de despesas operacionais. |
| 21 | `Sales Exp` | Sales Expenses (Inc Stmt) | Despesas com Vendas | ambos | Ind | 3m e 12m | Excesso: decomposição de despesas. |
| 22 | `Admin Expen` | Administrative expense (Inc Stmt) | Despesas administrativ | ambos | Ind, Banco, Seg | 3m e 12m | Excesso: decomposição de despesas (existe nos 3 formatos). |
| 23 | `Impairm` | Impairment (Inc Stmt) | Per p/ nao recuper de at | IFRS | Ind | 3m e 12m | Excesso: itens não recorrentes (ajuste de lucro). |
| 24 | `OthOperRev` | Other oper revenues (Inc Stmt) | Outras rec operacionais | IFRS | Ind, Banco | 3m e 12m | Excesso: itens não recorrentes. |
| 25 | `OOpExp` | Other Operat Expenses (Inc Stmt) | Outras Despesas Operac | ambos | Ind, Banco | 3m e 12m | Excesso: itens não recorrentes. |
| 26 | `OtOpRE` | Other operat incm(expns) (Inc Stmt) | Outras rec(desp)operac | antigo | Ind, Banco, Seg | 3m e 12m | Excesso: equivalente antigo de outras receitas/despesas. |
| 27 | `Equity Income` | Net equity income (Inc Stmt) | Equivalenc patrimonial | ambos | Ind, Banco, Seg | 3m e 12m | Excesso: separa resultado de participações (EBIT "limpo"). |
| 28 | `EBIT` | Profit loss from operating activities (Inc Stmt) | Lucro antes jur&imp EBIT | IFRS | Ind, Seg | 3m e 12m | EV/EBITDA (EBIT + D&A), EV/EBIT, ROIC/Greenblatt. Costura com `OpPro(Old)` antes do IFRS. |
| 29 | `OpPro(Old)` | Operating profit (old) (Inc Stmt) | Lucro operac (antigo) | antigo | Ind | 3m e 12m | EBIT do plano antigo (antes do resultado financeiro) — metade antiga da costura do EBIT. |
| 30 | `OpOtIc` | Operating + Other Inc (Inc Stmt) | Lucro Operacional | antigo | Ind, Banco | 3m e 12m | Excesso/auditoria: "lucro operacional" antigo, **depois** do resultado financeiro — não é EBIT. |
| 31 | `NetFinInc` | Net financial income (Inc Stmt) | Resultado financeiro | IFRS | Ind, Seg | 3m e 12m | Excesso: resultado financeiro líquido (cobertura de juros). |
| 32 | `NetFinInc(Old)` | Net Financ Income (old) (Inc Stmt) | Result Financ (antigo) | antigo | Ind | 3m e 12m | Idem, plano antigo. |
| 33 | `Financ Inc` | Finance income (Inc Stmt) | Receitas Financeiras | ambos | Ind, Seg | 3m e 12m | Excesso: receita financeira. |
| 34 | `Financ Exp` | Finance costs (Inc Stmt) | Despesas Financeiras | ambos | Ind, Seg | 3m e 12m | Cobertura de juros; F-Score/qualidade. |
| 35 | `FExIoE` | Fin Exp & Interest on Eq (Inc Stmt) | Desp Fin e Juros s/ Patr | antigo | Ind | 3m e 12m | Excesso: despesa financeira + JCP no plano antigo. |
| 36 | `IntOEq` | Interest on Equity (Inc Stmt) | Juros s/Patrim Liquido | antigo | Ind | 3m e 12m | Excesso: JCP lançado na DRE antiga (distorce o lucro se não revertido). |
| 37 | `RInOEq` | Rev Interest on Equity (Inc Stmt) | Rever Juros s/Patr Liqui | antigo | Ind, Banco | 3m e 12m | Excesso: reversão do JCP — par do anterior. |
| 38 | `NetNonOpInc` | Net Non Operating Inc (Inc Stmt) | Resultado nao Operac | antigo | Ind, Banco | 3m e 12m | Excesso: não recorrente do plano antigo. |
| 39 | `Pretax Income` | Profit loss before tax (Inc Stmt) | LAIR | ambos | Ind, Banco, Seg | 3m e 12m | Alíquota efetiva, qualidade de lucro. |
| 40 | `InTx&SoCo` | Income tax & social cont (Inc Stmt) | Imp renda e contrib soc | IFRS | Ind, Banco, Seg | 3m e 12m | IR/CS total. |
| 41 | `Income Tax` | Income tax expense continuing operations (Inc Stmt) | Provisao impost de rend | ambos | Ind, Banco, Seg | 3m e 12m | IR corrente (plano antigo e IFRS). |
| 42 | `DeInTa` | Deferred Income Tax (Inc Stmt) | IR Diferido | ambos | Ind, Banco, Seg | 3m e 12m | IR diferido (qualidade de lucro/accruals). |
| 43 | `DiStPa` | Direc/Statutory Partic (Inc Stmt) | Partic/Contrib Estatut | ambos | Ind, Banco | 3m e 12m | Excesso: participações estatutárias. |
| 44 | `Income Cont Oper` | Profit loss from continuing operations (Inc Stmt) | Lucro oper continuadas | IFRS | Ind, Banco, Seg | 3m e 12m | Lucro recorrente (exclui operação descontinuada). |
| 45 | `Discont Oper` | Profit loss from discontinued operations (Inc Stmt) | Operac descontinuadas | IFRS | Ind, Banco, Seg | 3m e 12m | Excesso: separa não recorrente. |

#### `02_balanco_ativo/` — Balanço — ativo (15 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 46 | `Total Assets` | Total assets (Assets) | Ativo total | ambos | Ind, Banco, Seg | — | ROA, F-Score, alavancagem, tamanho. |
| 47 | `Curr Assets` | Current Assets (Assets) | Ativo Circulante | ambos | Ind, Seg (Banco só antigo) | — | Liquidez corrente (F-Score), capital de giro (Greenblatt). |
| 48 | `Cash&EqCa` | Cash and cash equivalent (Assets) | Caixa e equivalentes de caixa | IFRS | Ind, Banco | — | EV (dívida líquida). Costura com `ChSTIn` antes do IFRS. |
| 49 | `Investmen` | Investments (Assets) — homônimo nº3 | Aplicacoes financeiras (CP) | IFRS | Ind | — | EV: aplicações financeiras de curto prazo somadas ao caixa. **Homônimo**: não confundir com `Investm`. |
| 50 | `ChSTIn` | Cash & ST Investments (Assets) | Disponivel e Inv CP | antigo | Ind | — | EV no plano antigo (caixa + aplicações). |
| 51 | `MarkSec` | Marketable Securities (Assets) | Aplicacoes Financ CP | antigo | Ind | — | Excesso: detalhe das aplicações no plano antigo. |
| 52 | `AccRecST` | Accounts receivable ST (Assets) | Contas a receber CP | IFRS | Ind | — | Capital de giro/accruals. |
| 53 | `Inventories` | Inventories (Assets) | Estoques | ambos | Ind | — | Capital de giro/accruals. |
| 54 | `Investm` | Investments (Assets) — homônimo nº2 | Investimentos (LP) | IFRS | Ind, Banco, Seg | — | Excesso: participações (ajuste de EV). **Homônimo** de `Investmen`. |
| 55 | `PPE Net` | Property plant and equipment (Assets) | Imobilizado | ambos | Ind, Banco, Seg | — | ROIC/Greenblatt (capital empregado), intensidade de capital. |
| 56 | `IntNet` | Intangibles net (Assets) | Intangiveis liquido | IFRS | Ind, Banco, Seg | — | Capital empregado; P/VPA tangível. |
| 57 | `Goodwilll` | Goodwill (Assets) | Goodwill | IFRS | Ind | — | P/VPA tangível. Termo tem **três** "l" (conferido). |
| 58 | `pmAsst` | Permanent Assets (Assets) | Permanente | antigo | Ind, Banco | — | Excesso: grupo antigo (auditoria da costura). |
| 59 | `Intan & Goodwill` | Intangibles & goodwill (Assets) | Intangiveis e agio | antigo | Ind, Banco | — | Costura de intangível antes do IFRS. |
| 60 | `Defer Charges` | Deferred Charges (Assets) — homônimo nº2 | Diferido | antigo | Ind, Banco | — | Excesso: ativo diferido antigo (capital empregado). O homônimo nº1 é da Colômbia. |

#### `03_balanco_passivo_pl/` — Balanço — passivo e patrimônio líquido (18 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 61 | `Curr Liab` | Current Liabilities (Liabilities) | Passivo Circulante | ambos | Ind, Seg (Banco só antigo) | — | Liquidez corrente, capital de giro. |
| 62 | `ST Acc Payable` | Accounts payable current (Liabilities) | Fornecedores CP | ambos | Ind | — | Capital de giro. |
| 63 | `TotDebtST` | Total short-term debt (Liabilities) | Total empres e financ CP | IFRS | Ind | — | EV — total pronto (conferência dos componentes). |
| 64 | `ST Debt` | Debt ST (Liabilities) | Financiamento CP | ambos | Ind | — | EV — componente contínuo nos 2 planos. |
| 65 | `ST Debent` | Debentures ST (Liabilities) | Debentures CP | ambos | Ind | — | EV — componente. |
| 66 | `FiLeObl` | Finance lease obligation (Liabilities) | Financ por arrend financ (CP) | IFRS | Ind | — | EV com/sem arrendamento (IFRS 16, 2019+). |
| 67 | `DvDuST` | Dividends Due ST (Liabilities) | Dividendos a Pagar CP | ambos | Ind | — | Excesso: dividendo declarado e não pago. |
| 68 | `NCurLiab` | Non current liability (Liabilities) | Passivo nao circulante | IFRS | Ind, Seg | — | Alavancagem (F-Score). |
| 69 | `LT Liab` | Noncurrent liabilities (Liabilities) | Exigivel LP | antigo (+Seg IFRS) | Ind, Banco, Seg | — | Costura do passivo de longo prazo antes do IFRS. |
| 70 | `TotDebtLT` | Total debt Long Term (Liabilities) | Total empres e financ LP | IFRS | Ind | — | EV — total pronto. |
| 71 | `LT Debt` | Debt LT (Liabilities) — homônimo nº1 | Financiamento LP | ambos | Ind | — | EV — componente. O homônimo nº2 é dos EUA. |
| 72 | `LT Total Bonds` | Total Bonds LT (Liabilities) | Debentures LP | ambos | Ind | — | EV — componente. |
| 73 | `Fin Lease LT` | Financing Lease LT (Liabilities) | Financ por arrend fin LP | IFRS | Ind | — | EV com/sem arrendamento. |
| 74 | `Debt For Cur` | Debt Foreign Currency (Liabilities) | Divida Fin Moeda Estrang | antigo | Ind | — | Excesso: exposição cambial (plano antigo). |
| 75 | `Stock Eq Total` | Stockholder equity (total) (Liabilities) | Patrim liq consolidado | IFRS | Ind, Banco, Seg | — | P/VPA v2 (PL total). |
| 76 | `MinInt` | Noncontrolling interests (Liabilities) | Part acionistas minorit | ambos | Ind, Banco, Seg | — | P/VPA v1 (isola o PL do controlador); EV (minoritários). |
| 77 | `Stock Eq Par` | Stockholders equity (parent) (Liabilities) | Patrimonio liquido | ambos | Ind, Banco, Seg | — | P/VPA, Lucro Residual, ROE. |
| 78 | `Capital Stock` | Issued capital (Liabilities) | Capital social | ambos | Ind, Banco, Seg | — | Excesso: emissão de ações (F-Score, auditoria). |

#### `04_fluxo_caixa_dfc/` — Demonstração de fluxo de caixa (DFC, IFRS) (15 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 79 | `Tot Cash Ope Act` | Cash flows from used in operating activities (Cash Flow) | Caixa gerado por operac | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | FCF Yield (CFO); F-Score (CFO > LL). |
| 80 | `CshGenOp` | Cash generated fr oper (Cash Flow) | Caixa gerado nas operac | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | Excesso: caixa das operações antes de capital de giro. |
| 81 | `DepAmortDepl` | Deprec, amortiz & deplet (Cash Flow) | Deprec, amortiz e exaust | IFRS (~2008+) | Ind | 3m e 12m | EBITDA = EBIT + D&A. Costura com `DeprecAmorDepl` (DOAR). |
| 82 | `Pu fix dif` | Purchase fix & dif asset (Cash Flow) | Compra ativos fix e dif | IFRS (~2008+) | Ind | 3m e 12m | Capex bruto → FCFF = CFO − Capex. |
| 83 | `Net Pu Per Ast` | Net purc of perman asset (Cash Flow) | Compra liq de ativo perm | IFRS (~2008+) | Ind | 3m e 12m | Capex líquido (variante). |
| 84 | `Sale Perm` | Sale of permanent asset (Cash Flow) | Venda de ativo permanent | IFRS (~2008+) | Ind | 3m e 12m | Excesso: fecha capex bruto × líquido. |
| 85 | `Tot Cash Inv Act` | Tot Cash from Inv Activ (Cash Flow) | Caixa gerado por invest | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | Excesso: fluxo de investimento total. |
| 86 | `Tot Cash Fin Act` | Cash flows from used in financing activities (Cash Flow) | Caixa gerado por financ | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | Excesso: fluxo de financiamento total. |
| 87 | `Div Paid` | Dividends paid classified as financing activities (Cash Flow) | Dividendos pagos | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | Conferência do DY (o DY principal vem de Proventos, point-in-time pela data-com). |
| 88 | `ProcDebtr` | Proceeds from debt (Cash Flow) | Financiamentos obtidos | IFRS (~2008+) | Ind | 3m e 12m | Excesso: captação de dívida. |
| 89 | `RepayDebt` | Repayment of debt (Cash Flow) | Financiamentos pagos | IFRS (~2008+) | Ind | 3m e 12m | Excesso: amortização de dívida. |
| 90 | `ProcIssuEqt` | Proc from issu of equity (Cash Flow) | Aumento de capital | IFRS (~2008+) | Ind | 3m e 12m | F-Score (emissão de ações). |
| 91 | `PayRepEqt` | Paym for repur of equity (Cash Flow) | Reducao de capital | IFRS (~2008+) | Ind | 3m e 12m | Excesso: recompra (shareholder yield). |
| 92 | `Net Change Cash` | Increase decrease in cash and cash equivalents (Cash Flow) — homônimo nº1 | Variac liquida de caixa | IFRS (~2008+) | Ind, Banco, Seg | 3m e 12m | Excesso: fechamento da DFC. |
| 93 | `Net Inc` | Net income (Cash Flow) | Lucro liquido (DFC) | IFRS (~2008+) | Ind | 3m e 12m | Excesso: conferência do lucro da DRE. |

#### `05_doar/` — DOAR (plano antigo) (4 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 94 | `DeprecAmorDepl` | Deprec, amort & deplet (SUFS) | Deprec, amort e exaust (DOAR) | antigo | Ind, Banco, Seg | 3m e 12m | D&A antes de ~2008 — metade antiga da costura do EBITDA. |
| 95 | `FroOpe` | From Operations (SUFS) | Das Operacoes | antigo | Ind, Banco, Seg | 3m e 12m | Excesso: recursos das operações (NÃO é caixa — não substitui o CFO). |
| 96 | `Purc Fxd Ast` | Purchase of fixed assets (SUFS) | Compra de ativos fixos | antigo | Ind, Seg | 3m e 12m | Excesso: capex antigo (FCF aproximado, se o usuário quiser testar). |
| 97 | `Nei Inc` | Net income (SUFS) | Lucro Liquido (DOAR) | antigo | Ind, Banco, Seg | 3m e 12m | Excesso: conferência do lucro. |

#### `06_bancos/` — Específicos de banco (Banco Bra) (13 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 98 | `Inc Financ Oper` | Rec da intermed financ (Dem result) | Rec da intermed financ | ambos | Banco | 3m e 12m | "Receita" do banco — excesso; **não** entra no EV/Receita. |
| 99 | `ExFiOp` | Desp Intermed Financ (Dem result) | Desp Intermed Financ | ambos | Banco | 3m e 12m | Excesso: margem financeira. |
| 100 | `Int Inc Aft Prv` | Result Bruto Inter Fin (Dem result) | Result Bruto Inter Fin | ambos | Banco | 3m e 12m | Excesso: resultado bruto da intermediação. |
| 101 | `SeFeCh` | Receitas de serv banc (Dem result) | Receitas de serv banc | ambos | Banco | 3m e 12m | Excesso: tarifas. |
| 102 | `SlBnEx` | Despesas de pessoal (Dem result) | Despesas de pessoal | ambos | Banco | 3m e 12m | Excesso: eficiência. |
| 103 | `ProvLoanLoss` | Despesa de provisao para perda esperada (Dem result) | Despesa de provisao para perda esperada | IFRS | Banco | 3m e 12m | Excesso: custo de crédito (IFRS). |
| 104 | `PvLoLo` | Prov Cred Liq Duvidosa (Dem result) | Prov Cred Liq Duvidosa | antigo | Banco | 3m e 12m | Excesso: custo de crédito (antigo). |
| 105 | `CredOper` | Operacoes de credito (Ativo) | Operacoes de credito | IFRS | Banco | — | Excesso: carteira de crédito. |
| 106 | `ProvAssoWiCredRisk` | Provisao para perdas esperadas associadas ao risco de credito (Ativo) | idem | IFRS | Banco | — | Excesso: estoque de provisão. |
| 107 | `stLoan` | Operacoes de Credito CP (Ativo) | Operacoes de Credito CP | antigo | Banco | — | Excesso: carteira (antigo, CP). |
| 108 | `ltLoan` | Operacoes de Credito LP (Ativo) | Operacoes de Credito LP | antigo | Banco | — | Excesso: carteira (antigo, LP). Primeira letra é **`l` minúsculo** (de *long term*, par de `stLoan`; conferido na extração real). |
| 109 | `PrLoLo` | Prov p/ Cred Liq Duvid (Ativo) | Prov p/ Cred Liq Duvid | antigo | Banco | — | Excesso: estoque de provisão (antigo). |
| 110 | `TotDeps` | Depositos Totais (Passivo) | Depositos Totais | ambos | Banco | — | Excesso: funding. |

#### `07_seguradoras/` — Específicos de seguradora (Insur Bra) (5 atributos)

| # | Termo exato da fórmula | Nome na árvore (EN) | Nome na árvore (PT) | Plano | Formatos com dado | Período (3º arg.) | Uso no projeto / justificativa |
|---|---|---|---|---|---|---|---|
| 111 | `OperRevenues` | Receitas das operacoes (Dem result) | Receitas das operacoes | IFRS | Seg | 3m e 12m | "Receita" da seguradora — excesso; **não** entra no EV/Receita. |
| 112 | `Ear Ins Pre` | Premios de seguro ganhos (Dem result) | Premios de seguro ganhos | IFRS | Seg | 3m e 12m | Excesso: prêmios ganhos. |
| 113 | `Cl&OpEx` | Sinist e desp das operac (Dem result) | Sinist e desp das operac | IFRS | Seg | 3m e 12m | Excesso: sinistralidade. |
| 114 | `Tech Prov` | Provisoes tecnicas (Passivo) — CP | Provisoes tecnicas (CP) | IFRS | Seg | — | Excesso: reservas técnicas CP. |
| 115 | `TechnicalProv` | Provisoes tecnicas (Passivo) — LP | Provisoes tecnicas (LP) | IFRS | Seg | — | Excesso: reservas técnicas LP. |

<!-- catalogo:demonstrativos:fim -->

### 6.4 Bancos e seguradoras: o que fica vazio e por quê

Regra geral (pecar por excesso): **todo atributo é pedido para todo ticker**,
qualquer que seja o formato. O campo só fica vazio quando o dado não existe
ou não faz sentido econômico:

1. **Não existe** — a empresa é de um formato que não tem aquela conta (ex.
   banco não tem `Revenues`, `EBIT`, `Cost Goods Sold`, `Inventories`,
   `ST Debt`). A Economatica devolve erro, `"-"` ou célula vazia → o notebook
   grava `NaN` (decisão nº120: `"-"` vira nulo em todo atributo; decisão da
   Sessão 11, continuação 10: `openpyxl` não devolve `None` para célula com
   erro do Excel, então erro precisa ser detectado explicitamente). **Nunca
   zero** — zero é valor. Exceção medida (decisão nº140): onde o item não
   existe no plano de contas daquele período, a Economatica às vezes devolve
   `0` (ex. `IntNet` em balanços de 1994; `ChSTIn`, `MarkSec`, `IntOEq` depois
   de 2010; `Intan & Goodwill` antes de 2003). A consolidação tira o zero que
   cai fora da janela `[T0, T1]` da série — a 1ª e a última data em que algum
   ticker tem valor não-zero — (`src/scripts/_zeros_estruturais_economatica.py`,
   relatório `relatorio_zeros_estruturais.csv`); zero dentro da janela fica.
2. **Existe, mas não faz sentido para a métrica** — a extração guarda o
   número; quem zera é a camada de métrica (`src/engine/valuation.py`), usando
   `Format` (`Fin statement format`) de cada empresa/período:

| Métrica | Industrial (`Ind`) | Banco | Seguradora | Motivo |
|---|---|---|---|---|
| P/L, PEG, Lucro Residual | sim | sim | sim | lucro e PL existem e são comparáveis |
| P/VPA | sim | sim | sim | idem |
| Dividend Yield | sim | sim | sim | vem de Proventos, independe do formato |
| EV/EBITDA, EV/EBIT | sim | **NaN** | **NaN** | em banco, dívida (depósito/captação) é matéria-prima, não estrutura de capital; seguradora opera com float (provisões técnicas) — EV não tem o significado usual |
| EV/Receita | sim | **NaN** | **NaN** | idem; e "receita" de banco/seguradora (`Inc Financ Oper`, `OperRevenues`) não é comparável a receita líquida |
| FCF Yield | sim (DFC ~2008+) | **NaN** | **NaN** | CFO de banco mistura captação e crédito; capex irrelevante |
| F-Score, ROIC (futuro) | sim | a definir | a definir | exigem estoques/capital de giro/margem bruta, inexistentes em banco |

Os campos específicos de banco (`06_bancos/`) e de seguradora
(`07_seguradoras/`) são extraídos por excesso — permitem, no futuro, métricas
setoriais próprias (ex. eficiência bancária, sinistralidade) sem nova rodada
de extração. Para empresas industriais eles ficam `NaN`.

Esta regra muda a cobertura de EV/EBITDA, EV/Receita e FCF Yield em relação
ao painel antigo da CVM — a conferir com o usuário quando a migração do motor
para a Economatica for feita.

### 6.5 Observações, desafios e decisões

#### 6.5.1 O que o 1º teste real precisa confirmar (antes da extração completa)

Rodar só com poucos tickers (ex. `PETR4`, `VALE3` — industriais com histórico
longo; `ITUB4`/`BBDC4` — bancos; `BBSE3` ou `SULA11` — seguradora; um ticker
só com dado pré-2000) e conferir:

1. **Continuidade entre planos**: um termo marcado `ambos` (ex. `Net Income`,
   `Total Assets`, `Stock Eq Par`, `ST Debt`) devolve série sem buraco na troca
   de plano de contas (~2008–2010)?
2. **Termos `IFRS` antes do IFRS**: `EBIT`, `Cash&EqCa`, `DepAmortDepl`
   devolvem algo antes de ~2008/2010 (a Economatica pode ter reclassificado o
   histórico)? Se sim, a costura da 5.2 fica mais simples.
3. **`"12m"` × `"3m"`**: `12m` bate com a soma de 4 trimestres de `3m`? Como se
   comporta quando `PerTyp` (meses do período) não é 3 — anos antigos com
   só semestral/anual?
4. **Moeda antes de 1994**: em que unidade vem o valor (`Fin Statement
   Currency`, `CurDat`)? Precisa estar na mesma unidade do preço de Cotações
   (que atravessa Cz$ → NCz$ → Cr$ → CR$ → R$) — senão todo múltiplo de
   1986–1994 quebra.
5. **Consolidado**: `Consol` diz se veio consolidado; o valor padrão é o
   consolidado quando existe? Existe opção no 12º argumento para forçar?
   (Não documentada na nº75.)
6. **Data de divulgação num balanço reapresentado**: `FiAODa` é a data da
   publicação original ou da reapresentação? Comparar com um caso conhecido.
7. **Erros**: como aparece, no `.xlsx` calculado, um atributo que não existe
   no formato da empresa (erro do Excel, `"-"`, vazio, zero?). A regra da
   seção 6.4 depende disso.

**Resultado** (nº124, tabela dos 7 itens; nº130, Seção 13 do notebook): (1) séries
`ambos` sem buraco aparente; (2) sim para 49 de 72 séries IFRS — `EBIT__12m` desde
1986, `DepAmortDepl` desde 2005, `Cash&EqCa` só desde 2010; (3) `12m` = soma dos 4
últimos `3m` em ≥ 93% dos casos de 1995 em diante, antes disso corrigido por índice;
(4) as moedas antigas já vêm convertidas para Real, em valores nominais (comparar
níveis entre anos exige deflacionar); (5) vem consolidado (`consolid:sim*`), e o `*`
devolve o individual quando não há consolidado; (6) `FiAODa` só existe de 2010 em
diante e é a data da versão servida, reapresentação inclusa (uso conservador);
(7) atributo inexistente no formato = célula vazia dentro da série.

#### 6.5.2 Dois planos de contas na mesma árvore — e a costura

Cada formato brasileiro traz **dois planos de contas** na mesma árvore: o
atual (IFRS/CPC, a partir de ~2010; DFC obrigatória desde 2008) e o antigo
(BR GAAP pré-Lei 11.638: "Permanente", "Diferido", "Exigível LP", DOAR no
lugar da DFC, "Lucro operacional" depois do resultado financeiro). A maioria
das contas-chave tem **o mesmo termo nos dois** (marcado `ambos` na seção 6.3)
e deve vir como série contínua (6.5.1-1). As que mudam de termo exigem
costura no notebook de consolidação ou no motor — **nunca** somar os dois
termos, e sim usar o do plano vigente naquele período (`AccMet`):

| Conceito | Plano IFRS | Plano antigo | Observação |
|---|---|---|---|
| EBIT | `EBIT` | `OpPro(Old)` | **Não** usar `OpOtIc` ("Lucro Operacional" antigo): já inclui o resultado financeiro |
| D&A (para EBITDA) | `DepAmortDepl` (DFC) | `DeprecAmorDepl` (DOAR) | Termos quase iguais — atenção |
| Caixa + aplicações (EV) | `Cash&EqCa` + `Investmen` | `ChSTIn` | `Investmen` ≠ `Investm` (homônimos) |
| Lucro consolidado | `Consol Net Inc` | `Net Income` + `MinorInter` | |
| Intangível | `IntNet` (+ `Goodwilll`) | `Intan & Goodwill` | |
| Passivo de longo prazo | `NCurLiab` | `LT Liab` | |
| Dívida total | `TotDebtST`/`TotDebtLT` (total pronto) ou componentes | só componentes | componentes `ST Debt`, `ST Debent`, `LT Debt`, `LT Total Bonds` são `ambos` → preferir componentes para a série longa |
| Carteira de crédito (banco) | `CredOper` | `stLoan` + `ltLoan` | |
| Provisão de crédito (banco, estoque) | `ProvAssoWiCredRisk` | `PrLoLo` | |
| Provisão de crédito (banco, resultado) | `ProvLoanLoss` | `PvLoLo` | |
| Fluxo de caixa operacional | `Tot Cash Ope Act` | **não existe** | `FroOpe` (DOAR) mede capital de giro, não caixa — não é substituto; FCF Yield = `NaN` antes da DFC |

#### 6.5.3 Nome na árvore ≠ termo da fórmula; homônimos

- O rótulo exibido na árvore não é o texto da fórmula (ex. "Net income" →
  `Net Income` / `Net Inc` / `Nei Inc`, conforme a demonstração).
- Há **homônimos** — mesmo rótulo, atributos diferentes, muitas vezes de outro
  país. Capturados com o painel de formatos: `Investments (Assets)` aparece
  4× (o nº2 = Investimentos LP brasileiro → `Investm`; o nº3 = Aplicações
  financeiras CP → `Investmen`; o nº1 é EUA); `Deferred Charges` 2× (nº1 =
  Colômbia; nº2 = Brasil → `Defer Charges`); `Debt LT` 2× (nº2 = EUA);
  `Administrative expense` e `Net financial income` 2× (nº2 = Argentina);
  `Intangibles net` 2× (nº2 = fundo de pensão chileno).
- **Letras ambíguas conferidas** (`I` maiúsculo × `l` minúsculo, iguais na
  fonte do Excel): `Nei Inc`, `DeInTa`, `InTx&SoCo`, `IndBal3And12M`,
  `OpOtIc`, `RInOEq`, `IntOEq`, `ChSTIn`, `MinInt`, `ProcIssuEqt` (todos com
  `I` maiúsculo); `Goodwilll` (**três** `l`), `FiLeObl`, `SlBnEx`,
  `Cl&OpEx`, `ltLoan` (com `l` minúsculo — `ltLoan` começa com `l`, par de
  `stLoan`); `ProcDebtr` (termina em `r`). Espaços também contam:
  `Net Pu Per Ast` (com espaço entre `Per` e `Ast`). Copiar os termos deste
  arquivo, não redigitar.

#### 6.5.4 Point-in-time

- `FiAODa` (Data de divulgação desta apresentação) existe nos três formatos e
  é o substituto do `DT_RECEB` da CVM (decisão nº51): um valor só pode ser
  usado a partir desta data.
- "Desta apresentação" + `DtAmmend` indicam que a Economatica pode servir a
  **versão reapresentada** do balanço. Se `FiAODa` for a data da
  reapresentação, o uso é conservador (o dado entra mais tarde, nunca antes);
  se for a da publicação original com valor revisado, há viés de antecipação
  pequeno — a confirmar (6.5.1-6) e registrar. **Resultado**: é a data da versão
  servida, inclusive reapresentação (nº124) — uso conservador; e só existe de 2010
  em diante (nº130).
- Se `FiAODa` faltar (todo balanço antes de 2010, 99,8% dos de 2010 e 23
  linhas depois), vale o **fallback** da decisão nº143: data do balanço + 90
  dias (ITR) ou + 140 dias (DFP, balanço de dezembro) — o p95 da defasagem
  real de 2010+ (ITR 88, DFP 136 dias, sem reapresentações acima de 1 ano).
  O prazo legal (45/90 dias) é só a mediana/p75 real e anteciparia ~1 em 6
  divulgações. A base larga dos demonstrativos traz `DATA_DISPONIVEL` e
  `ORIGEM_DATA_DISPONIVEL`. Nunca usar a data do balanço sozinha.

#### 6.5.5 Moeda e inflação (1986–1994)

`Fin Statement Currency` e `CurDat` são extraídos para auditar a unidade
monetária. O motor calcula múltiplos com preço × quantidade de ações (valor
de mercado) — balanço e preço precisam estar na mesma moeda e no mesmo corte
de zeros. Não pedir `"Inflation adjusted"`: múltiplo é razão entre valores do
mesmo período, correção monetária não muda o múltiplo e só adiciona uma
fonte de erro.

#### 6.5.6 Consolidado × individual

`Consol` é extraído como coluna de auditoria. O motor deve usar valor
consolidado (grupo econômico) — é o que o preço da ação reflete. Se a
Economatica devolver individual para alguma empresa/período, marcar e não
misturar com consolidado na mesma série sem registro.

**Medido** (decisões nº132 e nº141): `Consol` só existe estático (o de hoje:
771 Sim, 312 Não) e **não descreve o histórico** — 91 tickers com `Não` têm
minoritários em algum trimestre, o que só existe em balanço consolidado. Não
usar `Consol` como filtro por período. Toda série vem do pedido padrão
(`consolid:sim*`); em que trimestre o `*` serviu o individual não é
observável sem a variante individual (`OPCIONAL_INDIVIDUAL`, 1.6). P/L,
P/VPA, DY, PEG e Lucro Residual usam lucro e PL dos controladores, iguais no
individual e no consolidado; a exposição fica nas métricas de EV, receita e
EBITDA (teto de 5,6% dos trimestres elegíveis de empresas industriais).

#### 6.5.7 Seguradoras antes do IFRS

A árvore `Insur Bra` só tem DOAR no plano antigo (não tem balanço nem DRE
antigos). Seguradoras pré-2010 podem estar sob outro formato (ex. `Ind&ComBr`)
ou sem dado. `Format` por período vai mostrar; tratar como está, sem inventar
costura.

#### 6.5.8 Arrendamento (IFRS 16, 2019+)

`FiLeObl` e `Fin Lease LT` são extraídos separados da dívida financeira. O
motor decide se o EV inclui arrendamento (sugestão: variante v1 sem, v2 com —
o IFRS 16 cria um salto artificial de dívida em 2019 para varejo e aéreas).

#### 6.5.9 O que não está nesta extração, e por quê

- **Quantidade de ações** (`Qtd acoes`/`Num Shares` da árvore): já vem de
  `_extrair_quantidade_acoes_economatica.ipynb`.
- **Dividendos para o DY**: vêm de `_extrair_proventos_economatica.ipynb` (por
  data-com, point-in-time). `Div Paid` (DFC) entra só como conferência.
- **DVA inteira**: sem uso em métrica; está no catálogo (seção 6.6).
- **"Todos os formatos de balanços"**: não é um formato, é a união de todos os
  itens de todos os países (swaps, faixas de vencimento, INFONAVIT mexicano,
  "Indust Saudi Arabia"...). Nada novo para empresa brasileira — o atributo é
  o mesmo em qualquer pasta da árvore.
- **Itens `"(12m) ..."` prontos** (`(12m) Net income` etc.): pertencem só ao
  formato mexicano (`Ind2 Mexico`). O TTM brasileiro vem do 3º argumento
  `"12m"`.

#### 6.5.10 Volume e organização da extração

178 séries por ticker (seção 6.3) × ~1.076 tickers do universo × até ~160
trimestres. Mesmo cuidado de Cotações: particionar em vários `.xlsx` por
atributo/período/lote de tickers (decisão da Sessão 11, continuação 8: erro
35067/"Bad Gateway" ao calcular ~11.000 fórmulas de uma vez) e organizar em
subpastas por grupo:

```
data/demonstrativos_financeiros_economatica/
├── atributos/
│   ├── 00_controle/
│   ├── 01_dre/
│   ├── 02_balanco_ativo/
│   ├── 03_balanco_passivo_pl/
│   ├── 04_fluxo_caixa_dfc/
│   ├── 05_doar/
│   ├── 06_bancos/
│   └── 07_seguradoras/
└── (bases consolidadas: .parquet + manifest + auditoria)
```

Estrutura final (nº124): 1 pasta por atributo dentro de cada subpasta, com 1
arquivo por período × variante × partição de tickers (item (d) da seção 6).

### 6.6 Catálogo completo (todos os campos, PT e EN)

Tudo o que a árvore do Add-in mostra para os formatos brasileiros, na ordem da
árvore. Nomes em PT e EN são rótulos da árvore — **não** são termos de
fórmula, exceto os já capturados na seção 6.3. `[...]` = rótulo cortado na tela.

#### Principais itens
Ativo total; Patrimonio liquido; Receita liquida operac; Lucro Bruto; Lucro antes jur&imp EBIT; Lucro liquido; Data do Balanco; Moeda dos Balanços

#### Ind&ComBr — BLOCO 1 (plano IFRS/CPC, atual)
##### Diversos
Diversos; Metodo Contabil; Link notas explicativas
##### Ativo
Ativo total; Ativo Circulante; Caixa e equivalentes de caixa; Aplicacoes financeiras; Apl fin avali vlr jus CP; Aplicacoes financeiras avaliadas a valor [justo...]; Titulos para negociacao CP; Titulos designados a valor justo CP; Outros; Aplicacoes financeiras avaliadas a valor [...]; Apl fi aval custo amo CP; Contas a receber CP; Clientes CP; Outras contas a receb CP; Estoques; Ativos Biologicos CP; Impostos a Recuperar; Tributos cor a recuperar; Despesas pagas antecip; Outros ativos circulante; Atvs naocor mant p/venda; Operacoes Descon CP; Outros Ativos;
Ativo nao circulante; Realizavel LP; Aplicacao financeira avaliada a valor justo [...]; Aplicacoes financeiras avaliadas a valor [...]; Titulos designados a valor justo LP; Outros; Aplicacoes financeiras avaliadas a valor [...]; Aplicacao financeira avaliada a custo am[ortizado]; Contas a receber LP; Clientes LP; Out contas a cobrar LP; Estoques LP; Ativos Biologicos LP; Impostos Diferidos; IR e contr social difer; Outros; Despesas antecipadas; A receb de partes relaci; de Coligadas; de Controladas; Creditos com controlador; A rec de outr part relac; Outros ativos nao circul; Atv ncor mant p/venda LP; Operacoes Descontin LP; Outros;
Investimentos; Inv em subsid e outros; Investim em coligadas; Investim em controladas; Inves em control em conj; Outr invest em empr rela; Propriedades p/ investim; Imobilizado; Em operacao; Arrendado; Imobilizacoes em Curso; Intangiveis liquido; Intangiveis; Contrato de concessao LP; Outros; Goodwill
##### Passivo
Passivo e patrimonio liq; Passivo Circulante; Obrig sociais e trabalh; Obrigacoes sociais; Obrigac trabalhistas CP; Fornecedores CP; Nacionais; Estrangeiros; Impostos a pagar; Federais; IR e contrib social a pg; Outros; Estaduais; Municipais;
Total empres e financ CP; Financiamento CP; Financ moeda nacion CP; Financ moeda estrg CP; Debentures CP; Financ por arrend financ; Outras obrigacoes CP; Passivos com partes relacionadas CP; A pagar a coligadas CP; A pagar a controladas CP; A pag a controladores CP; A pag a out part rela CP; Outros CP; Dividendos a Pagar CP; Dividendo min obrig a pg; Obr p/pg bas em acoes CP; Outros; Provisoes CP; Prov fis,pre,trab&civ CP; Provisoes Para Impostos; Prov previd e trabalh CP; Provisao por beneficios aos empregados; Provisoes civeis CP; Outros; Outras provisoes a curto prazo; Provisoes p/garantias CP; Prov para reestrutur CP; Prov pas ambi e desat CP; Outros; Pa s/at ncor a ve+des CP; Pas s/ ativ ncor a ve CP; Pas s/ativ oper desco CP;
Passivo nao circulante; Total empres e financ LP; Financiamento LP; Financ moeda nacion LP; Financ moeda estrg LP; Debentures LP; Financ por arrend fin LP; Outras obrigacoes; Passivos com partes relacionadas LP; A pagar a coligadas LP; A pagar a controladas LP; A pag a controladores LP; A pag a out part rela LP; Outros LP; Obr p/pg bas em acoes LP; Adi p/fut aum d cap pass; Outros; Impostos Diferidos LP; IR e contri social difer; Provisoes LP; Prv fis,pre,trab&civ LP; Provisoes fiscais LP; Prov previd e trabalh LP; Provisao por beneficio a empregados; Provisoes civeis LP; Outros; Outras provisoes a longo prazo; Provisoes p/garantias LP; Prov para reestrutur LP; Prov pas ambi e desat LP; Outros; Pa s/at ncor a ve+des LP; Pas s/ ativ ncor a ve LP; Pas s/ativ oper desco LP; Lucros e receit a apropr; Lucros a apropriar; Receitas a apropriar; Subvenc de invest a apro;
Patrim liq consolidado; Part acionistas minorit; Patrimonio liquido; Capital social; Reservas de Capital; Agio na emissao de acoes; Res esp de agio na incor; Alien de bonus de subscr; Opcoes outorgadas; Acoes em tesour (re cap); Adiant p fut aum de cap; Outros; Reservas de Reavaliacao; Reserva de Lucros; Reserva Legal; Reserva Estatutaria; Reserva p/ Contingencias; Reservas de Luc a Realz; Resv de Retencao de Luc; Resv Esp p/ Div nao Dist; Reserva de incen fiscais; Dividendo adicional prop; Acoes em tesour (re luc); Outros; Lucros acumulados; Ajustes de aval patrimon; Ajustes acumul de conver; Outr result abrangentes
##### Dem result
Meses; Origem dos dados; Receita liquida operac; Custo Produtos Vendidos; Lucro Bruto; Desp (receit) operac; Despesas com Vendas; Despesas administrativ; Per p/ nao recuper de at; Outras rec operacionais; Outras Despesas Operac; Equivalenc patrimonial; Lucro antes jur&imp EBIT; Resultado financeiro; Receitas Financeiras; Despesas Financeiras; LAIR; Imp renda e contrib soc; Provisao impost de rend; IR Diferido; Lucro oper continuadas; Operac descontinuadas; Lu ou prej liq oper desc; Ga ou pe liq s/atv op de; Lucro Consolidado; Partic acion minoritar; Lucro liquido
##### Flx caixa
Meses; Origem dos dados; Caixa gerado por operac; Caixa gerado nas operac; Lucro liquido; Deprec, amortiz e exaust; Perd(gan) var monet&camb; Perd(gan) venda atv perm; Valor contab bem vendido; Perd(gan) na equival pat; Impostos diferidos; Gan(perd) dos minorit; Out perd(gan) nao caixa; Redu(aum) em ativ e pass; Redu(aum) dupl a receber; Redu(aum) estoques; Redu(aum) outros ativos; Aum(redu) fornecedores; Aum(redu) imp e obr trab; Aum(redu) outr passivos; Out Itens do Flx Cx Oper; Caixa gerado por invest; Compra liq de ativo perm; Compra de invest perman; Compra ativos fix e dif; Venda de ativo permanent; Dividendos recebidos; Resg (aplic) financ liq; Cx gerado(aplic) out inv; Caixa gerado por financ; Financiament obtidos liq; Financiamentos obtidos; Financiamentos pagos; Aumento liq de capital; Aumento de capital; Reducao de capital; Dividendos pagos; Cx gerado(aplic) out fin; Efeito Cambial; Outras variacoes; Variac liquida de caixa
##### DVA
Origem dos dados; Receitas; Vendas de mercadorias, produtos e serv[icos]; Outras receitas; Receitas referentes a construcao de ativ[os]; Provisao/Reversao de creditos liquidac[ao duvidosa]; Insumos adquiridos de terceiros; Custos dos produtos, mercadorias e serv[icos]; Materiais, energia, servicos de terceiros; Perda/Recuperacao de valores ativos; Outros; Valor adicionado bruto; Retencoes; Depreciacao, amortizacao e exaustao; Outras; Valor adicionado liquido produzido; Valor adicionado recebido em transferen[cia]; Resultado de equivalencia patrimonial; Receitas financeiras; Outros; Valor adicionado total a distribuir; Distribuicao do valor adicionado; Pessoal; Remuneracao direta; Beneficios; FGTS; Outros; Impostos, taxas e contribuicoes; Federais; Estaduais; Municipais; Remuneracao de capital de terceiros; Juros; Alugueis; Outros; Remuneracao de capitais proprios; Juros sobre o capital proprio; Dividendos; Lucros retidos/Prejuizo do periodo; Participacao nao controladores nos lucro[s]; Outros

#### Ind&ComBr — BLOCO 2 (plano antigo, pré-IFRS: "Permanente", "Diferido", "Exigivel LP", "(antigo)")
##### Diversos
Diversos; Metodo Contabil
##### Ativo
Ativo total; Ativo Circulante; Disponivel e Inv CP; Creditos Comerciais CP; Clientes CP; Creditos diversos; Aplicacoes Financ CP; Outros Creditos CP; Estoques; Outros Ativos CP; Ativo nao circulante; Realizavel LP; Creditos Comerciais LP; A Receber de Control LP; de Coligadas; de Controladas; de Outras Pessoas Ligad[as]; Outros Ativos LP; Permanente; Inv em subsid e outros; Inv em coligadas; Inv em coligadas - agio; Invest em Subsidiarias; Inv em subsid - agio; Outros Investimentos; Outros; Imobilizado; Intangiveis e agio; Diferido
##### Passivo
Passivo e patrimonio liq; Passivo Circulante; Financiamento CP; Debentures CP; Fornecedores CP; Impostos a Pagar CP; Dividendos a Pagar CP; Provisoes CP; A Pagar a Controlad CP; Outros Passivos CP; Passivo nao circulante; Exigivel LP; Financiamento LP; Debentures LP; Provisoes LP; A Pagar a Controlad LP; Adiant p fut aum de cap; Outros Passivos LP; Resultados de Exer Futur; Part acionistas minorit; Patrimonio liquido; Capital social; Reservas de Capital; Reservas de Reavaliacao; Ativos Proprios; Ativos de Contr/Colig; Reserva de Lucros; Reserva Legal; Reserva Estatutaria; Reserva p/ Contingencias; Reservas de Luc a Realz; Resv de Retencao de Luc; Resv Esp p/ Div nao Dist; Outras reservas; Ajustes de aval patrimon; Ajuste titulos val mobil; Ajustes acumul de conver; Ajustes de comb de negoc; Lucros acumulados; Adiant p fut aum de cap; Divida Fin Moeda Estrang
##### Dem result
Meses; Origem dos dados; Receita Bruta; Impostos sobre Vendas; Receita liquida operac; Custo Produtos Vendidos; Lucro Bruto; Despesas operac proprias; Despesas com Vendas; Despesas administrativ; Outras rec(desp)operac; Outras receitas operac; Outras despesas operac; Lucro operac (antigo); Result Financ (antigo); Receitas Financeiras; Desp Fin e Juros s/ Patr; Despesas Financeiras; Juros s/Patrim Liquido; Equivalenc patrimonial; Lucro Operacional; Resultado nao Operac; Receitas Nao Operac; Despesas Nao Operac; LAIR; Provisao impost de rend; IR Diferido; Partic/Contrib Estatut; Participacoes Estatut; Contribuicoes Estatut; Rever Juros s/Patr Liqui; Partic acion minoritar; Lucro liquido
##### DOAR
Meses; Origem dos dados; Tot de Recursos Obtidos; Das Operacoes; Lucro Liquido; Itens q nao Afet CapCir; Deprec, amort e exaust; Variacoes Monetar LP; Provis Itens nao Circ; Venda de ativos fixos; Ganhos part societ diver; Equivalencia Patrimon; Ajustes de exerc anter; Credito Tribut a Recup; Imposto Renda Diferido; Mutuo c/Control/Coligada; Provis Perdas em Invest; Gan(perd) dos minoritar; Provisoes diversas; Outros fluxos operacion; Integralizacao de capit; De Terceiros; Venda/Baixa Bens Permane; Dividendos recebidos; Incentivos Fiscais; Aumento do Passivo LP; Reducao do Realiz LP; Cap Circ Incor Cont/Coli; Transf Perm para Circ; Aumto de Acoes Tesour; Financmtos e Debent; Outras Origens; Tot Recurs Aplicados; Aplic no Ativo Permanent; Aumento invest permanen; Compra de ativos fixos; Aumento do Diferido; Aumento do Realiz LP; Diminuicao de Pasv LP; Dividendos; Transf do Circ p/ Perm; Adiant p Comp de Acoes; Aquis acoes proprias; Controladas/Incorporadas; Incorporacoes; Particip Minoritarias; Outros Recursos Aplic; Aumento Cap de Giro

#### Ind&ComBr — comum ao fim
##### Qtd acoes
Item selecionável (`Num Shares` em inglês). Não extraído aqui: a quantidade de ações vem de `_extrair_quantidade_acoes_economatica.ipynb`.
##### Diversos
Data do Balanco; Data da Moeda; Data de divulgacao (desta apresentacao); Ultimo processamento feito pela Econom[atica]; Indice usado para gerar valores de 3 e 1[2 meses?]; Formato do balanco; Metodo Contabil; Consolidado; Reclassif (inibe subtrac[ao]); Moeda dos Balanços

#### Banco Bra — BLOCO 1 (plano IFRS/CPC, atual)
##### Diversos
Diversos; Metodo Contabil; Link notas explicativas
##### Ativo
Ativo total; Caixa e equivalentes de caixa; Caixa; Aplicacoes de liquidez; Ativos financeiros; Deposito compulsorio Banco Central; Ativos financeiros avaliados a valor justo atraves do resultado; Titulos e valores mobiliarios (valor justo atraves do resultado); Derivativos; Ativos financeiros avaliados a valor justo atraves de outros resultados abrangentes; Titulos e valores mobiliarios (valor justo atraves de outros resultados abrangentes); Ativos financeiros avaliados ao custo amortizado; Aplicacoes em depositos interfinanceiros; Aplicacoes no mercado aberto; Titulos e valores mobiliarios (ao custo amortizado); Operacoes de credito; Provisao para perdas esperadas associadas ao risco de credito; Operacoes de arrendamento; Provisao para perdas esperadas associadas ao risco de credito de operacoes [de arrendamento]; Outros ativos financeiros (ao custo amortizado); Tributos; Imposto de renda e contribuicao social correntes; Impostos Diferidos; Outros tributos; Outros Ativos; Atvs naocor mant p/venda; Operacoes descontinuadas; Outros; Investimentos; Investim em coligadas; Inves em control em conj; Investim em controladas; Propriedades p/ investim; Outros Investimentos; Imobilizado; Imobilizado de uso; Direito de uso de arrendamento; Depreciacao Acumulada; Intangiveis liquido; Intangiveis (antes da amortizacao); Goodwill (antes da amortizacao); Amortizacao Acumulada
##### Passivo
Passivo e patrimonio liq; Passivo financeiro ao valor justo atraves [do resultado]; Outros passivos financeiros designados; Pas fin ao custo amortiz; Depositos Totais; Captacoes no mercado aberto; Recursos mercado interfinanceiro; Outras captacoes; Provisoes; Passivos fiscais; Outros passivos; Pa s/at ncor a ve+descon; Pas s/ ativ ncor a venda; Pas s/ ativ oper descont; Patrim liq consolidado; Part acionistas minorit; Patrimonio liquido; Capital social; Reservas de Capital; Agio na emissao de acoes; Res esp de agio na incor; Alien de bonus de subscr; Opcoes outorgadas; Acoes em tesour (re cap); Outros; Reservas de Reavaliacao; Reserva de Lucros; Reserva Legal; Reserva Estatutaria; Reserva p/ Contingencias; Reservas de Luc a Realz; Resv de Retencao de Luc; Resv Esp p/ Div nao Dist; Reserva de incen fiscais; Dividendo adicional prop; Acoes em tesour (re luc); Outros; Lucros acumulados; Ajustes de aval patrimon; Ajustes acumul de conver; Outr result abrangentes
##### Dem result
Meses; Origem dos dados; Rec da intermed financ; Desp Intermed Financ; Result Bruto Inter Fin; Outras desp/rec operac; Despesa de provisao para perda espera[da]; Receitas de serv banc; Despesas de pessoal; Despesas administrativ; Impostos diversos; Outras rec operacionais; Outras Despesas Operac; Equivalenc patrimonial; LAIR; Imp renda e contrib soc; Provisao impost de rend; IR Diferido; Lucro oper continuadas; Operac descontinuadas; Lucro ou prejuizo antes das participacoes; Partic/Contrib Estatut; Lucro Consolidado; Partic acion minoritar; Lucro liquido
##### Flx caixa
Meses; Origem dos dados; Caixa gerado por operac; Caixa gerado nas operac; Redu(aum) em ativ e pass; Out Itens do Flx Cx Oper; Caixa gerado por invest; Caixa gerado por financ; Dividendos pagos; Cx gerado(aplic) out fin; Efeito Cambial; Variac liquida de caixa
##### DVA
(nó sem filhos visíveis)

#### Banco Bra — BLOCO 2 (plano antigo, pré-IFRS)
##### Diversos
Diversos; Metodo Contabil
##### Ativo
Ativo total; Ativo Circulante; Disponivel; Aplic Interfin Liquidez; Titulos e Valores Mobil; Relacoes Interfinanc; Relacoes Interdependenc; Operacoes de Credito CP; Creditos antes provis CP; Prov p/ Cred Liq Duvid; Oper Arrendam Mercantil; Outros Creditos CP; Out Valores e Bens CP; Realizavel LP; Aplic interfin de liquid; Titulos e Valores Mobil; Relacoes Interfinanc; Relacoes Interdepend; Operacoes de Credito LP; Creditos antes provis LP; Prov p/ Cred Liq Duv LP; Oper Arrend Mercantil; Outros Creditos; Outros Ativos LP; Permanente; Inv em subsid e outros; Dependenc no Exterior; Invest em Subsidiarias; Inv em coligadas; Outros Investimentos; Provisao para Perdas; Imobilizado; De Uso; De Arrendamento; Intangiveis e agio; Diferido
##### Passivo
Passivo e patrimonio liq; Passivo Circulante; Depositos Totais; Depositos a Vista; Depositos de Poupanca; Depositos Interfinanc; Depositos a Prazo; Outros depositos; Capt no Merc Abert CP; Aceites e Emiss Tit CP; Relacoes Interfin CP; Relacoes Interdep CP; Obrg por Emprestimos CP; Obrig por Repasses CP; Repasses no Pais CP; Repasse no Exterior CP; Outras Obrigacoes CP; Exigivel LP; Depositos; Capt no Merc Abert LP; Aceites e Emiss Tit LP; Relacoes Interfin LP; Relacoes Interdep LP; Obrg por Emprestimos LP; Obrig por Repasses LP; Repasses no Pais LP; Repasse no Exterior LP; Outras Obrigacoes; Resultados de Exer Futur; Part acionistas minorit; Patrimonio liquido; Capital social; Reservas de Capital; Reservas de Reavaliacao; Ativos Proprios; Ativos de Contr/Colig; Reserva de Lucros; Reserva Legal; Reserva Estatutaria; Reserva p/ Contingencias; Reservas de Luc a Realz; Resv de Retencao de Luc; Resv Esp p/ Div nao Dist; Outras reservas; Ajustes de aval patrimon; Ajuste titulos val mobil; Ajustes acumul de conver; Ajustes de comb de negoc; Lucros acumulados
##### Dem result
Meses; Origem dos dados; Rec da intermed financ; Res Operac de Credito; Res Titulos Vals Mobs; Outras Rec Operacionais; Desp Intermed Financ; Captacao no Mercado; Prov Cred Liq Duvidosa; Outras Despesas Operac; Result Bruto Inter Fin; Outras Rec Desp Operac; Receitas de serv banc; Despesas de pessoal; Despesas administrativ; Impostos diversos; Outras rec(desp)operac; Outras receitas operac; Outras despesas operac; Equivalenc patrimonial; Lucro Operacional; Resultado nao Operac; Receitas Nao Operac; Despesas Nao Operac; LAIR; Provisao impost de rend; IR Diferido; Partic/Contrib Estatut; Participacoes Estatut; Contribuicoes Estatut; Rever Juros s/Patr Liqui; Partic acion minoritar; Lucro liquido
##### DOAR
Meses; Origem dos dados; Tot de Recursos Obtidos; Das Operacoes; Lucro Liquido; Itens q nao Afet CapCir; Deprec, amort e exaust; Outros fluxos operacion; Integralizacao de capit; De Terceiros; Tot Recurs Aplicados; Dividendos; Outros Recursos Aplic; Aumento nas Disponibilid

#### Banco Bra — comum ao fim
Qtd acoes; Diversos: Data do Balanco; Data da Moeda; Data de divulgacao (desta apresentacao); Ultimo processamento feito pela Economatica; Indice usado para gerar valores de 3 e 12 meses; Formato do balanco; Metodo Contabil; Consolidado; Reclassif (inibe subtrac); Moeda dos Balanços

#### Insur Bra — BLOCO 1 (plano IFRS/CPC, atual)
##### Diversos
Diversos; Metodo Contabil; Link notas explicativas
##### Ativo
Ativo total; Ativo Circulante; Disponivel; Investimentos CP; Apl fin avali vlr jus CP; Aplicacoes financeiras avaliadas a valor [justo]; Titulos para negociacao CP; Titulos designados a valor justo CP; Outros; Aplicacoes financeiras avaliadas a valor [...]; Apl fi aval custo amo CP; Creditos Operacionais; Seguros e resseguros; Previdencia complementar; Capitalizacao; Outras operacoes; Titulos e Cred a Receber; Outros Ativos CP; Emprest e dep compulsor; Despesas pagas antecip; Desp de Comerc Diferidas; Outros ativos circulante; Atvs naocor mant p/venda; Operacoes Descon CP; Outros Ativos; Ativo nao circulante; Realizavel LP; Aplicacao financeira avaliada a valor justo [...]; Aplicacoes financeiras avaliadas a valor [...]; Titulos designados a valor justo LP; Outros; Aplicacoes financeiras avaliadas a valor [...]; Aplicacao financeira avaliada a custo am[ortizado]; Creditos das operacoes; Titulos e Cred a Receber; Outros Ativos LP; Empr e depos compulsor; Despesas antecipadas; Desp de comercializ dif; Impostos Diferidos; Outros ativos nao circul; Atv ncor mant p/venda LP; Operacoes Descontin LP; Investimentos; Inv em subsid e outros; Inv em coligadas no pais; Inves em colig no exteri; Inves em control no pais; Inves em control no exte; Participacoes em controladas em conjunto [pais]; Participacoes em controladas em conjunto [exterior]; Outros investimentos; Propriedades p/ investim; Imobilizado; Em operacao; Arrendado; Imobilizacoes em Curso; Intangiveis liquido; Intangiveis; Goodwill
##### Passivo
Passivo e patrimonio liq; Passivo Circulante; Debitos Diversos a Pagar; Debitos Operacionais; Seguros e resseguros; Previdencia complementar; Capitalizacao; Outras operacoes; Depositos de terceiros; Provisoes tecnicas; Seguros e resseguros; Previdencia complementar; Capitalizacao; Outras provisoes; Outros Passivos CP; Pa s/at ncor a ve+des CP; Pas s/ ativ ncor a ve CP; Pas s/ativ oper desco CP; Passivo nao circulante; Exigivel LP; Contas a pagar; Debitos das operacoes; Provisoes tecnicas; Seguros e resseguros; Previdencia complementar; Capitalizacao; Outras provisoes; Outros Passivos; Impostos Diferidos LP; Pa s/at ncor a ve+des LP; Pas s/ ativ ncor a ve LP; Pas s/ativ oper desco LP; Lucros e receit a apropr; Lucros a apropriar; Receitas a apropriar; Subvenc de invest a apro; Adiant p fut aum de cap; Patrim liq consolidado; Part acionistas minorit; Patrimonio liquido; Capital social; Reservas de Capital; Agio na emissao de acoes; Res esp de agio na incor; Alien de bonus de subscr; Opcoes outorgadas; Acoes em tesour (re cap); Adiant p fut aum de cap; Outros; Reservas de Reavaliacao; Ativos Proprios; Ativos de Contr/Colig; Reserva de Lucros; Reserva Legal; Reserva Estatutaria; Reserva p/ Contingencias; Reservas de Luc a Realz; Resv de Retencao de Luc; Resv Esp p/ Div nao Dist; Reserva de incen fiscais; Dividendo adicional prop; Acoes em tesour (re luc); Lucros acumulados; Ajustes de aval patrimon; Ajustes acumul de conver; Outr result abrangentes
##### Dem result
Meses; Origem dos dados; Receitas das operacoes; Operacoes de seguros; Premios de seguro ganhos; Outr receitas de seguros; Operacoes de resseguros; Premios de ressegur ganh; Outr receitas resseguros; Oper de previdencia comp; Rendas de contrib retid; Variacoes das prov tec; Outr rec de previd compl; Operac de capitalizacao; Rec liq com tit de capit; Variacoes das prov tec; Out rec de capitalizacao; Sinist e desp das operac; Operacoes de seguros; Sinistros retidos; Despesas de comercializ; Outr despesas de seguros; Operacoes de resseguros; Sinistros retidos; Despesas de comercializ; Outr desp de resseguros; Oper de previdencia comp; Desp com benef e resgat; Despesas de comercializa; Out desp de previd compl; Operac de capitalizacao; Desp com resgates e sort; Despesas de comercializ; Out desp de op de capita; Lucro Bruto; Despesas administrativ; Desp com pessoal proprio; Desp com servic de terc; Desp com localiz e func; Desp com public e propag; Despesas com tributos; Despesas com publicacoes; Desp com donat e contrib; Outras desp administrat; Outras rec(desp)operac; Equivalenc patrimonial; Rec de equivalenc patrim; Perda em equivalenc patr; Lucro antes jur&imp EBIT; Resultado financeiro; Receitas Financeiras; Despesas Financeiras; LAIR; Imp renda e contrib soc; Provisao impost de rend; IR Diferido; Lucro oper continuadas; Operac descontinuadas; Lu ou prej liq oper desc; Ga ou pe liq s/atv op de; Lucro Consolidado; Partic acion minoritar; Lucro liquido
##### Flx caixa
Meses; Origem dos dados; Caixa gerado por operac; Caixa gerado nas operac; Redu(aum) em ativ e pass; Out Itens do Flx Cx Oper; Caixa gerado por invest; Caixa gerado por financ; Dividendos pagos; Cx gerado(aplic) out fin; Efeito Cambial; Variac liquida de caixa
##### DVA
Origem dos dados; Receitas; Receitas com operacoes de seguros; Receitas operacoes previdencia complementar; Rendas com taxas de gestao e outras ta[xas]; Outras; Provisao/Reversao de creditos liquidac[ao duvidosa]; Variacoes das provisoes tecnicas; Operacoes de seguros; Operacoes de previdencia; Outras; Receita operacional liquida; Beneficios e sinistros; Sinistros; Variacao em provisao sinistro ocorrido [...]; Despesas com beneficios e resgates; Variacao provisao evento ocorrido [...]; Outros; Insumos adquiridos de terceiros; Materiais, energia e outros; Servicos terceiros comissoes liquidas; Variacao despesas comercializacao difer[idas]; Perda/Recuperacao de valores ativos; Outros; Valor adicionado bruto; Retencoes; Depreciacao, amortizacao e exaustao; Outras; Valor adicionado liquido produzido; Valor adicionado recebido/cedido em tra[nsferencia]; Receitas financeiras; Resultado de equivalencia patrimonial; Resultado operacoes resseguros cedido[s]; (... trecho de distribuicao nao renderizado na leitura, analogo ao Ind&ComBr ...); Remuneracao de capital de terceiros; Juros; Alugueis; Outros; Remuneracao de capitais proprios; Juros sobre o capital proprio; Dividendos; Lucros retidos/Prejuizo do periodo; Participacao nao controladores nos lucros; Outros

#### Insur Bra — BLOCO 2 (plano antigo): SÓ tem DOAR (sem Ativo/Passivo/Dem result antigos na árvore)
##### DOAR
Meses; Origem dos dados; Tot de Recursos Obtidos; Das Operacoes; Lucro Liquido; Itens q nao Afet CapCir; Deprec, amort e exaust; Variacoes Monetar LP; Provis Itens nao Circ; Venda de ativos fixos; Amort Desag/Agio; Ganhos part societ diver; Equivalencia Patrimon; Ajustes de exerc anter; Credito Tribut a Recup; Imposto Renda Diferido; Mutuo c/Control/Coligada; Provis Perdas em Invest; Gan(perd) dos minoritar; Provisoes diversas; Outros fluxos operacion; Integralizacao de capit; De Terceiros; Venda/Baixa Bens Permane; Dividendos recebidos; Incentivos Fiscais; Aumento do Passivo LP; Reducao do Realiz LP; Cap Circ Incor Cont/Coli; Transf Perm para Circ; Aumto de Acoes Tesour; Financmtos e Debent; Outras Origens; Tot Recurs Aplicados; Aplic no Ativo Permanent; Aumento invest permanen; Compra de ativos fixos; Aumento do Diferido; Aumento do Realiz LP; Diminuicao de Pasv LP; Dividendos; Transf do Circ p/ Perm; Adiant p Comp de Acoes; Aquis acoes proprias; Controladas/Incorporadas; Incorporacoes; Particip Minoritarias; Outros Recursos Aplic; Aumento Cap de Giro

#### Insur Bra — comum ao fim
Qtd acoes; Diversos: Data do Balanco; Data da Moeda; Data de divulgacao (desta apresentacao); Ultimo processamento feito pela Economatica; Indice usado para gerar valores de 3 e 12 meses; Formato do balanco; Metodo Contabil; Consolidado; Reclassif (inibe subtrac); Moeda dos Balanços

#### Todos os formatos de balancos
Não é um formato: é o catálogo-união de TODOS os itens de TODOS os formatos de todos os países (ex.: Futuros, Swaps, faixas de vencimento "Até 30 dias"/"De 31 a 60 dias", "Carteira comercial (etapa 1)", "Creditos adquiridos do INFONAVIT" do México, "Indust Saudi Arabia"...). Milhares de linhas, ordenadas por grupo (Ativo, Passivo...). Nenhum item novo para empresas brasileiras: o mesmo atributo aparece também dentro de Ind&ComBr / Banco Bra / Insur Bra. Não deve ser usado como fonte de seleção.

#### Nomes em inglês (termo da árvore com o Add-in em "English") — Ind&ComBr
Obs.: nome da árvore ≠ necessariamente o texto exato da fórmula. Teste real: "Lucro liquido" em Principais itens inseriu "Net Income"; a busca mostra variantes com sufixo ("Net income (Inc Stmt)", "Net income (Cash Flow)", "Net income (SUFS)"). O texto exato de cada atributo deve ser capturado inserindo-o numa célula ("Select attribute").

##### Bloco IFRS
Misc: Accounting Method; Link to finan stat notes
Assets: Total assets; Current Assets; Cash and cash equivalent; Investments (= Aplicacoes financeiras CP); Fi ast valu at fa val ST; ...; Accounts receivable ST; Accounts receivable net; Other account receiv ST; Inventories; Biological assets ST; Recoverable Taxes ST; Impuesto cor a recuperar; Prepaid expenses ST; Other current assets; Noncur held-for-sale ast; Discontinued ops ST; Other Assets; Noncurrent assets; Assets LT; ...; Receivables LT; Other receivables LT; Noncurrent inventories; Biological assets LT; Deferred Taxes ST; Inc tax & soc cont defer; Prepaid expenses; Recevabl related parties; ...; Investments (= Investimentos LP — MESMO NOME do CP!); Inv in subs and others; Inv in associated compan; Invest in subsidiaries; Interest in joint ventur; Oth invest in relat comp; Investment property; Property plant and equipment; In operation; Leased; Inmobilizaciones enCurso; Intangibles net; Intangible; Concession arrangements LT; Goodwill
Liabilities: Liabilities and equity; Current Liabilities; Emplo & social relat lia; ...; Accounts payable current; Taxes payable; ...; Total short-term debt; Debt ST; Debt in local curr ST; Debt in foreig curr ST; Debentures ST; Finance lease obligation; Other obligations ST; Related party liabil ST; ...; Dividends Due ST; Minim mandat divid payab; Share-based payment ST; Provisions ST; ...; Non current liability; Total debt Long Term; Debt LT; Debt in local curr LT; Debt in foreig curr LT; Total Bonds LT; Financing Lease LT; Other obligations; ...; Provisons LT; ...; Unearned revenue/profit; Unearned profit; Unearned revenue; Subvenc de invest a apro; Stockholder equity (total); Noncontrolling interests; Stockholders equity (parent); Issued capital; Capital Reserves; Share premium; ...; Treasury shares (cap re); Prov for future cap incr; Revaluation Reserves; Earnings Reserve; Legal Reserve; Statutory Reserve; Reserve for Contingenc; Unrealized Earnings; Retained earnings reserv; Unpaid dividend reserves; ...; Treasury shares (ear re); Retained earnings; Ajustes de aval patrimon; Ajustes acumul de conver; Other comprehen income
Inc Stmt: Period type (months); Source of data; Net operating revenues; Cost of goods sold; Gross profit; Oper exp (income); Sales Expenses; Administrative expense; Impairment; Other oper revenues; Other Operat Expenses; Net equity income; Profit loss from operating activities (= EBIT); Net financial income; Finance income; Finance costs; Profit loss before tax; Income tax & social cont; Income tax expense continuing operations; Deferred Income Tax; Profit loss from continuing operations; Profit loss from discontinued operations; Net prof or loss disc op; Net ga or lo on as di op; Consolidated net income; Profit loss attributable to noncontrolling interests; Net income
Cash Flow: Period type (months); Source of data; Cash flows from used in operating activities; Cash generated fr oper; Net income; Deprec, amortiz & deplet; Los(gain) FX & monet chg; Los(gain) sale perm asst; Sold asset value(net dep; Los(gain) equity of subs; Deferred taxes; Gain(los) of minority in; Other non cash exp(inc); Decr(incr) assets & liab; Decr(incr) receivables; Decr(incr) inventories; Decr(incr) other assets; Incr(decr) suppliers; Incr(decr) taxes; Incr(decr) other liabil; Oth Oper Cash Flow Items; Tot Cash from Inv Activ; Net purc of perman asset; Purchase of perman inves; Purchase fix & dif asset; Sale of permanent asset; Dividends from unconsol; Net sale (acquis) of inv; Oth inv cash flow items; Cash flows from used in financing activiti[es]; Proceeds(repaym) of debt; Proceeds from debt; Repayment of debt; Proc from (repur) equity; Proc from issu of equity; Paym for repur of equity; Dividends paid classified as financing act[ivities]; Oth Fin Cash Flow Items; Effect of exchange rate changes on cash; Other changes; Increase decrease in cash and cash equ[ivalents]
DVA: Source of data; Revenues; Sales of goods, products and services; ... (não usado)

##### Bloco antigo (pré-IFRS)
Misc: Accounting Method
Assets: Total assets; Current Assets; Cash & ST Investments (= Disponivel e Inv CP); Goodwill(?); Accounts receivable net; Various credits; Marketable Securities; Other Credits ST; Inventories; Other Assets ST; Noncurrent assets; Assets LT; Commercial Credits LT; Noncurrent receivable from subsidiaries; From associated compans; From subsidiaries; From oth related parties; Other Assets LT; Permanent Assets; Inv in subs and others; Inv in associated co's; Inv in assoc cos-goodwil; Invest in Subsidiaries; Inv in subsid - goodwill; Other Investments; Others; Property plant and equipment; Intangibles & goodwill; Deferred Charges
Liabilities: Liabilities and equity; Current Liabilities; Debt ST; Debentures ST; Accounts payable current; Due Taxes ST; Dividends Due ST; Provisions ST; Due to subsidiaries current; Other ST Liabilit; Non current liability; Noncurrent liabilities; Debt LT; Total Bonds LT; Provisons LT; Due to Subsidiaries noncurrent; Prov for future cap incr; Other LT Liabilities; Deferred Income; Noncontrolling interests; Stockholders equity (parent); Issued capital; Capital Reserves; Revaluation Reserves; Parent Co Assets; Subsidiaries' Assets; Earnings Reserve; Legal Reserve; Statutory Reserve; Reserve for Contingenc; Unrealized Earnings; Retained earnings reserv; Unpaid dividend reserves; Other reserves; Ajustes de aval patrimon; Adjustments securities; Ajustes acumul de conver; Ajustes de comb de negoc; Retained earnings; Prov for future cap incr; Debt Foreign Currency
Inc Stmt: Period type (months); Source of data; Gross Operating Revenue; Sales Taxes; Net operating revenues; Cost of goods sold; Gross profit; Operating expenses; Sales Expenses; Administrative expense; Other operat incm(expns); Other operating income; Other operating expenses; Operating profit (old) (= EBIT antigo); Net Financ Income (old); Finance income; Fin Exp & Interest on Eq; Finance costs; Interest on Equity; Net equity income; Operating + Other Inc (= Lucro Operacional, após resultado financeiro); Net Non Operating Inc; Non Operating Income; Non Operating Expenses; Profit loss before tax; Income tax expense continuing operation[s]; Deferred Income Tax; Direc/Statutory Partic; Statutory Participation; Statutory Contributions; Rev Interest on Equity; Profit loss attributable to noncontrolling interests; Net income
SUFS (DOAR): Period type (months); Source of data; Total Funds Obtained; From Operations; Net income; Items not Affectg Wo Cap; Deprec, amort & deplet; Monetary Variations LT; ...; Dividends; ...; Increase in Working Cap

##### Comum
Num Shares
Misc: Financial Statement Date; Currency Date; Filed as of date (this publication); Date of last ammendment made by Economatica; Index used to generate values of 3 and 12 months; Fin statement format; Accounting Method; Consolidated; Reestat (inhibit subtrac); Fin Statement Currency

#### Formatos a que pertencem (painel "o item selecionado pertence aos formatos abaixo")
- Filed as of date (this publication): Ind&ComBr, Bank Bra, Insur Bra (+ Inf&Cri, Inf&Cra, US...)
- Net income (Inc Stmt): Ind&ComBr, Bank Bra, Insur Bra (+ US...)
- Lucro liquido (Principais itens, fórmula "Net Income"): Ind&ComBr, Banco Bra, Insur Bra, US Indust, US Banks, US Insur...
- Profit loss from operating activities (EBIT): Ind&ComBr, Insur Bra, US... — NÃO Bank Bra
- "(12m) ..." (Net income, Net revenues, Consol net income, Cont int in net in, Oper deprec & amor): só Ind2 Mexico — irrelevante

## 7. Indicadores financeiros

**(a) O que a Economatica fornece.** Indicadores calculados pela própria
Economatica a partir dos demonstrativos, sem preço (nº99): dados por ação,
estrutura de capital, liquidez, ciclo, rentabilidade e outros. As árvores
`Ind&ComBr`, `Banco Bra` e `Insur Bra` usam **o mesmo termo** para o mesmo
indicador: 63 aparecem em `Ind&ComBr`, 4 só em `Banco Bra`, e `Insur Bra` não
tem indicador exclusivo (7.1). São **67 termos** (7.3).

**(b) O que o projeto extrai, e por quê.** **Os 67** (pecar por excesso).
São indicadores prontos da Economatica: servem de **conferência cruzada** das
métricas que o motor calcula com os demonstrativos (seção 6) e de **sinais
alternativos** (ROIC, margens, giros, alavancagem, ciclo) sem nova rodada de
extração. Período (3º argumento), pela coluna "Período" da 7.3:

- os **46 indicadores de resultado** (`12m`) são pedidos em `"12m"` (TTM)
  **e** em `"3m"` (trimestre) — nunca sem período, que devolveria o valor
  "no exercício", não TTM (1.5);
- os **21 indicadores de balanço** (`sem`) vão sem período — com período dão
  o erro 20305.

O `"3m"` nunca foi testado: antes da extração, o notebook gera um arquivo de
teste de validação (7.5) e só gera os arquivos definitivos com as
combinações que o teste aprovar. O formato da empresa (`Format`:
`Ind&ComBr`/`Banco Bra`/`Insur Bra`) vem na base; indicador inexistente para
o formato fica `NaN`, nunca zero.

**(c) Fórmulas** (série trimestral desde 1986; `"D-0"` só funciona em série —
1.3):

```
resultado:  =ECONOMATICA(B2,"EPS","12m","D-0","1986-01-01","q")
            =ECONOMATICA(B2,"EPS","3m","D-0","1986-01-01","q")
balanço:    =ECONOMATICA(B2,"BVperShare",,"D-0","1986-01-01","q")
individual: as mesmas + ,,,,,,"<OPCIONAL_INDIVIDUAL>" no 12º argumento (1.6)
```

**(d) Notebook e saída.** `_extrair_indicadores_financeiros_economatica.ipynb`
→ `data/indicadores_financeiros_economatica/`:

```
data/indicadores_financeiros_economatica/
├── teste_validacao/     # 6 .xlsx do teste de validação (1 por ticker de teste, 7.5)
├── atributos/           # 00_dados_por_acao, 01_estrutura_capital, 02_liquidez, 03_ciclo,
│                        # 04_rentabilidade, 05_outros, 06_so_banco; em cada uma, 1 pasta por atributo:
│                        # <nº>_<termo sanitizado>/<termo sanitizado>[__<período>]__<variante>_particao<n>.xlsx
├── indicadores_financeiros_longo.parquet, indicadores_financeiros_largo.parquet/.csv
├── relatorio_*.csv, leitura_por_bloco.parquet, teste_validacao_resultado.csv
├── manifest.json        # universo, atributos, hash, mapa termo exato <-> pasta <-> arquivos
└── historico.jsonl
```

O nome de pasta/arquivo usa o termo **sanitizado** (os termos têm `/`, `$`,
`%`, `(`, `)`, `+`, `&`, `.` e espaços); o termo exato fica no manifest e na
célula `A1` de cada arquivo.

### 7.1 Como os termos foram capturados e testados (28/09/2026)

- Cada termo foi inserido numa célula pelo botão "Selecionar atributo" do Add-in (árvore: indicadores →
  indicadores financeiros / indicadores de mercado → Ind&ComBr / Banco Bra / Insur Bra) e **lido do
  .xlsx salvo com openpyxl** (não da tela — elimina a ambiguidade `I`×`l`).
- Depois, cada termo foi testado com fórmula real. A coluna "teste" mostra o valor devolvido:
  PETR4 em 2026-06-30 (ITUB4 para os de banco); `NP:` = só funcionou **sem** período.
- **Formatos** (painel "o item selecionado pertence aos formatos abaixo"): os itens das árvores de
  Banco Bra e Insur Bra usam **o mesmo termo** do Ind&ComBr (conferido em `EPS`, `BVperShare`,
  `Liab/Asset`, `Liab/StkhEq`: formatos Ind&ComBr, Banco Bra, Insur Bra e de outros países). Só 4
  indicadores são exclusivos de banco (últimas 4 linhas da tabela financeira). Insur Bra não tem
  nenhum indicador exclusivo. A coluna "formatos" diz em que árvore brasileira o item aparece; para
  empresa de outro formato a Economatica devolve vazio/`-`/erro → `NaN`.
- Rótulo PT = texto da árvore do Add-in em português (sem acento, como aparece; abreviações podem
  divergir levemente — o que vale é o termo).

### 7.2 Regras de fórmula descobertas no teste (valem para os 2 notebooks de indicadores)

1. **Indicadores financeiros não aceitam `"D-0"` em fórmula pontual**: `=ECONOMATICA("PETR4";"EPS";;"D-0")`
   → erro `15411: Invalid "Date": D-0`. Em **série** `"D-0"` funciona normalmente:
   `=ECONOMATICA("PETR4";"EPS";"12m";"D-0";"2024-01-01";"q")` devolve a série trimestral.
   Pontual só com data explícita (`"2026-06-30"`). Os notebooks usam série — sem impacto.
2. **Período (3º argumento) dos indicadores financeiros**:
   - **Sem período** o Add-in devolve o indicador **"no exercício"** (acumulado do ano — cabeçalho
     `RenPat(fim) no exercício consolid:sim*`), que NÃO é TTM. Para indicador de resultado é preciso
     pedir `"12m"` explicitamente (cabeçalho passa a `... de 12 meses ...`).
   - Indicador que só usa balanço (estoque) **recusa** período: erro `20305: "Attribute period" is ...`
     (não se aplica). Esses vão **sem** período (coluna "período" = `sem`).
   - `"3m"` não foi testado — o notebook deve validar no arquivo de teste (7.5).
3. **Indicadores de mercado**: pontual com `"D-0"` funciona (`=ECONOMATICA("PETR4";"P/E";;"D-0")` = 4,637);
   série diária funciona (`=ECONOMATICA("PETR4";"P/E";;"D-0";"2026-09-01";"d")`). Sem período o
   cabeçalho já é `P/L Em moeda orig de 12 meses consolid:sim*` — TTM e consolidado são o padrão.
4. Dados por ação saem **ajustados por proventos** (cabeçalho do LPA: `... ajust p/ prov`; decisão nº99:
   a quantidade de ações é sempre ajustada).
5. Todos os cabeçalhos trazem `consolid:sim*` — mesmo padrão dos demonstrativos (decisão nº125).

### 7.3 Termos (67 — 63 Ind&ComBr + 4 só de banco)

Tabela da captura de 28/09/2026, com a coluna **Subpasta** (pasta em
`atributos/`, derivada do grupo; os 4 de banco vão para `06_so_banco`). A
coluna "Teste" é o valor devolvido na captura (PETR4 em 2026-06-30; ITUB4
para os de banco; `NP:` = só funcionou **sem** período).

<!-- catalogo:indicadores_financeiros:inicio -->
| # | Termo exato da fórmula | Rótulo PT (árvore) | Grupo | Subpasta | Formatos | Período | Teste |
|---|---|---|---|---|---|---|---|
| 1 | `EPS` | LPA Lucro por Acao $ | Dados por acao | `00_dados_por_acao` | Ind, Banco, Seg | 12m | 10.35 |
| 2 | `BVperShare` | VPA Valor Patr por Acao $ | Dados por acao | `00_dados_por_acao` | Ind, Banco, Seg | sem | NP:37,315538224 |
| 3 | `Sales/Share` | Vendas por Acao $ | Dados por acao | `00_dados_por_acao` | Ind | 12m | 42.56 |
| 4 | `EBITDA/Share` | EBITDA por Acao $ | Dados por acao | `00_dados_por_acao` | Ind | 12m | 21.21 |
| 5 | `TtNetDebt` | Divida Liquida Total $ | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:312769000000 |
| 6 | `TtDebtGr` | Divida Bruta Total $ | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:366533000000 |
| 7 | `DebtGr/Assets` | Div Bruta / Ativo Tot % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:28,6573538 |
| 8 | `DebtGr/StkEq` | Div Bruta / Pat Liq % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:76,067231983 |
| 9 | `NetDebt/StckhEq` | Div Liq / Pat Liq % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:64,909495407 |
| 10 | `Cap Str (Stk Eq)` | Estr Cap (D/D+PL) % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:43,249599107 |
| 11 | `EBIT/DebtGr` | EBIT / Div Bruta % | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 50.68 |
| 12 | `EBIT/Net Debt` | EBIT / Div Liq % | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 59.39 |
| 13 | `EBIT/GrossIntExp` | EBIT / Desp Fin Bruta x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 14.14 |
| 14 | `EBIT/NetIntExp` | EBIT / Desp Fin Liq x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | -38.25 |
| 15 | `GrDebt/Ebitda` | Div Bruta / EBITDA x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 1.341 |
| 16 | `NetDebt/Ebitda` | Div Liq / EBITDA x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 1.144 |
| 17 | `Ebitda/IntExp` | EBITDA / Desp Fin x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 20.81 |
| 18 | `DebtST/DebtTt` | Div CP / Div Tot % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:16,503288926 |
| 19 | `Liab/Asset` | Exigivel Tt / Ativo Tt % | Estrutura de capital | `01_estrutura_capital` | Ind, Banco, Seg | sem | NP:62,326282878 |
| 20 | `Liab/StkhEq` | Exigivel Tt / Pat Liq % | Estrutura de capital | `01_estrutura_capital` | Ind, Banco, Seg | sem | NP:165,4370411 |
| 21 | `Liab/Sales` | Exigivel Tt / Vendas % | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 145.3 |
| 22 | `FixAsset/StkEq` | Ativo Fixo / Pat Liq % | Estrutura de capital | `01_estrutura_capital` | Ind, Banco, Seg | sem | NP:199,49299995 |
| 23 | `Invest/StkhEq` | Investimentos / Pat Liq % | Estrutura de capital | `01_estrutura_capital` | Ind, Seg | sem | erro em 2026-06-30; ITSA4: serie sem periodo OK (Inv / PL); 12m nao testado |
| 24 | `NetDebt/FCF` | Div Liq / Flx Cx Livre x | Estrutura de capital | `01_estrutura_capital` | Ind | 12m | 2.906 |
| 25 | `DebtLT/DebtTt` | Div LP / Div Tot % | Estrutura de capital | `01_estrutura_capital` | Ind | sem | NP:83,496711074 |
| 26 | `LiquidRatio` | Liquidez Geral x | Liquidez | `02_liquidez` | Ind, Banco | sem | NP:0,37661337364 |
| 27 | `CurrRatio` | Liquidez Corrente x | Liquidez | `02_liquidez` | Ind, Banco | sem | NP:0,85443728911 |
| 28 | `QuickRatio` | Liquidez Seca x | Liquidez | `02_liquidez` | Ind | sem | NP:0,57706812518 |
| 29 | `WorkCap` | Capital de Giro $ | Liquidez | `02_liquidez` | Ind | sem | NP:-26401000000 |
| 30 | `CapitalEmpl` | Capital Empregado $ | Liquidez | `02_liquidez` | Ind | sem | NP:1158137000000 |
| 31 | `InventTurn` | Prazo Medio Estoques (dias) | Ciclo | `03_ciclo` | Ind | 12m | 66.83 |
| 32 | `SupplierTurn` | Prazo Medio Fornecedores (dias) | Ciclo | `03_ciclo` | Ind | 12m | 45.51 |
| 33 | `ReceivabTurn` | Prazo Medio Recebimento (dias) | Ciclo | `03_ciclo` | Ind | 12m | 21.24 |
| 34 | `FinancTurn` | Ciclo Financeiro (dias) | Ciclo | `03_ciclo` | Ind | 12m | 42.57 |
| 35 | `OperatTurn` | Ciclo Operacional (dias) | Ciclo | `03_ciclo` | Ind | 12m | 88.08 |
| 36 | `EBITDA` | EBITDA $ | Rentabilidade | `04_rentabilidade` | Ind | 12m | 2.733e+11 |
| 37 | `Consol. payout` | Payout Consolidado % | Rentabilidade | `04_rentabilidade` | Ind, Seg | 12m | 28.9 |
| 38 | `Contr. payout` | Payout Controladora % | Rentabilidade | `04_rentabilidade` | Ind, Seg | 12m | 28.9 |
| 39 | `Pretax+NetFinExp` | LAIR + Desp Fin Liq $ | Rentabilidade | `04_rentabilidade` | Ind, Seg | 12m | 1.857e+11 |
| 40 | `AssetsTurn` | Giro do Ativo x | Rentabilidade | `04_rentabilidade` | Ind, Banco | 12m | 0.4288 |
| 41 | `EquityTurn` | Giro do Pat Liq x | Rentabilidade | `04_rentabilidade` | Ind, Banco | 12m | 1.138 |
| 42 | `GrossMargin` | Margem Bruta % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 50.6 |
| 43 | `EBITMargin` | Margem EBIT % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 33.86 |
| 44 | `Net Margin` | Margem Liquida % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 24.39 |
| 45 | `EbitdaMargin` | Margem EBITDA % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 49.83 |
| 46 | `ROA` | ROA Rentab do Ativo % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 10.46 |
| 47 | `ROE (end)` | ROE Rent Pat (pat final) % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 27.76 |
| 48 | `ROE (avg)` | ROE Rent Pat (pat medio) % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 30.27 |
| 49 | `ROE (start)` | ROE Rent Pat (pat inic) % | Rentabilidade | `04_rentabilidade` | Ind, Banco, Seg | 12m | 33.29 |
| 50 | `ROIC (IC end) %` | ROIC (cap invest final) % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 11.1 |
| 51 | `ROIC (avg IC) %` | ROIC (cap invest medio) % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 11.61 |
| 52 | `ROIC (start IC)%` | ROIC (cap invest inicial) % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 12.16 |
| 53 | `Invest Cap $` | Invested Capital $ | Rentabilidade | `04_rentabilidade` | Ind | sem | NP:1104373000000 |
| 54 | `RetInvSubs` | Rentab Invest Subsid % | Rentabilidade | `04_rentabilidade` | Ind, Seg | 12m | erro em 2026-06-30; serie aceita 12m (cabecalho 'ReInSu de 12 meses'), mas vazia para ITSA4 e VALE3 |
| 55 | `FinanLever` | Alavancagem Financ x | Rentabilidade | `04_rentabilidade` | Ind, Seg | 12m | 2.561 |
| 56 | `OperLever` | Alavancagem Operac x | Rentabilidade | `04_rentabilidade` | Ind | 12m | 1.183 |
| 57 | `FCFMargin` | Margem fluxo cxa livre % | Rentabilidade | `04_rentabilidade` | Ind | 12m | 19.62 |
| 58 | `Capex` | Capex (incl invest) $ | Outros | `05_outros` | Ind | 12m | 1.067e+11 |
| 59 | `Depr & Amor` | Depreciacao e amortiz $ | Outros | `05_outros` | Ind | 12m | 8.758e+10 |
| 60 | `Capex(+inv)/Dep` | Capex (inc inv) / Deprec % | Outros | `05_outros` | Ind | 12m | 121.9 |
| 61 | `Dep/FixAst&Int` | Deprec / Imob e Intang % | Outros | `05_outros` | Ind | 12m | 9.664 |
| 62 | `FCF` | Fluxo de caixa livre $ | Outros | `05_outros` | Ind | 12m | 1.076e+11 |
| 63 | `FCFCo` | Flx caixa livre firma $ | Outros | `05_outros` | Ind | 12m | 8.652e+10 |
| 64 | `CurDep/TotDep` | Dep a Vista / Dep Tot % | Estrutura de capital (so banco) | `06_so_banco` | Banco | sem | erro em 2026-06-30; ITUB4: serie sem periodo OK so ate ~2020 (DpV/DT) |
| 65 | `OnlendST+LT/Liab` | Repasses CP+LP / Pasv % | Estrutura de capital (so banco) | `06_so_banco` | Banco | sem | erro em 2026-06-30; ITUB4: serie sem periodo OK desde 2015 (ReCL/P) |
| 66 | `Depos/Reven` | Giro Depositos x | Rentabilidade (so banco) | `06_so_banco` | Banco | 12m | erro em 2026-06-30; ITUB4: serie 12m OK desde 2015 (GiroDp de 12 meses) |
| 67 | `CurDep/InFiOp` | Dep Vista / Rec Op Fin % | Rentabilidade (so banco) | `06_so_banco` | Banco | 12m | 34.09 |
<!-- catalogo:indicadores_financeiros:fim -->

### 7.4 Observações da captura
- `Invest Cap $` tem o `$` no próprio termo; `ROIC (start IC)%` não tem espaço antes do `%` (os outros
  2 ROIC têm) — copiar exatamente.
- `Consol. payout` e `Contr. payout` deram o mesmo valor para PETR4 (esperado quando não há minoritário
  relevante).
- `RetInvSubs` (rentabilidade de investimentos em subsidiárias) e os 4 de banco têm cobertura curta
  (`CurDep/TotDep` só até ~2020 para ITUB4) — extrair mesmo assim (pecar por excesso); a cobertura real
  sai do relatório do notebook.
- `EBITDA`, `Capex`, `Depr & Amor`, `FCF`, `FCFCo`, `TtNetDebt`, `TtDebtGr`, `WorkCap`, `CapitalEmpl`,
  `Invest Cap $`, `Pretax+NetFinExp` são valores em moeda (não razões) — em R$ unitários (PETR4:
  EBITDA 12m = 2,73e11).
- Esses indicadores são **calculados pela Economatica** a partir dos demonstrativos: servem como
  conferência cruzada das métricas que o motor calcula com `demonstrativos_financeiros` e como sinais
  alternativos. Point-in-time: indicador financeiro é indexado pela data do balanço (alinhar pela
  `FiAODa`/data de divulgação dos demonstrativos, nunca pela data do trimestre); indicador de
  mercado usa "o demonstrativo imediatamente anterior" (decisão nº99) **pela data do balanço** —
  medido na auditoria da seção 8.3 (95% dos trimestres): viés de antecipação, só conferência.

### 7.5 Teste de validação do período

Arquivos em `data/indicadores_financeiros_economatica/teste_validacao/`, 1
por ticker de teste — `PETR4`, `VALE3`, `WEGE3` (industriais), `ITUB4`
(banco), `BBSE3` (seguradora/holding) e `ITSA4` (holding) —, cada um com os
67 termos × {`12m`, `3m`, sem período} = 201 fórmulas, no mesmo layout dos
arquivos definitivos (o script de automação os calcula). Com 1 arquivo por
ticker, mesmo que o `3m` falhe em todos os termos, o pior caso previsto é 88
das 201 âncoras com erro (21 de balanço × 2 períodos + 46 × `3m` = 44%),
abaixo do limite de 50% acima do qual o script não salva (nº128).

Cada combinação termo × período é classificada sobre os 6 tickers:

| Classe | Critério |
|---|---|
| `OK` | a fórmula foi aceita e ao menos 1 ticker tem valor |
| `SEM_DADO` | aceita (sem erro), mas nenhum dos 6 tickers tem valor |
| `ERRO_PERIODO` | erro em todos os tickers, e outro período do mesmo termo foi aceito (ou o erro cita `20305`/"period") |
| `ERRO_TERMO` | erro em todos os tickers e em todos os períodos |
| `NAO_CALCULADO` | arquivo do teste ainda sem cálculo |

Entram na extração definitiva: o período da coluna "Período" (`12m` ou sem)
quando `OK` ou `SEM_DADO` (ex. `RetInvSubs`, vazio para ITSA4 e VALE3 na
captura, fica por excesso); o `3m` dos 46 de resultado só quando `OK`.
Indicador de resultado nunca entra sem período, qualquer que seja o teste.

**Resultado** (29/09/2026, `teste_validacao_resultado.csv`; decisão nº135):
201 combinações, os 6 tickers aceitos em todas as que passaram.

| Período | `OK` | `ERRO_PERIODO` | Entra |
|---|---|---|---|
| `12m` | 46 (os 46 de resultado) | 21 (os 21 de balanço — erro `20305`) | os 46 |
| `3m` | 46 (os 46 de resultado) | 21 (idem) | os 46 |
| sem período | 67 | 0 | só os 21 de balanço (resultado sem período = "no exercício", nunca entra) |

Nenhum `SEM_DADO`, `ERRO_TERMO` nem `NAO_CALCULADO`: os 67 termos existem e o
`3m` funciona em todos os indicadores de resultado. Entram **113 séries**
(46 × 2 + 21) → 226 arquivos. Os dados por ação (`EPS`, `BVperShare`...)
vêm **reexpressos na base de ações de hoje** (ajustados retroativamente por
desdobramento/bonificação/grupamento posteriores — medido na decisão nº142):
combinar só com preço ajustado na mesma base, nunca com preço bruto nem com
`QTD_ACOES`.

### 7.6 Point-in-time

A série vem indexada pela data do balanço (fim do trimestre, `DATA_BALANCO`),
não pela data de divulgação. O motor alinha cada valor pela `FiAODa` do mesmo
ticker × trimestre nos demonstrativos (6.5.4), que só existe de 2010 em
diante (nº130) — antes disso, a defasagem assumida é decisão do motor.

## 8. Indicadores de mercado

**(a) O que a Economatica fornece.** Indicadores que usam os demonstrativos
**e o preço** (nº99): múltiplos (P/L, P/VPA, PSR, P/EBITDA, P/FCF, EV/EBITDA,
EV/EBIT, EV/Vendas), rendimentos (L/P, FCF/valor de mercado), valor de
mercado, EV e estrutura de capital a mercado — **15 termos**, todos com valor
no teste (8.2).

**(b) O que o projeto extrai, e por quê.** Os 15, **sem período** (o padrão
já é 12 meses e consolidado — regra 3 da 7.2), em série **mensal** (fim de
mês, mesma cadência de Cotações — nº94); `PERIODICIDADE` é configurável
(`"d"` funciona, com mais linhas por arquivo). Servem de conferência dos
múltiplos que o motor calcula (preço × quantidade de ações × demonstrativos)
e de sinais alternativos. **Não entram em backtest** antes da auditoria
point-in-time (8.3).

**(c) Fórmula:**

```
=ECONOMATICA(B2,"P/E",,"D-0","1986-01-01","m")
individual: + ,,,,,,"<OPCIONAL_INDIVIDUAL>" no 12º argumento (1.6)
```

**(d) Notebook e saída.** `_extrair_indicadores_mercado_economatica.ipynb` →
`data/indicadores_mercado_economatica/atributos/<nº>_<termo sanitizado>/<termo sanitizado>__<variante>_particao<n>.xlsx`
(1 pasta por atributo, 2 partições de tickers); bases
`indicadores_mercado_longo.parquet`, `indicadores_mercado_largo.parquet`/`.csv`
(1 linha por ticker × fim de mês), relatórios, `auditoria_point_in_time.csv`,
`manifest.json` e `historico.jsonl`.

### 8.1 Captura e regras de fórmula

Mesma captura dos indicadores financeiros (7.1). Das regras da 7.2, a 3 é a
dos indicadores de mercado; a 4 (dados por ação ajustados por proventos) e a
5 (`consolid:sim*`) valem para os dois.

### 8.2 Termos (15)

<!-- catalogo:indicadores_mercado:inicio -->
| # | Termo exato da fórmula | Rótulo PT (árvore) | Período | Teste PETR4 (D-0) |
|---|---|---|---|---|
| 1 | `P/E` | Preco / Lucro x | sem (padrão 12m) | 4.637 |
| 2 | `P/BV` | Preco / Valor Patrim x | sem (padrão 12m) | 1.286 |
| 3 | `PSR` | Price Sales Ratio x | sem (padrão 12m) | 1.128 |
| 4 | `P/EBITDA` | Preco / EBITDA x | sem (padrão 12m) | 2.263 |
| 5 | `P/FCF` | Preco / Flx Cx Livre x | sem (padrão 12m) | 5.747 |
| 6 | `E/P` | Lucro / Preco % | sem (padrão 12m) | 21.56 |
| 7 | `MarketCapitaliz` | Valor de Mercado $ | sem (padrão 12m) | 6.561e+11 |
| 8 | `EV` | Enterprise Value $ | sem (padrão 12m) | 9.698e+11 |
| 9 | `Cap Str(Mkt Cap)` | Estr Cap (D/D+Val Merc) % | sem (padrão 12m) | 35.84 |
| 10 | `EV/EBITDA co` | EV/EBITDA da empresa x | sem (padrão 12m) | 3.548 |
| 11 | `EV/EBITDA cls` | EV/EBITDA da classe x | sem (padrão 12m) | 3.411 |
| 12 | `EV/EBIT co` | EV/EBIT da empresa x | sem (padrão 12m) | 5.221 |
| 13 | `EV/EBIT cls` | EV/EBIT da classe x | sem (padrão 12m) | 5.019 |
| 14 | `EV/Sales x` | EV/Vendas x | sem (padrão 12m) | 1.7 |
| 15 | `FCF/Mkt Cap` | Flx cx liv / Val merc % | sem (padrão 12m) | 16.4 |
<!-- catalogo:indicadores_mercado:fim -->

Os 15 aparecem nas árvores de Ind&ComBr; nas árvores de Banco Bra e Insur Bra aparecem P/L, P/VPA,
Lucro/Preço e Valor de Mercado com os mesmos termos. EV, EV/EBITDA, EV/EBIT, EV/Vendas, PSR e os de
fluxo de caixa não se aplicam a banco/seguradora (vazio → `NaN`). `co` = empresa (todas as classes),
`cls` = só a classe do ticker.

### 8.3 Point-in-time — reprovado: só conferência, nunca sinal

O cálculo usa "o demonstrativo imediatamente anterior" (nº99); a pergunta era
se "anterior" pela data de divulgação ou pela data do balanço. Se for pela
data do balanço, o indicador de um mês usa um lucro que ainda não era público
— viés de antecipação. A Seção 13 do notebook mede isso numa amostra de
tickers de classe única (valor de mercado = preço × todas as ações), com 2
fundamentos implícitos que só mudam quando um balanço novo entra no cálculo:
`MarketCapitaliz / P/E` (lucro de 12 meses) e `EV / EV/EBITDA co` (EBITDA de
12 meses). Para cada trimestre de 2010 em diante com `FiAODa` nos
demonstrativos, verifica se o fundamento implícito muda no mês do balanço
(fim do trimestre) ou no 1º fim de mês depois da divulgação.

**Resultado** (29/09/2026, `auditoria_point_in_time_resumo.csv`; decisões
nº136 e nº142): **pela data do balanço — viés de antecipação**.

| Fundamento implícito | Trimestres válidos | Muda no mês do balanço | Muda no mês da divulgação | Sem mudança | Colisões (fora) |
|---|---|---|---|---|---|
| lucro 12m (`MarketCapitaliz / P/E`) | 589 de 725 | 95,2% | 0,2% | 4,4% | 125 |
| EBITDA 12m (`EV / EV/EBITDA co`) | 587 de 725 | 94,9% | 0,0% | 5,1% | 125 |

O indicador de março já usa o balanço de 31/03, divulgado em abril/maio. Os
15 indicadores de mercado ficam **só como conferência**, nunca como sinal de
seleção — nem deslocados para a data de divulgação, porque o preço do mês e
o fundamento do balanço estão presos no mesmo número (mesma lógica da
decisão nº51 para os múltiplos pré-calculados do painel da CVM). O motor
calcula os múltiplos com Demonstrativos (alinhados por `DATA_DISPONIVEL`,
6.5.4) + Cotações + Quantidade de Ações. O `manifest.json` da extração grava
esse estado em `point_in_time`.

## 9. Séries macroeconômicas, juros e índices

> Mapeado pelo usuário nas **telas de screening** da Economatica em 08/10/2026
> (decisões nº207–nº209). Os termos e fórmulas das séries selecionadas foram
> **capturados e testados no Add-in em 08–09/10/2026** (nº211): seções 9.9 e
> 9.10. O plano do notebook está nas nº209, nº212 e nº215. A sonda de
> 09/10/2026 mostrou que o Focus da Economatica só tem valor desde jan/2020: o
> Focus vem do BCB (nº215), e o da Economatica fica só como conferência.

### 9.1 Focus (Macroeconômicos → Relatório Focus Expectativas)

- **Famílias**: IPCA (e grupos), PIB Total e componentes, Selic, câmbio, IGP-M,
  IGP-DI, INPC, IPA, IPC-Fipe, IPCA-15, fiscais, balança comercial, conta
  corrente, IDP, desocupação, produção industrial.
- **Código** `<SÉRIE><ALVO><BASE>`:
  - alvo: ano, mês, trimestre (T1–T4), reunião do Copom (R1–R8), 12 ou 24
    meses;
  - base: `D30` = últimos 30 dias úteis (a base oficial); `DU5` = últimos 5 dias
    úteis; `C`/`M`/`L` = Top 5 de curto, médio e longo prazo; `S`/`N` =
    suavizada ou não.
- **Campos**: `ExpMédia`, `ExpMínima`, `ExpMáxima`, `ExpMediana`, `ExpDesvPad`.
- A tela só lista os alvos ativos (2025–2030); os históricos se descobrem por
  sonda no Add-in.

### 9.2 Títulos públicos (TP → Básico e Relatório de monitoramento)

- LFT, LTN, NTN-B, NTN-B Principal, NTN-C e NTN-F, por vencimento (coluna
  "Classe"); fonte Anbima ou Tesouro Direto.
- **Campos**: PU, `Taxa (YTM)`, retornos, prêmios contra o CDI, volatilidade,
  Sharpe, início da série.
- NTN-B Anbima desde ~2004 (a 2045 começa em 16/09/2004).
- Só os vencimentos ativos aparecem; os vencidos se descobrem por sonda.

### 9.3 IPEA (Macroeconômicos → Indicadores Macroeconômicos IPEA)

- Cerca de 690 séries. **Os grupos ainda não foram transcritos da tela**
  (pendente).
- Inclui a Selic over mensal (`PAN12TJOVER12`) e o IPCA na sinopse
  (`PAN12IPCAG12`, aparentemente a taxa do mês anualizada — a confirmar).
- **Não inclui** CDI, Ibovespa nem EMBI+.

### 9.4 Índices de renda fixa

- `CDI` ("CDI Acumulado"); `LFT Acumulado` ("Selic"); `PoupAcum`; `OTNBTN`
  (TR).
- Famílias IMA, IMA-B, IDKA IPCA e Pré, IRF-M, IDA, IHFA.
- Campos de fechamento em pontos e de retorno.

### 9.5 Índices de ações

- `IBOV`, `IBXX`, `IBXL`, `IBRA`, `SMLL`, `MLCX`, `IDIV`; setoriais (`IFNC`,
  `IMAT`, `INDX`, `ICON`, `IEEX`, `UTIL`, `IMOB`); de governança e ESG; `IFIX`.
- Campos: fechamento, retorno e beta de 60 meses contra o IBOV.

### 9.6 Ações → Beta desalavancado e múltiplos

- Beta alavancado e desalavancado de 60 meses contra o IBOV; D/(D+E)
  (contábil, a mercado e mediana de 5 anos); valor de mercado; EV; múltiplos
  atuais e medianas de 5 anos.

### 9.7 Empresas → Modelo de análise de crédito

- Estrutura de capital, perfil da dívida (prazo, debêntures, moeda
  estrangeira), cobertura, margens, ROE, ROIC, ROA, liquidez, prazos médios,
  ciclos, alavancagem, capex e D&A.
- Conferido contra as seções 6.3 e 7.3 (nº208): cobertura, dívida de curto
  prazo %, capex ÷ depreciação, debêntures e dívida em moeda estrangeira já
  estão nos 115 atributos de demonstrativos ou nos 67 indicadores — nada a
  extrair.

### 9.8 O que não está na Economatica

- **Procurado nas telas e não encontrado**: EMBI+ / risco-país; prêmio de
  risco de ações (Damodaran).
- **Não existe em fonte nenhuma**: expectativa de inflação antes do Focus
  (IPCA 12 meses desde dez/2001; PIB por ano desde jul/1999, no BCB) e juro
  real de mercado antes da NTN-B (Anbima desde jan/2004).
- **Na Economatica, mas curto**: o Focus só desde jan/2020 (`PIBT1999D30` a
  `PIBT2018D30` dão erro). O Focus inteiro vem do BCB, dados abertos (nº215).

### 9.9 Seleção (nº208) e termos confirmados (nº211)

<!-- catalogo:series_macro:inicio -->
| # | Série | Ativo (código exato) | Termo | Período do atributo | Status |
|---|---|---|---|---|---|
| 1 | IPCA esperado 12 meses | `IPCA12MD30S<BCB>` | `ExpMedian` | — | confirmado, só conferência: valor desde jan/2020; a fonte é o BCB, desde dez/2001 (nº215) |
| 2 | PIB Total esperado por ano | `PIBT<AAAA>D30<BCB>` | `ExpMedian` | — | confirmado, só conferência: `PIBT2019D30`–`PIBT2030D30` com valor desde jan/2020 (`PIBT1999D30`–`PIBT2018D30` dão erro); a fonte é o BCB, desde jul/1999 (nº215) |
| 3 | Juro real (taxa da NTN-B) | `<ISIN><BraANB>` de cada NTN-B de nome `NTN-B 760199` ou `NTN-B 760100`, das listas ativa e vencida | `YTM`; `Maturity date`; `Name` | — | confirmado; 33 NTN-B (30 `760199` e 3 `760100`; vencimentos de 2011 a 2060), taxa desde jan/2004 |
| 4 | CDI | `CDI Acumulado<BraNa>` | `Close` | — | confirmado (2015: +13,23%) |
| 5 | Selic | `LFT Acumulado<BraNa>`; conferência `PAN12TJOVER12` | `Close` | — | confirmado (2015: +13,26%); o IPEA é a taxa do mês anualizada |
| 6 | Ibovespa | `IBOV` | `Close` | — | confirmado (30/12/2015 = 43.349) |
| 7 | Beta | `<ticker>` do universo de extração | `Beta` | `"60m"` | confirmado; série mensal desde 1995, com as canceladas; point-in-time conferido: = MQO de 60 retornos mensais até t (nº215) |
| 8 | IPCA realizado | `IPCAIBGE<IBGE>` (número-índice); conferência `IPCATXMES<IBGE>` (% do mês) | `Close` | — | confirmado (jan/2015 = 1,24%); `PAN12IPCAG12` é a taxa anualizada, não usada |
<!-- catalogo:series_macro:fim -->

Notebook: `src/scripts/_extrair_series_macro_economatica.ipynb` →
`data/series_macro_economatica/` (nº209, nº212, nº214 e nº215). A tabela
acima, entre os marcadores `catalogo:series_macro`, é o gate do notebook
(nº97): só os pares ativo × termo × período marcados "confirmado" são
gerados. Os itens 1 e 2 não são gerados: o Focus vem do BCB, por download
manual de 2 CSV em `data/series_macro_economatica/bcb_focus/` (links no
`LEIA-ME.md` da pasta), e a sonda confere. Sonda gravada e calculada em
`data/series_macro_economatica/sonda/`.

**Cobertura na sonda de 09/10/2026:**

| Série | Termo | Primeiro dado na Economatica | Existe desde | Suficiente? |
|---|---|---|---|---|
| CDI | `CDI Acumulado<BraNa>` / Close | 1986-03-06 (diário) | 1986 | sim |
| Selic | `LFT Acumulado<BraNa>` / Close | 1986-06-04 (diário) | 1986 | sim |
| Ibovespa | `IBOV` / Close (= `IBOV<XBSP>`) | 1968-01 (mensal), 1986-01-02 (diário) | 1968 | sim, melhor que o yfinance (1993) |
| IPCA realizado | `IPCAIBGE<IBGE>` / Close | 1979-12 | 1979-12 | sim |
| NTN-B | ISIN + `<BraANB>` / YTM | 2004-01 (Anbima; Tesouro Direto desde 2003-10, não usado) | 2000 | sim; antes de 2004 vale a regra (f) |
| Beta 60m | ticker / Beta / "60m" | 1995 (inclui empresas canceladas: OGXP3, AMBV4) | — | sim, point-in-time conferido |
| IPCA esperado 12m (Focus) | `IPCA12MD30S<BCB>` / ExpMedian | 2020-01 | ~2001 | não → BCB |
| PIB esperado anual (Focus) | `PIBT<AAAA>D30<BCB>` / ExpMedian | 2020-01 (PIBT1999–2018 dão erro) | ~2001 | não → BCB |

### 9.10 Regras de fórmula do grupo (nº211)

- **Termo ≠ nome da busca**: "Search list of attributes" mostra o nome de
  exibição ("Expectation median", "Yield to Maturity (YTM)"); o termo da
  fórmula é o cabeçalho da coluna do Screening em inglês sem parâmetros
  (`ExpMedian`, `YTM`). Para um atributo que a busca não mostre: montar a
  coluna numa tela de Screening e usar o botão direito → "Export to Excel add
  in", que cola as fórmulas exatas.
- **Códigos**: `=ECOSECURITIES("<tipo>","<active|canceled>",,"bra")`, com
  tipo `expectation`, `governmentbond`, `inflation`, `fixedincomeindex` ou
  `stockindex`. O sufixo entre `<>` é a fonte (`<BCB>`, `<BraANB>`,
  `<BraTD>`, `<BraNa>`, `<IBGE>`, `<IPEA>`, `<XBMF>`).
- **Sempre em intervalo**: data isolada sem dado devolve erro 15324 (não
  vazio). Focus: fim `"latest"` (valor em todo dia útil na série `"d"`).
  Demais: fim `"D-0"`.
- **Não são termos** (dão `#VALUE!`): `ExpAverage`, `ExpMean`,
  `ExpRespondents`, `Base da calculo da expectativa`. "Data alvo da
  expectativa" funciona (atributo cadastral). Beta `"52w"` dá erro; `"5y"` =
  `"60m"`.
- **Grade de datas**: a série vem com todas as datas desde `data_inicio`,
  vazias onde não há valor; a mensal traz o mês corrente incompleto (a leitura
  o descarta).
- **Cabeçalho**: 2 linhas (rótulo em português, código); com os argumentos 9
  e 10 = `"FALSE"` sai só a coluna de valores, alinhada à grade.
- **Erros**: 15324 "Parameters not supported" (genérico: atributo inexistente
  ou combinação sem dado); 15513 "Ticker not found".
- **Unidades**: `ExpMedian` e `YTM` em % a.a.; `Close` de `CDI Acumulado`,
  `LFT Acumulado` e `IPCAIBGE` é número-índice (usar razões; o `IPCAIBGE`
  começa em dez/1979 com valores ~1e-15, encadeado nas trocas de moeda);
  `IPCATXMES` em % do mês; `Beta` adimensional. `PAN12IPCAG12` é a taxa do
  mês anualizada (não usada); `LFT 252 dias` só desde 1998.
- **Point-in-time** (nº208, nº215): o Focus da data D (BCB) vale a partir do
  1º dia útil da semana seguinte a D (o BCB calcula todo dia e publica no 1º
  dia útil da semana); NTN-B no último dia útil do mês, sem os títulos com
  menos de 1 ano até o vencimento (taxa vira ruído: 23,4%, −1,75%, 10,0% na
  sonda); IPCA a partir da divulgação (proposta: dia 15 do mês seguinte); o
  beta da Economatica é o MQO de 60 retornos mensais até t (diferença mediana
  0,025 e máxima 0,12 na sonda) e vale para a base inteira.
- **Listas `ECOSECURITIES`** (sonda de 09/10/2026): 1.860 expectativas
  ativas e 2.755 canceladas; 62 títulos públicos ativos e 124 cancelados.

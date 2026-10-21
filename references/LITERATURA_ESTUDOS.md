# Literatura para os estudos H e I — valor justo, combinação, caixa, custos e inferência

> Base de literatura para os estudos H (valor justo por método) e I (valor justo combinado). Este documento **não
> muda nenhuma especificação**: as regras, os limites, as variantes e as hipóteses do H e do I são as de
> `cases/H_valor_justo/METODO.md` e `cases/I_valor_justo_combinado/METODO.md` (nº224, nº230, nº232). Tudo o que,
> na literatura, mudaria a especificação está só na seção (d), como proposta futura, sem aplicação.
>
> Regras de leitura:
> - cada referência foi conferida numa fonte (DOI resolvido na Crossref, resumo no OpenAlex, IDEAS/RePEc, página do
>   periódico ou o PDF do texto) antes de ser citada; a fonte de conferência vai junto de cada entrada;
> - número só aparece quando foi lido na fonte (resumo, texto ou tabela), com o local indicado; cálculo feito neste
>   documento a partir de fórmula ou tabela publicada é marcado como **cálculo deste documento**;
> - as referências que não puderam ser conferidas estão na subseção (f.2), com o motivo, e não sustentam nenhuma
>   afirmação do texto;
> - nenhum resultado dos estudos A–H foi usado.

## (a) O que cada trabalho testou e achou

### Tema 1 — Valor justo por lucro residual, DDM e DCF; V/P como sinal

**Base teórica e equivalência dos modelos**

- **Ohlson (1995)**, *Contemporary Accounting Research* 11(2). Modelo de valor da empresa a partir de lucro, patrimônio
  e dividendos, sob *clean surplus*; dividendos reduzem o patrimônio sem afetar o lucro corrente. É a base do LR com
  persistência do H. Conferência: doi:10.1111/j.1911-3846.1995.tb00461.x (resumo na Crossref).
- **Lundholm & O'Keefe (2001)**, *CAR* 18(2). Mostra que DCF e lucro residual, implementados de forma consistente,
  dão valores idênticos para todas as empresas em todos os anos; as diferenças publicadas vêm de premissas
  inconsistentes entre os dois. Conferência: doi:10.1506/W13B-K4BT-455N-TTR2 (resumo na Crossref).
- **Courteau, Kao & Richardson (2001)**, *CAR* 18(4). Horizonte de 5 anos, previsões da Value Line. Com o valor
  terminal "ideal" (preço previsto no horizonte), DCF e lucro residual são empiricamente equivalentes; a vantagem do
  lucro residual achada antes não se mantém nessa comparação. Modelos com valor terminal sem preço e com crescimento
  arbitrário têm erros de previsão bem maiores. Conferência: doi:10.1506/77TK-1N3Q-82QU-UATR (resumo na Crossref).

**Precisão comparada dos métodos (valor × preço)**

- **Penman & Sougiannis (1998)**, *CAR* 15(3). Compara DDM, DCF e lucro residual em horizonte finito, com payoffs ex
  post médios contra preços ex ante. Os erros de avaliação são menores com as técnicas de lucro contábil (accrual)
  do que com dividendos ou fluxo de caixa. Conferência: doi:10.1111/j.1911-3846.1998.tb00564.x (resumo na Crossref).
- **Francis, Olsson & Oswald (2000)**, *Journal of Accounting Research* 38(1). Previsões de 5 anos da Value Line. O
  modelo de lucro anormal supera dividendos e fluxo de caixa livre: desvia menos do preço e explica mais da variação
  dos preços, inclusive onde o patrimônio subestima o valor intrínseco. Os autores atribuem a vantagem à suficiência
  do patrimônio como medida de valor e à maior previsibilidade do lucro anormal. Conferência: doi:10.2307/2672922
  (resumo na página da Stockholm School of Economics, research.hhs.se).
- **Jiang & Lee (2005)**, *Journal of Business* 78(4). Testa a volatilidade dos preços em relação aos fundamentos e
  as restrições dinâmicas do DDM e do lucro residual: patrimônio e lucro contêm mais informação útil que os
  dividendos sozinhos. Conferência: doi:10.1086/430866 (resumo no IDEAS).
- **Liu, Nissim & Thomas (2002)**, *JAR* 40(1). Múltiplos de lucro previsto explicam bem o preço (erro dentro de 15%
  para cerca de metade da amostra); ordem: lucro previsto, lucro histórico, fluxo de caixa e patrimônio empatados,
  receita por último. Medidas de valor intrínseco por lucro residual simplificado não melhoram o múltiplo. A amostra
  exige previsão de analista. Conferência: doi:10.1111/1475-679X.00042 (resumo na Crossref e no OpenAlex).
- **Galdi, Teixeira & Lopes (2008)**, *Revista Contabilidade & Finanças* 19(47). Brasil, com projeções de analistas:
  os valores pelo DCF e pelo modelo de Ohlson (RIV) diferem de forma estatisticamente significante, e o P/VPA das
  estimativas dos analistas (DCF) explica melhor o P/VPA futuro do que o do RIV. Conferência:
  doi:10.1590/S1519-70772008000200004 (resumo na Crossref).

**Persistência do lucro anormal (ω)**

- **Dechow, Hutton & Sloan (1999)**, *Journal of Accounting and Economics* 26(1–3). Avaliação empírica do lucro
  residual com a dinâmica linear de Ohlson — a forma V = PL + ω/(1 + ke − ω)·xᵃ, usada no H. A persistência média do
  lucro residual numa ampla cross-section de empresas é **0,62** ("lentamente revertendo à média"); o número foi lido
  em Dechow & Schrand (2004, p. 17, nota 3), não no artigo, cujo resumo e texto não estavam acessíveis (ScienceDirect
  e IDEAS sem resumo). Conferência: doi:10.1016/S0165-4101(98)00049-4 (Crossref);
  rpc.cfainstitute.org/-/media/documents/book/rf-publication/2004/rf-v2004-n3-3927-pdf.pdf (PDF da monografia).
- **Myers (1999)**, *The Accounting Review* 74(1). Estimadas como série temporal, as dinâmicas lineares de Ohlson
  (1995) e de Feltham & Ohlson (1995) dão valores não melhores que o patrimônio sozinho; modelos mais complexos dão
  estimativas mais ruidosas que os parcimoniosos. Conferência: doi:10.2308/accr.1999.74.1.1 (resumo na Crossref).
- **Coelho & Aguiar (2008)**, *Revista de Contabilidade e Organizações* 2(3), 3–18. Brasil, 135 empresas da
  Economatica, 1996–2005, lucro residual calculado com a **poupança** como taxa livre de risco (não com o custo do
  capital próprio). Tabela 1: ω = 0,44 (MQO e efeitos aleatórios), 0,20 (efeitos fixos), −0,38 (primeiras
  diferenças), 0,19 (2SLS) e **0,21 (GMM de Arellano-Bond, o preferido pelos autores)**; ω significante e entre 0 e 1.
  Conferência: PDF em www.redalyc.org/articulo.oa?id=235217220002 (lido).

**V/P como sinal de retorno**

- **Frankel & Lee (1998)**, *JAE* 25(3). EUA; V estimado por lucro residual com o consenso do I/B/E/S. V correlaciona
  fortemente com o preço, e V/P prevê retornos de longo prazo na cross-section; o efeito não é explicado por beta, B/P
  ou tamanho; os erros previsíveis do consenso melhoram o poder de V/P. As magnitudes das carteiras não foram lidas
  (texto completo não acessível). Conferência: doi:10.1016/S0165-4101(98)00026-3 (resumo no OpenAlex).
- **Lee, Myers & Swaminathan (1999)**, *Journal of Finance* 54(5). Ações do Dow 30, 1963–1996; preço e valor como
  sistema cointegrado. Múltiplos tradicionais (B/P, E/P, D/P) têm pouco poder preditivo; o V/P do lucro residual tem
  poder estatisticamente confiável. Juros variáveis no tempo e previsões de analistas são importantes para o sucesso
  de V; horizontes de previsão e prêmios de risco alternativos importam menos. Conferência:
  doi:10.1111/0022-1082.00164 (resumo na Crossref).
- **Ali, Hwang & Trombley (2003)**, *The Accounting Review* 78(2). Retoma Frankel & Lee: o V/P prevê retornos
  anormais por até 3 anos; o efeito se concentra em parte em torno dos anúncios de resultado e continua significante
  depois de controlar um conjunto amplo de proxies de risco — evidência de erro de preço, não de risco omitido.
  Conferência: doi:10.2308/accr.2003.78.2.377 (resumo na Crossref).
- **Xu (2007)**, *Review of Accounting and Finance* 6(4). O V/P não acrescenta poder explicativo sobre os retornos
  anormais além das suas variáveis componentes, em especial a previsão de lucro dos analistas: não é uma anomalia
  distinta. Conferência: doi:10.1108/14757700710835069 (Crossref; resumo no IDEAS).
- **Bradshaw (2004)**, *TAR* 79(1). As recomendações dos analistas se explicam por heurísticas (PEG, crescimento de
  longo prazo), não pelo lucro residual; o investidor de compra e manutenção ganharia mais com modelos de valor
  presente sobre as previsões de lucro do que com as recomendações. Conferência: doi:10.2308/accr.2004.79.1.25
  (resumo na Crossref).
- **Gleason, Johnson & Li (2013)**, *CAR* 30(1). 45.693 preços-alvo de 1997–2003 (First Call): os preços-alvo têm
  desempenho de investimento superior quando o analista parece usar lucro residual em vez de PEG; a vantagem cai
  quando a previsão de lucro é imprecisa. Conferência: doi:10.1111/j.1911-3846.2011.01142.x (Crossref); resumo da
  versão SSRN, doi:10.2139/ssrn.930720.
- **Bartram & Grinblatt (2018)**, *Journal of Financial Economics* 128(1). Valor justo "agnóstico": regressão do
  valor de mercado sobre os itens contábeis dos pares, sem teoria de avaliação. A estratégia de convergência entre
  valor estimado e preço rende retornos ajustados ao risco de **até 10% ao ano**, em empresas grandes e pequenas; a
  taxa de convergência cai a zero em **34 meses**. Conferência: doi:10.1016/j.jfineco.2016.11.008 (Crossref; resumo
  no IDEAS).

**Valor justo sem previsão de analista** (o caso do projeto, que normaliza o histórico)

- **Hou, van Dijk & Zhang (2012)**, *JAE* 53(3). Previsões de lucro por um modelo cross-sectional, 1968–2008, superam
  as dos analistas em cobertura, viés e coeficiente de resposta; o custo de capital implícito delas é proxy melhor do
  retorno esperado. Conferência: doi:10.1016/j.jacceco.2011.12.001 (resumo no OpenAlex).
- **Li & Mohanram (2014)**, *Review of Accounting Studies* 19(3). As previsões do modelo de Hou et al. perdem para um
  passeio aleatório; dois modelos parcimoniosos — persistência do lucro (EP) e lucro residual de Feltham-Ohlson (RI) —
  são melhores em viés, precisão e correlação com retornos futuros. Conferência: doi:10.1007/s11142-014-9282-y
  (resumo no IDEAS).

**Quando o "valor" é só um múltiplo, e como refiná-lo**

- **Lakonishok, Shleifer & Vishny (1994)**, *JF* 49(5). Estratégias de valor (preço baixo em relação a lucro,
  dividendos, ativos) rendem mais porque exploram o comportamento subótimo do investidor típico, não por serem mais
  arriscadas. Conferência: doi:10.1111/j.1540-6261.1994.tb04772.x (resumo na Crossref).
- **Kok, Ribando & Sloan (2017)**, *Financial Analysts Journal* 73(2). Estratégias "de fórmula" (razões de patrimônio
  e lucro sobre preço) não entregam desempenho superior convincente nas ações dos EUA e selecionam sistematicamente
  empresas com números contábeis temporariamente inflados; não devem ser confundidas com a avaliação abrangente do
  valor intrínseco. Conferência: doi:10.2469/faj.v73.n2.2 (resumo no OpenAlex).
- **Piotroski & So (2012)**, *Review of Financial Studies* 25(9). O retorno valor/glamour se concentra nas empresas
  cujas expectativas implícitas no múltiplo destoam da força dos fundamentos, e some onde não destoam. Conferência:
  doi:10.1093/rfs/hhs061 (resumo no OpenAlex).
- **Anderson & Brooks (2006)**, *Journal of Business Finance & Accounting* 33(7–8). Reino Unido desde 1975: o efeito
  P/L com o lucro do último ano dá cerca de 6% ao ano entre decis de valor e glamour; com o lucro médio dos **8 anos
  anteriores**, o prêmio quase dobra. Conferência: doi:10.1111/j.1468-5957.2006.00621.x (resumo na Crossref).
- **Richardson, Tuna & Wysocki (2010)**, *JAE* 50(2–3). Revisão de anomalias contábeis e análise fundamentalista;
  traz uma análise de como o tratamento ex ante e ex post de risco e de custo de transação afeta as anomalias de
  accruals e PEAD. Conferência: doi:10.1016/j.jacceco.2010.09.008 (resumo no IDEAS).

### Tema 2 — Combinação de valuations e de previsões

**Combinação de previsões (forecast combination)**

- **Bates & Granger (1969)**, *Journal of the Operational Research Society* 20(4). A combinação de duas previsões
  pode ter erro quadrático médio menor que qualquer das duas; os pesos vêm dos erros passados. Conferência:
  doi:10.1057/jors.1969.103 (resumo no OpenAlex).
- **Makridakis & Winkler (1983)**, *Management Science* 29(9). Médias simples de métodos: a precisão melhora, e a
  variabilidade da precisão entre combinações cai, à medida que cresce o número de métodos na média. Conferência:
  doi:10.1287/mnsc.29.9.987 (resumo na Crossref).
- **Clemen (1989)**, *International Journal of Forecasting* 5(4). Revisão: a precisão pode melhorar de forma
  substancial com a combinação, e métodos simples de combinar funcionam razoavelmente bem diante dos complexos.
  Conferência: doi:10.1016/0169-2070(89)90012-5; resumo no PDF do autor (people.duke.edu/~clemen) e no IAOR.
- **Armstrong (2001)**, capítulo "Combining Forecasts", em *Principles of Forecasting*, pp. 417–439. Recomenda
  combinar métodos que diferem substancialmente e usam informação diferente, pesos iguais como ponto de partida e
  média aparada com 5 ou mais métodos. Em **30 comparações empíricas, a combinação com pesos iguais reduziu o erro ex
  ante em cerca de 12,5% em média (de 3% a 24%)** (resumo). Sobre concordância: a concordância entre métodos
  diferentes aumenta a confiança; na releitura de Lobo (1992) por Armstrong, as previsões de lucro de analistas em
  terços de dispersão têm MAPE de **10,8% (alta concordância), 25,3% (média) e 55,6% (baixa)** (seção "Assessing
  uncertainty"). Conferência: doi:10.1007/978-0-306-47630-3_19 (Crossref); texto no PDF da Wharton
  (marketing.wharton.upenn.edu/wp-content/uploads/2020/07/96-JSA-Combining-Forecasts.pdf).
- **Stock & Watson (2004)**, *Journal of Forecasting* 23(6). Crescimento do produto em 7 países, 1959–1999, até 73
  preditores: os preditores individuais são instáveis e, em média, piores que o autorregressivo, mas as combinações
  frequentemente melhoram; as melhores combinações, como a média, são as menos sensíveis ao desempenho recente.
  Conferência: doi:10.1002/for.928 (resumo na Crossref).
- **Timmermann (2006)**, *Handbook of Economic Forecasting*, vol. 1, cap. 4, pp. 135–196. Combinações costumam superar
  o melhor modelo individual ex ante, e combinações simples que ignoram correlações entre erros costumam dominar pesos
  "ótimos" estimados; explicações: má especificação, instabilidade e erro de estimação com muitos modelos e pouca
  amostra. Conferência: doi:10.1016/S1574-0706(05)01004-9 (resumo no IDEAS).
- **Smith & Wallis (2009)**, *Oxford Bulletin of Economics and Statistics* 71(3). O "forecast combination puzzle" —
  combinações simples batendo combinações ponderadas sofisticadas — se explica pelo erro amostral finito na estimação
  dos pesos. Conferência: doi:10.1111/j.1468-0084.2008.00541.x (resumo na Crossref).
- **Claeskens, Magnus, Vasnev & Wang (2016)**, *IJF* 32(3). Com pesos estimados (aleatórios), a combinação "ótima" fica
  viesada e com variância maior; não há garantia de que supere os pesos iguais. Conferência:
  doi:10.1016/j.ijforecast.2015.12.005 (resumo no IDEAS).
- **Genre, Kenny, Meyler & Timmermann (2013)**, *IJF* 29(1). Previsões do SPF do BCE: poucos esquemas superam a média
  simples para PIB e desemprego; com o *reality check* de White, as melhorias não devem ser tomadas como persistentes.
  Conferência: doi:10.1016/j.ijforecast.2012.06.004 (resumo no IDEAS).
- **Rapach, Strauss & Zhou (2010)**, *RFS* 23(2). Previsores individuais do prêmio de ações falham fora da amostra
  (Goyal & Welch); a combinação das previsões entrega ganhos fora da amostra estatística e economicamente
  significantes, por reduzir a volatilidade da previsão. Conferência: doi:10.1093/rfs/hhp063 (resumo no OpenAlex).

**Combinação de estimativas de valor**

- **Penman (1998)**, *CAR* 15(3). Pesos para combinar o valor por múltiplo de lucro e por múltiplo de patrimônio; os
  pesos variam, de forma não linear e sistemática no tempo, com a diferença entre lucro e patrimônio; aplicados fora da
  amostra. Conferência: doi:10.1111/j.1911-3846.1998.tb00562.x (resumo na Crossref).
- **Yee (2004)**, *FAJ* 60(4). DCF, comparáveis e preço de mercado costumam discordar; combinar faz sentido porque
  cada estimativa bona fide tem informação. Propõe cinco regras práticas para combinar, a partir da teoria bayesiana,
  do Delaware Block Method e da pesquisa em previsão. Conferência: doi:10.2469/faj.v60.n4.2633 (resumo no OpenAlex).
- **Yee (2008)**, *Review of Quantitative Finance and Accounting* 30(3). Arcabouço bayesiano para combinar duas ou
  mais estimativas — **incluindo o preço de mercado** — numa estimativa superior; justifica a prática de tirar a média.
  Conferência: doi:10.1007/s11156-007-0055-6 (resumo no IDEAS).
- **Tiwari & Singla (2015)**, *Journal of Accounting in Emerging Economies* 5(2). Índia, 1.075 empresas químicas
  listadas na BSE, 2002–2011: lucro residual e o modelo composto superam o DCF em precisão e poder explicativo; o
  composto é tratado como o mais confiável. Conferência: doi:10.1108/JAEE-09-2012-0036 (resumo na Crossref).
- **Pätäri & Leivo (2017)**, *Journal of Economic Surveys* 31(1). Revisão do prêmio de valor: o melhor critério varia
  no tempo e entre mercados; há evidência "leve" de que combinar razões de valor entre si ou com variáveis contábeis
  aumenta o prêmio, com poucas comparações transparentes. Conferência: doi:10.1111/joes.12133 (resumo na Crossref).

**Dispersão como sinal de incerteza; pesos iguais**

- **Diether, Malloy & Scherbina (2002)**, *JF* 57(5). Ações com maior dispersão das previsões de lucro dos analistas
  rendem menos no futuro, sobretudo pequenas e perdedoras; a leitura é de divergência de opinião, não de risco.
  Conferência: doi:10.1111/0022-1082.00490 (resumo na Crossref).
- **Zhang (2006)**, *JF* 61(1). Maior incerteza de informação produz maior continuação de preço: retorno esperado
  relativamente maior após boa notícia e menor após má. Conferência: doi:10.1111/j.1540-6261.2006.00831.x (resumo na
  Crossref).
- **DeMiguel, Garlappi & Uppal (2009)**, *RFS* 22(5). Dos 14 modelos de média-variância testados em 7 bases, nenhum é
  consistentemente melhor que a regra 1/N fora da amostra; seriam necessários cerca de 3.000 meses de janela para 25
  ativos. Conferência: doi:10.1093/rfs/hhm075 (resumo no OpenAlex).

### Tema 3 — Margem de segurança e caixa

**Limiar absoluto de valor (Graham), número variável de posições**

- **Oppenheimer (1986)**, *FAJ* 42(6). Ações abaixo do valor do ativo circulante líquido (NCAV), 1970–83: retornos
  médios maiores que os índices de mercado e retornos ajustados ao risco significativamente maiores em 13 anos; as
  mais descontadas (preço como fração do NCAV) superam pela maior margem; períodos de 30 meses variam muito.
  Conferência: doi:10.2469/faj.v42.n6.40 (resumo na página da CFA Institute).
- **Vu (1988)**, *Financial Review* 23(2). A regra NCAV continua lucrativa nos anos 1970 e início dos 1980; o ganho
  anormal não vem de fusões futuras. Conferência: doi:10.1111/j.1540-6288.1988.tb00787.x (resumo na Crossref).
- **Xiao & Arnold (2008)**, *Journal of Investing* 17(4). Londres, 1981–2005: ações com NCAV/valor de mercado acima de
  1,5 têm retornos ajustados ao mercado significativamente positivos (até **19,7% ao ano**) em 5 anos de retenção, não
  explicados por CAPM nem pelos 3 fatores. Conferência: doi:10.3905/joi.2008.17.4.011 (resumo no OpenAlex).
- **Mohanty & Oxman (2026)**, *Review of Financial Economics* 44(1). EUA, 1969–2019, 648 empresas: a carteira NCAV
  ponderada por valor rende 1,94% ao mês; alfa de **1,09% ao mês** contra 5 fatores, liquidez e janeiro; carteiras
  controle por setor e tamanho sem retorno anormal; a lucratividade cai em 2004–2019. Conferência:
  doi:10.1002/rfe.70034 (resumo na Crossref).
- **Santos & Montezano (2017)**, *Revista de Gestão, Finanças e Contabilidade* 7(1). Brasil, 1989–2009: carteiras de
  ações negociadas abaixo do valor patrimonial superam o Ibovespa em **1.425,39 pontos percentuais de retorno real
  acumulado**, com desempenho relativo forte em recessões e mercados de baixa. Conferência:
  doi:10.18028/2238-5320/rgfc.v7n1p48-59 (resumo no OpenAlex).

**Ficar fora do mercado quando ele está caro (timing por valuation)**

- **Welch & Goyal (2008)**, *RFS* 21(4). Os previsores do prêmio de ações propostos pela literatura previram mal dentro
  e fora da amostra por 30 anos e não teriam ajudado um investidor a fazer timing com informação disponível.
  Conferência: doi:10.1093/rfs/hhm014 (resumo no OpenAlex).
- **Campbell & Thompson (2008)**, *RFS* 21(4). Com restrições fracas de sinal nos coeficientes e nas previsões, muitas
  regressões batem a média histórica fora da amostra; o poder explicativo é pequeno, mas economicamente relevante.
  Conferência: doi:10.1093/rfs/hhm055 (resumo no OpenAlex).
- **Shen (2003)**, *Journal of Portfolio Management* 29(2). EUA, 1970–2000: estratégias de troca entre índice e
  títulos de curto prazo quando o spread entre E/P do S&P 500 e o juro fica abaixo de um limiar tiveram retorno médio
  maior e variância menor que o índice, mesmo com custos de transação. Conferência: doi:10.3905/jpm.2003.319873
  (resumo no OpenAlex).
- **Fisher & Statman (2006)**, *Journal of Financial Research* 29(3). P/L e dividend yield são ferramentas de timing
  pouco confiáveis; timing bem-sucedido exige percepção sobre sentimento e valor além das medidas disponíveis.
  Conferência: doi:10.1111/j.1475-6803.2006.00179.x (resumo na Crossref).
- **Asness, Chandra, Ilmanen & Israel (2017)**, *JPM* 43(5). O timing de fatores pelo spread de valor parece
  promissor isolado, mas, numa carteira que já tem o fator valor, acrescenta exposição a valor de forma intermitente e
  subótima; resultados fracos também em horizontes longos e nos extremos. Conferência: doi:10.3905/jpm.2017.43.5.072
  (resumo no OpenAlex).
- **Cohen, Polk & Vuolteenaho (2003)**, *JF* 58(2). O retorno esperado de valor-menos-crescimento é atipicamente alto
  quando o spread de book-to-market é largo. Conferência: doi:10.1111/1540-6261.00539 (resumo na Crossref).

Nenhum trabalho acadêmico encontrado testa exatamente a regra do H/I — valor justo por empresa, compra abaixo do
cenário conservador e caixa no CDI quando nada passa — no Brasil. Os paralelos mais próximos são as regras NCAV (limiar
absoluto, número variável de posições), o V/P de Lee, Myers & Swaminathan (1999) no nível do mercado e as regras de
troca para renda fixa de Shen (2003).

### Tema 4 — Valor no Brasil e em emergentes

**Internacional e emergentes**

- **Fama & French (1998)**, *JF* 53(6). 1975–1995: a diferença entre carteiras globais de alto e baixo book-to-market
  é de **7,68% ao ano**; valor supera crescimento em 12 de 13 grandes mercados. Conferência:
  doi:10.1111/0022-1082.00080 (resumo na Crossref).
- **Rouwenhorst (1999)**, *JF* 54(4). Em emergentes, os fatores são qualitativamente os dos desenvolvidos: momento,
  pequenas acima de grandes e valor acima de crescimento; beta alto não rende mais. Conferência:
  doi:10.1111/0022-1082.00151 (resumo na Crossref).
- **van der Hart, Slagter & van Dijk (2003)**, *Journal of Empirical Finance* 10(1–2). Valor, momento e revisões de
  lucro em emergentes; estratégias multivariadas melhoram; mesmo com falta de liquidez, limites a estrangeiros e
  custos de transação substanciais de um grande investidor institucional, os excessos continuam significantes; sem
  evidência de risco de mercado maior. Conferência: doi:10.1016/S0927-5398(02)00022-1 (resumo no IDEAS, tomado de
  outra versão do trabalho).
- **van der Hart, de Zwart & van Dijk (2005)**, *Emerging Markets Review* 6(3). Fatores de risco emergentes e globais
  não explicam os excessos de valor, momento e revisões; para valor, o viés principal é subestimar o crescimento de
  longo prazo. Conferência: doi:10.1016/j.ememar.2005.05.002 (resumo no IDEAS).
- **Cakici, Fabozzi & Tan (2013)**, *EMR* 16. 18 emergentes, 1990–2011: evidência forte de efeito valor em **todos**
  os emergentes; fatores locais explicam melhor que os dos EUA ou globais (segmentação). Conferência:
  doi:10.1016/j.ememar.2013.03.001 (resumo no IDEAS).
- **Hanauer & Linhart (2015)**, *Asia-Pacific Journal of Financial Studies* 44(2). América Latina, EMEA, Ásia e BRIC:
  efeito valor forte e muito significante, também nas grandes, e mais pronunciado que nos desenvolvidos; modelos
  globais vão mal, os locais vão melhor. Conferência: doi:10.1111/ajfs.12086 (resumo na Crossref).
- **Hanauer & Lauterbach (2019)**, *EMR* 38. 28 emergentes, 21 anos: as definições do modelo de 5 fatores de Fama-French
  são menos robustas; fluxo de caixa/preço, lucratividade bruta, emissão composta e momento são generalizados. Sem
  relação positiva entre risco e retorno. Conferência: doi:10.1016/j.ememar.2018.11.009 (resumo no IDEAS).
- **Jacobs (2016)**, *JFE* 122(2). 45 países, 1994–2013: o erro de preço das 11 anomalias do escore de Stambaugh, Yu &
  Yuan é pelo menos tão presente nos desenvolvidos quanto nos emergentes. Conferência: doi:10.1016/j.jfineco.2016.01.030
  (resumo no IDEAS).
- **Bartram & Grinblatt (2021)**, *JFE* 139(1). Dados contábeis point-in-time, 25.000+ ações de 36 países: a estratégia
  de desvio do valor justo rende alfa significante na maioria das regiões, sem relação com anomalias conhecidas; a
  diferença de alfa de 40–70 pontos-base ao mês entre emergentes e desenvolvidos contrasta com a literatura anterior;
  o alfa antes de custos de cada país cresce com o custo de negociação do país, mas o excede. Conferência:
  doi:10.1016/j.jfineco.2020.07.011 (resumo no IDEAS).
- **Asness, Moskowitz & Pedersen (2013)**, *JF* 68(3). Prêmios de valor e momento consistentes em 8 mercados e classes
  de ativos, com estrutura fatorial comum. Conferência: doi:10.1111/jofi.12021 (resumo na Crossref).

**Brasil**

- **Santos & Montezano (2011)**, *Revista Contabilidade & Finanças* 22(56). Dez/1988 a abr/2009; as 100 maiores não
  financeiras (45 a 94 por ano); quartis por P/L e P/VPA e 9 carteiras bidimensionais, formadas em 30 de abril,
  compra e manutenção por 1 ano, **pesos iguais**, retornos deflacionados pelo IPCA, **sem impostos nem custos de
  transação**. A carteira de valor por P/L rende **22,26% reais ao ano** composto contra **−3,12%** da de crescimento;
  spread anual composto de **25,38 pp (P/L), 18,34 pp (P/VPA) e 19,22 pp (bidimensional)**; o prêmio se mantém em
  todas as condições econômicas analisadas. Conferência: doi:10.1590/S1519-70772011000200005 (texto completo na
  SciELO).
- **Noda, Martelanc & Kayo (2016)**, *RCF* 27(70), 67–79. 1995–2013: comprar ações de E/P alto deu retornos anormais
  médios **próximos de 1,3% ao mês**; um fator E/P (alto menos baixo) é significante mesmo com tamanho e
  market-to-book; os autores atribuem a superioridade do E/P sobre o B/M à inflação histórica, que reduz a informação
  do patrimônio. Conferência: doi:10.1590/1808-057X201412060 (resumo na Crossref; a Crossref registra a publicação
  online em 2015).
- **Cordeiro & Machado (2013)**, *Revista Brasileira de Gestão de Negócios* 15(46), 91–111. 1995–2008, carteiras e
  painel com book-to-market, lucro/preço e fluxo de caixa/preço: **ações de crescimento renderam mais que as de
  valor**; o efeito valor não se confirma no período; o book-to-market é a variável que melhor identifica crescimento.
  Conferência: doi:10.7819/rbgn.v15i46.1170 (página do artigo na RBGN).
- **Domingues, Aronne, Pereira & Magalhães (2022)**, *Brazilian Business Review* 19(5), 475–491. Jan/2006 a dez/2019,
  598 ações, financeiras excluídas, dados da Economatica só disponíveis na data, rebalanceamento trimestral, pesos
  iguais, médias de **9 (Piotroski), 10 (Graham) e 15 (Greenblatt) ações**. Retornos anualizados de **30,06%, 36,14% e
  21,92%** contra **9,26%** do Ibovespa; alfas no modelo de 5 fatores (mercado, tamanho, valor, momento, iliquidez) de
  **4,83%, 4,76% e 2,68% ao ano** (Tabelas 4, 6 e 8); os alfas variam bastante com a especificação. O texto não
  menciona custos de transação. Conferência: doi:10.15728/bbr.2022.19.5.1.en (PDF do artigo lido).
- **De Paula (2024)**, TCC, Universidade Federal de Uberlândia (`references/BacktestingEfeitoValor.pdf`). 2008–2022
  (formação a partir de 2007), Economatica, empresas canceladas incluídas enquanto ativas, filtro de liquidez (90% dos
  pregões e pelo menos 70% do volume médio do ano), 1º quintil de cada múltiplo, pesos iguais, **sem custo de
  rebalanceamento**. Retorno anualizado (Tabela 2): **P/VP 13,20%, P/L 16,26%, P/EBITDA 18,72%, P/FCL 18,79%**;
  carteira neutra **8,74%**, Ibovespa **3,54%**, CDI **8,95%**; drawdown máximo do P/VP de 68,58% (Tabela 3); médias
  de 14 a 26 ativos por carteira. Conferência: PDF em `references/` (lido, pp. 5, 30–35, 41–43, 50–51).
- **Sant'Anna, Louzada, Queiroz & Ferreira (2015)**, *Revista de Contabilidade e Organizações* 9(23), 3–13. 1996–2014,
  carteiras de maior e menor P/VPA: as de maior P/VPA tiveram os maiores resultados anormais (lucro residual) em 16
  dos 19 anos — coerente com o P/VPA embutir o lucro residual esperado. Conferência: PDF em
  www.redalyc.org/articulo.oa?id=235242171001 (lido).
- Ver também Coelho & Aguiar (2008) e Galdi, Teixeira & Lopes (2008) no Tema 1.

### Tema 5 — Custos de transação de anomalias

- **Novy-Marx & Velikov (2016)**, *RFS* 29(1). Desempenho de anomalias depois de custos. A mitigação mais eficaz é o
  *buy/hold spread* (exigência maior para abrir posição do que para mantê-la); anomalias com giro abaixo de 50% ao mês
  geram spreads líquidos significantes; tamanho, valor e lucratividade são as de maior capacidade. Na versão NBER
  (w20721, 2014), **valor** (book-to-market, rebalanceamento anual, decis com pesos por valor, 1963–2012) tem retorno
  bruto de **0,47% ao mês** [t = 2,68], giro de **2,91% ao mês**, custo de **0,05% ao mês** e líquido de **0,42% ao
  mês** [t = 2,39] (Tabela 3, Painel A); o custo de ida e volta das estratégias típicas com pesos por valor passa de
  50 pontos-base, e o das com pesos iguais é **2 a 3 vezes maior** (introdução). Conferência: doi:10.1093/rfs/hhv063
  (resumo no OpenAlex); PDF de doi:10.3386/w20721 (lido).
- **Chen & Velikov (2023)**, *JFQA* 58(3). 204 anomalias long-short, com spreads efetivos, efeito pós-publicação e a
  era moderna de negociação (início dos anos 2000): o retorno esperado da anomalia média é de **4 pontos-base ao mês**;
  as mais fortes, **10 pb** depois de controlar mineração; combinações, **cerca de 20 pb** — sem contar impacto de
  preço. Conferência: doi:10.1017/S0022109022000874 (resumo na Crossref).
- **Patton & Weller (2020)**, *JFE* 137(2). Custo total de implementação medido pelos fundos mútuos: depois dele, os
  fundos típicos ganham **retornos baixos com valor e nenhum com momento**. Conferência:
  doi:10.1016/j.jfineco.2020.02.012 (resumo no IDEAS).
- **Frazzini, Israel & Moskowitz (2018)**, SSRN 3229719. US$ 1,7 trilhão de execuções reais de um grande gestor em 21
  mercados desenvolvidos, 19 anos: os custos reais são uma ordem de grandeza menores do que os estudos anteriores
  sugerem. Conferência: doi:10.2139/ssrn.3229719 (resumo na Crossref).
- **Lesmond (2005)**, *JFE* 77(2). Emergentes: custos de liquidez pelo spread vão de cerca de **1% (Taiwan) a mais de
  47% (Rússia)**; medidas baseadas em preço (LOT, Roll) representam melhor a liquidez entre países; instituições
  políticas e legais fracas elevam o custo. Conferência: doi:10.1016/j.jfineco.2004.01.005 (Crossref; resumo no
  registro da Web of Science reproduzido em academicnewsletter.sufe.edu.cn/info/357549).
- **Sanvicente (2012)**, *Revista Brasileira de Finanças* 10(2), 179–196. Estimativa de Lesmond (modelo de variável
  dependente limitada) no mercado brasileiro, dados diários de 1999 a 2009, mais de 250 ações por ano: o **custo total
  médio de transação cai de 2,95% (1999) para 1,22% (2009)**; volatilidade e nível diferenciado de governança são os
  determinantes mais importantes. Conferência: doi:10.12660/rbfin.v10n2.2012.3536 (resumo na Crossref).

### Tema 6 — Decaimento pós-publicação

- **Schwert (2003)**, *Handbook of the Economics of Finance* 1B, cap. 15, pp. 939–974. Os efeitos tamanho, **valor**,
  fim de semana e dividend yield parecem ter enfraquecido ou desaparecido depois dos artigos que os mostraram, quando
  surgiram veículos de investimento que os exploram. Conferência: doi:10.1016/S1574-0102(03)01024-0 (Crossref); resumo
  da versão NBER w9277 no IDEAS.
- **McLean & Pontiff (2016)**, *JF* 71(1). 97 previsores: retornos **26% menores fora da amostra** e **58% menores
  depois da publicação**; 32 pp atribuídos ao aprendizado com a publicação; quedas maiores onde o retorno na amostra
  era maior; retornos maiores em ações de alto risco idiossincrático e baixa liquidez. Conferência:
  doi:10.1111/jofi.12365 (resumo na Crossref).
- **Jacobs & Müller (2020)**, *JFE* 135(1). 241 anomalias em 39 mercados, mais de 2 milhões de anomalia-país-mês: **os
  EUA são o único país com queda confiável do retorno long-short depois da publicação**; barreiras à arbitragem
  segmentam mercados, e as anomalias parecem erro de preço, não mineração. Conferência: doi:10.1016/j.jfineco.2019.06.004
  (resumo no IDEAS).
- **Chen & Zimmermann (2020)**, *Review of Asset Pricing Studies* 10(2). 156 carteiras publicadas: o retorno corrigido
  do viés de publicação é só **12,3% menor** que o da amostra (erro-padrão de 1,7 pp); o viés é bem menor que o
  decaimento pós-publicação. Conferência: doi:10.1093/rapstu/raz011 (resumo na Crossref).
- **Linnainmaa & Roberts (2018)**, *RFS* 31(7). Com dados do século XX, a maioria das anomalias contábeis é provável
  artefato de *data snooping*: fora da amostra, para trás ou para frente, retornos médios e Sharpe caem, volatilidade
  e correlações sobem. Conferência: doi:10.1093/rfs/hhy030 (resumo no OpenAlex).
- **Fama & French (2021)**, *RAPS* 11(1). Os prêmios de valor são bem menores na 2ª metade de jul/1963–jun/2019, mas a
  volatilidade mensal impede rejeitar prêmios esperados iguais nas duas metades. Conferência: doi:10.1093/rapstu/raaa021
  (resumo na Crossref).
- **Arnott, Harvey, Kalesnik & Linnainmaa (2021)**, *FAJ* 77(1). O HML perdeu para crescimento desde 2007, com
  drawdown de **55%** em meados de 2020; a queda vem do patrimônio que ignora intangíveis e do colapso do spread de
  valuation entre valor e crescimento, não da "morte" do valor. Conferência: doi:10.1080/0015198X.2020.1842704 (resumo
  no OpenAlex).

### Tema 7 — Sobreajuste de backtest e testes múltiplos

- **Lo & MacKinlay (1990)**, *RFS* 3(3). Testes que usam propriedades dos dados para construir as carteiras podem dar
  inferências enganosas; o efeito pode ser substancial. Conferência: doi:10.1093/rfs/3.3.431 (resumo no OpenAlex).
- **Sullivan, Timmermann & White (1999)**, *JF* 54(5). *Reality check* aplicado ao universo inteiro de regras técnicas
  (100 anos do Dow) para quantificar o viés de *data snooping*. Conferência: doi:10.1111/0022-1082.00163 (resumo na
  Crossref).
- **White (2000)**, *Econometrica* 68(5). Teste de que o melhor modelo de uma busca não supera o benchmark (*reality
  check*). Conferência: doi:10.1111/1468-0262.00152 (resumo no OpenAlex).
- **Hansen (2005)**, *JBES* 23(4). Teste SPA: estatística studentizada e nula dependente da amostra, mais potente e
  menos sensível a alternativas ruins que o *reality check*. Conferência: doi:10.1198/073500105000000063 (resumo no
  OpenAlex).
- **Romano & Wolf (2005)**, *Econometrica* 73(4). Procedimento *stepwise* que controla o erro familiar, capta a
  dependência entre as estatísticas e recomenda studentização — formulado para várias estratégias contra um benchmark
  comum. Conferência: doi:10.1111/j.1468-0262.2005.00615.x (resumo no OpenAlex).
- **Politis & Romano (1994)**, *JASA* 89(428). Bootstrap estacionário: blocos de comprimento geométrico aleatório.
  Conferência: doi:10.1080/01621459.1994.10476870 (resumo no OpenAlex).
- **Politis & White (2004)**, *Econometric Reviews* 23(1), e **Patton, Politis & White (2009)**, *ER* 28(4). Seleção
  automática do tamanho de bloco e sua correção. Conferência: doi:10.1081/ETC-120028836 e doi:10.1080/07474930802459016
  (resumos no OpenAlex).
- **Ledoit & Wolf (2008)**, *Journal of Empirical Finance* 15(5). Para diferença de Sharpe com caudas pesadas e série
  temporal, intervalo por bootstrap studentizado de série temporal. Conferência: doi:10.1016/j.jempfin.2008.03.002
  (resumo no IDEAS).
- **Newey & West (1987)**, *Econometrica* 55(3), 703–708. Matriz de covariância robusta a heterocedasticidade e
  autocorrelação. Conferência: doi:10.2307/1913610 (resumo no OpenAlex).
- **Lo (2002)**, *FAJ* 58(4). Distribuição do Sharpe sob retornos iid e estacionários; Sharpe mensal não se anualiza
  por √12 com autocorrelação, e o anual pode ficar superestimado em até 65%. Conferência: doi:10.2469/faj.v58.n4.2453
  (resumo no OpenAlex).
- **Harvey, Liu & Zhu (2016)**, *RFS* 29(1). Com a mineração da literatura, um fator novo precisa de **t > 3,0**; a
  maioria dos achados publicados é provavelmente falsa. Conferência: doi:10.1093/rfs/hhv059 (resumo no OpenAlex).
- **Harvey & Liu (2015)**, *JPM* 42(1). "Haircut" do Sharpe de backtest pelo número de testes e barreira de lucro
  para a significância. Conferência: doi:10.3905/jpm.2015.42.1.013 (resumo no OpenAlex).
- **Hou, Xue & Zhang (2020)**, *RFS* 33(5). 452 anomalias, com microcaps mitigadas (pontos de corte da NYSE e pesos por
  valor): **65%** não passam de |t| = 1,96; com a barreira múltipla de **2,78**, **82%** falham; as replicadas têm
  magnitudes bem menores que as originais. Conferência: doi:10.1093/rfs/hhy131 (resumo na Crossref).
- **Bailey, Borwein, López de Prado & Zhu (2014)**, *Notices of the AMS* 61(5). Comprimento mínimo de backtest:
  MinBTL < 2·ln N / E[max_N]²; **com 5 anos de dados, não mais que 45 configurações independentes**, ou quase certamente
  aparece uma estratégia com Sharpe anualizado de 1 na amostra e esperado zero fora dela; MinBTL é condição
  necessária, não suficiente. Conferência: doi:10.1090/noti1105 (Crossref); texto da versão de abril/2014 no site do
  coautor (carmamaths.org/jon/backtest.pdf), seção 3.
- **Bailey, Borwein, López de Prado & Zhu (2017)**, *Journal of Computational Finance* 20(4), 39–69. Probabilidade de
  sobreajuste do backtest (PBO) por validação cruzada combinatorialmente simétrica (CSCV); o *hold-out* é pouco
  confiável em backtests. Conferência: doi:10.21314/JCF.2016.322 (página do artigo na Risk.net).
- **Bailey & López de Prado (2014)**, *JPM* 40(5). Sharpe deflacionado: corrige viés de seleção sob testes múltiplos e
  retornos não normais. Conferência: doi:10.3905/jpm.2014.40.5.094 (resumo no OpenAlex).

### Referências usadas nas armadilhas e nas premissas

- **Banz & Breen (1986)**, *JF* 41(4). Viés de antecipação e de seleção ex post na COMPUSTAT: retornos de carteiras
  por dado contábil diferem significativamente entre a base padrão e uma sem os vieses. Conferência:
  doi:10.1111/j.1540-6261.1986.tb04548.x (resumo na Crossref).
- **Fama & French (1992)**, *JF* 47(2), 427–465. O dado contábil de exercícios encerrados em t−1 é casado com retornos
  de julho de t a junho de t+1; o intervalo mínimo de 6 meses é "conservador"; em média 19,8% das empresas não entregam
  o 10-K em 90 dias. Conferência: doi:10.1111/j.1540-6261.1992.tb04398.x; texto lido no PDF (p. 429).
- **Kothari, Shanken & Sloan (1995)**, *JF* 50(1). A relação book-to-market–retorno é mais fraca e menos consistente
  que em Fama & French (1992); viés de seleção da COMPUSTAT. Conferência: doi:10.1111/j.1540-6261.1995.tb05171.x
  (resumo na Crossref).
- **Shumway (1997)**, *JF* 52(1), e **Shumway & Warther (1999)**, *JF* 54(6). Retornos de deslistagem por motivo
  negativo omitidos na CRSP são grandes; na Nasdaq, um retorno corrigido de **−55%** corrige o viés, e o efeito tamanho
  desaparece. Conferência: doi:10.1111/j.1540-6261.1997.tb03818.x e doi:10.1111/0022-1082.00192 (resumos na Crossref).
- **Fama & French (2008)**, *JF* 63(4). Algumas anomalias só existem em microcaps e pequenas (crescimento do ativo);
  outras aparecem em todos os tamanhos. Conferência: doi:10.1111/j.1540-6261.2008.01371.x (resumo na Crossref).
- **Statman (1987)**, *JFQA* 22(3). Uma carteira de ações sorteadas bem diversificada precisa de pelo menos 30 (quem
  toma emprestado) a 40 ações (quem empresta), contra a ideia de que 10 bastam. Conferência: doi:10.2307/2330969
  (resumo no OpenAlex).
- **Campbell, Lettau, Malkiel & Xu (2001)**, *JF* 56(1). Volatilidade idiossincrática maior de 1962 a 1997: o número de
  ações necessário para um dado nível de diversificação aumentou. Conferência: doi:10.1111/0022-1082.00318 (Crossref;
  resumo no IDEAS).
- **Fama & French (2002)**, *JF* 57(2). Prêmio de ações de 1951–2000 estimado por crescimento de dividendos e de lucro:
  **2,55% e 4,32%**, contra **7,43%** do retorno médio realizado. Conferência: doi:10.1111/1540-6261.00437 (resumo na
  Crossref).
- **Claus & Thomas (2001)**, *JF* 56(5). Prêmio implícito por fluxos contábeis previstos, 1985–1998: **cerca de 3% ou
  menos** nos EUA e em outros cinco mercados. Conferência: doi:10.1111/0022-1082.00384 (resumo na Crossref).
- **Gebhardt, Lee & Swaminathan (2001)**, *JAR* 39(1). Custo de capital implícito pelo lucro residual; função do setor,
  B/M, crescimento previsto e dispersão das previsões (cerca de 60% da variação). Conferência:
  doi:10.1111/1475-679X.00007 (resumo na Crossref).
- **Damodaran, prêmio implícito histórico** (página `histimpl`, dados anuais do S&P 500). Prêmio implícito (FCFE) no
  fim de cada ano: mínimo de **2,05% (1999)**, máximo de **6,43% (2008)**, **4,23% (2025)**. Média de 1997–2025:
  **4,56%**; de 2001–2025: **4,89%** (cálculo deste documento sobre a tabela). Conferência:
  pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histimpl.html (tabela lida em 17/10/2026).
- **Damodaran, prêmio por país** (página `ctryprem`, atualizada em 05/01/2026). Brasil, Moody's Ba1: spread de default
  ajustado 2,13%, **prêmio de risco-país 3,24%**, **prêmio de ações total 7,47%** (prêmio maduro 4,23% + risco-país).
  Conferência: pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html (tabela lida em 17/10/2026).

## (b) Premissas e magnitudes comparáveis às do projeto

### Premissas congeladas do H/I contra a literatura

| Premissa do projeto | O que a literatura usa ou acha | Onde a do projeto cai |
|---|---|---|
| Prêmio de risco 5% no base; 6% no conservador, 4% no otimista; ke = juro real + prêmio | Prêmio implícito dos EUA (Damodaran): 2,05%–6,43% em 1997–2025, média 4,56% (cálculo deste documento); prêmio maduro de 4,23% em jan/2026; Claus & Thomas (2001): ~3% ou menos em 1985–1998; Fama & French (2002): 2,55%–4,32% esperado contra 7,43% realizado; Lee, Myers & Swaminathan (1999): prêmios alternativos importam pouco para o poder preditivo de V/P. Damodaran soma 3,24% de risco-país para o Brasil (7,47% no total) | Base dentro da faixa do prêmio implícito dos EUA e acima das estimativas implícitas por fluxos contábeis; a faixa 4%–6% cobre o centro da série de Damodaran. Sem risco-país somado (nº204): o ke do projeto fica ~3 pp abaixo do de Damodaran para o Brasil na mesma data, com a ressalva de que o juro real do projeto é o brasileiro (NTN-B), que já embute parte do risco soberano |
| ω = 0,62 no base; 0,42 e 0,82 | Dechow, Hutton & Sloan (1999): 0,62 em média nos EUA (via Dechow & Schrand, 2004); Coelho & Aguiar (2008), Brasil 1996–2005: 0,19–0,44 (0,21 no GMM preferido; 0,44 no MQO), com a poupança como taxa; Myers (1999): ω estimado em série temporal não melhora o patrimônio | O base é o valor dos EUA; as estimativas brasileiras publicadas ficam abaixo dele, e o conservador (0,42) fica perto do MQO brasileiro. As taxas de desconto dos estudos diferem da do projeto, então os ω não são diretamente comparáveis |
| g de longo prazo = PIB esperado do Focus, teto 3% real; 0% no conservador; +0,5 pp no otimista | Nenhum valor de referência único na literatura conferida; Courteau, Kao & Richardson (2001): valor terminal com crescimento arbitrário gera erros bem maiores que o terminal baseado em preço | Âncora de mercado point-in-time em vez de crescimento arbitrário; o teto de 3% limita o problema de ke − g pequeno do Gordon. Sem paralelo direto para comparar o nível |
| Normalização: 5 exercícios, mínimo 3 | Anderson & Brooks (2006): lucro médio de 8 anos quase dobra o prêmio P/L no Reino Unido; Frankel & Lee (1998), Lee et al. (1999): previsões de analistas, não médias históricas; Li & Mohanram (2014): modelos parcimoniosos de persistência e lucro residual superam modelos cross-sectionais mais ricos | Entre o último exercício e os 8 anos de Anderson & Brooks. Sem previsão de analista, o projeto está no grupo de valor por modelo histórico, onde Lee et al. (1999) indicam perda de poder |
| Compra com P < V_cons; margem ≤ 90% | Oppenheimer (1986): as mais descontadas superam pela maior margem; Kok, Ribando & Sloan (2017): o extremo barato de fórmula seleciona números contábeis temporariamente inflados; Xiao & Arnold (2008): NCAV/MV > 1,5 | A margem de segurança (comprar abaixo de um valor conservador) segue a tradição de Graham testada nas regras NCAV; o teto de 90% corta o extremo, onde a literatura é dividida |
| N = 10, peso máximo 1/N | Statman (1987): 30–40 ações para diversificar; Campbell et al. (2001): o número necessário aumentou; DeMiguel et al. (2009): 1/N difícil de bater; carteiras brasileiras de valor publicadas com médias de 9–15 (Domingues et al., 2022) e 14–26 ações (De Paula, 2024) | Concentrada pelos padrões de diversificação, na faixa das carteiras brasileiras de valor publicadas; o 1/N segue a evidência a favor de pesos iguais |
| Venda pela tese realizada em V_base (ou V_otim); tese quebrada só após 12 meses | Frankel & Lee (1998) e Ali et al. (2003): V/P prevê retornos por até 3 anos; Bartram & Grinblatt (2018): convergência cai a zero em 34 meses; Oppenheimer (1986): períodos de 30 meses; Xiao & Arnold (2008): 5 anos; Novy-Marx & Velikov (2016): o *buy/hold spread* é a mitigação de custo mais eficaz | Comprar abaixo de V_cons e vender só em V_base ou V_otim é uma histerese do tipo *buy/hold spread*. O prazo de 12 meses para a tese quebrada é mais curto que o horizonte de convergência de 34 meses e que os 3 anos de previsibilidade do V/P |
| Mediana dos métodos aplicáveis, por cenário | Clemen (1989), Timmermann (2006), Smith & Wallis (2009), Claeskens et al. (2016), Genre et al. (2013): combinações simples batem pesos estimados; Armstrong (2001): pesos iguais, média aparada com 5 ou mais métodos; Yee (2008): o preço de mercado entra como uma das estimativas | Alinhada com o "forecast combination puzzle": sem pesos estimados. Com 2 ou 3 métodos, a mediana é a média de 2 ou o valor do meio; o projeto não usa o preço como estimativa (o preço é o termo de comparação da margem) |
| D = máx ÷ mín dos V_base ≤ 3 | Armstrong (2001): concordância entre métodos diferentes aumenta a confiança; Lobo (1992), via Armstrong: MAPE de 10,8% / 25,3% / 55,6% por terço de concordância; Diether, Malloy & Scherbina (2002): maior dispersão, menor retorno futuro | O filtro de concordância tem respaldo como indicador de confiança e de precisão. Não há na literatura conferida um limite numérico comparável a 3 |
| L = (V_otim − V_cons)/V_base ≤ 1 | Sem paralelo direto encontrado; Zhang (2006) trata incerteza de informação, não largura de cenários | Sem referência para comparar |

### Magnitudes reportadas na literatura

- **Retorno de estratégias V/P e de valor por fundamentos**
  - Long-short, EUA: valor justo "agnóstico", até 10% ao ano ajustado ao risco (Bartram & Grinblatt, 2018). As
    magnitudes de Frankel & Lee (1998) não foram lidas.
  - Long-short, Brasil, pesos iguais, sem custos: 18,34–25,38 pp ao ano entre valor e crescimento, 1989–2009 (Santos
    & Montezano, 2011).
  - Long-only, Brasil: alfas de 2,68%–4,83% ao ano em 5 fatores, 2006–2019, 9–15 ações (Domingues et al., 2022);
    1º quintil 4,5–10,0 pp ao ano acima da carteira neutra (13,20%–18,79% contra 8,74%), 2008–2022, sem custos (De
    Paula, 2024; diferença calculada neste documento); retorno anormal de ~1,3% ao mês no E/P alto, 1995–2013 (Noda et
    al., 2016).
  - Contra a regra: crescimento acima de valor no Brasil em 1995–2008 (Cordeiro & Machado, 2013); estratégias de
    fórmula sem desempenho superior convincente nos EUA (Kok et al., 2017).
  - Regras de limiar absoluto (NCAV): alfa de 1,09% ao mês nos EUA, 1969–2019, com queda em 2004–2019 (Mohanty &
    Oxman, 2026); até 19,7% ao ano ajustado ao mercado em Londres (Xiao & Arnold, 2008); abaixo do valor patrimonial no
    Brasil, +1.425 pp de retorno real acumulado sobre o Ibovespa em 1989–2009 (Santos & Montezano, 2017).
- **Sobrevida após custos**: valor de baixo giro perde pouco nos EUA (0,47% → 0,42% ao mês; Novy-Marx & Velikov,
  versão NBER); pesos iguais custam 2–3 vezes mais; fundos reais ganham pouco com valor (Patton & Weller, 2020); a
  anomalia média líquida de custos e de publicação rende 4 pb ao mês (Chen & Velikov, 2023). No Brasil, o custo total
  médio de transação estimado foi de 2,95% (1999) e 1,22% (2009) (Sanvicente, 2012), medida que abrange mais que a
  corretagem.
- **Decaimento pós-publicação**: −26% fora da amostra e −58% depois da publicação nos EUA (McLean & Pontiff, 2016);
  sem queda confiável fora dos EUA (Jacobs & Müller, 2020); viés de publicação de 12,3% (Chen & Zimmermann, 2020);
  prêmio de valor menor na 2ª metade de 1963–2019, sem rejeição estatística (Fama & French, 2021).
- **Ganho de precisão ao combinar**: −12,5% de erro em média (3%–24%) em 30 comparações (Armstrong, 2001); composto
  DCF + lucro residual mais confiável na Índia (Tiwari & Singla, 2015); concordância associada a erros menores (Lobo,
  1992, via Armstrong). Esses ganhos são de precisão de previsão; nenhum trabalho conferido mede o ganho de retorno de
  combinar métodos de valor justo numa estratégia.
- **Efeito valor no Brasil e em emergentes**: valor em todos os 18 emergentes (Cakici et al., 2013), mais forte que
  nos desenvolvidos (Hanauer & Linhart, 2015), com fatores locais melhores que globais; no Brasil, a evidência é
  majoritariamente favorável (Santos & Montezano, 2011; Noda et al., 2016; Domingues et al., 2022; De Paula, 2024),
  com uma exceção relevante (Cordeiro & Machado, 2013) e com o E/P superando o B/M (Noda et al., 2016).

## (c) Armadilhas metodológicas e como o projeto as trata

Fontes do lado do projeto: `README.md`, `cases/H_valor_justo/METODO.md`, `cases/I_valor_justo_combinado/METODO.md` e
`references/VALOR_JUSTO_METODOS.md`.

| Armadilha | Literatura | Como o projeto trata | Situação |
|---|---|---|---|
| Viés de olhar o futuro (point-in-time) | Banz & Breen (1986); Fama & French (1992) | Disciplina point-in-time no código de seleção (decisão de design 6); balanço só com `DATA_DISPONIVEL` < data da decisão; IPCA de m só a partir do dia 15 de m+1; Focus no 1º dia útil da semana seguinte; universo do ano t pela liquidez de t−1 | Tratada |
| Data de divulgação | Fama & French (1992): intervalo mínimo de 6 meses | Data observada desde ~2010/2011; antes, balanço + 90 dias (ITR) ou + 140 dias (DFP); a base não guarda a versão original dos balanços reapresentados (README, ressalva 2) | Parcial: data estimada no início da janela e versões reapresentadas |
| Sobrevivência e deslistagem | Shumway (1997); Shumway & Warther (1999); Kothari, Shanken & Sloan (1995) | Empresas canceladas presentes enquanto negociavam; fim de série: migra se é o mesmo papel, vende ao último preço se outra classe continua, perda total se não há sucessor (inclusive incorporação) — premissa conservadora (decisão de design 2, nº180) | Tratada, com viés conservador; o filtro de identidade na Economatica de hoje afeta sobretudo 1997–2000, antes da janela do H/I |
| Custos de transação e liquidez | Novy-Marx & Velikov (2016); Chen & Velikov (2023); Patton & Weller (2020); Lesmond (2005); Sanvicente (2012) | Corretagem histórica de pessoa física por ordem, 15% de IR com compensação, JCP líquido, CDI e Ibovespa investíveis com o custo da época; universo pelo critério de liquidez do NEFIN; histerese de compra e venda | Parcial: emolumentos, spread, impacto e custódia ficam fora (README, ressalva 1); o custo total estimado por Sanvicente (2012) abrange componentes fora do modelo |
| Microcapitalização | Fama & French (2008); Hou, Xue & Zhang (2020) | Universo NEFIN (volume diário acima de R$ 500 mil em mais de 80% dos pregões de t−1), 1 classe por empresa | Parcial: o limiar é nominal (mais restritivo no início); pesos iguais com teto de 1/N, não pesos por valor |
| Testes múltiplos e *data snooping* | White (2000); Hansen (2005); Romano & Wolf (2005); Harvey, Liu & Zhu (2016) | Bootstrap estacionário studentizado (Newey-West, nula imposta), Romano-Wolf por família dentro do cenário e global por aporte, aleatorização contra as simulações; todos os 30 cenários reportados | Parcial: a multiplicidade é corrigida dentro das famílias de cada estudo, não entre os estudos da escada (A–I, métodos, variantes, H_ord); sem a barreira t > 3,0 nem Sharpe deflacionado |
| Sobreajuste de parâmetros | Bailey et al. (2014, 2017); Bailey & López de Prado (2014) | Parâmetros da literatura ou de mercado, congelados antes de rodar (nº224, nº230), nunca escolhidos pelo retorno; no máximo 1 sensibilidade (o I não tem nenhuma); hipóteses registradas antes (decisão de design 8) | Tratada por desenho; PBO não calculado (não há busca de parâmetros) |
| Especificação sequencial (escolha do desenho depois de ver estudos anteriores) | Harvey, Liu & Zhu (2016); Bailey & López de Prado (2014) | O I foi congelado antes do seu código e resultado; declara fora de critério superar o melhor método do H escolhido depois; o H_ord (nº232) entra como referência fora das famílias | Parcial: as tentativas anteriores não entram no número efetivo de testes |
| Decaimento pós-publicação | Schwert (2003); McLean & Pontiff (2016); Jacobs & Müller (2020) | A janela 2001–2025 é toda posterior a Fama & French (1992) e Frankel & Lee (1998); sub-janela 2008–2025 pré-registrada como leitura descritiva | Não tratada explicitamente (sem ajuste), embora a janela já seja pós-publicação |
| Escolha de janela | Fama & French (2021); Linnainmaa & Roberts (2018) | Janela fixada por motivo técnico (3 exercícios; nº216, nº224), igual à do H; blocos não sobrepostos de 1 ano; bootstrap com bloco médio de 12 meses; sub-janela pré-registrada | Tratada (fixada antes); uma única realização histórica, com caixa por regra em 2001–07 |
| Combinação com pesos estimados × pesos iguais/mediana | Smith & Wallis (2009); Claeskens et al. (2016); Timmermann (2006) | Mediana por cenário, sem pesos estimados | Tratada |
| Régua que confunde caixa e escolha | — (próprio do desenho com caixa) | Aleatório com a mesma regra de caixa (`CX`), que copia vendas, posições e fração investida e sorteia no mesmo grupo elegível; `A_ref`, CDI e Ibovespa ao lado | Tratada |
| Ajuste de risco por fatores | Frankel & Lee (1998); Domingues et al. (2022); Hanauer & Linhart (2015) | As réguas são aleatórias, CDI e Ibovespa; o `METODO.md` do H e do I não prevê regressão em fatores locais | Não tratada |
| Classificação não point-in-time | Banz & Breen (1986) | Setor e holding pelo cadastro de hoje (limitação declarada) | Não tratada |
| Poder estatístico | Lo (2002); Harvey & Liu (2015) | O efeito mínimo detectável é reportado nas tabelas de robustez (README) | Tratada como leitura; ver (e) |

## (d) Propostas futuras (nada aqui é aplicado)

Cada item mudaria parâmetro, regra, variante, hipótese ou régua do H/I e, portanto, exigiria uma decisão nova em
`DECISOES.md` antes de qualquer implementação.

1. Régua de risco por fatores locais (mercado, tamanho, valor, momento, iliquidez do NEFIN) ao lado das réguas
   aleatórias — Domingues et al. (2022); Hanauer & Linhart (2015); Cakici et al. (2013).
2. Cenário de custo com spread e impacto, pelo estimador de Lesmond por ação e ano ou pela faixa de Sanvicente (2012) —
   Lesmond (2005); Sanvicente (2012); Novy-Marx & Velikov (2016); Chen & Velikov (2023).
3. Leitura adicional com barreira t ≥ 3,0, *haircut* do Sharpe ou Sharpe deflacionado — Harvey, Liu & Zhu (2016);
   Harvey & Liu (2015); Bailey & López de Prado (2014).
4. Teste global de superioridade sobre todas as estratégias já rodadas na escada (A–I, métodos, variantes) —
   White (2000); Hansen (2005); Romano & Wolf (2005).
5. PBO por CSCV sobre o conjunto de variantes e cenários — Bailey et al. (2017).
6. Sensibilidade de ω com a faixa brasileira publicada (0,2–0,44) ou ω por empresa ou setor — Coelho & Aguiar (2008);
   Dechow, Hutton & Sloan (1999); Myers (1999).
7. Variante de prêmio com risco-país ou com prêmio implícito variável no tempo — Damodaran (`ctryprem`, `histimpl`);
   Claus & Thomas (2001); Gebhardt, Lee & Swaminathan (2001).
8. Preço de mercado como uma das estimativas combinadas, ou pesos por precisão — Yee (2004, 2008); Penman (1998).
9. Média aparada e mais métodos na combinação (5 ou mais) — Armstrong (2001); Makridakis & Winkler (1983).
10. Prazo da tese quebrada mais longo (24–36 meses), dado o horizonte de convergência — Bartram & Grinblatt (2018);
    Frankel & Lee (1998); Ali, Hwang & Trombley (2003).
11. Janela de normalização mais longa (8 anos) — Anderson & Brooks (2006).
12. Previsão de lucro por modelo parcimonioso (EP ou RI) em vez da média histórica — Li & Mohanram (2014); Hou, van
    Dijk & Zhang (2012).
13. Filtro de fundamentos contra armadilhas de valor (já previsto como estudos J e K) — Piotroski & So (2012); Kok,
    Ribando & Sloan (2017).
14. Variante de N maior (20–30) para diversificação — Statman (1987); Campbell et al. (2001).
15. Robustez com pesos por valor ou pontos de corte por tamanho — Hou, Xue & Zhang (2020); Fama & French (2008).
16. Patrimônio ajustado por intangíveis capitalizados — Arnott, Harvey, Kalesnik & Linnainmaa (2021).
17. Sensibilidade do fim de série com retorno de deslistagem negativo fixo em vez de perda total — Shumway & Warther
    (1999); Shumway (1997).

## (e) Expectativa de magnitude (descritiva, não é critério de hipótese)

Este parágrafo é uma expectativa descritiva, registrada antes de qualquer resultado do I; não muda nem substitui as
hipóteses Hi1–Hi4, Hi1-ord e Hi2-ord. Na literatura conferida, seleções long-only de valor por fundamentos no Brasil
mostram alfas de 2,7% a 4,8% ao ano em modelos de 5 fatores (Domingues et al., 2022, 2006–2019, 9–15 ações, sem
custos mencionados) e 1º quintil de 4,5 a 10 pp ao ano acima da carteira neutra (De Paula, 2024, 2008–2022, sem
custos); long-short de valor justo chega a 10% ao ano nos EUA (Bartram & Grinblatt, 2018). Descontos plausíveis: 26%
a 58% de decaimento fora da amostra e pós-publicação nos EUA (McLean & Pontiff, 2016), possivelmente menor fora dos
EUA (Jacobs & Müller, 2020), e um custo total médio de transação no Brasil de 1,22% (2009) a 2,95% (1999), medida
que abrange mais que a corretagem modelada no projeto (Sanvicente, 2012). Aplicado aos alfas brasileiros, o desconto dá algo como 1% a 3,5% ao ano antes de spread (cálculo
deste documento), e um excesso sobre o aleatório com a mesma regra de caixa entre zero e poucos pontos percentuais ao
ano é a faixa plausível, com resultado negativo possível (Cordeiro & Machado, 2013; Kok, Ribando & Sloan, 2017). Sobre
o CDI, o excesso se dilui na fração do tempo em caixa e depende quase só da escolha: em 2008–2022 a carteira neutra
brasileira rendeu 8,74% contra 8,95% do CDI (De Paula, 2024). Poder: com t = IR·√T (Lo, 2002, sob iid), 25 anos e
teste unicaudal a 5% com 80% de poder exigem razão de informação de cerca de 0,50 — 5 pp ao ano de excesso com
tracking error de 10% contra a régua, ou 7,5 pp com 15% (cálculo deste documento, tracking error hipotético); com o I
em caixa em 2001–07 (METODO.md do I, seção 10), o trecho efetivo de ~18 anos eleva a exigência para ~0,59, e a
barreira t > 3,0 de Harvey, Liu & Zhu (2016) para ~0,60. A expectativa, portanto, fica abaixo do mínimo detectável:
o desfecho mais provável é um excesso não significante mesmo que o efeito exista. Com 4 variantes sem habilidade, o
maior Sharpe anualizado esperado ao acaso em 25 anos é de ~0,33 (fórmula do MinBTL de Bailey et al., 2014, cálculo
deste documento).

## (f) Referências

### (f.1) Conferidas

Formato: autor (ano). Título. Periódico, volume(número), páginas. DOI ou URL de conferência.

- Ali, A., Hwang, L.-S., Trombley, M. A. (2003). Residual-income-based valuation predicts future stock returns: evidence on mispricing vs. risk explanations. *The Accounting Review*, 78(2), 377–396. doi:10.2308/accr.2003.78.2.377
- Anderson, K., Brooks, C. (2006). The long-term price-earnings ratio. *Journal of Business Finance & Accounting*, 33(7–8), 1063–1086. doi:10.1111/j.1468-5957.2006.00621.x
- Armstrong, J. S. (2001). Combining forecasts. In J. S. Armstrong (ed.), *Principles of Forecasting*, 417–439. Kluwer. doi:10.1007/978-0-306-47630-3_19
- Arnott, R. D., Harvey, C. R., Kalesnik, V., Linnainmaa, J. T. (2021). Reports of value's death may be greatly exaggerated. *Financial Analysts Journal*, 77(1), 44–67. doi:10.1080/0015198X.2020.1842704
- Asness, C., Chandra, S., Ilmanen, A., Israel, R. (2017). Contrarian factor timing is deceptively difficult. *The Journal of Portfolio Management*, 43(5), 72–87. doi:10.3905/jpm.2017.43.5.072
- Asness, C. S., Moskowitz, T. J., Pedersen, L. H. (2013). Value and momentum everywhere. *The Journal of Finance*, 68(3), 929–985. doi:10.1111/jofi.12021
- Bailey, D. H., Borwein, J. M., López de Prado, M., Zhu, Q. J. (2014). Pseudo-mathematics and financial charlatanism: the effects of backtest overfitting on out-of-sample performance. *Notices of the American Mathematical Society*, 61(5), 458–471. doi:10.1090/noti1105
- Bailey, D. H., Borwein, J. M., López de Prado, M., Zhu, Q. J. (2017). The probability of backtest overfitting. *Journal of Computational Finance*, 20(4), 39–69. doi:10.21314/JCF.2016.322
- Bailey, D. H., López de Prado, M. (2014). The deflated Sharpe ratio: correcting for selection bias, backtest overfitting, and non-normality. *The Journal of Portfolio Management*, 40(5), 94–107. doi:10.3905/jpm.2014.40.5.094
- Banz, R. W., Breen, W. J. (1986). Sample-dependent results using accounting and market data: some evidence. *The Journal of Finance*, 41(4), 779–793. doi:10.1111/j.1540-6261.1986.tb04548.x
- Bartram, S. M., Grinblatt, M. (2018). Agnostic fundamental analysis works. *Journal of Financial Economics*, 128(1), 125–147. doi:10.1016/j.jfineco.2016.11.008
- Bartram, S. M., Grinblatt, M. (2021). Global market inefficiencies. *Journal of Financial Economics*, 139(1), 234–259. doi:10.1016/j.jfineco.2020.07.011
- Bates, J. M., Granger, C. W. J. (1969). The combination of forecasts. *Journal of the Operational Research Society*, 20(4), 451–468. doi:10.1057/jors.1969.103
- Bradshaw, M. T. (2004). How do analysts use their earnings forecasts in generating stock recommendations? *The Accounting Review*, 79(1), 25–50. doi:10.2308/accr.2004.79.1.25
- Cakici, N., Fabozzi, F. J., Tan, S. (2013). Size, value, and momentum in emerging market stock returns. *Emerging Markets Review*, 16, 46–65. doi:10.1016/j.ememar.2013.03.001
- Campbell, J. Y., Lettau, M., Malkiel, B. G., Xu, Y. (2001). Have individual stocks become more volatile? An empirical exploration of idiosyncratic risk. *The Journal of Finance*, 56(1), 1–43. doi:10.1111/0022-1082.00318
- Campbell, J. Y., Thompson, S. B. (2008). Predicting excess stock returns out of sample: can anything beat the historical average? *Review of Financial Studies*, 21(4), 1509–1531. doi:10.1093/rfs/hhm055
- Chen, A. Y., Velikov, M. (2023). Zeroing in on the expected returns of anomalies. *Journal of Financial and Quantitative Analysis*, 58(3), 968–1004. doi:10.1017/S0022109022000874
- Chen, A. Y., Zimmermann, T. (2020). Publication bias and the cross-section of stock returns. *The Review of Asset Pricing Studies*, 10(2), 249–289. doi:10.1093/rapstu/raz011
- Claeskens, G., Magnus, J. R., Vasnev, A. L., Wang, W. (2016). The forecast combination puzzle: a simple theoretical explanation. *International Journal of Forecasting*, 32(3), 754–762. doi:10.1016/j.ijforecast.2015.12.005
- Claus, J., Thomas, J. (2001). Equity premia as low as three percent? Evidence from analysts' earnings forecasts for domestic and international stock markets. *The Journal of Finance*, 56(5), 1629–1666. doi:10.1111/0022-1082.00384
- Clemen, R. T. (1989). Combining forecasts: a review and annotated bibliography. *International Journal of Forecasting*, 5(4), 559–583. doi:10.1016/0169-2070(89)90012-5
- Coelho, A. C. D., Aguiar, A. B. (2008). Relacionamento entre persistência do lucro residual e participação de mercado em firmas brasileiras de capital aberto. *Revista de Contabilidade e Organizações*, 2(3), 3–18. http://www.redalyc.org/articulo.oa?id=235217220002
- Cohen, R. B., Polk, C., Vuolteenaho, T. (2003). The value spread. *The Journal of Finance*, 58(2), 609–641. doi:10.1111/1540-6261.00539
- Cordeiro, R. A., Machado, M. A. V. (2013). Value or growth strategy? Empirical evidence in Brazil. *Revista Brasileira de Gestão de Negócios*, 15(46), 91–111. doi:10.7819/rbgn.v15i46.1170
- Courteau, L., Kao, J. L., Richardson, G. D. (2001). Equity valuation employing the ideal versus ad hoc terminal value expressions. *Contemporary Accounting Research*, 18(4), 625–661. doi:10.1506/77TK-1N3Q-82QU-UATR
- Damodaran, A. Historical implied equity risk premiums (`histimpl`). https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histimpl.html (lida em 17/10/2026)
- Damodaran, A. Country default spreads and risk premiums (`ctryprem`), atualizada em 05/01/2026. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html (lida em 17/10/2026)
- De Paula, E. E. (2024). *Backtesting do efeito valor em portfólios no mercado acionário brasileiro entre 2007 e 2022*. Trabalho de Conclusão de Curso, Universidade Federal de Uberlândia. `references/BacktestingEfeitoValor.pdf`
- Dechow, P. M., Hutton, A. P., Sloan, R. G. (1999). An empirical assessment of the residual income valuation model. *Journal of Accounting and Economics*, 26(1–3), 1–34. doi:10.1016/S0165-4101(98)00049-4
- Dechow, P. M., Schrand, C. M. (2004). *Earnings Quality*. The Research Foundation of CFA Institute. ISBN 0-943205-68-9. https://rpc.cfainstitute.org/research/foundation/2004/earnings-quality
- DeMiguel, V., Garlappi, L., Uppal, R. (2009). Optimal versus naive diversification: how inefficient is the 1/N portfolio strategy? *Review of Financial Studies*, 22(5), 1915–1953. doi:10.1093/rfs/hhm075
- Diether, K. B., Malloy, C. J., Scherbina, A. (2002). Differences of opinion and the cross section of stock returns. *The Journal of Finance*, 57(5), 2113–2141. doi:10.1111/0022-1082.00490
- Domingues, C. H. S., Aronne, A., Pereira, F., Magalhães, F. (2022). Piotroski, Graham e Greenblatt: uma abordagem empírica do value investing no mercado acionário brasileiro. *Brazilian Business Review*, 19(5), 475–491. doi:10.15728/bbr.2022.19.5.1.en
- Fama, E. F., French, K. R. (1992). The cross-section of expected stock returns. *The Journal of Finance*, 47(2), 427–465. doi:10.1111/j.1540-6261.1992.tb04398.x
- Fama, E. F., French, K. R. (1998). Value versus growth: the international evidence. *The Journal of Finance*, 53(6), 1975–1999. doi:10.1111/0022-1082.00080
- Fama, E. F., French, K. R. (2002). The equity premium. *The Journal of Finance*, 57(2), 637–659. doi:10.1111/1540-6261.00437
- Fama, E. F., French, K. R. (2008). Dissecting anomalies. *The Journal of Finance*, 63(4), 1653–1678. doi:10.1111/j.1540-6261.2008.01371.x
- Fama, E. F., French, K. R. (2021). The value premium. *The Review of Asset Pricing Studies*, 11(1), 105–121. doi:10.1093/rapstu/raaa021
- Fisher, K. L., Statman, M. (2006). Market timing in regressions and reality. *Journal of Financial Research*, 29(3), 293–304. doi:10.1111/j.1475-6803.2006.00179.x
- Francis, J., Olsson, P., Oswald, D. R. (2000). Comparing the accuracy and explainability of dividend, free cash flow, and abnormal earnings equity value estimates. *Journal of Accounting Research*, 38(1), 45–70. doi:10.2307/2672922
- Frankel, R., Lee, C. M. C. (1998). Accounting valuation, market expectation, and cross-sectional stock returns. *Journal of Accounting and Economics*, 25(3), 283–319. doi:10.1016/S0165-4101(98)00026-3
- Frazzini, A., Israel, R., Moskowitz, T. J. (2018). Trading costs. Working paper, SSRN. doi:10.2139/ssrn.3229719
- Galdi, F. C., Teixeira, A. J. C., Lopes, A. B. (2008). Análise empírica de modelos de valuation no ambiente brasileiro: fluxo de caixa descontado versus modelo de Ohlson (RIV). *Revista Contabilidade & Finanças*, 19(47), 31–43. doi:10.1590/S1519-70772008000200004
- Gebhardt, W. R., Lee, C. M. C., Swaminathan, B. (2001). Toward an implied cost of capital. *Journal of Accounting Research*, 39(1), 135–176. doi:10.1111/1475-679X.00007
- Genre, V., Kenny, G., Meyler, A., Timmermann, A. (2013). Combining expert forecasts: can anything beat the simple average? *International Journal of Forecasting*, 29(1), 108–121. doi:10.1016/j.ijforecast.2012.06.004
- Gleason, C. A., Johnson, W. B., Li, H. (2013). Valuation model use and the price target performance of sell-side equity analysts. *Contemporary Accounting Research*, 30(1), 80–115. doi:10.1111/j.1911-3846.2011.01142.x
- Hanauer, M. X., Lauterbach, J. G. (2019). The cross-section of emerging market stock returns. *Emerging Markets Review*, 38, 265–286. doi:10.1016/j.ememar.2018.11.009
- Hanauer, M. X., Linhart, M. (2015). Size, value, and momentum in emerging market stock returns: integrated or segmented pricing? *Asia-Pacific Journal of Financial Studies*, 44(2), 175–214. doi:10.1111/ajfs.12086
- Hansen, P. R. (2005). A test for superior predictive ability. *Journal of Business & Economic Statistics*, 23(4), 365–380. doi:10.1198/073500105000000063
- Harvey, C. R., Liu, Y. (2015). Backtesting. *The Journal of Portfolio Management*, 42(1), 13–28. doi:10.3905/jpm.2015.42.1.013
- Harvey, C. R., Liu, Y., Zhu, H. (2016). … and the cross-section of expected returns. *Review of Financial Studies*, 29(1), 5–68. doi:10.1093/rfs/hhv059
- Hou, K., van Dijk, M. A., Zhang, Y. (2012). The implied cost of capital: a new approach. *Journal of Accounting and Economics*, 53(3), 504–526. doi:10.1016/j.jacceco.2011.12.001
- Hou, K., Xue, C., Zhang, L. (2020). Replicating anomalies. *The Review of Financial Studies*, 33(5), 2019–2133. doi:10.1093/rfs/hhy131
- Jacobs, H. (2016). Market maturity and mispricing. *Journal of Financial Economics*, 122(2), 270–287. doi:10.1016/j.jfineco.2016.01.030
- Jacobs, H., Müller, S. (2020). Anomalies across the globe: once public, no longer existent? *Journal of Financial Economics*, 135(1), 213–230. doi:10.1016/j.jfineco.2019.06.004
- Jiang, X., Lee, B.-S. (2005). An empirical test of the accounting-based residual income model and the traditional dividend discount model. *The Journal of Business*, 78(4), 1465–1504. doi:10.1086/430866
- Kok, U.-W., Ribando, J., Sloan, R. (2017). Facts about formulaic value investing. *Financial Analysts Journal*, 73(2), 81–99. doi:10.2469/faj.v73.n2.2
- Kothari, S. P., Shanken, J., Sloan, R. G. (1995). Another look at the cross-section of expected stock returns. *The Journal of Finance*, 50(1), 185–224. doi:10.1111/j.1540-6261.1995.tb05171.x
- Lakonishok, J., Shleifer, A., Vishny, R. W. (1994). Contrarian investment, extrapolation, and risk. *The Journal of Finance*, 49(5), 1541–1578. doi:10.1111/j.1540-6261.1994.tb04772.x
- Ledoit, O., Wolf, M. (2008). Robust performance hypothesis testing with the Sharpe ratio. *Journal of Empirical Finance*, 15(5), 850–859. doi:10.1016/j.jempfin.2008.03.002
- Lee, C. M. C., Myers, J., Swaminathan, B. (1999). What is the intrinsic value of the Dow? *The Journal of Finance*, 54(5), 1693–1741. doi:10.1111/0022-1082.00164
- Lesmond, D. A. (2005). Liquidity of emerging markets. *Journal of Financial Economics*, 77(2), 411–452. doi:10.1016/j.jfineco.2004.01.005
- Li, K. K., Mohanram, P. (2014). Evaluating cross-sectional forecasting models for implied cost of capital. *Review of Accounting Studies*, 19(3), 1152–1185. doi:10.1007/s11142-014-9282-y
- Linnainmaa, J. T., Roberts, M. R. (2018). The history of the cross-section of stock returns. *The Review of Financial Studies*, 31(7), 2606–2649. doi:10.1093/rfs/hhy030
- Liu, J., Nissim, D., Thomas, J. (2002). Equity valuation using multiples. *Journal of Accounting Research*, 40(1), 135–172. doi:10.1111/1475-679X.00042
- Lo, A. W. (2002). The statistics of Sharpe ratios. *Financial Analysts Journal*, 58(4), 36–52. doi:10.2469/faj.v58.n4.2453
- Lo, A. W., MacKinlay, A. C. (1990). Data-snooping biases in tests of financial asset pricing models. *Review of Financial Studies*, 3(3), 431–467. doi:10.1093/rfs/3.3.431
- Lundholm, R., O'Keefe, T. (2001). Reconciling value estimates from the discounted cash flow model and the residual income model. *Contemporary Accounting Research*, 18(2), 311–335. doi:10.1506/W13B-K4BT-455N-TTR2
- Makridakis, S., Winkler, R. L. (1983). Averages of forecasts: some empirical results. *Management Science*, 29(9), 987–996. doi:10.1287/mnsc.29.9.987
- McLean, R. D., Pontiff, J. (2016). Does academic research destroy stock return predictability? *The Journal of Finance*, 71(1), 5–32. doi:10.1111/jofi.12365
- Mohanty, S. K., Oxman, J. J. (2026). Does Ben Graham's net current asset value investing continue to generate excess returns? *Review of Financial Economics*, 44(1). doi:10.1002/rfe.70034
- Myers, J. N. (1999). Implementing residual income valuation with linear information dynamics. *The Accounting Review*, 74(1), 1–28. doi:10.2308/accr.1999.74.1.1
- Newey, W. K., West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. *Econometrica*, 55(3), 703–708. doi:10.2307/1913610
- Noda, R. F., Martelanc, R., Kayo, E. K. (2016). The earnings/price risk factor in capital asset pricing models. *Revista Contabilidade & Finanças*, 27(70), 67–79. doi:10.1590/1808-057X201412060
- Novy-Marx, R., Velikov, M. (2016). A taxonomy of anomalies and their trading costs. *Review of Financial Studies*, 29(1), 104–147. doi:10.1093/rfs/hhv063 (versão NBER w20721, 2014: doi:10.3386/w20721)
- Ohlson, J. A. (1995). Earnings, book values, and dividends in equity valuation. *Contemporary Accounting Research*, 11(2), 661–687. doi:10.1111/j.1911-3846.1995.tb00461.x
- Oppenheimer, H. R. (1986). Ben Graham's net current asset values: a performance update. *Financial Analysts Journal*, 42(6), 40–47. doi:10.2469/faj.v42.n6.40
- Pätäri, E., Leivo, T. (2017). A closer look at value premium: literature review and synthesis. *Journal of Economic Surveys*, 31(1), 79–168. doi:10.1111/joes.12133
- Patton, A. J., Weller, B. M. (2020). What you see is not what you get: the costs of trading market anomalies. *Journal of Financial Economics*, 137(2), 515–549. doi:10.1016/j.jfineco.2020.02.012
- Patton, A., Politis, D. N., White, H. (2009). Correction to "Automatic block-length selection for the dependent bootstrap" by D. Politis and H. White. *Econometric Reviews*, 28(4), 372–375. doi:10.1080/07474930802459016
- Penman, S. H. (1998). Combining earnings and book value in equity valuation. *Contemporary Accounting Research*, 15(3), 291–324. doi:10.1111/j.1911-3846.1998.tb00562.x
- Penman, S. H., Sougiannis, T. (1998). A comparison of dividend, cash flow, and earnings approaches to equity valuation. *Contemporary Accounting Research*, 15(3), 343–383. doi:10.1111/j.1911-3846.1998.tb00564.x
- Piotroski, J. D., So, E. C. (2012). Identifying expectation errors in value/glamour strategies: a fundamental analysis approach. *Review of Financial Studies*, 25(9), 2841–2875. doi:10.1093/rfs/hhs061
- Politis, D. N., Romano, J. P. (1994). The stationary bootstrap. *Journal of the American Statistical Association*, 89(428), 1303–1313. doi:10.1080/01621459.1994.10476870
- Politis, D. N., White, H. (2004). Automatic block-length selection for the dependent bootstrap. *Econometric Reviews*, 23(1), 53–70. doi:10.1081/ETC-120028836
- Rapach, D. E., Strauss, J. K., Zhou, G. (2010). Out-of-sample equity premium prediction: combination forecasts and links to the real economy. *Review of Financial Studies*, 23(2), 821–862. doi:10.1093/rfs/hhp063
- Richardson, S., Tuna, İ., Wysocki, P. (2010). Accounting anomalies and fundamental analysis: a review of recent research advances. *Journal of Accounting and Economics*, 50(2–3), 410–454. doi:10.1016/j.jacceco.2010.09.008
- Romano, J. P., Wolf, M. (2005). Stepwise multiple testing as formalized data snooping. *Econometrica*, 73(4), 1237–1282. doi:10.1111/j.1468-0262.2005.00615.x
- Rouwenhorst, K. G. (1999). Local return factors and turnover in emerging stock markets. *The Journal of Finance*, 54(4), 1439–1464. doi:10.1111/0022-1082.00151
- Sant'Anna, D. P., Louzada, L. C., Queiroz, E., Ferreira, B. P. (2015). Valor de mercado e valor contábil e sua relação com os resultados anormais no mercado de capitais no Brasil. *Revista de Contabilidade e Organizações*, 9(23), 3–13. http://www.redalyc.org/articulo.oa?id=235242171001
- Santos, L. R., Montezano, R. M. S. (2011). Value and growth stocks in Brazil: risks and returns for one- and two-dimensional portfolios under different economic conditions. *Revista Contabilidade & Finanças*, 22(56), 189–202. doi:10.1590/S1519-70772011000200005
- Santos, L. R., Montezano, R. M. S. (2017). The long-run performance of Brazilian stocks traded below book value. *Revista de Gestão, Finanças e Contabilidade*, 7(1), 48–59. doi:10.18028/2238-5320/rgfc.v7n1p48-59
- Sanvicente, A. Z. (2012). Determinantes dos custos de transação no mercado de ações no Brasil. *Revista Brasileira de Finanças*, 10(2), 179–196. doi:10.12660/rbfin.v10n2.2012.3536
- Schwert, G. W. (2003). Anomalies and market efficiency. In *Handbook of the Economics of Finance*, vol. 1B, cap. 15, 939–974. Elsevier. doi:10.1016/S1574-0102(03)01024-0 (versão NBER w9277: doi:10.3386/w9277)
- Shen, P. (2003). Market timing strategies that worked. *The Journal of Portfolio Management*, 29(2), 57–68. doi:10.3905/jpm.2003.319873
- Shumway, T. (1997). The delisting bias in CRSP data. *The Journal of Finance*, 52(1), 327–340. doi:10.1111/j.1540-6261.1997.tb03818.x
- Shumway, T., Warther, V. A. (1999). The delisting bias in CRSP's Nasdaq data and its implications for the size effect. *The Journal of Finance*, 54(6), 2361–2379. doi:10.1111/0022-1082.00192
- Smith, J., Wallis, K. F. (2009). A simple explanation of the forecast combination puzzle. *Oxford Bulletin of Economics and Statistics*, 71(3), 331–355. doi:10.1111/j.1468-0084.2008.00541.x
- Statman, M. (1987). How many stocks make a diversified portfolio? *Journal of Financial and Quantitative Analysis*, 22(3), 353–363. doi:10.2307/2330969
- Stock, J. H., Watson, M. W. (2004). Combination forecasts of output growth in a seven-country data set. *Journal of Forecasting*, 23(6), 405–430. doi:10.1002/for.928
- Sullivan, R., Timmermann, A., White, H. (1999). Data-snooping, technical trading rule performance, and the bootstrap. *The Journal of Finance*, 54(5), 1647–1691. doi:10.1111/0022-1082.00163
- Timmermann, A. (2006). Forecast combinations. In *Handbook of Economic Forecasting*, vol. 1, cap. 4, 135–196. Elsevier. doi:10.1016/S1574-0706(05)01004-9
- Tiwari, R., Singla, H. K. (2015). Do combining value estimates increase valuation accuracy? Evidence from Indian chemical industry. *Journal of Accounting in Emerging Economies*, 5(2), 170–183. doi:10.1108/JAEE-09-2012-0036
- van der Hart, J., de Zwart, G., van Dijk, D. (2005). The success of stock selection strategies in emerging markets: is it risk or behavioral bias? *Emerging Markets Review*, 6(3), 238–262. doi:10.1016/j.ememar.2005.05.002
- van der Hart, J., Slagter, E., van Dijk, D. (2003). Stock selection strategies in emerging markets. *Journal of Empirical Finance*, 10(1–2), 105–132. doi:10.1016/S0927-5398(02)00022-1
- Vu, J. D. (1988). An empirical analysis of Ben Graham's net current asset value rule. *The Financial Review*, 23(2), 215–225. doi:10.1111/j.1540-6288.1988.tb00787.x
- Welch, I., Goyal, A. (2008). A comprehensive look at the empirical performance of equity premium prediction. *Review of Financial Studies*, 21(4), 1455–1508. doi:10.1093/rfs/hhm014
- White, H. (2000). A reality check for data snooping. *Econometrica*, 68(5), 1097–1126. doi:10.1111/1468-0262.00152
- Xiao, Y., Arnold, G. C. (2008). Testing Benjamin Graham's net current asset value strategy in London. *The Journal of Investing*, 17(4), 11–19. doi:10.3905/joi.2008.17.4.011
- Xu, L. (2007). Is V/P a distinct anomaly? *Review of Accounting and Finance*, 6(4), 404–418. doi:10.1108/14757700710835069
- Yee, K. K. (2004). Combining value estimates to increase accuracy. *Financial Analysts Journal*, 60(4), 23–28. doi:10.2469/faj.v60.n4.2633
- Yee, K. K. (2008). A Bayesian framework for combining valuation estimates. *Review of Quantitative Finance and Accounting*, 30(3), 339–354. doi:10.1007/s11156-007-0055-6
- Zhang, X. F. (2006). Information uncertainty and stock returns. *The Journal of Finance*, 61(1), 105–137. doi:10.1111/j.1540-6261.2006.00831.x

### (f.2) Não conferidas (não sustentam nenhuma afirmação do texto)

- Oppenheimer, H. R., Schlarbaum, G. G. (1981). Investing with Ben Graham: an ex ante test of the efficient markets
  hypothesis. *JFQA*, 16(3), 341–360 (doi:10.2307/2330242). Referência conferida na Crossref, mas o achado não: o
  resumo disponível traz só a motivação, e o texto (JSTOR, Cambridge) não estava acessível.
- Israel, R., Laursen, K., Richardson, S. (2021). Is (systematic) value investing dead? *JPM*, 47(2), 38–62
  (doi:10.3905/jpm.2020.1.194). Referência conferida na Crossref; resumo inacessível (SSRN e OpenAlex sem resumo).
- Campbell, J. Y., Shiller, R. J. (1998). Valuation ratios and the long-run stock market outlook. *JPM*, 24(2), 11–26
  (doi:10.3905/jpm.24.2.11). O resumo encontrado é o da atualização de 2001 (dados até 2000), não o do artigo de 1998.
- Lobo, G. J. (1992), sobre dispersão e precisão das previsões de analistas: citado só por meio de Armstrong (2001); os
  números usados no texto são os de Armstrong, não os do original.
- Costa Jr., N. C. A., Neves, M. B. E. (2000). Variáveis fundamentalistas e os retornos das ações. *Revista Brasileira
  de Economia*, 54(1). Volume e número conferidos no IDEAS; páginas e resumo não (a página da SciELO não respondeu).
- Contani, E. A. R. (2009), dissertação sobre prêmio de valor no Ibovespa/IBrX (2000–2009): citada por De Paula (2024);
  original não localizado.
- Lev, B., Srivastava, A. (2019). Explaining the recent failure of value investing: citado por De Paula (2024); não
  conferido.
- Asness, C., Ilmanen, A., Maloney, T. (2017). Market timing: sin a little: não localizado na Crossref; não conferido.
- Lauterbach, B., Vu, J. D. (1993). Ben Graham's net current asset value rule revisited: não localizado; não conferido.
- Haboub, A., Kartsaklas, A., Sarafidis, V. (2025). Residual income valuation and stock returns: evidence from a
  value-to-price investment strategy. arXiv:2506.00206. Pré-publicação (sem revisão por pares); magnitudes não lidas.
- Prêmio de risco implícito e realizado brasileiro (Insper, repositorio.insper.edu.br/handle/11224/8301), citado em
  `references/VALOR_JUSTO_METODOS.md`: a página devolveu acesso negado; autor, ano e números não conferidos.

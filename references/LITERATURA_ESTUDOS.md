# Literatura para os estudos H, I e J — valor justo, combinação, caixa, qualidade, custos e inferência

> Base de literatura para os estudos H (valor justo por método), I (valor justo combinado) e J (qualidade testada
> isoladamente, sem olhar preço). Este documento **não muda nenhuma especificação**: as regras, os limites, as
> variantes e as hipóteses do H e do I são as de `cases/H_valor_justo/METODO.md` e
> `cases/I_valor_justo_combinado/METODO.md` (nº224, nº230, nº232); o J ainda não foi especificado, e a seção
> "Estudo J — qualidade", no fim do arquivo, só reúne a literatura, sem decidir nada. Tudo o que, na literatura,
> mudaria uma regra já congelada está só na seção (d) ou na (J.e), como proposta futura, sem aplicação.
>
> Regras de leitura:
> - cada referência foi conferida numa fonte (DOI resolvido na Crossref, resumo no OpenAlex, IDEAS/RePEc, página do
>   periódico ou o PDF do texto) antes de ser citada; a fonte de conferência vai junto de cada entrada;
> - número só aparece quando foi lido na fonte (resumo, texto ou tabela), com o local indicado; cálculo feito neste
>   documento a partir de fórmula ou tabela publicada é marcado como **cálculo deste documento**;
> - as referências que não puderam ser conferidas estão na subseção (f.2), com o motivo, e não sustentam nenhuma
>   afirmação do texto;
> - nenhum resultado dos estudos A–I foi usado (na seção do J, a leitura de `DECISOES.md` ficou restrita às
>   decisões nº195, nº201, nº202, nº224 e nº230, que não trazem retorno).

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

---

# Estudo J — qualidade (literatura; nada aqui é especificação)

> Esta seção reúne a literatura de *quality investing* para o estudo J — qualidade testada **isoladamente, sem olhar
> preço**. O roteiro da nº201 pede construtos fixados antes, critérios absolutos por empresa sempre que possível e
> critérios próprios para bancos e seguradoras; o ponto 8 da nº202 pede pesos iguais entre construtos se houver nota.
>
> A seção **não escolhe** medida, corte, universo nem janela do J; só registra o que cada artigo define e acha. As
> regras de leitura são as do topo do arquivo, com duas marcas a mais:
> - o que vem sem marca é **afirmação do artigo citado**, com o local onde foi lido;
> - **Inferência deste documento** marca o que é leitura ou dedução nossa, não do artigo;
> - **Cálculo deste documento** marca contas feitas aqui sobre números publicados.
>
> Pela regra R1/R2 do pedido, a definição, o sinal e o peso de cada medida são os do artigo:
> - o F-score é a soma simples dos 9 sinais;
> - o QMJ é a média simples dos componentes e, dentro de cada componente, a média simples dos indicadores do artigo.
>
> Nada foi escolhido por retorno.

## (J.a) Cada medida: definição, natureza (absoluta ou relativa), pesos, resultado reportado e armadilhas

### J.a.1 — Piotroski (2000): F-score

Fonte: Piotroski (2000), *Journal of Accounting Research* 38 (Supplement), 1–41; texto lido no PDF (pp. 1–41).

**Desenho do artigo** (seções 2.3 e 3):
- **Amostra**: em cada ano fiscal de 1976 a 1996, todas as empresas da Compustat com preço e patrimônio são
  ordenadas por book-to-market (BM).
  - Ficam as do **quintil de maior BM**, com os cortes tirados da distribuição do ano fiscal anterior, para não
    olhar o futuro.
  - Resultado: **14.043 empresa-ano** de alto BM em 21 anos (seção 3.1).
- **Formação e horizonte** (seção 3.2):
  - retorno de compra e manutenção de 1 ano (e de 2 anos) a partir do **início do 5º mês depois do fim do
    exercício** ("to ensure that the necessary annual financial information is available");
  - retorno ajustado ao mercado = retorno da ação − retorno da carteira de mercado ponderada por valor no mesmo
    período;
  - **deslistagem com retorno zero**;
  - as carteiras são médias simples dos retornos das empresas, com pesos iguais (Tabela 3).
- **Uso do score**: F_SCORE = soma dos 9 indicadores binários, de 0 a 9 (seção 2.3.4).
  - O artigo chama de **"high F_SCORE" as empresas com 8 ou 9** e de **"low F_SCORE" as com 0 ou 1** (seção 3.3).
  - Os testes comparam alto × baixo e alto × todo o quintil de alto BM; a estratégia comprada no alto e vendida no
    baixo é a do resumo.
  - Na robustez ano a ano, por falta de observações, compara F ≥ 5 com F ≤ 4 (seção 5).
- **Fora das ações de valor**: o artigo **não aplica** o F-score fora do quintil de alto BM.
  - Justifica a escolha dizendo que ações de valor são "inherently more conducive to financial statement analysis
    than growth (i.e., glamour) stocks".
  - Diz também que a previsibilidade das de crescimento "appears to be momentum driven" (seção 2.1, p. 5).

**Os 9 sinais** (seções 2.3.1–2.3.3 e notas da Tabela 1; "início do ano" = ativo total no início do exercício t):

| Sinal | Definição no artigo | F = 1 se | Observação do artigo |
|---|---|---|---|
| ROA | lucro líquido antes de itens extraordinários ÷ ativo total do início do ano | ROA > 0 | benchmark zero, sem comparação com setor, mercado ou data (nota 3); versão ajustada pelo setor "not substantially different" |
| CFO | fluxo de caixa operacional ÷ ativo total do início do ano | CFO > 0 | idem |
| ΔROA | ROA do ano − ROA do ano anterior | ΔROA > 0 | — |
| ACCRUAL | (lucro antes de extraordinários − CFO) ÷ ativo total do início do ano | CFO > ROA (isto é, ACCRUAL < 0) | inclui a depreciação como accrual negativo (nota 4) |
| ΔLEVER | variação da razão dívida de longo prazo ÷ ativo total **médio** (a dívida de LP inclui a parcela classificada no circulante; nota i da Tabela 1) | a alavancagem caiu no ano anterior à formação | aumento de dívida é tratado como sinal ruim porque a amostra é de empresas em dificuldade |
| ΔLIQUID | variação da liquidez corrente (ativo circulante ÷ passivo circulante, no fim do exercício) | ΔLIQUID > 0 | a variante com corte em liquidez 1,5 dá resultado mais forte, mas não é a usada (nota 5) |
| EQ_OFFER | emissão de ações ordinárias no ano anterior à formação | não emitiu | — |
| ΔMARGIN | margem bruta (receita − CPV, ÷ receita) do ano − a do ano anterior | ΔMARGIN > 0 | — |
| ΔTURN | giro do ativo (receita ÷ ativo total do início do ano) do ano − o do ano anterior | ΔTURN > 0 | a nota j da Tabela 1 diz "average total assets"; o texto diz início do ano |

**Natureza**: **absoluta**.
- Cada sinal compara a empresa com zero ou com o próprio ano anterior. O artigo diz que o benchmark zero foi
  escolhido por não depender de "industry, market-level, or time-specific comparisons" (nota 3).
- A **amostra**, porém, é relativa (quintil de BM), e o corte de alto BM usa preço.

**Pesos**: iguais (soma simples).
- O artigo diz que os sinais "do not represent ... the optimal set" e que análise fatorial poderia extrair uma
  combinação melhor, com custo de implementabilidade (nota 2).
- Como robustez, apresenta um RANK-SCORE (sinais contínuos ordenados e somados). Ele funciona, mas "much of the loss
  in efficiency" vem de ordenar sem olhar o sinal da notícia (seção 4.2).

**Resultado reportado** (Tabela 3, retornos de 1 ano ajustados ao mercado, pesos iguais):
- todo o quintil de alto BM: **+5,9%**; alto F (8–9, n = 1.448): **+13,4%**; baixo F (0–1, n = 396): **−9,6%**;
- alto − todos = **7,5 pp** (o "at least 7.5% annually" do resumo);
- alto − baixo = **23,0 pp** (o "23% annual return" do resumo), t = 5,59; em 2 anos, alto − baixo = 43,2 pp
  (Painel C);
- ano a ano (F ≥ 5 contra F ≤ 4): diferença média de 9,7 pp, positiva em **18 de 21 anos** (seção 5);
- um ponto a mais de F-score ≈ **2,5% a 3%** de retorno ajustado em 1 ano, controlando tamanho e BM (seção 5);
- o ganho se concentra em **empresas pequenas e médias**, de baixo giro e **sem cobertura de analistas**:
  - entre as grandes, a diferenciação é "weak";
  - na Tabela 4, alto − baixo é de 0,270 nas pequenas, 0,173 nas médias e 0,021, não significante, nas grandes;
  - o resultado não depende de preço baixo da ação (Tabela 5);
- empresas de F baixo têm deslistagem por desempenho cerca de 5 vezes mais frequente (seção 7; Tabela 9: 10,1% ×
  1,8%).

**Armadilhas**:
- **testado só em ações de valor**: o efeito fora delas não é afirmação do artigo (ver J.c);
- o grupo "high" é pequeno: 1.448 de 14.043 observações (~10%, **cálculo deste documento**);
- **ambiguidade de denominador**: ΔTURN usa o ativo do início do ano no texto e o ativo médio na Tabela 1, e ΔLEVER
  usa o ativo médio; uma implementação precisa escolher uma forma e registrá-la;
- o sinal de cada variável é condicionado a empresas em dificuldade (seção 2.3: "conditioned on the fact that these
  firms are financially distressed"); em empresa saudável, mais dívida ou emissão não é necessariamente ruim;
- **deslistagem com retorno zero** (o projeto usa perda total quando não há sucessor, nº180) e pesos iguais;
- ΔMARGIN exige margem bruta e ΔLIQUID exige ativo e passivo circulantes, que bancos e seguradoras não têm.
  **Inferência deste documento**: o artigo não diz se exclui financeiras; só exige "sufficient financial statement
  data to calculate the various performance signals" (seção 3.1).

**Adaptações brasileiras publicadas** (não são do Piotroski; ver J.c):
- Lopes & Galdi (versão de trabalho) usam alto = **7–9** e baixo = **≤ 3** "due to the sample size and to special
  features of Brazilian capital markets (e.g. the low number of equity offerings)";
- Galdi & Lima (2016) usam o BrF_Score com dados trimestrais, alto = 7–9 e baixo = 0–2, e trocam o 9º sinal pelo
  **giro dos estoques**;
- Domingues et al. (2022) usam F ≥ 7 nos **dois** quintis de maior BM, com rebalanceamento trimestral, e excluem
  financeiras.

### J.a.2 — Asness, Frazzini & Pedersen: Quality Minus Junk (QMJ)

Fontes:
- versão publicada: *Review of Accounting Studies* 24(1), 34–112 (2019; online em 05/11/2018), texto lido no PDF da
  Springer (seções 3.2–3.3 e Apêndice 1);
- versão de trabalho de **09/10/2013**, lida em conference.nber.org/conf_papers/f69835.pdf (pp. 9–11 e Apêndice).

**Payout — as duas versões dizem coisas diferentes** (conferido nas duas):
- **Working paper (out/2013)**: qualidade tem **quatro** componentes, "Profitability, Growth, Safety and Payout", e
  "we combine the four measures into a single quality score" (pp. 10–11). Payout = z(z_EISS + z_DISS + z_NPOP).
- **Versão publicada (2019)**: **três** componentes; Quality = z(Profitability + Growth + Safety) (eq. 6).
  - Pela nota 2, no modelo dinâmico o payout "only comes in implicitly through its effect on residual income", e
    por isso o foco passa ao lucro residual "and not explicitly on payout (as we did in an earlier version of this
    paper)".
  - O payout **não é incorporado em outra medida**: sai do score principal e volta só como **definição
    alternativa** no Apêndice (Quality_alt = z(Profitability + Growth + Safety + Payout); Tabela 23).
  - Sobre a alternativa, a seção 6.3 diz: "All our results are robust to this alternative specification".
  - O que muda no lugar é que o crescimento passa a ser medido em **lucro residual por ação**, descontando
    rf × patrimônio ou ativo defasado.
- **Outras diferenças** da versão de 2013 para a publicada:
  - a de 2013 tem **IVOL** (volatilidade idiossincrática) na segurança e o **crescimento dos accruals** no
    crescimento;
  - a publicada tira os dois.

**Indicadores da versão publicada** (Apêndice 1, pp. 74–75; itens da Compustat; ano fiscal t salvo indicação):

| Componente | Indicador | Definição publicada | Sentido no score |
|---|---|---|---|
| Rentabilidade | GPOA | (REVT − COGS)/AT | maior é melhor |
| | ROE | IB/BE (BE = patrimônio − preferenciais) | maior é melhor |
| | ROA | IB/AT | maior é melhor |
| | CFOA | (IB + DP − ΔWC − CAPX)/AT (o PDF grafa "NB") | maior é melhor |
| | GMAR | (REVT − COGS)/SALE | maior é melhor |
| | ACC | **−(ΔWC − DP)/AT** — "low accruals", já com o sinal invertido | maior (menos accrual) é melhor |
| | (WC) | ACT − LCT − CHE + DLC + TXP | — |
| Crescimento | ΔGPOA | [(gp_t − rf·at_{t−1}) − (gp_{t−5} − rf·at_{t−6})]/at_{t−5}, por ação | maior é melhor |
| | ΔROE | [(ib_t − rf·be_{t−1}) − (ib_{t−5} − rf·be_{t−6})]/be_{t−5}, por ação | maior é melhor |
| | ΔROA | [(ib_t − rf·at_{t−1}) − (ib_{t−5} − rf·at_{t−6})]/at_{t−5}, por ação | maior é melhor |
| | ΔCFOA | [(cf_t − rf·at_{t−1}) − (cf_{t−5} − rf·at_{t−6})]/at_{t−5}, cf = IB + DP − ΔWC − CAPX, por ação | maior é melhor |
| | ΔGMAR | (gp_t − gp_{t−5})/sale_{t−5}, por ação | maior é melhor |
| Segurança | BAB | **−β**; β como em Frazzini & Pedersen (2014): desvio-padrão diário de 1 ano × correlação de 5 anos de retornos de 3 dias | menor beta é melhor |
| | LEV | **−(DLTT + DLC + MIBT + PSTK)/AT** | menos dívida é melhor |
| | O | **−O-score**, O = −1,32 − 0,407·log(ADJASSET/CPI) + 6,03·TLTA − 1,43·WCTA + 0,076·CLCA − 1,72·OENEG − 2,37·NITA − 1,83·FUTL + 0,285·INTWO − 0,521·CHIN; ADJASSET = AT + 0,1·(ME − BE) | menor risco é melhor |
| | Z | Z = (1,2·WC + 1,4·RE + 3,3·EBIT + 0,6·ME + SALE)/AT | maior é melhor |
| | EVOL | desvio-padrão do ROE trimestral em 60 trimestres (mínimo 12); sem trimestral, do ROE anual em 5 anos (5 exigidos) | menor é melhor |
| Payout (só alternativo) | EISS | −log(ações ajustadas_t / ações ajustadas_{t−1}) | menos emissão é melhor |
| | DISS | −log(dívida total_t / dívida total_{t−1}) | menos dívida nova é melhor |
| | NPOP | Σ5 anos (IB − ΔBE) ÷ Σ5 anos (REVT − COGS) (o PDF grafa "RETV") | mais payout é melhor |

**Padronização e pesos** (seção 3.2 e Apêndice 1):
- a cada mês, cada variável vira rank no corte transversal, e o rank vira z-score, z(x) = (r − μ_r)/σ_r;
- cada componente é o z da média (o artigo escreve z da soma) dos z dos seus indicadores:
  - Rentabilidade = z(z_gpoa + z_roe + z_roa + z_cfoa + z_gmar + z_acc);
  - Crescimento = z dos 5 indicadores;
  - Segurança = z(z_bab + z_lev + z_o + z_z + z_evol);
- Quality = z(Profitability + Growth + Safety);
- com indicador faltante, "we simply average the remaining ones" (p. 44).

**Inferência deste documento**: como o z-score não muda com a escala, z(soma) = z(média), e a regra R2 (média
simples) coincide com a fórmula do artigo.

**Carteiras** (seção 3.3):
- os dados contábeis do exercício encerrado em t−1 são alinhados a **junho de t** (convenção de Fama & French,
  1992);
- no fim de cada mês, as ações vão para 2 grupos de tamanho (mediana da NYSE nos EUA; percentil 80 por país fora) e,
  dentro de cada um, são ordenadas por qualidade (o resumo da seção 1 fala em top 30% e bottom 30%);
- as carteiras são **ponderadas por valor**, refeitas e rebalanceadas **todo mês**;
- QMJ = ½(Small Quality + Big Quality) − ½(Small Junk + Big Junk);
- amostra: EUA de jul/1957 a dez/2016; global com **24 mercados desenvolvidos** (nenhum emergente).

**Resultado reportado** (versão publicada):
- QMJ nos EUA (Tabela 4):
  - excesso de **0,29% ao mês** (t = 3,62);
  - alfas CAPM, de 3 e de 4 fatores de **0,39%, 0,51% e 0,60%** (t = 5,43, 8,90, 9,95);
  - Sharpe de 0,47;
- QMJ global: excesso de 0,38% (t = 3,33), alfas de 0,51%, 0,61% e 0,61% e Sharpe de 0,64; a razão de informação
  passa de 1 nos dois casos;
- alfas positivos em 23 dos 24 países (a exceção é a Nova Zelândia), e alfas de 4 fatores significantes em 18
  (seção 5.2);
- com os 5 e 6 fatores de Fama & French (2015), o alfa cai mas continua significante (Tabela 5: 6 fatores, 0,33% nos
  EUA e 0,28% global); controlar por QMJ elimina o alfa do RMW (seção 6.2);
- o QMJ tem cargas **negativas** em mercado, tamanho e valor (qualidade é cara e de beta baixo), daí o alfa maior que
  o excesso bruto (Tabela 4);
- a qualidade é persistente: o diferencial entre decis extremos continua significante 10 anos depois (Tabela 1);
- **decis** (Tabela 3):

  | Medida (ao mês) | EUA, P1 (junk) | EUA, P10 (qualidade) | Global, P1 | Global, P10 |
  |---|---|---|---|---|
  | Excesso | 0,28% | 0,70% | — | — |
  | Alfa CAPM | **−0,44%** | **+0,20%** | −0,41% | +0,29% |
  | Alfa de 4 fatores | **−0,59%** | **+0,46%** | −0,43% | +0,56% |

**Armadilhas**:
- **relativa por construção**: rank no corte transversal todo mês; não existe no artigo versão absoluta, e qualquer
  "QMJ absoluto" seria construção nova (**inferência deste documento**);
- **usa preço** em BAB (β), em O (ADJASSET usa ME) e em Z (0,6·ME/AT), e IVOL na versão de 2013:
  - isso **não é olhar preço no sentido de valuation**: nenhum múltiplo preço/fundamento entra no score;
  - mas é uso de preço, e o J "sem preço" precisa decidir e registrar se aceita medidas de risco de mercado;
- **o Z do QMJ não é o de Altman (1968)**: o QMJ divide tudo por AT, inclusive ME, enquanto o original usa ME ÷
  passivo total no X4 (Altman, 2000; ver J.a.7);
- **o O entra com o sinal invertido** (−O), e ACC, LEV, BAB e EVOL também entram com o sinal trocado ("low ...");
- o crescimento exige **6 exercícios** (t, t−5 e os denominadores defasados t−1 e t−6) e é medido por ação
  (ajustado por desdobramento); o EVOL exige 5 exercícios anuais ou 12+ trimestres. **Inferência deste documento**:
  com balanço anual desde 1995, o crescimento só existiria a partir dos exercícios de 2000–2001;
- o artigo **não exclui financeiras** explicitamente e faz a média dos indicadores disponíveis; assim, um banco sem
  CPV e sem circulante ficaria com nota parcial (**inferência deste documento**, a partir da regra de faltantes);
- o QMJ é long-short, ponderado por valor e rebalanceado todo mês: o giro e o lado vendido não existem num motor só
  comprado (**inferência deste documento**).

### J.a.3 — Novy-Marx (2013): lucratividade bruta (GP/A)

Fontes: *Journal of Financial Economics* 108(1), 1–28 (Crossref); os números foram lidos na versão de trabalho NBER
w15940 (abril/2010), não no artigo publicado.
- **Definição**: GP/A = (REVT − COGS)/AT (receita − custo dos produtos vendidos, ÷ ativo total).
  - Os dados contábeis são defasados até o fim de junho do ano seguinte.
  - As **financeiras são excluídas** (SIC de 1 dígito igual a 6) (Tabelas 2 e 4).
- **Natureza**: relativa (quintis com cortes da NYSE, ponderados por valor, rebalanceados em junho).
- **Resultado (WP)**, jul/1963–dez/2009:
  - o quintil mais lucrativo rende **0,33% ao mês** a mais que o menos lucrativo (t = 2,63);
  - o alfa de 3 fatores é de **0,55%** (t = 4,75), apesar de as lucrativas serem, em média, de crescimento (BM baixo);
  - controlar por lucratividade melhora muito as estratégias de valor (resumo).
- **Depois de custos**: decis, 1963–2012, ponderados por valor, **0,40% bruto → 0,37% líquido ao mês** (t = 2,74),
  com giro de 1,96% ao mês (Novy-Marx & Velikov, versão NBER, Tabela 3, Painel A).
- **Replicação** (Hou, Xue & Zhang, versão NBER w23394, 2017, seção 3):
  - com o ativo corrente no denominador, 0,38% ao mês (t = 2,62);
  - com o ativo **defasado** (Gla), só 0,16% (t = 1,04), porque o Gpa mistura o efeito investimento.
- **Emergentes**: a lucratividade bruta está entre as anomalias "pervasive" em 28 emergentes, enquanto as definições
  do modelo de 5 fatores (inclusive a lucratividade operacional do RMW) são "less robust" (Hanauer & Lauterbach,
  2019, resumo no IDEAS).
- **Armadilhas**:
  - não existe para bancos e seguradoras (sem CPV);
  - o denominador corrente ou defasado muda o resultado;
  - o artigo não define corte absoluto. **Inferência deste documento**: um limiar de GP/A "bom" não vem da
    literatura conferida.

### J.a.4 — Sloan (1996): accruals pelo balanço

Fonte: *The Accounting Review* 71(3), 289–315; PDF da cópia JSTOR lido (cuhk.edu.hk).
- **Definição** (eq. 1): Accruals = (ΔCA − ΔCash) − (ΔCL − ΔSTD − ΔTP) − Dep, **dividido pelo ativo total médio**
  (notas da Tabela 1), onde:
  - ΔCA = variação do ativo circulante;
  - ΔCash = variação do caixa e equivalentes;
  - ΔCL = variação do passivo circulante;
  - ΔSTD = variação da dívida no passivo circulante;
  - ΔTP = variação do IR a pagar;
  - Dep = depreciação e amortização.
  
  A DFC não é usada porque o SFAS 95 só vigorou nos 4 últimos anos da amostra.
- **Amostra e formação**:
  - NYSE e AMEX, 1962–1991, **40.679 empresa-ano**;
  - **bancos e seguradoras de vida e de ramos elementares ficam fora**, porque a Compustat não tem os dados para
    calcular os accruals;
  - retornos acumulados a partir de **4 meses** depois do fim do exercício;
  - deslistagem por liquidação com −100%.
- **Natureza**: relativa (decis de accruals).
- **Resultado** (Tabela 6): a carteira comprada no decil de menor accrual e vendida no de maior rende **10,4%** no
  1º ano ajustado por tamanho (t = 4,71), 4,8% no 2º e 3,8% (não significante) no 3º.
- **Armadilha de sinal**: accrual alto é **ruim**; o QMJ usa −accrual ("low accruals"), e o Piotroski dá 1 quando
  CFO > ROA; trocar o sinal inverte o resultado.
- **Depois**:
  - na replicação com cortes da NYSE e pesos por valor, o decil extremo rende só **−0,27% ao mês** (t = −2,13),
    contra os 10,4% ao ano de Sloan (Hou, Xue & Zhang, NBER 2017);
  - com custos, **0,27% → 0,18%** (t = 1,43, não significante) (Novy-Marx & Velikov, NBER, Tabela 3);
  - Ball et al. (2016): a lucratividade operacional por caixa (sem accruals) "subsumes accruals" na previsão do
    retorno (resumo no IDEAS).

### J.a.5 — Fama & French (2015): RMW e CMA

Fontes: *JFE* 116(1), 1–22 (Crossref; resumo no IDEAS); definições operacionais lidas nas páginas do Data Library de
Kenneth French (`f-f_5_factors_2x3`, `six_portfolios_me_op`, `six_portfolios_me_inv`, lidas em 21/10/2026).
- **Lucratividade operacional (OP)** de junho de t = (receita − CPV − despesas de juros − despesas de vendas, gerais e
  administrativas) ÷ patrimônio do último exercício encerrado em t−1; exige patrimônio positivo e receita.
- **Investimento (Inv)** = variação do ativo total do exercício de t−2 para o de t−1, ÷ ativo total de t−2.
- **RMW e CMA**:
  - RMW = média das 2 carteiras de OP robusta − média das 2 de OP fraca;
  - CMA = média das 2 conservadoras − média das 2 agressivas;
  - carteiras 2×3 ponderadas por valor, com a mediana da NYSE para tamanho e os **percentis 30 e 70 da NYSE** para OP
    e Inv;
  - formadas no fim de junho de t e mantidas de julho de t a junho de t+1.
- **Natureza**: relativa (percentis no corte transversal).
- **Resultado (resumo)**:
  - o modelo de 5 fatores supera o de 3;
  - a falha principal é não explicar o retorno baixo de ações pequenas que investem muito apesar da lucratividade
    baixa;
  - com lucratividade e investimento, o HML fica redundante na amostra.
- **Armadilhas**:
  - o CMA não é qualidade no sentido de fundamento bom: é crescimento do ativo, e mede a política de investimento;
  - a definição de OP do RMW é "less robust" em emergentes (Hanauer & Lauterbach, 2019);
  - o QMJ explica o alfa do RMW (AFP, 2019, seção 6.2).

### J.a.6 — Graham: critérios do investidor defensivo

Fonte: *The Intelligent Investor*, edição revista (Graham & Zweig, 2003), **não lida** (ver f.2).
- Os critérios abaixo foram conferidos só em fonte secundária acadêmica: Domingues et al. (2022, Tabela 2, que cita
  Graham & Zweig, 2003).
- Os detalhes que só aparecem em fontes não acadêmicas estão marcados como não conferidos.

| # | Critério (Domingues et al., 2022, Tabela 2) | Tipo | Absoluto? |
|---|---|---|---|
| 1 | Tamanho: vendas anuais de pelo menos US$ 100 milhões | porte (contábil, nominal de 1973) | sim |
| 2 | Condição financeira: ativo circulante ÷ passivo circulante ≥ 2 (a regra "dívida de longo prazo ≤ capital de giro líquido" **não foi conferida**) | qualidade | sim |
| 3 | Estabilidade: nenhum prejuízo nos últimos 10 anos | qualidade | sim |
| 4 | Dividendos pagos nos últimos 20 anos | qualidade | sim |
| 5 | Crescimento do lucro de pelo menos ⅓ (30%, nominal) em 10 anos (o uso de médias de 3 anos no início e no fim **não foi conferido**) | qualidade | sim |
| 6 | P/L ≤ 15 (o P/L sobre o lucro médio de 3 anos **não foi conferido**) | **preço** | sim |
| 7 | P/VPA × P/L ≤ 22,5 (o P/VPA ≤ 1,5 **não foi conferido**) | **preço** | sim |

- **Natureza**: todos são **absolutos** (a empresa passa ou não). Para o J "sem preço", só os critérios 1–5 cabem;
  6 e 7 são de preço (**inferência deste documento**, pela definição do J).
- **Adaptação brasileira publicada**: Domingues et al. (2022) usam a adaptação de Testa & Lima (2012, não lida):
  - receita > R$ 300 milhões;
  - liquidez corrente ≥ 1;
  - nenhum prejuízo em 10 anos;
  - dividendo no último trimestre;
  - +30% do lucro em 10 anos;
  - P/L < 15 e P/VPA × P/L < 22,5;
  - compram quem passa em **pelo menos 6 dos 7**, com alfa de 4,76% ao ano em 5 fatores (já registrado no Tema 4).
- **Armadilhas**:
  - os valores são nominais de 1973, e o critério 1 não se transporta sem correção;
  - 20 anos de dividendos exigem histórico anterior à base (dado pós-Real desde 1995; **inferência deste
    documento**);
  - a liquidez corrente não existe para bancos.

### J.a.7 — Medidas auxiliares (risco de falência, beta, G-score)

**Altman (1968), Z-score** (Altman, 2000, que reproduz o modelo de 1968):
- função discriminante original: Z = 0,012·X1 + 0,014·X2 + 0,033·X3 + 0,006·X4 + 0,999·X5, com:
  - X1 = capital de giro ÷ ativo total;
  - X2 = lucros retidos ÷ ativo total;
  - X3 = EBIT ÷ ativo total;
  - **X4 = valor de mercado do patrimônio ÷ valor contábil do passivo total**;
  - X5 = vendas ÷ ativo total;
- X1–X4 entram em percentual (10% entra como 10,0); a forma equivalente Z = 1,2·X1 + 1,4·X2 + 3,3·X3 + 0,6·X4 +
  1,0·X5 usa as razões em decimal;
- amostra: 33 **indústrias** falidas e 33 pares;
- o corte de menor erro é **2,675**; Altman recomenda o limite inferior da "zone of ignorance", **1,81**;
- para não industriais e emergentes, **Z''** = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, sem X5 e com o **patrimônio
  contábil** no X4 — sem preço;
- **absoluto** (cortes fixos), mas **usa preço** no X4 da versão original.

**Ohlson (1980), O-score**:
- os coeficientes conferidos são os reproduzidos por AFP (2019, Apêndice 1; ver J.a.2), não os do original, que não
  foi lido;
- **usa preço** (no QMJ, via ADJASSET);
- o logit foi estimado em industriais (o setor da amostra original não foi conferido).

**Risco de falência e retorno**:
- Dichev (1998): o risco de falência (medido por O e Z) **não é recompensado** com retorno maior; empresas com risco
  alto rendem **menos** que a média desde 1980 (resumo na Crossref);
- Campbell, Hilscher & Szilagyi (2008): desde 1981, ações em dificuldade têm retorno anomalamente baixo, com desvio,
  beta e cargas em valor e tamanho maiores (resumo na Crossref);
- na replicação de Hou, Xue & Zhang (NBER 2017), os decis de O e Z **não têm retorno significante** em nenhum
  horizonte (O: −0,06% a −0,36% ao mês; Z: 0,01% a −0,09%), contra 1,17% ao mês (t = 3,36) de Dichev com pesos
  iguais e cortes de todas as bolsas.

**Frazzini & Pedersen (2014), beta do BAB** (versão de maio/2013 no site do autor):
- β = ρ·σ_i/σ_m, com a volatilidade de 1 ano de retornos diários (mínimo de 120 dias) e a correlação de 5 anos de
  retornos de 3 dias (mínimo de 750 dias);
- encolhimento β = 0,6·β_TS + 0,4·1, que "does not affect how securities are sorted";
- **usa preço**.

**Mohanram (2005), G-score** (resumo na SpringerLink):
- índice de sinais para ações de **baixo BM**: lucro e caixa, estabilidade do lucro e do crescimento, e intensidade de
  P&D, capex e propaganda;
- a estratégia long-short rende excesso significante, "though most of the returns come from the short side";
- o artigo conclui: "traditional analysis appropriate for high BM stocks and growth oriented fundamental analysis
  appropriate for low BM stocks";
- na replicação de Hou, Xue & Zhang, o G1 compara o ROA com a **mediana do setor** (SIC de 2 dígitos): parte do
  G-score é relativa.

## (J.b) Tabela-resumo

| Medida | Absoluta ou relativa | Insumos contábeis | Bancos e seguradoras? | Armadilha principal |
|---|---|---|---|---|
| F-score: ROA, CFO, ΔROA, ACCRUAL | absoluta (contra zero ou o ano anterior) | lucro antes de extraordinários, FCO, ativo do início do ano, 2 exercícios | parcial (ROA e ΔROA sim; o CFO de banco é pouco informativo, **inferência deste documento**) | testado só em valor; ACCRUAL com o sinal "CFO > ROA" |
| F-score: ΔLEVER, ΔLIQUID, EQ_OFFER | absoluta (contra o ano anterior) | dívida de LP, ativo médio, ativo e passivo circulantes, emissão de ações | ΔLIQUID não; ΔLEVER sem sentido para banco (**inferência deste documento**) | sinais pensados para empresa em dificuldade; emissão × desdobramento |
| F-score: ΔMARGIN, ΔTURN | absoluta (contra o ano anterior) | receita, CPV, ativo | não (sem CPV) | denominador de ΔTURN ambíguo no artigo |
| F-score (soma) | absoluta; cortes 8–9 / 0–1 | os acima, 2 exercícios | não, como definido | amostra de valor (alto BM) e pesos iguais |
| QMJ — rentabilidade (GPOA, ROE, ROA, CFOA, GMAR, ACC) | relativa (rank → z, mensal) | receita, CPV, IB, DP, capital de giro, capex, ativo, patrimônio | parcial (ROE e ROA sim; o resto não) | ACC com sinal invertido; média dos disponíveis |
| QMJ — crescimento (Δ5 anos dos 5 acima) | relativa | os acima, 6 exercícios, por ação, rf | parcial | janela longa; lucro **residual** (usa rf) |
| QMJ — segurança (BAB, LEV, O, Z, EVOL) | relativa | dívida, ativo, circulante, lucros retidos, EBIT, ROE trimestral, **preço** (β, ME) | não para O e Z; LEV sem sentido para banco | usa preço; o Z do QMJ ≠ o Z de Altman |
| QMJ — payout (EISS, DISS, NPOP) | relativa | ações ajustadas, dívida, IB, patrimônio, 5 anos | parcial | componente só na versão de 2013 e no alternativo de 2019 |
| GP/A (Novy-Marx) | relativa (quintis/decis) | receita, CPV, ativo | não (excluídas no artigo) | ativo corrente × defasado |
| Accruals (Sloan) | relativa (decis) | circulantes, caixa, dívida de CP, IR a pagar, depreciação, ativo médio | não (excluídas por falta de dado) | sinal: accrual alto é ruim; o efeito encolheu na replicação |
| RMW (OP) | relativa (percentis 30/70 da NYSE) | receita, CPV, SG&A, juros, patrimônio | não, como definido (**inferência deste documento**) | "less robust" em emergentes |
| CMA (Inv) | relativa | ativo total de t−1 e t−2 | sim, em tese | mede investimento, não qualidade do fundamento |
| Graham defensivo (1–5) | absoluta | vendas, circulantes, 10 anos de lucro, 20 de dividendos | não (liquidez corrente) | valores nominais de 1973; 20 anos de histórico; 6 e 7 são de preço |
| Z (Altman, 1968) / Z'' | absoluta (cortes 1,81 e 2,675) | capital de giro, lucros retidos, EBIT, vendas, passivo; ME (Z) ou PL (Z'') | não (modelo de indústrias) | o Z original usa preço; o Z'' não |
| O-score (Ohlson) | absoluta como probabilidade; relativa no QMJ | ativo, passivo, circulantes, lucro de 2 anos | não | coeficientes do original não conferidos aqui |
| G-score (Mohanram) | em parte relativa (mediana do setor) | lucro, caixa, P&D, capex, propaganda, 2+ anos | não | desenhado para baixo BM; o retorno vem do lado vendido |

## (J.c) F-score fora das ações de valor; qualidade isolada; só comprado × long-short

**F-score fora do quintil de alto BM**
- O próprio Piotroski (2000) não testa e diz por que restringe (seção 2.1, citada em J.a.1).
- Mohanram (2005): para baixo BM, a análise "tradicional" é a menos adequada; o artigo propõe o G-score (resumo).
- Galdi & Lima (2016), Brasil, 2001–2011 (Tabelas 5 e 6):
  - no grupo de valor, o long-short pelo BrF_Score rende **11% ao trimestre**, significante;
  - no grupo de crescimento, o score usado é o BrG_Score, com 1,9% ao trimestre, **não significante**.
- Piotroski & So (2012): o retorno valor/glamour se concentra onde as expectativas do múltiplo destoam dos fundamentos
  (resumo, já registrado no Tema 1). Que a medida de fundamentos seja o F-score aplicado a todo o BM **não foi
  conferido** (texto não lido).
- Evidência de F-score aplicado a **todas** as ações:
  - Walkshäusl (2020), 2000–2018, desenvolvidos fora dos EUA e emergentes: alto F supera baixo F em **cerca de 10% ao
    ano**, em todos os segmentos de tamanho, controlando tamanho, BM, momento, lucratividade operacional e
    investimento (resumo na Crossref);
  - Turtle & Wang (2017): carteiras de fundamentos fortes têm desempenho condicional positivo e variável no tempo,
    maior quando a incerteza de informação é alta (resumo);
  - Novy-Marx & Velikov (NBER, Tabela 3): decis do F-score em **todo o universo**, ponderados por valor e com cortes
    da NYSE, 1963–2012, rendem só **0,20% ao mês bruto** (t = 1,04), com alfa de 4 fatores de 0,31% (t = 1,75), giro
    de 7,24% ao mês e **0,09% líquido** (t = 0,45);
  - Hou, Xue & Zhang (NBER 2017): o F-score **trimestral** rende 0,58%, 0,53% e 0,42% ao mês nos horizontes de 1, 6 e
    12 meses (t = 2,47, 2,52, 2,22), mas os alfas do modelo q são 0,13%, 0,15% e 0,07%, não significantes,
    explicados pela carga no fator de rentabilidade (Roe).
- **Inferência deste documento**: fora de valor e com pesos por valor, o F-score anual americano é fraco antes de
  custo e nulo depois; a evidência internacional de Walkshäusl é mais forte, mas só o resumo foi lido.

**Qualidade isolada, sem preço**
- O QMJ é, por construção, um score **sem múltiplo de preço**: o preço entra só no risco (β, e ME no Z e no O).
  - Testado isolado, tem alfa nos EUA e em 23 de 24 desenvolvidos (J.a.2).
  - O retorno bruto (0,29% ao mês nos EUA) é menor que o alfa (0,60%), porque o QMJ é vendido em beta, tamanho e
    valor.
- AFP (2019) também mostram que a qualidade **tem preço** (P/B maior), mas pouco: R² médio de ~10% (resumo da
  seção 1). No Brasil, Bortoluzzo et al. (2021) acham coeficiente de 0,1741 (t = 18,55) e R² de 2,7%.
- O GP/A isolado tem retorno, embora as empresas lucrativas sejam caras (Novy-Marx, 2013).

**Só comprado × long-short** (o motor do projeto só compra)
- Piotroski (2000), 1 ano: o alto F rende 7,5 pp acima do quintil de valor, e o baixo F, 15,5 pp abaixo. Assim,
  **cerca de ⅓** dos 23 pp vem do lado comprado (**cálculo deste documento**, sobre a Tabela 3).
- QMJ, decis nos EUA (**cálculo deste documento**, sobre a Tabela 3):
  - alfa CAPM de +0,20% ao mês no decil de qualidade contra −0,44% no de junk: o lado comprado responde por **~31%**
    do spread de 0,64%;
  - com 4 fatores, +0,46% contra −0,59%: **~44%**;
  - o alfa CAPM do decil de qualidade, +0,20% ao mês, é da ordem de **2,4% ao ano** (×12), antes de custos.
- Mohanram (2005): "most of the returns come from the short side".
- **Inferência deste documento**: em todas as medidas conferidas, a maior parte do spread vem de **evitar o junk**, e o
  ganho esperado da ponta comprada isolada é uma fração do long-short publicado.

## (J.d) Dado brasileiro e financeiras (sem decidir)

**O que a literatura faz com financeiras**
- **Excluem**:
  - Sloan (1996): por falta de dado — bancos, seguradoras de vida e de ramos elementares;
  - Novy-Marx (2013): SIC 6;
  - Novy-Marx & Velikov: SIC 6000–6999, no GP;
  - Domingues et al. (2022), Brasil;
  - Martins (2021), Brasil: "empresas do setor financeiro bancário" excluídas.
- **Não excluem explicitamente**:
  - Piotroski (2000): exige dado suficiente para os 9 sinais, o que na prática tira quem não tem circulante nem CPV
    (**inferência deste documento**);
  - AFP (2019): média dos indicadores disponíveis.
- **Modelos de falência**: Altman (1968) é de indústrias; o Z'' de Altman (2000) é a versão para não industriais.
- Não se achou na literatura conferida um F-score ou um QMJ próprio para bancos (**inferência deste documento**, a
  partir da busca feita).

**Adaptações já publicadas com dado brasileiro**
- **Data de formação**:
  - Lopes & Galdi: 1º de maio, porque as companhias abertas divulgam as demonstrações anuais até o fim de abril;
  - Domingues et al. (2022): só dado disponível na data, com rebalanceamento trimestral;
  - o projeto já usa `DATA_DISPONIVEL` e não precisa da defasagem fixa.
- **Cortes do F-score afrouxados** (7–9 em vez de 8–9) por amostra pequena e poucas emissões de ações (Lopes & Galdi;
  Galdi & Lima, 2016; Domingues et al., 2022, citando Baldo, 2016, não lido). A amostra de Lopes & Galdi tem só **476
  empresa-ano** de alto BM em 1994–2004.
- **Troca de indicador**: Galdi & Lima (2016) usam o giro dos estoques no lugar do giro do ativo, e o accrual calculado
  pelo balanço sobre o ativo de t−1.
- **Ações preferenciais e ordinárias**: Lopes & Galdi tratam as duas como patrimônio e usam a classe mais líquida (o
  mesmo critério do universo do projeto, nº191).
- **Universo**: Bortoluzzo et al. (2021), 2000–2018, dados da Bloomberg:
  - usam o filtro do NEFIN (volume médio > R$ 500 mil em mais de 80% dos pregões do ano anterior);
  - têm 239 empresas por ano em média;
  - estimam o beta contra o Ibovespa.

**Resultados brasileiros** (todos sem custos de transação, salvo menção)
- **Lopes & Galdi** (versão de trabalho), 1994–2004, alto BM:
  - o retorno ajustado ao mercado em 1 ano (2 anos) passa de **8,3% (11,5%) para 34,5% (98,2%)** ao selecionar as
    financeiramente fortes;
  - o long-short rende **52% ao ano** em 1994–2006;
  - o efeito vem das pequenas e médias.
- **Galdi & Lima (2016)**: ver J.c.
- **Maia et al. (2016)**: o BrF_Score se associa a retorno anormal sobretudo nas empresas fora do ISE (governança mais
  baixa), 2005–2011 (resumo).
- **Domingues et al. (2022)**: carteira Piotroski adaptada, com alfa de 4,83% ao ano em 5 fatores (Tema 4).
- **Bortoluzzo et al. (2021)**, QMJ no Brasil, 2000–2018:
  - a qualidade é persistente e tem preço;
  - o decil de maior qualidade tem alfas positivos e significantes em todas as especificações;
  - o QMJ, apesar do retorno alto, "does not have statistical significance as a new risk factor";
  - o Sharpe fica abaixo de 1, e os autores esperam resultado menor com custos;
  - a segurança tem coeficiente **negativo** no preço.
- **Martins (2021)**, dissertação, 2004–2019, Economatica, pesos iguais, rebalanceamento anual:
  - o QMJ não tem prêmio estatisticamente significante;
  - o componente de segurança é significante.
- **Emergentes**:
  - Hanauer & Lauterbach (2019): a lucratividade bruta generaliza, e as definições de Fama & French (2015) não;
  - Walkshäusl (2020): F-score com cerca de 10% ao ano em emergentes;
  - AFP (2019) **não têm emergentes** (24 desenvolvidos).

**Depois de custos e depois da publicação** (já nos Temas 5 e 6; acréscimos do J)
- **Novy-Marx & Velikov (NBER, Tabela 3)**:
  - GP: 0,40% → 0,37% ao mês;
  - accruals: 0,27% → 0,18%, não significante;
  - F-score: 0,20% → 0,09%, não significante;
  - probabilidade de falência: 0,85% → 0,24%, com giro de 26,1% ao mês.
- **McLean & Pontiff (2016)**: −26% fora da amostra e −58% depois da publicação, na média dos 97 previsores (o resumo
  não separa F-score nem qualidade).
- **Hou, Xue & Zhang (2020)**: 65% das 452 anomalias não passam de |t| = 1,96 (resumo). A versão NBER mostra o GP/A
  replicado, os accruals encolhidos, o F-score trimestral explicado pelo modelo q, e O e Z nulos.
- **Jacobs & Müller (2020)**: fora dos EUA, sem queda confiável depois da publicação (Tema 6).

## (J.e) Propostas futuras (não aplicadas)

Cada item mudaria uma regra já congelada (H, I, motor, universo ou janela) ou é uma escolha que só pode entrar por
decisão nova em `DECISOES.md`. Nada aqui é aplicado. Os itens 13 e 15 da seção (d) já cobrem o filtro de qualidade no
valor justo (o K) e a robustez com pesos por valor.

18. **Tese quebrada pelo F-score no H/I** — o "fundamento piorou" medido por queda do F-score ou por F ≤ 1, em vez de
    V_base < V_cons da compra.
    - Mudaria o ponto 17 da nº224 e o ponto 8 da nº230.
    - Fontes: Piotroski (2000); Piotroski & So (2012).
    - **Não aplicada.**
19. **Janela do J mais curta que a do H/I**, se o J usar o crescimento de 5 anos do QMJ (6 exercícios) ou os 20 anos
    de dividendos de Graham.
    - Seria uma exceção técnica nova à janela comum, como as do D, do H e do I.
    - Fontes: AFP (2019, Apêndice 1); Graham & Zweig (2003, não lido).
    - **Não aplicada.**
20. **Universo do J sem bancos e seguradoras**, ou com critérios próprios para eles (nº201).
    - Excluir mudaria o universo NEFIN comum e a régua `A_ref`, que sorteia entre todas as empresas escolhidas.
    - Fontes: Sloan (1996); Novy-Marx (2013); Domingues et al. (2022); Martins (2021).
    - **Não aplicada.**
21. **Fim de série alternativo**, com retorno de deslistagem fixo, para comparar com a literatura.
    - Os valores publicados são zero (Piotroski, 2000), −30% (AFP, 2019) e −100% (Sloan, 1996); o projeto usa perda
      total quando não há sucessor (nº180).
    - Complementa o item 17 da seção (d).
    - **Não aplicada.**
22. **Beta diário de Frazzini & Pedersen (2014)** no lugar do `beta_mensal` de 60 meses da Economatica, caso o J use
    BAB.
    - Mudaria a sensibilidade de beta do H (ponto 10 da nº224).
    - **Não aplicada.**
23. **Ponta vendida (long-short)**, para comparar com os números publicados, que são quase todos long-short.
    - Exigiria um motor novo; o motor atual só compra.
    - Fontes: AFP (2019); Piotroski (2000); Mohanram (2005).
    - **Não aplicada.**
24. **Régua de fatores locais com QMJ ou RMW brasileiros**, ao lado das réguas aleatórias.
    - Estende o item 1 da seção (d).
    - Fontes: Bortoluzzo et al. (2021); Hanauer & Lauterbach (2019).
    - **Não aplicada.**

## (J.f) Referências do J

Acréscimos às listas (f.1) e (f.2), no mesmo formato. As referências do J já presentes na (f.1) não se repetem:
Domingues et al. (2022), Fama & French (1992), Hanauer & Lauterbach (2019), Hou, Xue & Zhang (2020), Jacobs & Müller
(2020), McLean & Pontiff (2016), Novy-Marx & Velikov (2016), Piotroski & So (2012) e Shumway (1997).

### (f.1) Conferidas — acréscimos do J

- Altman, E. I. (1968). Financial ratios, discriminant analysis and the prediction of corporate bankruptcy. *The Journal of Finance*, 23(4), 589–609. doi:10.1111/j.1540-6261.1968.tb00843.x (referência na Crossref; coeficientes lidos em Altman, 2000)
- Altman, E. I. (2000). *Predicting financial distress of companies: revisiting the Z-score and ZETA® models*. Working paper, Stern School of Business, New York University, julho de 2000. PDF lido em moodle2.units.it/pluginfile.php/322514/mod_resource/content/0/Zscores.pdf
- Asness, C. S., Frazzini, A., Pedersen, L. H. (2013). *Quality minus junk*. Working paper, versão de 09/10/2013. https://conference.nber.org/conf_papers/f69835.pdf (lido)
- Asness, C. S., Frazzini, A., Pedersen, L. H. (2019). Quality minus junk. *Review of Accounting Studies*, 24(1), 34–112. doi:10.1007/s11142-018-9470-2 (PDF da Springer lido)
- Ball, R., Gerakos, J., Linnainmaa, J. T., Nikolaev, V. (2016). Accruals, cash flows, and operating profitability in the cross section of stock returns. *Journal of Financial Economics*, 121(1), 28–45. doi:10.1016/j.jfineco.2016.03.002 (resumo no IDEAS)
- Bortoluzzo, A. B., Pistili, G. N., Bortoluzzo, M. M. (2021). Analyzing the quality factor for Brazil. *Brazilian Review of Finance*, 19(3), 31–52. doi:10.12660/rbfin.v19n3.2021.83068 (PDF lido)
- Campbell, J. Y., Hilscher, J., Szilagyi, J. (2008). In search of distress risk. *The Journal of Finance*, 63(6), 2899–2939. doi:10.1111/j.1540-6261.2008.01416.x (resumo na Crossref)
- Dichev, I. D. (1998). Is the risk of bankruptcy a systematic risk? *The Journal of Finance*, 53(3), 1131–1147. doi:10.1111/0022-1082.00046 (resumo na Crossref)
- Fama, E. F., French, K. R. (2015). A five-factor asset pricing model. *Journal of Financial Economics*, 116(1), 1–22. doi:10.1016/j.jfineco.2014.10.010 (resumo no IDEAS)
- Frazzini, A., Pedersen, L. H. (2014). Betting against beta. *Journal of Financial Economics*, 111(1), 1–25. doi:10.1016/j.jfineco.2013.10.005 (resumo no OpenAlex; versão de maio/2013 lida em pages.stern.nyu.edu/~lpederse/papers/BettingAgainstBeta.pdf)
- French, K. R. Data Library: descrições dos 5 fatores (2×3) e das carteiras por tamanho × OP e tamanho × Inv. https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_5_factors_2x3.html, six_portfolios_me_op.html, six_portfolios_me_inv.html (lidas em 21/10/2026)
- Galdi, F. C., Lima, V. S.-M. (2016). Value & growth investing e PEAD no Brasil. *Revista Brasileira de Finanças*, 14(4), 551–577. doi:10.12660/rbfin.v14n4.2016.56744 (PDF lido)
- Hou, K., Xue, C., Zhang, L. (2017). *Replicating anomalies*. NBER Working Paper 23394. https://www.nber.org/papers/w23394 (PDF lido; versão de trabalho do artigo de 2020 já listado)
- Lopes, A. B., Galdi, F. C. (s.d.; citado como 2007 por Maia et al., 2016). *Financial statement analysis also separate winners from losers in Brazil*. Versão de trabalho. https://atendimentotic.fgv.br/files/2128.pdf (lido; periódico de publicação não conferido)
- Maia, S., Nossa, V., Galdi, F., Nossa, S. (2016). A utilidade do BrF_Score para as empresas não participantes do Índice de Sustentabilidade Empresarial (ISE). *BASE – Revista de Administração e Contabilidade da Unisinos*, 13(2), 93–110. doi:10.4013/base.2016.132.01 (resumo no OpenAlex; página inicial do PDF lida)
- Martins, R. A. (2021). *O fator qualidade para o mercado acionário brasileiro*. Dissertação de mestrado, PUC-Rio. https://www.maxwell.vrac.puc-rio.br/54880/54880.PDF (lida; sem revisão por pares)
- Mohanram, P. S. (2005). Separating winners from losers among low book-to-market stocks using financial statement analysis. *Review of Accounting Studies*, 10(2–3), 133–170. doi:10.1007/s11142-005-1526-4 (resumo na página da SpringerLink)
- Novy-Marx, R. (2013). The other side of value: the gross profitability premium. *Journal of Financial Economics*, 108(1), 1–28. doi:10.1016/j.jfineco.2013.01.003 (referência na Crossref; números lidos na versão NBER w15940, 2010, doi:10.3386/w15940)
- Ohlson, J. A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), a partir da p. 109. doi:10.2307/2490395 (referência na Crossref; coeficientes lidos em AFP, 2019, Apêndice 1)
- Piotroski, J. D. (2000). Value investing: the use of historical financial statement information to separate winners from losers. *Journal of Accounting Research*, 38 (Supplement), 1–41. doi:10.2307/2672906 (PDF lido)
- Sloan, R. G. (1996). Do stock prices fully reflect information in accruals and cash flows about future earnings? *The Accounting Review*, 71(3), 289–315. JSTOR: http://links.jstor.org/sici?sici=0001-4826(199607)71:3<289:DSPFRI>2.0.CO;2-H (PDF da cópia JSTOR lido em cuhk.edu.hk)
- Turtle, H. J., Wang, K. (2017). The value in fundamental accounting information. *Journal of Financial Research*, 40(1), 113–140. doi:10.1111/jfir.12119 (resumo na Crossref)
- Walkshäusl, C. (2020). Piotroski's FSCORE: international evidence. *Journal of Asset Management*, 21(2), 106–118. doi:10.1057/s41260-020-00157-2 (resumo na Crossref)

### (f.2) Não conferidas — acréscimos do J (não sustentam nenhuma afirmação do texto)

- Graham, B., Zweig, J. (2003). *The Intelligent Investor*, edição revista (HarperBusiness). O livro não foi lido; os
  critérios defensivos da J.a.6 vêm de Domingues et al. (2022, Tabela 2). Ficam sem conferência a regra "dívida de
  longo prazo ≤ capital de giro líquido", as médias de 3 anos no crescimento e no P/L, o P/VPA ≤ 1,5 e a regra própria
  das utilities, vistas só em fontes não acadêmicas.
- Ohlson (1980), tabela original de coeficientes: não lida; os números usados são os de AFP (2019).
- Piotroski & So (2012), texto: não lido. Fica sem conferência se a medida de fundamentos é o F-score aplicado a todo
  o BM; só o resumo sustenta o texto.
- Tikkanen, J., Äijö, J. (2018). Does the F-score improve the performance of different value investment strategies
  in Europe? *Journal of Asset Management*, 19(7), 495–506 (doi:10.1057/s41260-018-0098-3). Referência conferida na
  Crossref; resumo não lido.
- Asness, C., Frazzini, A., Israel, R., Moskowitz, T. J., Pedersen, L. H. (2018). Size matters, if you control your
  junk. *JFE*, 129(3), 479–509 (doi:10.1016/j.jfineco.2018.05.006). Referência conferida na Crossref; texto e resumo
  não lidos.
- Fama, E. F., French, K. R. (2006). Profitability, investment and average returns. *JFE*, 82(3), 491–518
  (doi:10.1016/j.jfineco.2005.09.009). Referência conferida na Crossref; resumo indisponível.
- Testa & Lima (2012), Baldo (2016) e Galdi (2008): citados por Domingues et al. (2022) e por Galdi & Lima (2016)
  como fonte das adaptações brasileiras; não localizados nem lidos.
- Asness, Frazzini & Pedersen, página SSRN 2312432 (versão revisada de jun/2017): vista só no resultado de busca; não
  lida.

---

# Estudo K — combinação de qualidade e valor (literatura; nada aqui é especificação)

> Esta seção reúne a literatura sobre **combinar qualidade e valor**, base do estudo K: o valor justo do I aplicado só
> entre as empresas aprovadas no portão de qualidade do J. No K, pela descrição recebida, os dois critérios são
> **absolutos**:
> - a qualidade é um portão por empresa: F-score ≥ 8 dos 9 sinais, ou o QMJ traduzido em sinais binários contra
>   limites econômicos, aprovado com média > ½;
> - o valor é a margem de segurança sobre o valor justo da própria empresa;
> - nenhum dos dois é quantil ou ranking no corte transversal.
>
> A seção **não escolhe** medida, limite, ordem, universo nem janela do K. As regras de leitura são as do topo do
> arquivo e as da seção do J (sem marca = afirmação do trabalho citado, com o local; **Inferência deste documento**;
> **Cálculo deste documento**). As definições das medidas já estão na J.a (F-score na J.a.1, QMJ na J.a.2, GP/A na
> J.a.3, critérios de Graham na J.a.6) e não se repetem; aqui entra só o que cada trabalho diz sobre a combinação.
> Nenhum resultado do projeto e nenhuma entrada de resultado do `DECISOES.md` foram lidos.
>
> Para cada trabalho: (i) como qualidade e valor são combinados; (ii) se cada critério é absoluto ou relativo;
> (iii) o resultado e o tratamento de custos; (iv) a amostra e o rebalanceamento; (v) a relevância para o K.

## (K.a) Cada trabalho: combinação, natureza dos critérios, resultado, custos, amostra e relevância

### K.a.1 — Piotroski (2000): F-score dentro das ações de valor

Fonte: a da J.a.1 (PDF lido; doi:10.2307/2672906), seções 3, 4.4 e 8.
- **Combinação**: filtro em sequência, **valor primeiro e qualidade dentro**.
  - O universo de cada ano é o quintil de maior BM; dentro dele, o F-score separa alto (8–9) de baixo (0–1).
  - O artigo não aplica o F-score fora desse quintil (J.a.1).
- **Natureza**:
  - valor **relativo** (quintil de BM, com os cortes do ano anterior);
  - qualidade **absoluta** (cada sinal contra zero ou contra o ano anterior; corte fixo em 8–9).
- **Resultado** (J.a.1, Tabela 3):
  - o alto F rende 7,5 pp ao ano acima do quintil de valor inteiro, e alto − baixo, 23 pp;
  - o ganho se concentra em pequenas e médias, de baixo giro e sem analistas;
  - nas partições de **preço de ação alto** e de **alto volume**, o alto − baixo continua significante, mas a diferença
    entre o alto F e todo o quintil de valor **não é significante**; no preço alto, a média e a mediana dessa diferença
    são "(insignificantly) negative" (seção 4.4.1).
- **Custos**: o artigo **não estima custo de transação**.
  - Pelas partições de preço e de giro, argumenta que o ganho "not likely to disappear after accounting for a low
    share price effect or additional transaction costs associated with stale prices or thinly traded securities"
    (seção 4.4.1).
  - Pesos iguais, compra e manutenção por 1 ano.
- **Amostra e rebalanceamento**: EUA, exercícios de 1976 a 1996; formação no 5º mês depois do fim do exercício;
  retenção de 1 ano (J.a.1).
- **Relevância para o K**:
  - é o caso mais próximo do K quanto à qualidade (portão absoluto, o mesmo corte 8–9), mas na ordem inversa: lá o
    valor, relativo, vem primeiro e define o universo; no K, a qualidade vem primeiro e o valor é absoluto;
  - **Inferência deste documento**: a evidência de que o portão de qualidade melhora a ponta comprada de valor vem
    sobretudo das empresas menores e menos negociadas, que o universo NEFIN do projeto tende a deixar de fora; entre as
    de preço alto e as mais negociadas, o artigo não mostra ganho significante da ponta comprada sobre o valor sem
    filtro.

### K.a.2 — Piotroski & So (2012): congruência entre o múltiplo e os fundamentos

Fonte: *Review of Financial Studies* 25(9), 2841–2875 (doi:10.1093/rfs/hhs061, Crossref); texto lido numa cópia do PDF
publicado (ver K.e), seções 1.1–1.4, 2, 4.1 e 6, e Tabela 2.
- **Combinação**: **ordenação dupla independente** (interseção de grupos), não filtro em sequência.
  - Cada ano, o BM vai a 3 grupos pelos percentis 30 e 70 da distribuição do ano anterior ("Glamour", "Middle",
    "Value"), e o F-score a 3 grupos: baixo (≤ 3), médio (4–6) e alto (≥ 7) (seção 1.1).
  - A estratégia **incongruente** compra valor com F alto e vende glamour com F baixo; a **congruente** compra valor
    com F baixo e vende glamour com F alto.
  - Os cortes de F são mais largos que os de Piotroski (2000), para ter mais observações; com os cortes originais, os
    resultados "yield similar inferences" (nota 2). Tudo é robusto a quintis de BM e de F (nota 1).
  - O texto define o grupo médio como 4–6; as legendas das tabelas dizem "between four to seven".
- **Natureza**: valor **relativo** (percentis); qualidade **absoluta** (F-score com cortes fixos).
- **Resultado** (Tabela 2: retornos de compra e manutenção de 12 meses ajustados ao tamanho, 137.304 empresa-ano):
  - valor − glamour incondicional: 11,81 pp;
  - incongruente: **22,64%** (t = 18,73); em 24 meses, 37,66%;
  - congruente: **0,14%** (t = 0,13); em 24 meses, −2,29%;
  - dentro do grupo de valor: alto F **8,26%**, grupo inteiro 6,32%, baixo F 2,21%; alto − baixo = **6,04 pp**
    (t = 5,40);
  - o efeito valor é mais forte entre as F baixas (16,59 pp) e médias (12,04 pp) que entre as altas (6,19 pp);
  - a incongruente é positiva em 35 dos 39 anos, contra 27 do valor tradicional (seção 2);
  - alfas mensais de 4 fatores, não tabulados (seção 4.1): 0,980% no grupo incongruente (t = 5,37), 0,603% no neutro
    (t = 5,77) e −0,078% no congruente (t = −0,40);
  - **cálculo deste documento**: a ponta comprada (valor com F alto) fica **1,94 pp** ao ano acima do grupo de valor
    inteiro (8,26% − 6,32%), contra 22,64 pp do long-short.
- **Custos**: não estimados. A carteira é refeita uma vez por ano "to reduce the cost of implementation associated
  with portfolio rebalancing" (seção 1.3). Os retornos são médias por empresa (pesos iguais).
- **Amostra e rebalanceamento**: EUA, 1972–2010, CRSP e Compustat; formação 4 meses depois do fim do exercício;
  retenção de 1 e 2 anos; retornos de deslistagem por Shumway & Warther (1999) (seção 1.3).
- **Relevância para o K**:
  - o artigo trata a qualidade como a medida de se o múltiplo baixo é "merecido": valor com fundamento fraco é a
    armadilha, e o efeito valor some onde preço e fundamento concordam (conclusão, seção 6). É o argumento do portão
    de qualidade do K;
  - **Inferência deste documento**: o ganho da ponta comprada, ~2 pp ao ano antes de custos e ajustado ao tamanho, é
    uma fração pequena do long-short; o K, só comprado, só pode capturar essa fração, e com margem sobre o valor justo
    no lugar do tercil de BM.
- A leitura do texto resolve a pendência registrada na (f.2) do J: a medida de fundamentos é o F-score aplicado em
  **todo** o espectro de BM (tercis), não só no quintil de valor.

### K.a.3 — Novy-Marx (2013): lucratividade bruta junto com valor

Fontes: as da J.a.3 (*JFE* 108(1), 1–28, doi:10.1016/j.jfineco.2013.01.003); números da versão NBER w15940 (abril de
2010), seções 4.2–4.4 e Tabelas 7–10, PDF lido de novo.
- **Combinação** — três formas no artigo:
  - **mistura de carteiras** 50/50 das estratégias de lucratividade e de valor (seção 4.2);
  - **ranking somado**: entre as 500 maiores não financeiras, média dos ranks de GP/A e de BM; compra 1 dólar de cada
    uma das 150 de maior média e vende 1 dólar de cada uma das 150 de menor, isto é, pesos iguais (seção 4.3.1;
    Tabela 7, Painel C);
  - **ordenação dupla independente** em quintis de GP/A e de BM, com cortes da NYSE (seção 4.4; Tabelas 8–10).
- **Natureza**: os dois critérios **relativos** (ranks, tercis e quintis).
- **Resultado** (versão NBER, jul/1963–dez/2009, sem financeiras; pesos por valor, salvo o ranking somado):
  - a mistura 50/50 rende 0,75% ao mês com desvio de 2,90%, t = 6,11 e Sharpe anual de 0,90;
  - o ranking somado nas 500 maiores rende **0,64% ao mês** long-short (t = 5,21) e Sharpe de 0,76; **58% do lucro vem
    da ponta comprada**;
  - a ponta comprada desse ranking rende 0,78% ao mês de excesso, contra 0,68% do tercil de maior BM e 0,63% do de
    maior GP/A; um terço de cada ponta gira por ano (Tabela 7);
  - na ordenação dupla, o spread de valor dentro dos quintis de GP/A é de 0,71% ao mês em média, contra 0,42% do valor
    incondicional; entre as grandes, 0,64% contra 0,29%; entre as pequenas, quase nada muda (0,87% contra 0,83%), e os
    cantos de valor lucrativo das grandes têm poucas empresas (seção 4.4.1).
- **Custos**: a versão lida **não trata custos de transação**. Para o GP/A isolado, Novy-Marx & Velikov dão 0,40% →
  0,37% ao mês (J.a.3); para a combinação com valor, ver K.a.4.
- **Amostra e rebalanceamento**: EUA, jul/1963–dez/2009; dado contábil defasado até junho; carteiras refeitas uma vez
  por ano.
- **Relevância para o K**:
  - é o argumento de que uma medida de qualidade que favorece empresas caras (as lucrativas tendem a ter BM baixo)
    complementa o valor;
  - **Inferência deste documento**: o GP/A não é critério do K, e a combinação é sempre relativa; o artigo mostra que a
    qualidade ajuda mais o valor entre as grandes, o padrão oposto ao do F-score em Piotroski (2000).

### K.a.4 — Novy-Marx (c. 2013): "The quality dimension of value investing" — as combinações lado a lado

Fonte: versão de trabalho sem data impressa (cita Novy-Marx, 2013, como "forthcoming"; amostra até dez/2012), PDF lido
(Tabelas 1–5, notas 1–9 e conclusão). É a única fonte conferida que compara, com a mesma metodologia e **com custos**,
as combinações de Graham, Greenblatt, F-score e GP/A.
- **Combinação**: em todas as estratégias, **ranking somado**: média do rank do sinal de qualidade e do rank do sinal
  de preço; a ponta comprada tem os 30% de maior média (seção 2):
  - Graham: preço = média dos ranks de B/P e E/P; qualidade = rank do "G-score", de 0 a 5 (liquidez corrente > 2;
    ativo circulante líquido > dívida de longo prazo; 10 anos de lucro positivo; 10 anos de retorno de caixa ao
    acionista; LPA pelo menos ⅓ maior que 10 anos antes);
    - o autor encurta os 20 anos de dividendos para 10, aceita recompras e ignora o porte (nota 2);
    - usa a soma de ranks em vez do produto P/L × P/VPA, para evitar o patrimônio negativo (nota 1);
  - Greenblatt: qualidade = rank do ROIC (EBIT ÷ capital tangível, isto é, capital de giro líquido + ativo fixo
    líquido); preço = rank do EY (EBIT ÷ valor da firma), "as in Greenblatt (2010)";
  - "Piotroski and So": rank do F-score + rank do B/P. **Inferência deste documento**: é a construção de Novy-Marx, não
    a de Piotroski & So (2012), que usam tercis de BM × grupos de F (K.a.2);
  - GP/A: rank do GP/A + rank do B/P.
- **Natureza**: tudo **relativo** (ranks), inclusive os critérios de Graham, que no original são absolutos.
- **Amostra, rebalanceamento e custos**:
  - EUA, jul/1963–dez/2012; grandes ≈ as 1.000 maiores, pequenas ≈ as 2.000 seguintes; financeiras excluídas;
    pesos por valor; carteiras refeitas no fim de junho (nota 3 e seção 2);
  - custo pelo spread efetivo de Hasbrouck (2009) por ação, descrito como o de ordens a mercado de tamanho médio, que
    subestima o impacto de ordens muito grandes (nota 5).
- **Resultado** (só comprado; retorno ativo líquido de custos sobre o universo, em % ao ano; Tabelas 1–4):

  | Estratégia | Grandes | Pequenas | Giro anual (grandes / pequenas) | Custo anual (grandes / pequenas) |
  |---|---|---|---|---|
  | Valor (B/P + E/P) | 2,3 | 2,7 | 31,8% / 32,9% | 0,2% / 0,4% |
  | Graham (valor + G-score) | 1,2 | 2,2 | 33,0% / 25,1% | 0,2% / 0,3% |
  | Greenblatt (EY + ROIC) | 1,9 | 2,1 | 31,0% / 28,2% | 0,2% / 0,3% |
  | "Piotroski and So" (B/P + F) | 1,8 | 3,4 | 55,1% / 50,7% | 0,3% / 0,6% |
  | GP/A + B/P | 3,1 | 3,9 | 29,1% / 25,8% | 0,2% / 0,3% |

  - alfa da ponta comprada sobre o valor e o benchmark (Tabelas 1–3): Graham −0,1% (t = −0,17) nas grandes e 0,7%
    (t = 1,84) nas pequenas; Greenblatt 1,2% (t = 1,82) e 0,3% (t = 0,46); "Piotroski and So" 0,6% (t = 1,15) e
    **1,3% (t = 2,77)**;
  - nos testes de abrangência long-short (Tabela 5), entre as grandes só Greenblatt, "Piotroski and So" e GP/A têm
    alfa significante sobre o valor, e o GP/A explica todas as demais exceto "Piotroski and So" (alfa do GP/A sobre
    ela de 5,3% ao ano, t = 4,48, contra 3,4%, t = 2,68, no sentido inverso); entre as pequenas, GP/A e "Piotroski
    and So" explicam todas as outras, exceto uma à outra (seção 6);
  - a qualidade de Graham reduz o poder do sinal na ponta comprada, sobretudo nas grandes, e ajuda só a escolher as
    perdedoras pequenas (seção 2); o autor diz que as métricas de qualidade de Graham "have not reliably forecast
    relative stock performance" (introdução);
  - a nota 9 diz que valor e lucratividade também se combinam "at the portfolio level", com o ganho vindo sobretudo de
    menor volatilidade, e que a integração no sinal capta mais;
  - **cálculo deste documento**: a diferença de retorno ativo líquido em relação ao valor puro vai de **−1,1 pp**
    (Graham, grandes) a **+1,2 pp** ao ano (GP/A, pequenas).
- **Relevância para o K**:
  - mostra que, com spread americano e rebalanceamento anual, as combinações custam pouco na ponta comprada (0,2%–0,6%
    ao ano), mas a do F-score gira 51%–55% ao ano, contra ~32% do valor puro;
  - mostra que a versão de Graham por ranks (a única cujos critérios originais são absolutos) **piora** a ponta
    comprada;
  - **Inferência deste documento**: nenhum dos testes usa portão absoluto; o resultado de Graham é o de um rank de
    G-score, não o do filtro original; e o custo modelado é só o spread de ações americanas.

### K.a.5 — Asness, Frazzini & Pedersen (2019): preço da qualidade e QARP

Fontes: as da J.a.2 (*Review of Accounting Studies* 24(1), 34–112, doi:10.1007/s11142-018-9470-2); PDF da Springer
lido de novo, seções 1, 5.6 e 6.1 e Fig. 12.
- **Combinação**: **score conjunto**, "quality at a reasonable price" (QARP), descrito como generalização do GARP
  (nota 3):
  - sinal n·Quality − z(P/B), com a mesma construção de carteira do QMJ (seção 6.1);
  - ou uma carteira combinada de QMJ e HML.
- **Natureza**: **relativa** (z-scores de ranks no corte transversal, todo mês).
- **Resultado**:
  - o alfa do QARP é maior para n próximo de 1, nos EUA e no global (Fig. 12);
  - a combinação de QMJ e HML de maior Sharpe põe ~63% no QMJ nos EUA e ~62% no global;
  - o Sharpe do QARP, por sinais ou por carteiras, é "about 0.7" nos EUA e 0,9 no global, acima de qualidade ou valor
    isolados;
  - o QARP ajuda a evitar a "value trap", comprando o que é barato em relação à qualidade (seção 6.1);
  - QMJ e HML são negativamente correlacionados (seção 1);
  - o preço da qualidade varia no tempo (mínimo em fevereiro de 2000), e um preço baixo da qualidade prevê retorno
    alto do QMJ (seção 5.6, Tabela 8).
- **Custos**: o artigo **não trata custos de transação** nem giro.
- **Amostra e rebalanceamento**: EUA de jul/1957 a dez/2016 e 24 desenvolvidos; long-short, pesos por valor,
  refeitas todo mês (J.a.2).
- **Relevância para o K**:
  - o QARP é a forma "barato em relação à qualidade" de combinar, o oposto de um portão: uma empresa de qualidade
    média entra se for barata o bastante;
  - **Inferência deste documento**: o K não deixa um critério compensar o outro; a qualidade é condição necessária. O
    valor justo, porém, já é função dos fundamentos da empresa, e a margem sobre ele mede "barato em relação ao que a
    empresa vale" — parente do QARP, mas absoluto. A previsibilidade do QMJ pelo preço da qualidade sugere que o ganho
    de exigir qualidade varia no tempo.

### K.a.6 — Greenblatt: a Magic Formula

Fontes:
- livros: Greenblatt, *The Little Book That Beats the Market* (Wiley; registros de 2005 e 2006) e *The Little Book
  That Still Beats the Market* (Wiley, 2010), referências conferidas no Open Library; **nenhum dos dois foi lido**;
- a definição vem de Novy-Marx (c. 2013, K.a.4), que cita Greenblatt (2010, p. 47), e de Domingues et al. (2022,
  seções 3.3 e 4), PDF lido de novo;
- as regras de uso vêm da página do método (magicformulainvesting.com, "How it works", lida em 22/10/2026).
- **Combinação**: **ranking somado**: ordena pelo ROIC (qualidade) e pelo EY (valor), soma as posições e compra as
  primeiras da lista (Novy-Marx; Domingues et al., 2022). O objetivo citado é comprar "good companies... only at
  bargain prices" (Greenblatt, 2010, p. 47, via Novy-Marx).
- **Natureza**: **relativa** (ranking, com número fixo de ações).
  - Na aplicação brasileira de Domingues et al. (2022) há filtros absolutos de elegibilidade: exclusão de EV/EBIT < 5
    e de valor de mercado < R$ 160 milhões ("following the pioneer author's methodology"), e ROIC mínimo de 20%,
    descrito como adaptação ao Brasil de um mínimo de 25% (o mínimo de 25% **não foi conferido** no livro).
- **Regras de uso** (página do método): manter pelo menos 20 ações, comprar ao longo de 12 meses, reter cerca de 1 ano
  e refazer. Domingues et al. dizem que o livro sugere 20 a 30 ações.
- **Resultado**:
  - o retorno publicado nos livros **não foi conferido**; Domingues et al. (2022) atribuem a Greenblatt 22,5% ao ano
    em 1988–2004 "when no restrictions are considered on any filter" (fonte secundária);
  - Novy-Marx (c. 2013): só comprada, retorno ativo líquido de 1,9% ao ano nas grandes (t = 2,59), razão de informação
    de 0,37 e maior perda relativa de 23,0%, dois terços da do valor puro; nas pequenas, pior que o valor puro (K.a.4);
  - Domingues et al. (2022), Brasil, 2006–2019: 21,92% ao ano e alfa de 2,68% ao ano em 5 fatores, com ~15 ações em
    média (não 20–30) e sem menção a custos (Tema 4);
  - Blackburn & Cakici (versão SSRN de 2017; resumo na Crossref): 1991–2016, América do Norte, Europa, Japão e Ásia; uma
    Magic Formula modificada, com lucro bruto como medida de lucratividade, tem retornos anormais significantes em
    todos os tamanhos e regiões; o resumo não fala de custos;
  - Podgórski (2026), revisão (resumo): a fórmula supera os benchmarks na maioria dos mercados, mas o resultado depende
    de custos de transação, que frequentemente consomem o alfa, de tamanho, de condição de mercado e de modificações; às
    vezes estratégias só de earnings yield vão melhor.
- **Custos**: das fontes conferidas, só Novy-Marx (c. 2013) estima custo: 0,2%–0,3% ao ano na ponta comprada, com giro
  de 28%–31% ao ano.
- **Relevância para o K**:
  - é a combinação qualidade + valor mais difundida fora da academia, mas por ranking relativo e com N fixo: compra as
    primeiras da lista mesmo quando nenhuma é barata em termos absolutos;
  - **Inferência deste documento**: o K difere nos dois pontos — exige qualidade e margem absolutas e fica em caixa
    quando nada passa; a evidência independente conferida é mista quanto ao ganho do componente de qualidade sobre o
    earnings yield sozinho.

### K.a.7 — Graham: investidor defensivo, qualidade e limite de preço

Fontes: *The Intelligent Investor* **não lido** (ver J.a.6 e a f.2 do J). Fonte secundária acadêmica acrescentada:
Novy-Marx (c. 2013, seção 2 e nota 1), que cita Graham (1973, 4ª edição revista, Harper & Row, p. 183). Nem a edição
nem o capítulo foram verificados no livro; o capítulo 14 ("Stock Selection for the Defensive Investor") aparece só em
fonte não acadêmica.
- **Combinação**: **interseção de filtros absolutos**.
  - Na citação de Novy-Marx, o investidor deve obter "(1) a minimum of quality in the past performance and current
    financial position of the company, and also (2) a minimum of quantity in terms of earnings and assets per dollar of
    price" (Graham, 1973, p. 183).
  - Dos 7 critérios, 5 são de qualidade e 2 de preço.
- **Natureza**: todos **absolutos**.
  - Novy-Marx lista os critérios de preço como P/L que "typically should not exceed 15" e P/VPA que "typically should
    not exceed 1½".
  - Graham aceitaria violar um dos dois se o outro compensasse, desde que o produto nunca passasse de **22,5**
    (nota 1).
  - O critério de condição financeira aparece como liquidez corrente > 2 **e** ativo circulante líquido > dívida de
    longo prazo.
  - **Acréscimo à J.a.6, sem alterá-la**: o P/VPA ≤ 1,5, o produto ≤ 22,5 e a regra "ativo circulante líquido > dívida
    de longo prazo", lá sem conferência em fonte acadêmica, aparecem em Novy-Marx (c. 2013); as médias de 3 anos no
    P/L e no crescimento continuam sem conferência.
- **Resultado**: nenhum backtest do próprio Graham foi conferido.
  - Novy-Marx (c. 2013), com os critérios transformados em ranks (K.a.4): a qualidade de Graham reduz a ponta comprada
    (1,2% contra 2,3% ao ano nas grandes; 2,2% contra 2,7% nas pequenas).
  - Domingues et al. (2022), Brasil, critérios absolutos adaptados, compra quem passa em ≥ 6 de 7: 36,14% ao ano e alfa
    de 4,76% ao ano em 5 fatores, ~10 ações, sem menção a custos (Tema 4 e J.a.6).
- **Custos**: nenhum estimado para a regra absoluta; Novy-Marx estima 0,2%–0,3% ao ano para a versão por ranks.
- **Relevância para o K**:
  - é a única regra conferida com a forma do K: portão de qualidade absoluto, limite de preço absoluto e número
    variável de posições;
  - **Inferência deste documento**: o limite de preço de Graham é um múltiplo fixo, igual para todas as empresas,
    enquanto o K usa a margem sobre o valor justo de cada uma; a evidência sobre a regra absoluta é só a brasileira de
    Domingues et al., com 6 de 7 critérios, não 7 de 7.

## (K.b) Tabela-resumo

| Trabalho | Combinação | Qualidade | Valor | Custos | Amostra e rebalanceamento |
|---|---|---|---|---|---|
| Piotroski (2000) | sequência: valor primeiro, qualidade dentro | absoluta (F 8–9) | relativa (quintil de BM) | não estimados; argumento qualitativo | EUA, 1976–1996; anual, 1 ano, pesos iguais |
| Piotroski & So (2012) | ordenação dupla (interseção de grupos) | absoluta (F ≥ 7 e ≤ 3) | relativa (tercis 30/70 de BM) | não estimados; refeita 1 vez por ano | EUA, 1972–2010; anual, pesos iguais, ajustado ao tamanho |
| Novy-Marx (2013) | mistura 50/50; ranking somado; ordenação dupla | relativa (GP/A) | relativa (BM) | não tratados (versão lida) | EUA, 1963–2009; anual em junho; pesos por valor (o ranking somado, pesos iguais) |
| Novy-Marx (c. 2013) | ranking somado, em todas as estratégias | relativa | relativa | spread efetivo de Hasbrouck e giro | EUA, 1963–2012; anual em junho, pesos por valor |
| AFP (2019), QARP | score conjunto; ou carteira QMJ + HML | relativa (z mensal) | relativa (z do P/B) | não tratados | EUA 1957–2016 e 24 desenvolvidos; mensal, pesos por valor |
| Greenblatt (Magic Formula) | ranking somado (ROIC + EY), N fixo | relativa | relativa | livros não lidos; ver K.a.4 | ≥ 20 ações, retenção de ~1 ano (página do método) |
| Graham (defensivo) | interseção de filtros | absoluta | absoluta (P/L ≤ 15; P/VPA ≤ 1,5; produto ≤ 22,5) | sem backtest conferido | — |
| **K (descrição recebida)** | portão de qualidade; a margem decide entre as aprovadas | **absoluta** (F ≥ 8; QMJ binário > ½) | **absoluta** (margem sobre o valor justo) | os do motor do projeto | Brasil, universo NEFIN |

## (K.c) Síntese (descritiva; nada aqui escolhe parâmetro)

**Ordem dos critérios**
- A literatura conferida combina de três formas:
  - valor primeiro, qualidade dentro: Piotroski (2000) e a carteira Piotroski de Domingues et al. (2022);
  - interseção ou ordenação dupla: Piotroski & So (2012) e Graham;
  - score conjunto, em que um critério compensa o outro: Novy-Marx (2013, c. 2013), o QARP de AFP (2019) e a Magic
    Formula.
- Nenhum trabalho conferido testa qualidade como portão absoluto com valor justo absoluto decidindo.
- **Inferência deste documento**: com os dois critérios absolutos, o conjunto elegível é a interseção, e a ordem dos
  filtros não muda quem passa. A ordem só importa:
  - quando um critério é relativo dentro do conjunto deixado pelo outro (o quintil de BM de Piotroski é tirado de todo
    o universo, não das aprovadas);
  - ou quando passam mais empresas que as N vagas e um dos critérios ordena.
  
  No K, quem ordena é a margem: o valor decide entre as aprovadas. É a divisão de papéis de Piotroski (2000) e de
  Graham (qualidade como condição, preço como escolha), e o contrário do score conjunto, em que qualidade alta
  compensa preço alto.
- O argumento comum é o da armadilha de valor: o barato com fundamento fraco tende a merecer o preço (Piotroski & So,
  2012; AFP, 2019, seção 6.1; Novy-Marx, c. 2013, conclusão).
- Onde exigir qualidade ajuda mais a ponta comprada de valor depende da medida: para o F-score, nas empresas pequenas e
  pouco negociadas (Piotroski, 2000; Novy-Marx, c. 2013); para o GP/A, também entre as grandes (Novy-Marx, 2013,
  c. 2013).

**O que esperar depois de custos**
- Só Novy-Marx (c. 2013) mede o custo da combinação: com rebalanceamento anual e spread efetivo americano, a ponta
  comprada custa 0,2%–0,6% ao ano, e a combinação com o F-score gira mais (51%–55% ao ano, contra ~32% do valor puro).
- O F-score isolado, em todo o universo, gira 7,24% ao mês e não rende nada líquido (Novy-Marx & Velikov, J.c).
- Os demais trabalhos não estimam custo; a revisão de Podgórski (2026) diz que o custo frequentemente consome o alfa da
  Magic Formula.
- **Inferência deste documento**:
  - o que a literatura sugere para o K, só comprado, é uma fração do long-short publicado: ~2 pp ao ano da ponta
    comprada de valor com F alto acima do valor sem filtro em Piotroski & So (antes de custos, ajustado ao tamanho), e
    de −1,1 a +1,2 pp ao ano de ganho da qualidade sobre o valor puro, na ponta comprada e depois de spread, em
    Novy-Marx (c. 2013);
  - no Brasil, o custo total estimado (1,22%–2,95%; Sanvicente, 2012) é maior que o spread americano usado nesses
    testes, e o portão de qualidade, por mudar a cada balanço, acrescenta saídas que o valor sozinho não tem;
  - o portão reduz o número de elegíveis, de modo que o K tende a passar mais tempo em caixa que o I;
  - somado ao decaimento pós-publicação (Tema 6), o excesso plausível do K sobre o I vai de negativo a poucos pontos
    percentuais ao ano, provavelmente abaixo do efeito mínimo detectável da seção (e).

## (K.d) Referências do K

Acréscimos às listas (f.1) e (f.2), no mesmo formato. Já presentes e não repetidas: Piotroski (2000), Piotroski & So
(2012), Novy-Marx (2013), Asness, Frazzini & Pedersen (2019), Domingues et al. (2022), Novy-Marx & Velikov (2016),
Sanvicente (2012) e Shumway & Warther (1999).
- Piotroski & So (2012): texto lido agora numa cópia do PDF publicado (com a marca de download da *RFS*), em
  https://gritcap.com/enoalroa/2020/10/Piotroski-and-So-Identifying-Expectation-Errors-in-Value-Glamour-Strategies-2012.pdf
  (cópia de terceiro); resolve a pendência da (f.2) do J.
- Piotroski (2000): PDF lido de novo em https://www.ivey.uwo.ca/media/3775523/value_investing_the_use_of_historical_financial_statement_information.pdf
  (seção 4.4.1).
- Domingues et al. (2022): PDF lido de novo (seções 3.3 e 4) em https://bbronline.com.br/index.php/bbr/article/download/719/1077.

### (f.1) Conferidas — acréscimos do K

- Blackburn, D. W., Cakici, N. (2017). *The magic formula: value, profitability, and the cross section of global stock returns*. Working paper, SSRN. doi:10.2139/ssrn.2956448 (resumo na Crossref). Publicado em *The Journal of Investment Management*, 19(2), 2021 (página do periódico; páginas e texto não conferidos)
- Greenblatt, J. *How it works*. https://www.magicformulainvesting.com/Home/HowItWorks (página do método; lida em 22/10/2026)
- Novy-Marx, R. (s.d., c. 2013). *The quality dimension of value investing*. Versão de trabalho, sem data impressa (cita Novy-Marx, 2013, como "forthcoming"; amostra até dez/2012). https://www.ivey.uwo.ca/media/3775548/novy-marx.pdf (PDF lido)
- Podgórski, K. (2026). Assessing the effectiveness of Greenblatt's Magic Formula across international stock markets: literature review. *Research Papers in Economics and Finance*, 10(1), 7–25. doi:10.18559/ref.2026.1.2790 (resumo na página do periódico)

### (f.2) Não conferidas — acréscimos do K (não sustentam nenhuma afirmação do texto)

- Greenblatt, J. (2005/2006). *The Little Book That Beats the Market*. Wiley (ISBN 978-0-471-73306-5), e Greenblatt,
  J. (2010). *The Little Book That Still Beats the Market*. Wiley (ISBN 978-0-470-62415-5). Referências conferidas no
  Open Library; os livros não foram lidos. Ficam sem conferência os retornos publicados, o ROIC mínimo de 25%, os
  filtros de tamanho e as exclusões de setores.
- Graham, B. (1973). *The Intelligent Investor*, 4ª edição revista. Harper & Row. Citado por Novy-Marx (c. 2013,
  p. 183 do livro); o livro não foi lido, e a edição, o capítulo e a página não foram verificados nele.
- Gray, W. R., Carlisle, T. E. (2012). *Quantitative Value*. Wiley (registros de 2012 e 2013 no Open Library). O livro
  não foi lido; a avaliação que ele faz da Magic Formula não sustenta nada no texto.
- Davydov, D., Tikkanen, J., Äijö, J. (2016). Magic formula vs. traditional value investment strategies in the Finnish
  stock market. *Nordic Journal of Business*, 65(3–4), 38–54. Referência listada por Podgórski (2026); o repositório da
  Universidade de Vaasa bloqueou o acesso automatizado, e o resumo foi visto só no resultado de busca.
- Hasbrouck, J. (2009), estimador de spread efetivo usado por Novy-Marx (c. 2013): citado só por meio de Novy-Marx; não
  conferido.

---

# Consensos — o que a literatura estabelecida diz e o que implica para os resultados (posterior aos resultados; nada aqui é especificação)

> Esta seção foi escrita **depois** das leituras nº258–nº261 do `DECISOES.md` e usa os resultados delas só na parte
> **Implicação**, marcada como leitura posterior aos resultados. Nada aqui muda regra, parâmetro, régua ou hipótese
> congelada de qualquer estudo; nenhuma implicação é proposta de mudança. As regras de leitura são as do topo do
> arquivo e as da seção do J:
> - cada referência foi conferida numa fonte (DOI na Crossref, resumo no OpenAlex ou no IDEAS, página do periódico,
>   PDF, ou, para relatório e dado, a página oficial), indicada ao lado; as já conferidas nas seções anteriores são
>   citadas pelo lugar onde estão, sem repetir a entrada;
> - número só aparece quando lido na fonte, com o local; **cálculo deste documento** marca contas feitas aqui;
>   **Inferência deste documento** marca leitura nossa;
> - o que não pôde ser conferido está em "Não conferidas" e não sustenta nenhuma afirmação.
>
> Números do projeto usados nas implicações (cenário principal, com corretagem, aporte anual de R$ 12 mil, N = 10,
> 2001–2025, CAGR): CDI investível 11,41%; Ibovespa 9,42%; aleatório (`A_ref`) 10,33%; mediana do núcleo do H 10,89%
> (DCF 16,97%); I 12,87%; K 12,14%; QMJ do J 10,63%; médias das 8 métricas do E, F e G, 12,32%, 13,35% e 13,55%.
> Nenhuma estratégia fundamentalista (H, I, J, K) teve excesso significante (5%, unicaudal, Romano-Wolf) ao mesmo
> tempo sobre a régua aleatória com a mesma agenda de caixa e sobre o CDI; o DCF do H teve sobre a sua régua
> (+6,27 pp, p = 0,030), não sobre o CDI; nenhuma métrica do E foi significante contra o aleatório. I e K ficam em
> caixa 60% e 69% do tempo; o K tem ~3 posições em média; o excesso mínimo detectável com 80% de poder é de ~4 pp ao
> ano contra a régua aleatória.

## Consenso 1 — Os prêmios de valor e de qualidade existem no longo prazo, mas são ruidosos e têm secas longas

- **Asness, Moskowitz & Pedersen (2013)**, *JF* 68(3). Valor e momento rendem prêmios em 8 mercados e classes de ativos
  (conferência na (f.1), Tema 4). PDF lido (Tabela I, Painel A; terços extremos, pesos por valor, excesso anualizado):
  valor nas ações dos EUA, jan/1972–jul/2011, **3,7% ao ano** (t = 1,83; Sharpe 0,29; alfa de 5,3%, t = 2,66); nas
  ações globais (EUA, Reino Unido, Europa e Japão), **6,2% ao ano** (t = 3,60; Sharpe 0,57). Quase 40 anos de valor só
  nos EUA não chegam a t = 1,96.
- **Fama & French (2021)**, *RAPS* 11(1). Prêmios de valor bem menores na 2ª metade de jul/1963–jun/2019, mas a
  volatilidade mensal impede rejeitar prêmios esperados iguais nas duas metades (resumo; conferência na (f.1),
  Tema 6). Texto não lido. Na série HML da Data Library de French (cálculo deste documento): **0,41% ao mês**
  (t = 2,98) em jul/1963–jun/1991, **0,21%** (t = 1,28) em jul/1991–jun/2019, **0,07%** (t = 0,39) em
  jan/2001–dez/2025, e perda acumulada máxima de **58%** de dez/2006 a set/2020 (Arnott et al., 2021, Tema 6, dão 55%).
- **Asness, Frazzini & Pedersen (2019)**, QMJ, *RAS* 24(1). Excesso de **0,29% ao mês** (t = 3,62) nos EUA e de
  0,38% (t = 3,33) no global; alfa de 4 fatores de 0,60% e 0,61% (Tabela 4; conferência e detalhe na J.a.2). O preço
  da qualidade varia no tempo, e um preço baixo prevê retorno alto do QMJ (seção 5.6; K.a.5).
- **NEFIN-FEA/USP, fator HML brasileiro** (série mensal; cálculo deste documento, jan/2001–dez/2025): média de
  **6,04% ao ano** (t = 1,36) no arquivo *value weighted* e de **8,10%** (t = 2,63) no *equally weighted*; os dois
  são long-short de tercis de book-to-market, sem custos. Conferência: página e arquivos do NEFIN (Referências).
- **Implicação (leitura posterior aos resultados)**: o excesso médio do E, F e G sobre o `A_ref` é de **+2,0, +3,0 e
  +3,2 pp ao ano** (cálculo deste documento), da ordem do prêmio de valor publicado e abaixo dos ~4 pp detectáveis.
  **Inferência deste documento**: 25 anos de um prêmio com essa razão sinal/ruído raramente dão significância (nem o
  HML americano deu na 2ª metade); um resultado não significante é o esperado mesmo que o prêmio exista, e não
  distingue "prêmio pequeno" de "sem prêmio".

## Consenso 2 — O retorno das anomalias publicadas cai depois da publicação

- **McLean & Pontiff (2016)**, *JF* 71(1). 97 previsores: **26% menores fora da amostra** e **58% menores depois da
  publicação** (resumo; conferência na (f.1), Tema 6). Jacobs & Müller (2020, Tema 6) só acham queda confiável nos
  EUA, e Chen & Zimmermann (2020, Tema 6) atribuem ao viés de publicação só 12,3%.
- **Harvey, Liu & Zhu (2016)**, *RFS* 29(1). Com a mineração da literatura, um fator novo precisa de **t > 3,0**
  (conferência na (f.1), Tema 7).
- **Implicação (leitura posterior aos resultados)**: os critérios do projeto (múltiplos de valor, lucro residual,
  F-score) foram publicados antes de 2001, e o QMJ circula desde 2013; a janela é, quase toda, pós-publicação.
  **Inferência deste documento**: aplicar 26%–58% de desconto aos prêmios originais leva a esperança para a faixa de
  0 a poucos pp ao ano da seção (e), que os resultados confirmam. O DCF do H, com p = 0,030 unicaudal, corresponde a
  z ≈ **1,88** (cálculo deste documento), abaixo da barreira de 3,0 para um achado entre muitas variantes; o
  Romano-Wolf do projeto já trata a multiplicidade dentro do estudo, não a de toda a escada de estudos.

## Consenso 3 — Custos de transação comem boa parte das anomalias, mais as de giro alto e pesos iguais

- **Novy-Marx & Velikov (2016)**, *RFS* 29(1). Valor (B/M, refeito 1 vez por ano, pesos por valor): bruto de **0,47% ao
  mês**, custo de **0,05%**, líquido de **0,42%**; custo de ida e volta das estratégias com pesos iguais **2 a 3 vezes**
  o das com pesos por valor; giro abaixo de 50% ao mês ainda deixa spread líquido significante (conferência e
  locais na (f.1), Tema 5). O F-score isolado gira 7,24% ao mês e não rende nada líquido (J.c).
- **Sanvicente (2012)**, *RBFin* 10(2). Custo total médio de transação no Brasil de **2,95% (1999)** a **1,22% (2009)**
  (conferência na (f.1), Tema 5).
- **Implicação (leitura posterior aos resultados)**: o cenário principal cobra corretagem; o custo total medido por
  Sanvicente abrange mais que ela (seção (e)). **Inferência deste documento**: os excessos do F e do G (que giram) e
  do J (que vende ao perder a aprovação) sobre o `A_ref` seriam menores com o custo total; como nenhum já é
  significante, o custo não muda a leitura, só reforça que o excesso líquido plausível é pequeno.

## Consenso 4 — A maioria dos gestores ativos não bate o índice depois de custos

- **Fama & French (2010)**, *JF* 65(5). Fundos de ações americanos ativos, jan/1984–set/2006: a carteira agregada é
  quase o mercado, e o custo aparece inteiro como retorno menor; interceptos de 3 e 4 fatores dos retornos líquidos,
  com pesos iguais e por valor, de **−0,81% a −1,00% ao ano** (t de −2,05 a −3,02); brutos, de −0,05% a 0,39% e não
  significantes (p. 1921); desvio-padrão do alfa verdadeiro bruto de ~**1,25% ao ano**, com menos de 16% dos fundos
  acima de 1,25% (introdução). Conferência: resumo na Crossref; PDF lido (cópia em site de curso da Tuck).
- **Borges & Martelanc (2015)**, *Revista de Administração (RAUSP)* 50(2). Brasil, metodologia de Fama & French com 10
  mil fundos simulados: há habilidade em gerar alfa positivo, sobretudo nos fundos grandes. O resumo não traz o
  tamanho do efeito. Conferência: resumo no OpenAlex.
- **SPIVA (S&P Dow Jones Indices)**: não conferido (ver "Não conferidas"); nenhum número dele é usado aqui.
- **Implicação (leitura posterior aos resultados)**: não bater o CDI e o `A_ref` de forma significante é o resultado
  típico da gestão ativa medida com rigor, não uma anomalia do projeto. **Inferência deste documento**: o `A_ref` faz
  o papel do contrafactual sem habilidade que Fama & French constroem por bootstrap; a evidência brasileira (Borges &
  Martelanc) deixa aberta a existência de alguma habilidade, sem dizer quanto.

## Consenso 5 — Múltiplos do mercado preveem mal o retorno agregado; timing por valuation é frágil

- **Welch & Goyal (2008)**, *RFS* 21(4). Os previsores do prêmio de ações da literatura previram mal dentro e fora da
  amostra "for 30 years now", são instáveis e não teriam ajudado a fazer timing (resumo; conferência na (f.1),
  Tema 3). Campbell & Thompson (2008, Tema 3) acham ganho fora da amostra pequeno, com restrições de sinal.
- **Implicação (leitura posterior aos resultados)**: H, I e K fazem timing implícito ao ir para o CDI quando nada
  passa na margem (I e K em caixa 60% e 69% do tempo). **Inferência deste documento**: a régua com a mesma agenda de
  caixa isola a escolha das ações do efeito do caixa; o caixa em si foi favorável no período porque o CDI (11,41%)
  rendeu mais que o Ibovespa (9,42%) e que o `A_ref` (10,33%) — circunstância do período (Consenso 10), que a
  literatura de timing não permite tomar como regra.

## Consenso 6 — O retorno das ações é concentrado em poucas vencedoras

- **Bessembinder (2018)**, *JFE* 129(3). EUA, CRSP desde 1926: a **maioria** das ações rende menos que a letra do
  Tesouro de 1 mês ao longo da vida; as **4%** de melhor desempenho explicam o ganho líquido do mercado inteiro, e as
  demais, juntas, empatam com a letra do Tesouro; a causa é a assimetria positiva, e o resultado ajuda a explicar por
  que estratégias ativas pouco diversificadas costumam ficar abaixo da média (resumo no IDEAS). O resumo da escola
  do autor dá **58%** abaixo da letra do Tesouro e 1.092 empresas (4,3% de ~26 mil) com toda a riqueza criada.
- **Bessembinder, Chen, Choi & Wei (2023)**, *FAJ* 79(3). Mais de 64 mil ações globais, jan/1990–dez/2020: **55,2%**
  das americanas e **57,4%** das não americanas rendem menos que a letra do Tesouro de 1 mês; **2,4%** das empresas
  explicam toda a riqueza líquida criada (US$ 75,7 trilhões); fora dos EUA, **1,41%** (resumo na página da CFA
  Institute). O resumo não traz número por país.
- **Implicação (leitura posterior aos resultados)**: com N = 10 e, no K, ~3 posições em média, o resultado depende de
  ter ou não as poucas grandes vencedoras. **Inferência deste documento**: a assimetria põe a mediana de carteiras
  pequenas abaixo da média e aumenta a dispersão entre caminhos, o que reduz o poder (Consenso 8); ver também
  Statman (1987, (f.1)): 10 ações não diversificam.

## Consenso 7 — Ações "loteria" (assimetria positiva) rendem menos

- **Bali, Cakici & Whitelaw (2011)**, *JFE* 99(2). Relação negativa e significante entre o maior retorno diário do mês
  anterior (MAX) e o retorno esperado: a diferença entre os decis extremos de MAX passa de **1% ao mês**, bruta e
  ajustada ao risco, com controles de tamanho, B/M, momento, reversão, liquidez e assimetria (resumo no IDEAS).
- **Barberis & Huang (2008)**, *AER* 98(5). Com a ponderação de probabilidades da teoria do prospecto cumulativa, a
  assimetria própria de um ativo é apreçada: um ativo de assimetria positiva pode ser sobreapreçado e render excesso
  médio negativo (resumo na Crossref; modelo teórico, sem número empírico).
- **Implicação (leitura posterior aos resultados)**: a régua aleatória sorteia entre todas as empresas escolhidas,
  inclusive as de tipo loteria. **Inferência deste documento**: um critério que exclui empresas sem lucro ou caras
  tende a evitar parte delas, o que jogaria a favor das estratégias contra o `A_ref`; o projeto não mede MAX, e a
  literatura conferida não diz quanto desse efeito sobra num universo NEFIN de empresas líquidas.

## Consenso 8 — Lei fundamental da gestão ativa: razão de informação = habilidade × transferência × √amplitude

- **Grinold (1989)**, *JPM* 15(3). Lei fundamental: a razão de informação (IR) é o coeficiente de informação (IC, a
  correlação entre previsão e retorno) vezes a raiz da amplitude (BR, o número de apostas independentes por ano).
  Conferência: referência na Crossref; texto não lido; a fórmula, na versão generalizada **IR = IC × TC × √N**, foi
  lida em Polakow & Gebbie (2008, eq. 1.1), que cita Grinold (1989) e Clarke, de Silva & Thorley (2002).
- **Clarke, de Silva & Thorley (2002)**, *FAJ* 58(5). Restrições (só comprado, giro) entram como o coeficiente de
  transferência (TC), um fator de escala na lei; na prática, TC de **0,3 a 0,8**; ex post, só a fração TC² da variação
  do desempenho vem do sinal, e o resto é ruído das restrições (resumo no IDEAS e no OpenAlex).
- **Implicação (leitura posterior aos resultados)**: a seção (e) estimou que 25 anos exigem IR ≈ 0,50 para 80% de
  poder. Com IR = 0,50, o IC exigido é de **0,20 a 0,53** com BR = 10 e TC de 0,8 a 0,3; de **0,10 a 0,26** com
  BR = 40; e de **0,36 a 0,96** com BR = 3 (cálculo deste documento; BR hipotético: o número de posições, ou posições ×
  rebalanceamentos por ano). **Inferência deste documento**: carteiras só compradas, de poucas posições e com caixa
  (o K, ~3 posições) têm amplitude e transferência baixas e precisariam de habilidade de previsão muito alta para um
  excesso detectável; o resultado não significante é compatível com habilidade moderada.

## Consenso 9 — Comprar e manter qualidade × vender no valor justo; o custo de vender as vencedoras cedo

- **Buffett, Fisher e Graham**: a posição "manter para sempre" negócios excelentes (Buffett, carta de 1988; Fisher,
  1958) contra vender quando o preço passa do valor (Graham) **não foi conferida** nas fontes primárias (ver "Não
  conferidas") e não sustenta nada aqui.
- **Shefrin & Statman (1985)**, *JF* 40(3). Propõem o efeito disposição — vender as vencedoras cedo e segurar as
  perdedoras — dentro de contabilidade mental, aversão ao arrependimento e autocontrole; impostos não explicam sozinhos
  o padrão (resumo na Crossref; sem número no resumo).
- **Odean (1998)**, *JF* 53(5). 10 mil contas de uma corretora de desconto, 1987–1993: proporção de ganhos realizados de
  **0,148** contra **0,098** de perdas (t = 35; Tabela I); as vencedoras vendidas rendem, no ano seguinte (252 pregões),
  **3,41 pp** acima das perdedoras mantidas, em excesso sobre o índice CRSP (p ≈ 0,001; Tabela VI). Conferência:
  resumo na Crossref; PDF lido no site do autor.
- **Akepanidtaworn, Di Mascio, Imas & Schmidt (2023)**, *JF* 78(6). Gestores institucionais (carteiras de US$ 573
  milhões em média) têm habilidade ao comprar, mas vendem pior que uma venda sorteada (resumo na Crossref). Na versão
  NBER w29076 (2021; 783 carteiras, 2000–2016; introdução e Figura 1): compras batem a compra sorteada em ~**120 pb**
  em 1 ano; vendas perdem ~**80 pb ao ano** para a venda sorteada; o efeito aparece mais nos gestores
  fundamentalistas de carteiras ativas e concentradas.
- **Implicação (leitura posterior aos resultados)**: H, I e K vendem quando o preço chega ao valor justo base — por
  construção, vendem vencedoras; o J vende ao perder a aprovação, por fundamento. **Inferência deste documento**: a
  literatura conferida mede o custo de vender vencedoras em investidores (não em regras de valor justo) e acha esse
  custo; nenhum trabalho conferido testa "vender no valor justo" contra "manter a qualidade" no Brasil. A rotação
  sorteada do projeto (`ROT_ref`) é parente da venda sorteada de Akepanidtaworn et al.; a comparação entre regras de
  venda fica como leitura, sem mudar a regra congelada.

## Consenso 10 — No Brasil, o prêmio das ações sobre o CDI foi pequeno e instável

- **NEFIN-FEA/USP, fator de mercado** (Rm − Rf; carteira de mercado ponderada por valor das ações elegíveis pelo
  critério do NEFIN, com preços ajustados por proventos; Rf derivada do swap DI de 30 dias; metodologia, seções 2.1, 3
  e 5.1). Na página, jan/2001–set/2026: Rm − Rf de **1,26% ao ano** e Rf de **11,87%** (tabela-resumo, amostra
  inteira). Cálculo deste documento na série mensal, jan/2001–dez/2025: mercado **13,09%** contra Rf **11,80%** ao ano
  composto (+1,29 pp); excesso médio de 3,44% ao ano, volatilidade de 21,3%, **t = 0,81**; em 2013–2025, **−0,45 pp**
  ao ano composto.
- **Araújo, Brito & Sanvicente (2021; online em 2020)**, *International Journal of Finance & Economics* 26(4). Ibovespa,
  1968–2019, em termos reais: retorno aritmético médio de **21,3% ao ano** e prêmio de **20,1%**, com desvio-padrão de
  **67%** (resumo na Crossref). Na versão BCB WP 525 (jul/2020), o prêmio geométrico é de **5,91% ao ano** (Tabela II,
  dados trimestrais), e o ativo "sem risco" é a **caderneta de poupança** (seção 2.1), não o CDI nem a Selic; o texto
  diz que o prêmio é bem menor e menos volátil nas subamostras recentes (Apêndice A).
- **Implicação (leitura posterior aos resultados)**: no período do projeto, o próprio mercado bateu o CDI por pouco
  (NEFIN) ou perdeu dele (Ibovespa do projeto, 9,42% contra 11,41%), sem significância. **Inferência deste
  documento**: para uma estratégia de ações bater o CDI de forma significante, a seleção teria de entregar sozinha
  quase todo o excesso, num período em que o prêmio de mercado foi estatisticamente nulo; o juro real alto faz do CDI
  uma régua exigente, e não bater as duas réguas ao mesmo tempo é o desfecho mais provável sob a literatura
  conferida. O prêmio de longo prazo medido contra a poupança (Araújo et al.) não é comparável à régua CDI do projeto.

## Referências dos consensos

Já presentes nas listas (f.1) e citadas pelo lugar onde foram conferidas, sem repetir a entrada: Arnott, Harvey,
Kalesnik & Linnainmaa (2021); Asness, Moskowitz & Pedersen (2013) — PDF lido agora em
pages.stern.nyu.edu/~lpederse/papers/ValMomEverywhere.pdf (Tabela I); Asness, Frazzini & Pedersen (2019); Campbell &
Thompson (2008); Chen & Zimmermann (2020); Fama & French (2021); Harvey, Liu & Zhu (2016); Jacobs & Müller (2020);
McLean & Pontiff (2016); Novy-Marx & Velikov (2016); Sanvicente (2012); Statman (1987); Welch & Goyal (2008).

### Conferidas

- Akepanidtaworn, K., Di Mascio, R., Imas, A., Schmidt, L. D. W. (2023). Selling fast and buying slow: heuristics and trading performance of institutional investors. *The Journal of Finance*, 78(6), 3055–3098. doi:10.1111/jofi.13271 (resumo na Crossref; versão NBER w29076, 2021, doi:10.3386/w29076, PDF lido)
- Araújo, E., Brito, R. D., Sanvicente, A. Z. (2021). Long-term stock returns in Brazil: volatile equity returns for U.S.-like investors. *International Journal of Finance & Economics*, 26(4), 6249–6263. doi:10.1002/ijfe.2118 (resumo na Crossref; versão Banco Central do Brasil, Working Paper 525, jul/2020, www.bcb.gov.br/pec/wps/ingl/wps525.pdf, PDF lido)
- Bali, T. G., Cakici, N., Whitelaw, R. F. (2011). Maxing out: stocks as lotteries and the cross-section of expected returns. *Journal of Financial Economics*, 99(2), 427–446. doi:10.1016/j.jfineco.2010.08.014 (resumo no IDEAS)
- Barberis, N., Huang, M. (2008). Stocks as lotteries: the implications of probability weighting for security prices. *American Economic Review*, 98(5), 2066–2100. doi:10.1257/aer.98.5.2066 (resumo na Crossref)
- Bessembinder, H. (2018). Do stocks outperform Treasury bills? *Journal of Financial Economics*, 129(3), 440–457. doi:10.1016/j.jfineco.2018.06.004 (resumo no IDEAS; resumo da W. P. Carey School, wpcarey.asu.edu/sites/default/files/2021-10/do-stocks-outperform-treasury-bills.pdf, lido)
- Bessembinder, H., Chen, T.-F., Choi, G., Wei, K. C. J. (2023). Long-term shareholder returns: evidence from 64,000 global stocks. *Financial Analysts Journal*, 79(3), 33–63. doi:10.1080/0015198X.2023.2188870 (Crossref; resumo na página da CFA Institute)
- Borges, E. C., Martelanc, R. (2015). Sorte ou habilidade: uma avaliação dos fundos de investimento no Brasil. *Revista de Administração*, 50(2), 196–207. doi:10.5700/rausp1194 (resumo no OpenAlex)
- Clarke, R., de Silva, H., Thorley, S. (2002). Portfolio constraints and the fundamental law of active management. *Financial Analysts Journal*, 58(5), 48–66. doi:10.2469/faj.v58.n5.2468 (resumo no OpenAlex e no IDEAS)
- Fama, E. F., French, K. R. (2010). Luck versus skill in the cross-section of mutual fund returns. *The Journal of Finance*, 65(5), 1915–1947. doi:10.1111/j.1540-6261.2010.01598.x (resumo na Crossref; PDF lido em cópia de site de curso da Tuck, introdução e p. 1921)
- French, K. R. Data Library: *Fama/French 3 Factors* (arquivo F-F_Research_Data_Factors_CSV.zip, gerado com a base CRSP de 202609). https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html (lido em 28/10/2026; série HML usada em cálculo deste documento)
- Grinold, R. C. (1989). The fundamental law of active management. *The Journal of Portfolio Management*, 15(3), 30–37. doi:10.3905/jpm.1989.409211 (referência na Crossref; texto não lido; fórmula lida em Polakow & Gebbie, 2008)
- NEFIN — Brazilian Center for Research in Financial Economics, FEA-USP. *Risk factors* (página e arquivos nefin_factors.csv, nefin_factors_monthly.csv e nefin_factors_equally_weighted_monthly.csv) e *Methodology* (nefin_methodology.pdf). https://nefin.com.br/data/risk-factors/ (lidos em 28/10/2026; séries até 08/09/2026)
- Odean, T. (1998). Are investors reluctant to realize their losses? *The Journal of Finance*, 53(5), 1775–1798. doi:10.1111/0022-1082.00072 (resumo na Crossref; PDF lido em faculty.haas.berkeley.edu/odean, Tabelas I e VI)
- Polakow, D., Gebbie, T. (2008). How many independent bets are there? *Journal of Asset Management*, 9(4), 278–288. doi:10.1057/jam.2008.26 (Crossref; versão arXiv physics/0601166v2 lida, eq. 1.1)
- Shefrin, H., Statman, M. (1985). The disposition to sell winners too early and ride losers too long: theory and evidence. *The Journal of Finance*, 40(3), 777–790. doi:10.1111/j.1540-6261.1985.tb05002.x (resumo na Crossref)

### Não conferidas

- Buffett, W. E. Carta aos acionistas da Berkshire Hathaway de 1988 ("our favorite holding period is forever"). A página
  oficial (berkshirehathaway.com/letters/1988.html) recusou a conexão, e a cópia do Internet Archive bloqueou o acesso
  automatizado; a frase foi vista só em fontes secundárias. Não sustenta nada no texto.
- Fisher, P. A. (1958). *Common Stocks and Uncommon Profits*. Harper. O Open Library registra edições da Harper a
  partir de 1960 e da Wiley (1996, com outros escritos); o livro não foi lido, e a edição de 1958 não foi conferida.
- Graham, B. *The Intelligent Investor*: ver a (f.2) do J e a do K. A regra "vender quando o preço passa do valor" não
  foi conferida no livro.
- Grinold, R. C., Kahn, R. N. *Active Portfolio Management*. Registros no Open Library (Probus/Irwin, 1995;
  McGraw-Hill, 1999); o livro não foi lido.
- SPIVA (S&P Dow Jones Indices): SPIVA Latin America Year-End 2025 e SPIVA U.S. A página e o PDF oficiais
  (spglobal.com/spdji) devolveram acesso negado (HTTP 403). Os números do Brasil, vistos só em resultado de busca, não
  foram conferidos e não são citados.
- Fama & French (2021), números por metade da amostra no texto do artigo: o texto (periódico e SSRN) não estava
  acessível; os números por metade citados na imprensa não foram usados, e os do Consenso 1 são cálculo deste
  documento sobre a Data Library.
- Andrade (IFMG, 2008–2024), prêmio de −0,15% ao mês do Ibovespa sobre o CDI: trabalho de conclusão visto só no
  resultado de busca; não lido.

---

# Estudo P — diversificação e limite por emissor (nº268, nº270; posterior aos resultados de A–K; nada aqui escolhe parâmetro)

> Seção escrita na sessão 35, junto com a mudança de direção para o proprietário permanente (nº268). As regras de
> leitura são as do topo do arquivo: referência conferida numa fonte indicada ao lado; número só quando lido; o que não
> pôde ser conferido fica em "Não conferidas" e não sustenta nada. No P, o número de empresas **não é parâmetro** (é
> resultado da regra 1/n, nº270); esta literatura serve para comparar o resultado depois, não para fixar N.

## P.1 — Quantas ações diversificam uma carteira

- **Evans & Archer (1968)**: carteiras sorteadas de n ações e a dispersão delas. Dados bibliográficos conferidos no
  IDEAS/RePEc; o resumo não está disponível ali e o texto não foi lido (JSTOR e Wiley recusaram o acesso). O achado
  que costuma ser atribuído ao artigo (pouco ganho depois de ~10 ações) **não foi conferido**.
- **Statman (1987)**, resumo lido no IDEAS/RePEc: "a well-diversified portfolio of randomly chosen stocks must include
  at least 30 stocks for a borrowing investor and 40 stocks for a lending investor", o que contradiz a noção
  amplamente aceita de que os benefícios se esgotam com ~10 ações.
- **Domian, Louton & Racine (2007)**, resumo lido no IDEAS/RePEc: carteiras de 1.000 ações grandes dos EUA mantidas
  por 20 anos; o risco de a riqueza final ficar abaixo de uma meta ("shortfall risk") continua caindo "even above 100
  stocks"; diversificar entre setores reduz um pouco o risco das carteiras pequenas, aumentar o número de ações
  reduz mais.
- **Brasil — Duarte (2024)**, monografia de especialização (FACE/UFMG), resumo lido no repositório da UFMG: "a
  quantidade de ativos entre 15 e 20 são suficientes para reduzir significativamente o risco não-sistemático". Não é
  artigo revisado por pares.
- **Inferência deste documento**: os três primeiros medem o risco de carteiras **sorteadas** e mantidas; a faixa de
  15–20 do usuário fica abaixo do que Statman e Domian et al. pedem para diversificar uma carteira sorteada, e dentro
  do que Duarte (2024) mede para o Brasil. Uma carteira **selecionada** pode ter risco diferente do da sorteada com o
  mesmo número de ações (correlação entre as escolhidas).

## P.2 — Limite por emissor na regulação (a fonte do teto da variante (b) da nº270)

- **Resolução CVM 175 (2022), Anexo Normativo I, art. 44** (texto consolidado da CVM, PDF lido): a classe de cotas
  observa limites de concentração por emissor de "até 20% (vinte por cento) do patrimônio líquido quando o emissor for
  instituição financeira" (inciso I) e "até 10% (dez por cento) do patrimônio líquido quando o emissor for companhia
  aberta" (inciso II). O art. 47 dá 60 dias, desde a 1ª integralização, para a classe aberta atingir os limites; o
  art. 76, I permite à classe destinada só a investidores profissionais não observar os limites dos arts. 44, 45 e 70.
- **Diretiva 2009/65/CE (UCITS), art. 52** (ESMA, Interactive Single Rulebook, lido): (1) até 5% dos ativos em valores
  mobiliários de um mesmo emissor; (2) os Estados-Membros podem elevar o limite a 10%, desde que a soma das posições em
  emissores acima de 5% não passe de 40% dos ativos.

## P.3 — Referências do P

### Conferidas

- Domian, D. L., Louton, D. A., Racine, M. D. (2007). Diversification in portfolios of individual stocks: 100 stocks
  are not enough. *The Financial Review*, 42(4), 557–570. doi:10.1111/j.1540-6288.2007.00183.x (resumo no IDEAS/RePEc)
- Duarte, T. P. (2024). *Avaliação da quantidade mínima de ativos para um portfólio diversificado aplicado ao mercado
  brasileiro*. Monografia (Especialização em Gestão Estratégica), FACE/UFMG. hdl.handle.net/1843/76635 (resumo no
  repositório)
- Evans, J. L., Archer, S. H. (1968). Diversification and the reduction of dispersion: an empirical analysis. *The
  Journal of Finance*, 23(5), 761–767. doi:10.1111/j.1540-6261.1968.tb00315.x (só os dados bibliográficos, no
  IDEAS/RePEc)
- Statman, M. (1987). How many stocks make a diversified portfolio? *Journal of Financial and Quantitative Analysis*,
  22(3), 353–363 (resumo no IDEAS/RePEc)
- Comissão de Valores Mobiliários. Resolução CVM nº 175, de 23 de dezembro de 2022, Anexo Normativo I (texto
  consolidado; conteudo.cvm.gov.br), arts. 44, 47 e 76
- Diretiva 2009/65/CE do Parlamento Europeu e do Conselho (UCITS), art. 52 (ESMA, Interactive Single Rulebook)

### Não conferidas (não sustentam nenhuma afirmação do texto)

- Ceretta, P. S., Costa Jr., N. C. A. "Quantas ações tornam um portfólio diversificado no mercado de capitais
  brasileiro?" — título visto só em busca; não localizado nem lido.
- Brito & Brito (2000) e Oliveira & Paula (2008), estudos brasileiros sobre o número de ações, citados em fontes
  secundárias; não lidos.
- Munger, C. (1994). Palestra na USC Business School ("A Lesson on Elementary, Worldly Wisdom"): a frase de que o
  retorno de longo prazo de uma ação tende ao retorno sobre o capital do negócio. Citada na nº268 como a formulação da
  tese do usuário; não conferida na fonte.

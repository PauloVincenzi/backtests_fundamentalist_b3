# Estudo B — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: aleatório — 500 simulações Monte Carlo por setor.
- **Abordagem**: régua condicionada (setor).
- **Mecanismo**: nunca vende.
- **Pergunta**: restringir o sorteio do A a um setor macro muda o resultado? É
  o efeito setorial, isolado: o mesmo procedimento do A, uma variante por
  setor, contra o A na mesma janela e no mesmo cenário.

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191), com preço nas três séries
  no mês e 1 classe por empresa (nº150) — o mesmo do A (ver o `METODO.md` do
  A, seção 2).
- **Recorte próprio**: as empresas do setor macro da variante
  (`SETOR_MACRO`, `setores.py`). O setor da Economatica
  (`CAD__SETOR_ECONOMATICA`, 20 valores mapeados para 10 setores macro) decide
  sempre que diz alguma coisa; só quando a Economatica diz "Outros" (ou nada) o
  NAICS (`CAD__SETOR_NAICS`) desempata — é onde estão saúde, saneamento,
  educação e shoppings. Holdings e o resto de "Outros" ficam "Não
  Classificado" e fora do estudo. O setor é o do cadastro de hoje, aplicado a
  toda a janela.
- Os 10 setores (`config.yaml`, `setores`): Bens Industriais; Comunicações;
  Consumo Cíclico; Consumo não Cíclico; Financeiro; Materiais Básicos;
  Petróleo, Gás e Biocombustíveis; Saúde; Tecnologia da Informação; Utilidade
  Pública.

## 3. Sinal / regra de decisão

Nenhum sinal de valuation. Em cada variante, sorteio uniforme, sem reposição
dentro da rodada, entre as empresas elegíveis do setor no mês
(`selection.selecionar_aleatorio`, com o filtro de setor em
`estudo.variantes_do_estudo`). Sementes `seed_base + i`; ilustrativa em
`seed_base`.

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Janela 1997-01 a
  2025-12, medida a partir do 1º mês de rodada.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o do cenário principal), 36.000 ou 60.000 por ano, dividido
  pelas rodadas (no `Q`, um quarto por rodada; no `M`, um doze avos). No bruto
  a quota não depende do aporte (nº218): os 6 brutos rodam só no aporte do config, e a
  interface reescala o R$ (nº219); com corretagem, cada aporte é um cenário (`_a<aporte>`).
- **Caixa da rodada** = aporte + provento creditado (só no `carteira`) + caixa
  parado + venda ao último preço por fim de série.
- **N e peso**: até N = 10 empresas do setor, partes iguais, compra
  fracionária.
- **Menos de N no setor**: divide entre as que houver; nenhuma: o caixa espera
  a próxima rodada com empresa do setor, rendendo CDI.
- **Recompra**: sorteada que já está na carteira recebe a sua parte.
- **Momento**: universo e compra no fechamento do mesmo mês.

## 5. Regra de venda

- **Nunca vende** por regra de seleção.
- **Fim da série de preço** (nº180): migra (mesmo papel renomeado), vende ao
  último preço com o caixa voltando ao sorteio do setor (outra classe da mesma
  empresa continua) ou perda total (sem sucessor) — como no A.

## 6. Dividendos

Os 3 tratamentos do A: `nenhum` (série `EX_DIVIDENDO`, provento retirado),
`acao` (série `AJUSTADO`, reinvestido na própria ação) e `carteira` (série
`EX_DIVIDENDO`, provento creditado no mês da data-ex e aplicado na 1ª rodada a
partir desse mês, pelo sorteio no setor). JCP líquido do IR retido na fonte
(15%; 17,5% a partir de 2026), com a correção da série ajustada no `acao`
(nº188); dividendo isento.

## 7. Custos e imposto

- **`bruto`**: sem custo; **`corretagem`**: a corretagem histórica de pessoa
  física por ordem (tabela da Bovespa até 1999; R$ 20 em 2000–2009; R$ 10 em
  2010–2018/08; zero depois; mais 5% de ISS), como custo do mês na quota (medido contra o capital do instante da rodada, carteira + aporte (nº227)), só
  em cada um dos 4 aportes da grade (nº189/nº190, nº219).
- **Imposto**: nenhum (não vende por regra; a venda por fim de série não paga
  imposto no motor que nunca vende).
- Fora do modelo: emolumentos, spread, impacto e custódia.

## 8. Réguas e inferência

- **`A_ref`**: o aleatório do A no universo inteiro, rodado junto, na mesma
  janela e nos mesmos cenários (500 simulações); CDI e Ibovespa.
- **Inferência** (nº192): o teste do excesso da quota mediana de cada setor
  sobre o A e o CDI (o Ibovespa fica como régua descritiva, pelo CAGR) — bootstrap estacionário studentizado
  (Newey-West, H0 imposta, 10.000 réplicas, bloco médio de 12 meses), IC,
  menor excesso detectável; **Romano-Wolf** entre os 10 setores do cenário e
  na família global (os 10 setores nos 12 cenários), Holm como conferência; o
  `A_ref` forma família à parte contra o CDI. Blocos de 12 meses
  vencidos.
- **CDI e Ibovespa**: no bruto, os índices, sem custo; no cenário com
  corretagem, as **réguas investíveis** (nº219), com os mesmos aportes e o
  custo que a pessoa física pagava para ter cada uma — o CDI pelo fundo DI de
  varejo até 2001 (3% a.a.) e pelo Tesouro Selic depois (custódia de 0,5% a
  0,2% a.a.); o Ibovespa pelo fundo indexado até 2008-11 (1,5% a.a.) e pelo
  BOVA11 depois (0,54% a 0,10% a.a., mais a corretagem da ordem de compra). O
  caixa parado da estratégia paga o mesmo carregamento do CDI investível (nº298, revisa a nº160).
- **Cenário principal** (nº219): `Q_carteira_corretagem_a12000`, N = 10 —
  trimestral, dividendo na carteira, com corretagem, R$ 12.000 por ano; os
  outros cenários, aportes e N são robustez. A inferência tem uma família de
  Romano-Wolf por aporte.

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `setores` | os setores rodados (uma variante cada) |
| `periodo_inicio`, `periodo_fim` | janela |
| `n` | empresas sorteadas por rodada |
| `aporte_anual` | R$ por ano |
| `seed_base`, `n_sims` | sementes e simulações |
| `histerese_liquidez` | histerese da escolha de classe |
| `remunerar_caixa_cdi` | caixa no CDI |
| `deslistagem` | `sucessao` ou `perda_total` |

O mapa de setores fica em `setores.py` (`SETOR_ECONOMATICA_PARA_MACRO`,
`NAICS_EM_OUTROS_PARA_MACRO`). As demais constantes, como no A.

## 10. Limitações próprias do estudo

- Setor estático: o cadastro de hoje aplicado a 1997–2025 (empresa que mudou
  de ramo fica no setor atual).
- Setores pequenos (Saúde, Tecnologia da Informação, Petróleo) têm rodadas com
  menos de N empresas, ou nenhuma, sobretudo no começo da janela, quando o
  universo é pequeno: a variante fica concentrada ou em caixa.
- Holdings e o resto de "Outros" ficam fora ("Não Classificado").
- Com 10 setores, a correção para muitos testes pesa: o p de Romano-Wolf é o
  que vale.
- As do A: universo pequeno em 1997–2000, perda total em incorporação, sem
  imposto na venda por fim de série.

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº1 (os 10 setores), nº153 e nº167
(setor macro pela Economatica, NAICS só em "Outros"), nº150, nº157, nº159,
nº160, nº168, nº169, nº170 (hipótese), nº180, nº187–nº192, nº195–nº196.

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219.

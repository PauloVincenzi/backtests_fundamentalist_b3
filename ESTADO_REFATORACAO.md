# Estado da refatoração geral (motor, estudos, interface, dados)

Handoff vivo da sessão de 01/10/2026. Atualizado ao fim de cada camada.
Base factual: `ANALISE_MIGRACAO_ARQUITETURA.md`. Decisões: `DECISOES.md`,
Sessão 14 (nº148 em diante).

## 1. Estado por camada

| Camada | Status | Portão | Arquivos tocados |
|---|---|---|---|
| 0 — plano, registro, handoff | CONCLUÍDA | passou | `ESTADO_REFATORACAO.md`, `DECISOES.md` (nº148–nº165) |
| 1 — testes de caracterização | CONCLUÍDA | passou (41/41) | `src/tests/` (conftest, sintetico, 5 arquivos de teste), `pytest.ini`, `DECISOES.md` nº166 |
| 2 — camada de dados nova | NÃO INICIADA | — | — |
| 3 — runner e matriz de 6 cenários | NÃO INICIADA | — | — |
| 4 — estudos A–F | NÃO INICIADA | — | — |
| 5 — interface v2 | NÃO INICIADA | — | — |
| 6 — limpeza | NÃO INICIADA | — | — |
| 7 — documentação | NÃO INICIADA | — | — |

## 2. O que foi feito

- Commits de proteção do trabalho pendente da sessão anterior, antes de
  qualquer alteração: `3be9952` (`_consolidar_dados.ipynb`), `a2b8c90`
  (`DECISOES.md` nº146–nº147), `61e976f` (`README.md`), `c493909`
  (`ANALISE_MIGRACAO_ARQUITETURA.md`).
- Camada 1: `src/tests/` com 41 testes de caracterização do núcleo, verdes no motor ainda na fonte CVM (nº166); pytest instalado no Python do usuário (`pip install --user pytest`).
- `DECISOES.md`, Sessão 14: nº148 (exceção de commit), nº149–nº158 (D1–D14),
  nº159 (B.1 séries), nº160 (B.3 cenários), nº161 (B.4 dedupe), nº162 (B.2
  medição, decisão final pendente da sensibilidade), nº163–nº164 (achados
  independentes), nº165 (nº7 com o peso do mensal).

## 3. O que NÃO foi feito

- Testes das funções puras de `interface_export` ficam até a camada 5 (o módulo será substituído).

- B.2 ainda sem decisão final: depende da sensibilidade 1995/1996/1997 com o
  runner (camada 3).
- B.4: divergência entre dedupe antes/depois ainda não medida (camada 2).
- Contagem de cisões/subscrições em posições simuladas: depende da camada 3.

## 4. Problemas encontrados

- `VALOR_RS_POR_ACAO` (proventos) está na base de ações da época; creditar
  em unidades da série `EX_DIVIDENDO` sem conversão multiplicaria o provento
  pelo fator dos desdobramentos posteriores (nº159). A conversão é
  `valor × EX_DIVIDENDO ÷ BRUTO` no mês do evento.
- Buracos de preço dentro da vida do ticker são frequentes (9.432 começando
  em 1995+, mediana 2 meses, máximo 251): vender durante um mês sem negócio
  precisa ser bloqueado no motor rotativo (a fazer na camada 2).
- A `base_final` agrega `PROV__` pelo mês da data-com; para o crédito em
  caixa o motor usa o mês da data-ex (nº160).

## 5. Decisões que ficaram abertas para mim

(nenhuma até aqui)

## 6. Números medidos nesta sessão

- Oráculo do P/E (1996–2025, n = 109.627): `BRUTO` × `QTD_ACOES_VIGENTE`
  79,9% a <1%; `EX_DIVIDENDO` 38,7%; `AJUSTADO` 10,6%. `MarketCapitaliz`
  (empresas de 1 ticker): 96,3%. P/BV com `Stock Eq Par` 89,2%.
- Provento × fator: `valor ÷ BRUTO` mediana 1,002 (88% a ±20%) contra
  `valor ÷ EX_DIVIDENDO` 12% a ±20% onde há evento estrutural posterior.
- Classe mais líquida (12 meses): 43,4% dos ticker-mês elegíveis são de
  empresas multi-classe; trocas 2,02% sem histerese, 0,98% com 1,5×.
- B.2 por ano: tabela da nº162 (cobertura de fundamento 45% em 1995 → 88% em
  2004+; balanço da era da correção monetária 100%/72%/0% em 1995/96/97).
- Janela: 1995-01 = 372 meses; 1996-01 = 360; 1997-01 = 348.
- Cisões/subscrições no universo elegível desde 1995-01: 74 / 807.

## 7. PRÓXIMO PROMPT

(será escrito ao fim da próxima camada)

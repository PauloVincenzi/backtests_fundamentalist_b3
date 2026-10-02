# Estado da refatoração geral (motor, estudos, interface, dados)

Handoff da sessão de 01/10/2026, **fechado** ao fim da camada 7. Base
factual: `ANALISE_MIGRACAO_ARQUITETURA.md`. Decisões: `DECISOES.md`, Sessão 14
(nº148 a nº174).

## 1. Estado por camada

| Camada | Status | Portão | Commits |
|---|---|---|---|
| 0 — plano, registro, handoff | CONCLUÍDA | passou | `3be9952`…`c493909`, `7b4fb1c` |
| 1 — testes de caracterização | CONCLUÍDA | passou (41/41) | `0af7ab0` |
| 2 — camada de dados nova | CONCLUÍDA | passou (universo confere, oráculo do P/L 79,9%) | `38d17cf` |
| 3 — runner e matriz de 6 cenários | CONCLUÍDA | passou (15,88% → 6,30% decomposto: fonte × universo × dedupe × janela) | `40875a2`, `0b08801`, `248b95e` |
| 4 — estudos A–F | CONCLUÍDA | passou (6 notebooks de ponta a ponta; 36 `config_usado.json` com sha e cenário) | `e53fbc0`, `875b60e`, `6480f95`, `934ad2c`, `a8f14c8` |
| 5 — interface v2 | CONCLUÍDA | passou (offline por `file://`, 6 cenários, log, zoom, legenda, claro/escuro, comparador; tooltip configurado, não verificado por imagem) | `d113923`, `f2ec455` |
| 6 — limpeza | CONCLUÍDA | passou (imports ok, suíte verde, pipeline intacto; 32 arquivos de `data/` apagados com sha conferido) | `0fadcfe`, `44b17ec` (inventário) |
| 7 — documentação | CONCLUÍDA | — | commits de `docs:` do fim da sessão |

## 2. O que foi feito

- **Dado**: o motor lê a base Economatica; 1 ticker por empresa (classe mais
  líquida, histerese 1,5×); setor da Economatica (NAICS só em "Outros");
  as 3 séries de preço com o uso de cada uma (nº159); provento convertido para
  a base da série e conferido contra o fator (nº168); guarda de ajuste
  inconsistente que compara o tamanho do ajuste com o preço bruto (nº172).
- **Runner** (`src/engine/estudo.py`): variantes × 6 cenários × N, `A_ref`
  automático, tabelas (resumo, cenários, vitórias, robustez com Bonferroni),
  sensibilidades (`neutralizar_saltos`, `defasagem_sinal`,
  `sensibilidade_ranking`), diagnósticos e exportação.
- **Estudos**: janela 1997-01 a 2025-12 (D de 1999-01); notebooks reescritos,
  editados direto (sem gerador); hipóteses registradas antes (nº170) e lidas
  contra o resultado em cada notebook e na nº173.
- **Interface**: `interface.html` na raiz (ECharts 6.1.0 embutido), dado em
  `results/dados/*.js` (schema 2), vista de estudo + comparador.
- **Testes**: `src/tests/` — 64 rápidos + 5 contra a base real.
- **Limpeza**: 20 scripts por estudo, a interface antiga e 32 arquivos de
  `data/` (275,3 MB) apagados.

## 3. O que NÃO foi feito

- Custo de transação/spread como sensibilidade (pesa no F e no mensal).
- As cópias `.csv` dos parquets voltam se um notebook de extração for rodado
  de novo (o pipeline não foi mudado).
- O tooltip da interface não foi verificado por imagem (depende de hover).

## 4. Problemas encontrados (detalhe em DECISOES)

- Motor antigo: detector de desdobramento disparando em aumentos de capital,
  preço CVM escondendo perdas, quota sem o dividendo reinvestido (nº168).
- Texto de Proventos com unidade errada; `AJUSTE_GENERICO` às vezes real,
  às vezes sem lastro (nº168, nº172).
- A 1ª versão da guarda impôs perdas falsas a `LAND3`, `SRNA3`, `USIM6`,
  `IVIL4`, `CRGT5` e deixou passar `GSHP3` na `AJUSTADO` — achado pelo F
  (nº172).
- Saúde (B) só tem empresa a partir de 2003: antes disso o aporte fica no CDI
  (nº173).

## 5. Decisões que ficaram abertas para o usuário

1. **NAICS em "Outros" (Estudo B)**: a D6 dizia "NAICS sem uso em estudo"; sem
   ele o setor Saúde fica vazio. Implementado: NAICS só onde a Economatica diz
   "Outros" (`ORIGEM_SETOR`). **Recomendação**: manter. Alternativa: mapa vazio
   em `NAICS_EM_OUTROS_PARA_MACRO` (`src/engine/setores.py`) e rodar o B de novo.
2. **Custo de transação na rotação (F)**: o prêmio de rotação medido (nº172,
   nº173) não tem custo nem spread; vale uma sensibilidade antes de usar o F
   como conclusão.

## 6. Números medidos nesta sessão

Todos em `DECISOES.md` (nº159–nº174). Os principais: oráculo do P/L 79,9%;
universo 1997–2025 com 93.190 empresa-mês; A `Q_carteira` 11,68% (CDI 13,40%,
Ibovespa 10,54%); portão 3 15,88% → 6,30%; interface 1,20 MB + 41,07 MB de dado
em 43 arquivos; 32 arquivos / 275.254.564 bytes apagados de `data/`.

## 7. PRÓXIMO PROMPT

```
A refatoração geral (Sessão 14, nº148–nº174) está concluída e commitada.
Leia CLAUDE.md, README.md e DECISOES.md da nº168 em diante. Pendências: (1)
decidir o NAICS em "Outros" (ESTADO_REFATORACAO.md, seção 5); (2) se for
usar o resultado do F, rodar uma sensibilidade de custo de transação/spread
na rotação; (3) o próximo estudo da escada (G, combinação de métricas) usa
o mesmo runner: um config.yaml com `tipo` novo em estudo.variantes_do_estudo
e um notebook em cases/G_*/.
```

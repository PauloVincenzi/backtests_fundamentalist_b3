"""
O que acontece com uma posição quando a série de preço do ticker acaba
(decisão nº180, que altera a decisão de design nº2).

Cada ticker cujo último preço na série inteira da Economatica é anterior ao
fim da janela é classificado uma vez, pela identidade que o projeto já tem:
empresa = `ID_EMPRESA` do cadastro (a unidade da nº150) ou o mesmo CNPJ; papel =
o sufixo de classe do ticker (o que vem depois das 4 letras).

- **(a) mesmo papel, ticker renomeado**: um ticker da mesma empresa, com o mesmo
  sufixo, começa a até `JANELA_RENOMEACAO_MESES` do último preço do antigo, e o
  preço bruto atravessa a troca sem salto (razão entre `RAZAO_PRECO_RENOMEACAO`
  e o inverso). A posição migra para o novo pelo valor ao último preço do antigo
  — não é venda.
- **(b) mesma empresa, papel diferente**: outra classe da mesma empresa tem preço
  por mais de `SOBREVIDA_MINIMA_MESES` depois do último preço do papel (a empresa
  sobrevive à classe). Sem fator de conversão documentado na base, a posição é
  vendida ao último preço e o caixa volta à rodada pela regra de seleção do
  estudo.
- **(c) deslistagem de verdade**: o resto — falência, fechamento de capital,
  incorporação por outra empresa (a base não tem o tipo do evento nem o fator).
  Perda total, a premissa conservadora da nº2 — ou, com a regra
  `SUCESSAO_ULTIMO_PRECO` (nº272, o estudo P), venda ao último preço, como a (b).

Com a opção `eventos_societarios: migrar` (nº280, robustez posterior, desligada por padrão), a (b) ou a (c) de um
papel que está em `data/eventos_societarios.csv` migra para o(s) destino(s) pela razão documentada, e a parte em
dinheiro vai para o caixa (`portfolio.trocas_documentadas`).

A Economatica guarda o histórico de um papel renomeado sob o ticker atual, e o
universo já mapeia os tickers antigos da B3 para ele (nº118, nº119, nº139), por
isso (a) não tem nenhum caso na base atual; o mecanismo existe para uma
reextração que traga um.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

PERDA_TOTAL = "perda_total"
SUCESSAO = "sucessao"
SUCESSAO_ULTIMO_PRECO = "sucessao_ultimo_preco"  # nº272: a (c) sai ao último preço; desligada por padrão (A–K: SUCESSAO)
REGRAS = (SUCESSAO, PERDA_TOTAL, SUCESSAO_ULTIMO_PRECO)

RENOMEADO, OUTRA_CLASSE, DESLISTADO = "a", "b", "c"

JANELA_RENOMEACAO_MESES = 1
RAZAO_PRECO_RENOMEACAO = 1.25
SOBREVIDA_MINIMA_MESES = 3  # da distribuição medida antes de rodar (nº180): 35 irmãs morrem em até 3 meses


ARQUIVO_EVENTOS = "eventos_societarios.csv"  # em data/, escrito à mão (nº280)
COLUNAS_EVENTOS = ("origem", "classe", "evento", "data", "destino_1", "acoes_destino_1", "destino_2", "acoes_destino_2",
                   "dinheiro_por_acao", "documento", "tipo_fonte", "link", "observacao")


def carregar_eventos(caminho=None) -> pd.DataFrame:
    """
    A tabela das trocas documentadas (nº280): uma linha por evento de troca ou unificação de classe (i) ou de
    incorporação por troca de ações (ii), com até dois papéis de destino, as ações de cada destino por ação de origem e
    o dinheiro por ação de origem (0 sem parte em dinheiro), da fonte citada na linha. Só a opção
    `eventos_societarios: migrar` a lê; sem ela, nada no motor muda.
    """
    from . import data_io

    caminho = data_io.DATA_DIR / ARQUIVO_EVENTOS if caminho is None else caminho
    ev = pd.read_csv(caminho, dtype={"origem": str, "destino_1": str, "destino_2": str})
    faltam = [c for c in COLUNAS_EVENTOS if c not in ev.columns]
    if faltam:
        raise ValueError(f"{caminho}: colunas faltando {faltam}")
    if ev["origem"].duplicated().any():
        raise ValueError(f"{caminho}: origem repetida {sorted(ev.loc[ev['origem'].duplicated(), 'origem'])}")
    if not ev["classe"].isin(["i", "ii"]).all():
        raise ValueError(f"{caminho}: só eventos (i) e (ii) migram")
    for col in ("acoes_destino_1", "acoes_destino_2", "dinheiro_por_acao"):
        ev[col] = pd.to_numeric(ev[col])
    ev["dinheiro_por_acao"] = ev["dinheiro_por_acao"].fillna(0.0)
    if ev["destino_1"].isna().any() or not (ev["acoes_destino_1"] > 0).all() or (ev["dinheiro_por_acao"] < 0).any():
        raise ValueError(f"{caminho}: todo evento precisa de destino_1 com ações > 0 e dinheiro ≥ 0")
    if (ev["destino_2"].notna() != ev["acoes_destino_2"].notna()).any():
        raise ValueError(f"{caminho}: destino_2 e acoes_destino_2 andam juntos")
    return ev


def destinos_dos_eventos(ev: pd.DataFrame) -> list[str]:
    """Os papéis de destino da tabela (o mercado da simulação precisa tê-los para a troca acontecer)."""
    return sorted(set(ev["destino_1"].dropna()) | set(ev["destino_2"].dropna()))


def sufixo_classe(ticker: str) -> str:
    """O papel dentro da empresa: '3' (ON), '4' (PN), '11' (unit), '3B'..."""
    return re.sub(r"^[A-Z0-9]{4}", "", ticker, count=1)


def classificar_saidas(tickers: list[str], meses: list[str], bruto: np.ndarray, cadastro: pd.DataFrame,
                       mes_fim: str) -> pd.DataFrame:
    """
    `tickers`, `meses`, `bruto` [T, K]: a série de preço bruto de **todos** os
    tickers extraídos, na grade mensal inteira da extração (inclusive depois da
    janela: é o que diz se a empresa sobreviveu à classe). `cadastro`:
    `TICKER`, `ID_EMPRESA`, `CNPJ`. Devolve 1 linha por ticker com último preço
    antes de `mes_fim`: `TICKER`, `ULTIMO_MES`, `TIPO` (a/b/c), `SUCESSOR` (só
    em a) e `EVIDENCIA` (a classe irmã e a sobrevida, ou o motivo).
    """
    com_preco = np.isfinite(bruto) & (bruto > 0)
    tem = com_preco.any(axis=0)
    primeiro = np.where(tem, np.argmax(com_preco, axis=0), -1)
    ultimo = np.where(tem, len(meses) - 1 - np.argmax(com_preco[::-1], axis=0), -1)
    t_fim = meses.index(mes_fim)
    pos = {t: k for k, t in enumerate(tickers)}
    cad = cadastro.drop_duplicates("TICKER").set_index("TICKER")
    grupos: dict[tuple[str, str], set[str]] = {}
    chaves: dict[str, list[tuple[str, str]]] = {}
    for t in tickers:
        chaves[t] = [(campo, str(cad.at[t, campo])) for campo in ("ID_EMPRESA", "CNPJ")
                     if t in cad.index and pd.notna(cad.at[t, campo]) and str(cad.at[t, campo]).strip()]
        for c in chaves[t]:
            grupos.setdefault(c, set()).add(t)

    linhas = []
    for k, t in enumerate(tickers):
        if not tem[k] or ultimo[k] >= t_fim:
            continue
        u = int(ultimo[k])
        mesma_empresa = sorted(set().union(*[grupos[c] for c in chaves[t]]) - {t}) if chaves[t] else []
        tipo, sucessor, evidencia = DESLISTADO, None, "sem classe da mesma empresa que sobreviva"
        renomeados = []
        for o in mesma_empresa:
            j = pos[o]
            if not tem[j] or sufixo_classe(o) != sufixo_classe(t) or abs(int(primeiro[j]) - u) > JANELA_RENOMEACAO_MESES:
                continue
            razao = bruto[primeiro[j], j] / bruto[u, k]
            if 1.0 / RAZAO_PRECO_RENOMEACAO <= razao <= RAZAO_PRECO_RENOMEACAO and ultimo[j] > u:
                renomeados.append((o, razao))
        if renomeados:
            o, razao = renomeados[0]
            tipo, sucessor, evidencia = RENOMEADO, o, f"{o}: mesma classe, 1º preço {meses[primeiro[pos[o]]]}, razão {razao:.3f}"
        else:
            sobrevida = {o: int(ultimo[pos[o]]) - u for o in mesma_empresa if tem[pos[o]]}
            vivas = {o: s for o, s in sobrevida.items() if s > SOBREVIDA_MINIMA_MESES}
            if vivas:
                o = max(vivas, key=vivas.get)
                tipo, evidencia = OUTRA_CLASSE, f"{o} com preço {vivas[o]} meses depois"
            elif sobrevida:
                o = max(sobrevida, key=sobrevida.get)
                evidencia = f"a empresa sai junto: {o} só {sobrevida[o]} meses depois" if sobrevida[o] > 0 else evidencia
        linhas.append({"TICKER": t, "ULTIMO_MES": meses[u], "TIPO": tipo, "SUCESSOR": sucessor, "EVIDENCIA": evidencia})
    return pd.DataFrame(linhas, columns=["TICKER", "ULTIMO_MES", "TIPO", "SUCESSOR", "EVIDENCIA"])

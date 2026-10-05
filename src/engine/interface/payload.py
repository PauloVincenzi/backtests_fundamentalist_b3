"""
Dado da interface v2, schema 2 (decisão nº171). Três tipos de arquivo em
`results/dados/`, todos `.js` que chamam `window.B3.registrar(chave, dado)` —
`<script src>` funciona em `file://`, `fetch` não:

- `<L>_<cenario>.js` (ex. `A_Q_carteira.js`): séries mediana/p10/p90 da quota
  e do valor por N da grade (D13), resumo e blocos de 1 ano por N, robustez,
  composição da carteira ilustrativa nos checkpoints (dezembro e o último
  mês) e as compras de cada rodada;
- `<L>_estudo.js`: tickers do universo do estudo e o estado de cada um por mês
  em intervalos (RLE): 1 = elegível, 2 = classe escolhida da empresa;
- `indice.js`: o que existe (estudos, cenários, variantes), lido primeiro.

Números com 5 algarismos significativos. Tudo o que é métrica sai do motor
(`estudo.tabela_resumo`, `metrics.retornos_por_bloco`); a interface só
rebaseia e escala o aporte.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .. import data_io, estudo, metrics, viz
from ..config import CENARIOS

SCHEMA = 2
REPO_ROOT = Path(__file__).resolve().parents[3]
DIR_DADOS = REPO_ROOT / "results" / "dados"
ALGARISMOS = 5
TOP_COMPOSICAO = 25

_CHAVES_RESUMO = {
    "CAGR": "cagr",
    "Volatilidade": "vol",
    "Drawdown máximo": "dd",
    "Sharpe": "sharpe",
    "Sortino": "sortino",
    "Calmar": "calmar",
    "Excesso de CAGR sobre o CDI": "exc_cdi",
    "Excesso de CAGR sobre o aleatório A": "exc_a",
    "Excesso de CAGR sobre a rotação sorteada": "exc_rot",
    "Valor final mediano (R$)": "valor_final",
    "Aporte total (R$)": "aporte_total",
}


def _num(x) -> float | None:
    if x is None:
        return None
    x = float(x)
    if not math.isfinite(x):
        return None
    if x == 0:
        return 0.0
    return float(f"{x:.{ALGARISMOS}g}")


def _serie(valores) -> list:
    return [_num(v) for v in np.asarray(valores, dtype=float)]


def _envolver(chave: str, dado: dict) -> str:
    corpo = json.dumps(dado, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return f'window.B3.registrar("{chave}", {corpo});\n'


def _ler_envolvido(caminho: Path) -> dict | None:
    if not caminho.exists():
        return None
    texto = caminho.read_text(encoding="utf-8")
    return json.loads(texto[texto.index("{"): texto.rindex("}") + 1])


def codificar_rle(coluna) -> list[int]:
    """Estados de um ticker mês a mês -> [início, comprimento, estado, ...], só os trechos com estado != 0."""
    coluna = np.asarray(coluna)
    corridas, inicio = [], 0
    for t in range(1, len(coluna) + 1):
        if t == len(coluna) or coluna[t] != coluna[inicio]:
            if coluna[inicio] != 0:
                corridas += [inicio, t - inicio, int(coluna[inicio])]
            inicio = t
    return corridas


def _resumo_linha(linha: pd.Series) -> dict:
    out = {curto: _num(linha.get(longo)) for longo, curto in _CHAVES_RESUMO.items()}
    real = [c for c in linha.index if c.startswith("Aporte total (R$ de")]
    out["aporte_total_real"] = _num(linha[real[0]]) if real else None
    return out


def _blocos(serie: pd.Series) -> list:
    b = estudo.blocos_12m(serie)
    return _serie(b["retorno_periodo"]) if len(b) else []


def _fins_blocos(serie: pd.Series) -> list[str]:
    b = estudo.blocos_12m(serie)
    return [str(x) for x in b["fim"]] if len(b) else []


def _ilustrativa(res: estudo.ResultadoEstudo, chave: str, cenario: str, periodos: list[str], indice_ticker: dict) -> dict:
    """Compras de cada rodada e composição nos checkpoints, da simulação ilustrativa no N padrão."""
    r = res.resultados.get((chave, cenario, res.cfg.n))
    if r is None:
        return {}
    il = r.ilustrativa
    pos = {p: i for i, p in enumerate(periodos)}
    selecionados = {str(pos[p]): [indice_ticker[t] for t in ts if t in indice_ticker]
                    for p, ts in il.selecionados_por_periodo.items() if ts and p in pos}
    composicao = []
    if il.holdings_por_periodo:
        dados = res.contexto.dados(cenario.split("_", 1)[1])
        col = {t: i for i, t in enumerate(dados.tickers)}
        idx_periodo = {p: i for i, p in enumerate(dados.periodos)}
        checkpoints = [p for p in periodos if p.endswith("-12")]
        if periodos[-1] not in checkpoints:
            checkpoints.append(periodos[-1])
        for p in checkpoints:
            hold = il.holdings_por_periodo.get(p, {})
            precos = dados.preco[idx_periodo[p]]
            valores = sorted(((t, u * float(precos[col[t]])) for t, u in hold.items()
                              if np.isfinite(precos[col[t]]) and precos[col[t]] > 0), key=lambda x: -x[1])
            total = float(il.historico.loc[p, "valor_carteira"])
            caixa = float(il.historico.loc[p, "caixa_ocioso_fim_periodo"])
            itens = [[indice_ticker.get(t, -1), _num(v)] for t, v in valores[:TOP_COMPOSICAO]]
            composicao.append({
                "periodo": p, "total": _num(total), "caixa": _num(caixa), "n_ativos": len(valores),
                "itens": itens, "outros": _num(sum(v for _, v in valores[TOP_COMPOSICAO:])),
            })
    return {"selecionados": selecionados, "composicao": composicao}


def dados_estudo(res: estudo.ResultadoEstudo) -> dict:
    """Tickers do universo na janela do estudo e o estado de cada um por mês (RLE)."""
    ctx = res.contexto
    p = ctx.universo.painel
    p = p[p["MES"].isin(res.periodos)]
    cad = data_io.load_cadastrais().drop_duplicates("TICKER").set_index("TICKER")
    ultimo = p.sort_values("MES").drop_duplicates("TICKER", keep="last").set_index("TICKER")
    tickers = sorted(ultimo.index)
    pos_mes = {m: i for i, m in enumerate(res.periodos)}
    estados = np.zeros((len(res.periodos), len(tickers)), dtype=np.int8)
    col = {t: i for i, t in enumerate(tickers)}
    estados[p["MES"].map(pos_mes).to_numpy(), p["TICKER"].map(col).to_numpy()] = np.where(p["ESCOLHIDO"].to_numpy(), 2, 1)
    rle = [codificar_rle(estados[:, k]) for k in range(len(tickers))]
    return {
        "schema": SCHEMA,
        "tipo": "estudo",
        "estudo": res.cfg.estudo,
        "periodos": list(res.periodos),
        "tickers": [{"t": t, "nome": str(cad["NOME"].get(t, "")) if "NOME" in cad else "",
                     "setor": str(ultimo.loc[t, "SETOR_MACRO"]), "empresa": str(ultimo.loc[t, "ID_EMPRESA"])} for t in tickers],
        "estados": rle,
    }


def dados_cenario(res: estudo.ResultadoEstudo, cenario: str, indice_ticker: dict, ns: list[int],
                  resumos: dict[int, pd.DataFrame], robustez: dict[str, pd.DataFrame]) -> dict:
    freq, trat = cenario.split("_", 1)
    b = res.benchmarks[cenario]
    cdi_q = res.recorte(cenario, b["quota_cdi"])
    periodos = list(cdi_q.index)
    ibov_q = res.recorte(cenario, b["quota_ibovespa"])
    cfg_c = res.cfg.com_cenario(freq, trat)
    variantes = []
    for v in res.variantes:
        item = {"chave": v.chave, "rotulo": v.rotulo, "familia": v.familia, "mecanismo": v.mecanismo,
                "deterministico": v.deterministico, "pendente": v.pendente,
                "referencia": v.chave in (estudo.CHAVE_REFERENCIA, estudo.CHAVE_ROTACAO)}
        if v.pendente is None:
            por_n = {}
            for n in ns:
                r = res.resultados.get((v.chave, cenario, n))
                if r is None:
                    continue
                base = float(r.quota["mediana"].loc[periodos[0]])
                q = {k: _serie(r.quota[col].loc[periodos] / base) for k, col in (("p10", "p10"), ("p50", "mediana"), ("p90", "p90"))}
                val = {k: _serie(r.valor[col].loc[periodos]) for k, col in (("p10", "p10"), ("p50", "mediana"), ("p90", "p90"))}
                linha = resumos[n].loc[(cenario, v.rotulo)] if (cenario, v.rotulo) in resumos[n].index else None
                por_n[str(n)] = {"quota": q, "valor": val, "n_sims": r.n_sims,
                                 "resumo": _resumo_linha(linha) if linha is not None else {},
                                 "blocos": _blocos(res.recorte(cenario, r.quota["mediana"]))}
                if n == res.cfg.n:
                    item["n_sims"] = r.n_sims
            item["por_n"] = por_n
            rob = {}
            for nome, t in robustez.items():
                if len(t) and (cenario, v.rotulo) in t.index:
                    linha = t.loc[(cenario, v.rotulo)]
                    dif = [c for c in t.columns if c.startswith("diferença de CAGR")]
                    rob[nome] = {"ic90": [_num(linha["IC90 inferior"]), _num(linha["IC90 superior"])],
                                 "diferenca": _num(linha[dif[0]]) if dif else None,
                                 "p_bruto": _num(linha.get("p-valor unilateral (bruto)")),
                                 "p_ajustado": _num(linha.get("p-valor ajustado (Bonferroni)")),
                                 "n_testes": int(linha["n testes"]) if pd.notna(linha.get("n testes")) else None}
            item["robustez"] = rob
            item.update(_ilustrativa(res, v.chave, cenario, periodos, indice_ticker))
        variantes.append(item)
    resumo_n = resumos[res.cfg.n]
    return {
        "schema": SCHEMA,
        "tipo": "cenario",
        "estudo": res.cfg.estudo,
        "cenario": {"nome": cenario, "frequencia": freq, "tratamento": trat, "rotulo": viz.CENARIO_ROTULO.get(cenario, cenario)},
        "config": {k: v for k, v in json.loads(json.dumps(cfg_c.__dict__, default=str)).items() if k != "versao_base_final"},
        "periodos": periodos,
        "rodada": [int(x) for x in np.asarray(b["aporte"].loc[periodos] > 0)],
        "aporte_por_rodada": _num(cfg_c.aporte_por_rodada),
        "ns": [n for n in ns],
        "n_padrao": res.cfg.n,
        "benchmarks": {
            "cdi": {"quota": _serie(cdi_q), "valor": _serie(b["valor_cdi"].loc[periodos]), "blocos": _blocos(cdi_q),
                    "resumo": _resumo_linha(resumo_n.loc[(cenario, "CDI")])},
            "ibovespa": {"quota": _serie(ibov_q), "valor": _serie(b["valor_ibovespa"].loc[periodos]), "blocos": _blocos(ibov_q),
                         "resumo": _resumo_linha(resumo_n.loc[(cenario, "Ibovespa")])},
        },
        "blocos_fim": _fins_blocos(cdi_q),
        "variantes": variantes,
    }


def escrever_dados(res: estudo.ResultadoEstudo, dir_dados: Path = DIR_DADOS, pasta: str | None = None,
                   descricao: str = "") -> list[Path]:
    """Grava `<L>_estudo.js`, um `<L>_<cenario>.js` por cenário e atualiza `indice.js`. Devolve os caminhos."""
    dir_dados = Path(dir_dados)
    dir_dados.mkdir(parents=True, exist_ok=True)
    letra = res.cfg.estudo
    gerado_em = datetime.now(timezone.utc).isoformat(timespec="seconds")
    versao = data_io.versao_base_final()
    ns = sorted({n for (_, _, n) in res.resultados})
    resumos = {n: estudo.tabela_resumo(res, n=n) for n in ns}
    robustez = {"vs_a": estudo.tabela_robustez(res, "Aleatório A"), "vs_cdi": estudo.tabela_robustez(res, "CDI"),
                "vs_rot": estudo.tabela_robustez(res, "Rotação sorteada")}

    de = dados_estudo(res)
    indice_ticker = {t["t"]: i for i, t in enumerate(de["tickers"])}
    gravados = []
    caminho = dir_dados / f"{letra}_estudo.js"
    caminho.write_text(_envolver(f"{letra}_estudo", de), encoding="utf-8")
    gravados.append(caminho)
    cenarios = []
    for freq, trat in res.cenarios:
        cen = f"{freq}_{trat}"
        d = dados_cenario(res, cen, indice_ticker, ns, resumos, robustez)
        d["proveniencia"] = {**versao, "gerado_em": gerado_em}
        caminho = dir_dados / f"{letra}_{cen}.js"
        caminho.write_text(_envolver(f"{letra}_{cen}", d), encoding="utf-8")
        gravados.append(caminho)
        cenarios.append(cen)

    caminho_indice = dir_dados / "indice.js"
    indice = _ler_envolvido(caminho_indice) or {"schema": SCHEMA, "estudos": []}
    entrada = {
        "letra": letra, "pasta": pasta or "", "nome": res.cfg.extra.get("nome", ""), "descricao": descricao,
        "tipo": res.cfg.extra.get("tipo", ""), "periodo_inicio": res.cfg.periodo_inicio, "periodo_fim": res.cfg.periodo_fim,
        "cenarios": [c for c in (f"{f}_{t}" for f, t in CENARIOS) if c in cenarios],
        "variantes": [{"chave": v.chave, "rotulo": v.rotulo, "pendente": v.pendente,
                       "referencia": v.chave in (estudo.CHAVE_REFERENCIA, estudo.CHAVE_ROTACAO)} for v in res.variantes],
        "n_padrao": res.cfg.n, "ns": ns, "n_sims": res.cfg.n_sims, "aporte_anual": res.cfg.aporte_anual,
        "gerado_em": gerado_em, "versao_base_final": versao,
    }
    indice["estudos"] = sorted([e for e in indice["estudos"] if e["letra"] != letra] + [entrada], key=lambda e: e["letra"])
    indice["schema"] = SCHEMA
    caminho_indice.write_text(_envolver("indice", indice), encoding="utf-8")
    gravados.append(caminho_indice)
    return gravados

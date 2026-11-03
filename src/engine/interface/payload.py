"""
Dado da interface v2, schema 3 (decisões nº171 e nº190). Três tipos de arquivo em
`results/dados/`, todos `.js` que chamam `window.B3.registrar(chave, dado)` —
`<script src>` funciona em `file://`, `fetch` não:

- `<L>_<cenario>.js` (ex. `A_Q_carteira.js`, `A_Q_carteira_corretagem.js`,
  `A_Q_carteira_corretagem_a12000.js` — o aporte é dimensão de cenário, nº219):
  séries mediana/p10/p90 da quota e do valor por N da grade (D13), resumo e
  blocos de 1 ano por N, robustez (nº192), composição da carteira ilustrativa
  nos checkpoints (dezembro e o último mês) e as compras de cada rodada; o
  cenário diz o custo e se o aporte pode ser reescalado (só no bruto: com
  corretagem o resultado não é proporcional ao aporte, nº190);
- `<L>_estudo.js`: tickers do universo do estudo e o estado de cada um por mês
  em intervalos (RLE): 1 = elegível, 2 = classe escolhida da empresa; no I
  (nº230), também o valor combinado de cada empresa nos checkpoints e a tabela
  das hipóteses;
- `indice.js`: o que existe (estudos, cenários, variantes), lido primeiro.

Números com 5 algarismos significativos. Tudo o que é métrica sai do motor
(`estudo.tabela_resumo`, `estudo.tabela_robustez`, `metrics.retornos_por_bloco`);
a interface só rebaseia e, no cenário bruto, escala o aporte.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config, data_io, estudo, metrics, viz
from ..config import ler_cenario

SCHEMA = 3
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
    "Excesso de CAGR sobre o F (mesma métrica)": "exc_f",
    "Excesso de CAGR sobre o " + estudo.REFERENCIA_CX.lower(): "exc_cx",
    "Excesso de CAGR sobre a " + estudo.REFERENCIA_QUALIDADE.lower(): "exc_qn",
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


def _primeira_simulada(res: estudo.ResultadoEstudo) -> str:
    return res.simuladas()[0].chave


def _robustez_linha(t: pd.DataFrame, linha: pd.Series) -> dict:
    """Uma linha de `estudo.tabela_robustez` (nº192) para a interface."""
    dif = [c for c in t.columns if c.startswith("diferença de CAGR")]
    inteiro = lambda v: int(v) if pd.notna(v) else None  # noqa: E731
    return {"diferenca": _num(linha[dif[0]]) if dif else None,
            "excesso": _num(linha.get("excesso anualizado (log)")),
            "ic90": [_num(linha.get("IC90 inferior")), _num(linha.get("IC90 superior"))],
            "ic95": [_num(linha.get("IC95 inferior")), _num(linha.get("IC95 superior"))],
            "p_bruto": _num(linha.get("p bootstrap (bruto)")),
            "p_nw": _num(linha.get("p Newey-West")),
            "p_rw": _num(linha.get("p Romano-Wolf (cenário)")),
            "p_rw_global": _num(linha.get("p Romano-Wolf (global)")),
            "p_holm": _num(linha.get("p Holm (cenário)")),
            "n_testes": inteiro(linha.get("n testes (cenário)")),
            "n_testes_global": inteiro(linha.get("n testes (global)")),
            "mde": _num(linha.get("excesso mínimo detectável (80%)")),
            "p_aleat": _num(linha.get("p aleatorização")),
            "percentil": _num(linha.get("percentil na referência"))}


def _blocos(serie: pd.Series) -> list:
    b = estudo.blocos_12m(serie)
    return _serie(b["retorno_periodo"]) if len(b) else []


def _fins_blocos(serie: pd.Series) -> list[str]:
    b = estudo.blocos_12m(serie)
    return [str(x) for x in b["fim"]] if len(b) else []


def _ilustrativa(res: estudo.ResultadoEstudo, chave: str, cenario: str, periodos: list[str], indice_ticker: dict,
                 candidatas: np.ndarray | None = None) -> dict:
    """
    Compras de cada rodada e composição nos checkpoints, da simulação ilustrativa no N padrão. Em cada checkpoint, além
    das maiores posições: a carteira inteira, as posições novas desde o checkpoint anterior e as que saíram nesse
    intervalo (venda por regra, venda ao último preço ou perda total) — índices dos tickers do estudo. Com `candidatas`
    ([T, K], o P, nº272): também as posições da carteira que não são candidatas no mês (ficam, sem receber caixa).
    """
    r = res.resultados.get((chave, cenario, res.cfg.n))
    if r is None:
        return {}
    il = r.ilustrativa
    pos = {p: i for i, p in enumerate(periodos)}
    selecionados = {str(pos[p]): [indice_ticker[t] for t in ts if t in indice_ticker]
                    for p, ts in il.selecionados_por_periodo.items() if ts and p in pos}
    composicao = []
    if il.holdings_por_periodo:
        dados = res.contexto.dados(ler_cenario(cenario).tratamento)
        col = {t: i for i, t in enumerate(dados.tickers)}
        idx_periodo = {p: i for i, p in enumerate(dados.periodos)}
        checkpoints = _checkpoints(periodos)
        meses_com_posicao = [q for q in dados.periodos if q in il.holdings_por_periodo]
        anterior = None
        for p in checkpoints:
            hold = il.holdings_por_periodo.get(p, {})
            # entre o checkpoint anterior (inclusive) e este: o que entrou, o que ficou e o que saiu (vendido por
            # regra, ao último preço por fim de série ou perdido), para a grade da interface
            antes = set(il.holdings_por_periodo.get(anterior, {})) if anterior else set()
            no_periodo = {t for q in meses_com_posicao if (anterior is None or q >= anterior) and q < p
                          for t in il.holdings_por_periodo[q]}
            idx = lambda ts: sorted(indice_ticker[t] for t in ts if t in indice_ticker)  # noqa: E731
            anterior = p
            precos = dados.preco[idx_periodo[p]]
            valores = sorted(((t, u * float(precos[col[t]])) for t, u in hold.items()
                              if np.isfinite(precos[col[t]]) and precos[col[t]] > 0), key=lambda x: -x[1])
            total = float(il.historico.loc[p, "valor_carteira"])
            caixa = float(il.historico.loc[p, "caixa_ocioso_fim_periodo"])
            itens = [[indice_ticker.get(t, -1), _num(v)] for t, v in valores[:TOP_COMPOSICAO]]
            item = {
                "periodo": p, "total": _num(total), "caixa": _num(caixa), "n_ativos": len(valores),
                "itens": itens, "outros": _num(sum(v for _, v in valores[TOP_COMPOSICAO:])),
                "carteira": idx(hold), "novas": idx(set(hold) - antes), "vendidas": idx(no_periodo - set(hold)),
            }
            if candidatas is not None:
                item["nao_candidatas"] = idx(t for t in hold if not candidatas[idx_periodo[p], col[t]])
            composicao.append(item)
    return {"selecionados": selecionados, "composicao": composicao}


def _checkpoints(periodos: list[str]) -> list[str]:
    """Os meses da composição da carteira ilustrativa: cada dezembro e o último mês."""
    ck = [p for p in periodos if p.endswith("-12")]
    return ck if periodos and periodos[-1] in ck else ck + periodos[-1:]


def _valor_combinado_checkpoints(res: estudo.ResultadoEstudo, tickers: list[str]) -> dict:
    """
    Estudo I (nº230): o valor combinado de cada empresa com pelo menos 1 método do núcleo aplicável, em cada
    checkpoint. Linha = [índice do ticker, métodos aplicáveis (bits na ordem de `metodos`), V_cons,I, V_base,I,
    V_otim,I, D, L, P, marcas], marcas = 16 no universo do mês (a classe escolhida da empresa) e, só no universo (o
    grupo elegível é definido nele, seção 3.5 do `METODO.md`), 1 grupo sem confiança, 2 grupo com confiança, 4 candidata
    sem confiança, 8 candidata com confiança. Valores não finitos (D ou L infinitos, fora de ordem) saem como null.
    """
    vc = res.contexto.valor_combinado()
    esc = res.contexto.mascara(apenas_escolhidos=True).astype(int)
    pos_t = {t: i for i, t in enumerate(vc.periodos)}
    col = {t: i for i, t in enumerate(vc.tickers)}
    bits = sum((vc.aplicavel[m].astype(int) << j) for j, m in enumerate(vc.metodos))
    marcas = esc * (vc.grupo(False).astype(int) | (vc.grupo(True).astype(int) << 1) | (vc.candidata(False).astype(int) << 2)
                    | (vc.candidata(True).astype(int) << 3) | 16)
    por_mes = {}
    for p in _checkpoints(res.periodos):
        t = pos_t.get(p)
        if t is None:
            continue
        linhas = []
        for i_ticker, tk in enumerate(tickers):
            k = col.get(tk)
            if k is None or vc.k[t, k] == 0:
                continue
            linhas.append([i_ticker, int(bits[t, k])] + [_num(vc.valores[c][t, k]) for c in ("conservador", "base", "otimista")]
                          + [_num(vc.divergencia[t, k]), _num(vc.largura[t, k]), _num(vc.preco[t, k]), int(marcas[t, k])])
        por_mes[p] = linhas
    return {"metodos": list(vc.metodos), "limite_divergencia": vc.limite_divergencia,
            "limite_largura": vc.limite_largura, "por_mes": por_mes}


def _proprietario(res: estudo.ResultadoEstudo, chave: str, cenario: str, periodos: list[str]) -> dict:
    """
    O P (nº272), descritivo, na trajetória da variante: a carteira mês a mês (posições, posições que não são candidatas,
    N efetivo, maior peso, peso das 5 maiores, fração em caixa) alinhada a `periodos`, e as leituras pré-registradas
    resumidas (correlação retorno × ROE, permanência, concentração do ganho, saídas forçadas, safras).
    """
    lt = estudo.leituras_p(res, chave, cenario)
    if not lt:
        return {}
    c = lt["carteira"].reindex(periodos)
    linha = lambda t: {k: (_num(v) if isinstance(v, (int, float, np.floating, np.integer)) else v)  # noqa: E731
                       for k, v in t.iloc[0].to_dict().items()} if len(t) else {}
    s = lt["saidas"]
    return {
        "posicoes": _serie(c["posições"]), "nao_candidatas": _serie(c["posições não candidatas"]),
        "n_efetivo": _serie(c["N efetivo"]), "maior_peso": _serie(c["maior peso"]), "top5": _serie(c["peso das 5 maiores"]),
        "caixa": _serie(c["fração em caixa"]),
        "correlacao": linha(lt["correlacao"]), "permanencia": linha(lt["permanencia"]), "concentracao": linha(lt["concentracao"]),
        "saidas": [{"ticker": r["ticker"], "mes": r["mes"], "tipo": str(r["tipo"]), "fracao": _num(r["fração do patrimônio anterior"]),
                    "ganho": _num(r["ganho contra o custo"])} for _, r in s.iterrows()],
        "safras": [[int(r["safra"]), int(r["posicoes"]), _num(r["retorno_mediano"]), _num(r["roe_mediano"])]
                   for _, r in lt["safras"].iterrows()],
    }


def _tabela_lista(t: pd.DataFrame) -> list[dict]:
    """Uma tabela pequena do motor como lista de dicionários (números com 5 algarismos, texto como está)."""
    return [{k: (_num(v) if isinstance(v, (int, float, np.floating, np.integer)) and not isinstance(v, bool) else
                 (None if v is None or (isinstance(v, float) and not math.isfinite(v)) else str(v)))
             for k, v in r.items()} for r in t.to_dict(orient="records")]


def _hipoteses(res: estudo.ResultadoEstudo) -> list[dict]:
    """A tabela das hipóteses do I (nº230, nº232), de `estudo.tabela_hipoteses_i`."""
    t = estudo.tabela_hipoteses_i(res)
    saida = []
    for _, r in t.iterrows():
        saida.append({"hipotese": r["hipotese"], "componente": r["componente"], "janela": r["janela"],
                      "criterio": r["criterio"], "valor_i": _num(r["valor I"]), "referencia": _num(r["referência"]),
                      "diferenca": _num(r["diferença"]), "p": _num(r["p"]), "p_global": _num(r["p global"]),
                      "observacao": str(r["observação"]), "veredito": str(r["veredito"])})
    return saida


def dados_estudo(res: estudo.ResultadoEstudo) -> dict:
    """Tickers do universo na janela do estudo e o estado de cada um por mês (RLE); no I, o valor combinado e as hipóteses."""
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
    saida = {
        "schema": SCHEMA,
        "tipo": "estudo",
        "estudo": res.cfg.estudo,
        "periodos": list(res.periodos),
        "tickers": [{"t": t, "nome": str(cad["NOME"].get(t, "")) if "NOME" in cad else "",
                     "setor": str(ultimo.loc[t, "SETOR_MACRO"]), "empresa": str(ultimo.loc[t, "ID_EMPRESA"])} for t in tickers],
        "estados": rle,
    }
    if res.cfg.extra.get("tipo") == "valor_justo_combinado":
        saida["valor_combinado"] = _valor_combinado_checkpoints(res, tickers)
        saida["hipoteses"] = _hipoteses(res)
    if res.cfg.extra.get("tipo") == "proprietario":  # o P (nº272): as hipóteses e o P − K (descritivo) de todos os cenários
        saida["hipoteses_p"] = _tabela_lista(estudo.tabela_hipoteses_p(res))
        saida["comparacao_k"] = _tabela_lista(estudo.tabela_comparacao_k_p(res))
    return saida


def dados_cenario(res: estudo.ResultadoEstudo, cenario: str, indice_ticker: dict, ns: list[int],
                  resumos: dict[int, pd.DataFrame], robustez: dict[str, pd.DataFrame]) -> dict:
    """`robustez`: as tabelas da família do aporte deste cenário (nº219)."""
    c = ler_cenario(cenario)
    b = res.benchmarks[cenario]
    cdi_q = res.recorte(cenario, b["quota_cdi"])
    periodos = list(cdi_q.index)
    ibov_q = res.recorte(cenario, b["quota_ibovespa"])
    cfg_c = res.cfg.com_cenario(*c)
    variantes = []
    for v in res.variantes:
        item = {"chave": v.chave, "rotulo": v.rotulo, "familia": v.familia, "mecanismo": v.mecanismo,
                "deterministico": v.deterministico, "pendente": v.pendente,
                "referencia": estudo.eh_referencia(v)}
        if v.metodo or v.selecao:  # H (nº224) e I (nº230): o método ou a seleção e a venda, para o seletor da interface
            item.update({"metodo": v.metodo, "venda": v.venda, "espelho_de": v.espelho_de, "selecao": v.selecao})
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
                    rob[nome] = _robustez_linha(t, t.loc[(cenario, v.rotulo)])
            item["robustez"] = rob
            r_padrao = res.resultados.get((v.chave, cenario, res.cfg.n))
            if r_padrao is not None and r_padrao.operacional:  # motor rotativo (nº220): giro, imposto, corretagem...
                inicio = periodos[0]
                item["operacional"] = {k: _num(x) for k, x in r_padrao.operacional.items()}
                item["operacional"]["prazo_medio_meses"] = _num(estudo.prazo_medio_permanencia(
                    r_padrao, res.periodos[res.periodos.index(inicio):]))
            if v.alocacao == "1n" and v.espelho_de is None:  # o P (nº272): carteira no tempo e as não candidatas
                entrada = "base" if v.chave.endswith("_BASE") else "conservador"
                item.update(_ilustrativa(res, v.chave, cenario, periodos, indice_ticker,
                                         candidatas=estudo.candidatas_p(res.contexto, entrada)))
                item["proprietario"] = _proprietario(res, v.chave, cenario, periodos)
            else:
                item.update(_ilustrativa(res, v.chave, cenario, periodos, indice_ticker))
        variantes.append(item)
    resumo_n = resumos[res.cfg.n]
    return {
        "schema": SCHEMA,
        "tipo": "cenario",
        "estudo": res.cfg.estudo,
        "cenario": {"nome": cenario, "frequencia": c.frequencia, "tratamento": c.tratamento, "custo": c.custo,
                    "rotulo": viz.rotulo_cenario(cenario),
                    # nº190/nº219: com corretagem (parte fixa) o resultado só vale no aporte em que foi calculado; a
                    # interface troca de cenário pré-calculado. No bruto, o R$ é reescalado para qualquer aporte.
                    "aporte": res.aporte(cenario),
                    "aporte_reescalavel": c.custo == "bruto",
                    "principal": cenario == config.CENARIO_PRINCIPAL},
        "config": {k: v for k, v in json.loads(json.dumps(cfg_c.__dict__, default=str)).items() if k != "versao_base_final"},
        "periodos": periodos,
        "rodada": [int(x) for x in np.asarray(b["aporte"].loc[periodos] > 0)],
        "aporte_por_rodada": _num(cfg_c.aporte_por_rodada),
        # nº190: o cenário com corretagem pode ter só o N padrão (a grade inteira dobraria o custo da exportação)
        "ns": [n for n in ns if (_primeira_simulada(res), cenario, n) in res.resultados],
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


def escrever_dados_sinal(res, dir_dados: Path = DIR_DADOS, pasta: str | None = None, descricao: str = "") -> list[Path]:
    """
    O S (nº288), que não tem cenários: grava `<L>_sinal.js` (`sinal.dados_interface`: os quintis acumulados, o IC no
    tempo, a tabela das famílias, as hipóteses e o mínimo detectável) e põe a entrada `sinal` no `indice.js`, fora da
    lista `estudos` (a vista de estudo continua só com os estudos de carteira).
    """
    from .. import sinal

    dir_dados = Path(dir_dados)
    dir_dados.mkdir(parents=True, exist_ok=True)
    letra = res.cfg.estudo
    gerado_em = datetime.now(timezone.utc).isoformat(timespec="seconds")
    versao = data_io.versao_base_final()
    dado = {"schema": SCHEMA, **sinal.dados_interface(res), "proveniencia": {**versao, "gerado_em": gerado_em}}
    caminho = dir_dados / f"{letra}_sinal.js"
    caminho.write_text(_envolver(f"{letra}_sinal", dado), encoding="utf-8")
    caminho_indice = dir_dados / "indice.js"
    indice = _ler_envolvido(caminho_indice) or {"schema": SCHEMA, "estudos": []}
    indice["sinal"] = {"letra": letra, "pasta": pasta or "", "nome": res.cfg.extra.get("nome", ""),
                       "descricao": descricao, "periodo_inicio": res.cfg.periodo_inicio,
                       "periodo_fim": res.cfg.periodo_fim, "gerado_em": gerado_em, "versao_base_final": versao}
    indice["schema"] = SCHEMA
    caminho_indice.write_text(_envolver("indice", indice), encoding="utf-8")
    return [caminho, caminho_indice]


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
    # nº219: uma família de testes por aporte; o cenário bruto usa a do aporte do config
    robustez_por_aporte = {a: {"vs_a": estudo.tabela_robustez(res, "Aleatório A", aporte=a),
                               "vs_cdi": estudo.tabela_robustez(res, "CDI", aporte=a),
                               "vs_rot": estudo.tabela_robustez(res, "Rotação sorteada", aporte=a),
                               "vs_f": estudo.tabela_robustez(res, "F (mesma métrica)", aporte=a),
                               "vs_cx": estudo.tabela_robustez(res, estudo.REFERENCIA_CX, aporte=a),
                               "vs_qn": estudo.tabela_robustez(res, estudo.REFERENCIA_QUALIDADE, aporte=a)}
                           for a in res.aportes()}

    de = dados_estudo(res)
    indice_ticker = {t["t"]: i for i, t in enumerate(de["tickers"])}
    gravados = []
    caminho = dir_dados / f"{letra}_estudo.js"
    caminho.write_text(_envolver(f"{letra}_estudo", de), encoding="utf-8")
    gravados.append(caminho)
    cenarios = []
    for cen in res.nomes_cenarios():
        c = ler_cenario(cen)
        aporte_familia = res.cfg.aporte_anual if c.custo == "bruto" else res.aporte(cen)
        d = dados_cenario(res, cen, indice_ticker, ns, resumos, robustez_por_aporte[aporte_familia])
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
        "cenarios": [c for c in res.nomes_cenarios() if c in cenarios],
        # nº219: o aporte é dimensão de cenário; o bruto vale para qualquer aporte (reescalado), o com corretagem só nos da grade
        "aportes": res.aportes(), "aporte_base": res.cfg.aporte_anual, "cenario_principal": config.CENARIO_PRINCIPAL,
        # N exportados por cenário (nº190: o cenário com corretagem pode ter só o N padrão)
        "ns_por_cenario": {cen: sorted({n for (_, c, n) in res.resultados if c == cen}) for cen in cenarios},
        "variantes": [{"chave": v.chave, "rotulo": v.rotulo, "pendente": v.pendente,
                       "referencia": estudo.eh_referencia(v),
                       **({"metodo": v.metodo, "venda": v.venda, "selecao": v.selecao} if (v.metodo or v.selecao) else {})}
                      for v in res.variantes],
        "regra_venda": res.cfg.extra.get("regra_venda"),
        "n_padrao": res.cfg.n, "ns": ns, "n_sims": res.cfg.n_sims, "aporte_anual": res.cfg.aporte_anual,
        "gerado_em": gerado_em, "versao_base_final": versao,
    }
    indice["estudos"] = sorted([e for e in indice["estudos"] if e["letra"] != letra] + [entrada], key=lambda e: e["letra"])
    indice["schema"] = SCHEMA
    caminho_indice.write_text(_envolver("indice", indice), encoding="utf-8")
    gravados.append(caminho_indice)
    return gravados

"""
Do motor à interface (nº218): para todo estudo e cenário exportado, `results/<estudo>/<cenário>/` e
`results/dados/<L>_<cenário>.js` contam a mesma história — patrimônio, quota, CAGR, valor final, aporte e
benchmarks. Precisa de `results/` exportado (pula sem ele).

O que é identidade e o que não é:
- na trajetória ilustrativa de toda variante, e na única trajetória das determinísticas, patrimônio(t) =
  patrimônio(t−1)·(1 + r_quota(t)) + aporte(t), com imposto e corretagem dentro de r (nº187, nº190);
- no P (nº272), sem N e sem venda por regra: nenhuma venda por regra, e a carteira no tempo do payload (posições e
  caixa) é a da trajetória; a margem da `P_BASE` vai até 90% sem piso (ela compra até o V_base);
- nas variantes aleatórias, a curva em R$ e a quota exportadas são medianas tiradas de simulações diferentes:
  a identidade não vale nas medianas (a interface diz isso na legenda do gráfico de valor) e não é testada.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import estudo

pytestmark = pytest.mark.dados

# B3_RESULTS: outra raiz de results/ (ex.: a de uma exportação de fumaça com `exportar_estudo.py --saida`)
RESULTS = Path(os.environ.get("B3_RESULTS") or Path(__file__).resolve().parents[2] / "results")
TOL_EXATO = 1e-9
TOL_PAYLOAD = 1e-4  # o payload guarda 5 algarismos significativos


def _cenarios_exportados():
    if not RESULTS.exists():
        return []
    out = []
    for pasta in sorted(p for p in RESULTS.iterdir() if p.is_dir() and p.name != "dados"):
        for c in sorted(p for p in pasta.iterdir() if (p / "config_usado.json").exists()):
            cfg = json.loads((c / "config_usado.json").read_text(encoding="utf-8"))
            js = RESULTS / "dados" / f"{cfg['estudo']}_{c.name}.js"
            if js.exists():
                out.append(pytest.param(c, js, id=f"{cfg['estudo']}_{c.name}"))
    return out


CENARIOS = _cenarios_exportados()
if not CENARIOS:
    pytest.skip("results/ sem estudos exportados", allow_module_level=True)


def _ler_js(caminho: Path) -> dict:
    t = caminho.read_text(encoding="utf-8")
    return json.loads(t[t.index("{"): t.rindex("}") + 1])


def _rel(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.max(np.abs(a[ok] - b[ok]) / np.maximum(np.abs(b[ok]), 1e-12))) if ok.any() else 0.0


def _cagr(q) -> float:
    q = np.asarray(q, float)
    return (q[-1] / q[0]) ** (12 / (len(q) - 1)) - 1


@pytest.mark.parametrize("dir_cenario, js", CENARIOS)
def test_motor_results_e_payload_contam_a_mesma_historia(dir_cenario, js):
    cfg = json.loads((dir_cenario / "config_usado.json").read_text(encoding="utf-8"))
    eq = pd.read_parquet(dir_cenario / "equity_curve.parquet")
    aud = pd.read_csv(dir_cenario / "auditoria_ilustrativa.csv")
    res = pd.read_csv(dir_cenario / "metrics_resumo.csv").set_index("serie")
    p = _ler_js(js)
    per = p["periodos"]
    aporte = eq["aporte"]
    erros = []

    def confere(nome, desvio, tol):
        if not desvio <= tol:
            erros.append(f"{nome}: {desvio:.3g} > {tol:g}")

    # aporte: o mesmo calendário e o mesmo valor em results/, no payload e no config
    rodadas_por_ano = 4 if cfg["frequencia"] == "Q" else 12
    confere("aporte por rodada", _rel([p["aporte_por_rodada"]], [cfg["aporte_anual"] / rodadas_por_ano]), TOL_PAYLOAD)
    confere("rodadas do payload = meses com aporte", float(np.any(np.asarray(p["rodada"], bool) != (aporte.loc[per] > 0).to_numpy())), 0)

    # benchmarks em R$ com os mesmos aportes da estratégia
    for b, rot in (("cdi", "CDI"), ("ibovespa", "Ibovespa")):
        q, v = eq[f"quota_{b}"], eq[f"valor_{b}"]
        if f"corretagem_{b}" in eq:
            # nº227: r = [V_mercado/V(t−1)] × [V(t)/(V(t) + corretagem)], V_mercado = V(t) + corretagem − aporte
            c = eq[f"corretagem_{b}"].fillna(0.0)
            fator = (v / (v + c)).where(c != 0, 1.0)
            esperado = ((v + c - aporte) / v.shift(1) * fator).where(v.shift(1) > 0, 1.0)
            confere(f"{b}: quota = V e corretagem do instante", _rel((q / q.shift(1)).iloc[1:], esperado.iloc[1:]), TOL_EXATO)
        else:
            esperado = v.shift(1) * (q / q.shift(1)) + aporte
            confere(f"{b}: V(t) = V(t−1)(1 + r) + aporte", _rel(v.iloc[1:], esperado.iloc[1:]), TOL_EXATO)
        confere(f"{b}: quota no payload", _rel(p["benchmarks"][b]["quota"], q.loc[per] / q.loc[per[0]]), TOL_PAYLOAD)
        confere(f"{b}: valor no payload", _rel(p["benchmarks"][b]["valor"], v.loc[per]), TOL_PAYLOAD)
        confere(f"{b}: CAGR no payload", abs(p["benchmarks"][b]["resumo"]["cagr"] - res.loc[rot, "CAGR"]), 1e-5)

    for var in p["variantes"]:
        if var.get("pendente") or str(cfg["n"]) not in var.get("por_n", {}):
            continue  # a variante que só roda em alguns cenários (a sensibilidade de beta do H, nº224)
        k, rot = var["chave"], var["rotulo"]
        h = aud[aud["variante"] == k].set_index("periodo")
        # patrimônio(t) = patrimônio(t−1)·(1 + r) + aporte, na trajetória ilustrativa
        dif = (h["valor_carteira"] - h["valor_antes_aporte"] - h["aporte_periodo"]).abs() / h["valor_carteira"].abs().clip(lower=1.0)
        confere(f"{k}: V(t) − V_antes(t) = aporte(t)", float(dif.max()), TOL_EXATO)
        q_med, v_med = eq[f"quota_{k}_mediana"], eq[f"valor_{k}_mediana"]
        if var["deterministico"]:
            vc, va = h["valor_carteira"], h["valor_antes_aporte"]
            # nº227: o custo da rodada (corretagem e imposto) medido contra o capital do instante, V(t) + custo
            custo = h["corretagem_periodo"].fillna(0.0) + (h["imposto_pago_periodo"].fillna(0.0) if "imposto_pago_periodo" in h else 0.0)
            fator = (vc / (vc + custo)).where((custo != 0) & (vc + custo > 0), 1.0)
            q_traj = (1 + ((va + custo) / vc.shift(1) * fator - 1).where(vc.shift(1) > 0, 0.0).fillna(0.0)).cumprod()
            confere(f"{k}: quota = a da trajetória", _rel(q_med.loc[per] / q_med.loc[per[0]], q_traj.loc[per] / q_traj.loc[per[0]]), TOL_EXATO)
            confere(f"{k}: valor = o da trajetória", _rel(v_med.loc[per], vc.loc[per]), TOL_EXATO)
        pn = var["por_n"][str(cfg["n"])]
        confere(f"{k}: quota p50 do payload", _rel(pn["quota"]["p50"], q_med.loc[per] / q_med.loc[per[0]]), TOL_PAYLOAD)
        confere(f"{k}: valor p50 do payload", _rel(pn["valor"]["p50"], v_med.loc[per]), TOL_PAYLOAD)
        # o que a tabela e os cartões mostram
        confere(f"{k}: CAGR exibido = o da quota", abs(pn["resumo"]["cagr"] - _cagr(pn["quota"]["p50"])), 1e-5)
        confere(f"{k}: CAGR exibido = metrics_resumo", abs(pn["resumo"]["cagr"] - res.loc[rot, "CAGR"]), 1e-5)
        confere(f"{k}: valor final = último valor", _rel([pn["resumo"]["valor_final"]], [pn["valor"]["p50"][-1]]), TOL_PAYLOAD)
        confere(f"{k}: total aportado = soma dos aportes", _rel([pn["resumo"]["aporte_total"]], [aporte.sum()]), TOL_PAYLOAD)
        confere(f"{k}: excesso sobre o CDI = diferença dos CAGR",
                abs(pn["resumo"]["exc_cdi"] - (pn["resumo"]["cagr"] - p["benchmarks"]["cdi"]["resumo"]["cagr"])), 2e-5)
        blocos = estudo.blocos_12m(q_med.loc[per] / q_med.loc[per[0]])["retorno_periodo"].to_numpy()
        confere(f"{k}: blocos de 1 ano",
                max(abs(a - b) / max(abs(b), 0.1) for a, b in zip(pn["blocos"], blocos)) if len(blocos) else 0.0, TOL_PAYLOAD)
        for ck in var.get("composicao", []):
            if "carteira" not in ck:
                continue  # payload exportado antes da grade de vendas
            carteira = set(ck["carteira"])
            confere(f"{k} {ck['periodo']}: carteira inteira = posições", float(abs(len(carteira) - ck["n_ativos"]) > 0), 0)
            confere(f"{k} {ck['periodo']}: compras ⊆ carteira", float(not set(ck["novas"]) <= carteira), 0)
            confere(f"{k} {ck['periodo']}: vendidas fora da carteira", float(bool(set(ck["vendidas"]) & carteira)), 0)
        if var.get("mecanismo") == "tese" and var["deterministico"]:
            # H (nº224): patrimônio = posições + caixa, caixa nunca negativo, no máximo N posições, a fração em caixa
            # exibida é a da trajetória e a margem média é a das compras novas
            hh = h.loc[per[0]:]
            confere(f"{k}: caixa ≥ 0", float(max(0.0, -hh["caixa_ocioso_fim_periodo"].min())), TOL_EXATO)
            proprietario = "proprietario" in var  # o P (nº272): sem N, nunca vende por regra, carteira no tempo no payload
            if proprietario:
                confere(f"{k}: nenhuma venda por regra", float(hh["vendas_regra_periodo"].sum()), 0)
                pp = var["proprietario"]
                confere(f"{k}: posições do payload = da trajetória",
                        float(np.any(np.asarray(pp["posicoes"], float) != hh["n_ativos_carteira"].loc[per].to_numpy(float))), 0)
                caixa_mes = (hh["caixa_ocioso_fim_periodo"] / hh["valor_carteira"].where(hh["valor_carteira"] > 0)).loc[per]
                confere(f"{k}: caixa do payload = da trajetória", _rel(pp["caixa"], caixa_mes.to_numpy()), TOL_PAYLOAD)
                # a grade rotula o que sai pelo tipo (B3.saidaForcadaDe): toda posição que sai entre dois checkpoints é
                # exatamente uma saída forçada com mês em (anterior, checkpoint], e toda saída forçada aparece na grade
                tickers = [t["t"] for t in _ler_js(js.parent / f"{cfg['estudo']}_estudo.js")["tickers"]]
                anterior, vistas = None, set()
                for ck in var.get("composicao", []):
                    for i in ck.get("vendidas", []):
                        casam = [s for s in pp["saidas"] if s["ticker"] == tickers[i]
                                 and (anterior is None or s["mes"] > anterior) and s["mes"] <= ck["periodo"]]
                        confere(f"{k} {ck['periodo']}: {tickers[i]} sai como uma saída forçada", float(len(casam) != 1), 0)
                        vistas.update((s["ticker"], s["mes"]) for s in casam)
                    anterior = ck["periodo"]
                confere(f"{k}: toda saída forçada aparece na grade", float(len(vistas) != len(pp["saidas"])), 0)
            else:
                confere(f"{k}: posições ≤ N", float(max(0, hh["n_ativos_carteira"].max() - cfg["n"])), 0)
            frac = (hh["caixa_ocioso_fim_periodo"] / hh["valor_carteira"].where(hh["valor_carteira"] > 0)).mean()
            confere(f"{k}: fração em caixa do payload", _rel([var["operacional"]["fracao_caixa"]], [frac]), TOL_PAYLOAD)
            compras = hh["compras_novas_periodo"].sum()
            if compras:
                margem = hh["margem_compra_soma_periodo"].sum() / compras
                confere(f"{k}: margem média na compra", _rel([var["operacional"]["margem_media_compra"]], [margem]), TOL_PAYLOAD)
                if k.endswith("_BASE") and proprietario:  # a P_BASE compra até o V_base: a margem sobre V_cons pode ser ≤ 0
                    confere(f"{k}: margem da compra até 90%", float(not margem <= 0.9), 0)
                else:
                    confere(f"{k}: margem da compra entre 0 e 90%", float(not 0 < margem <= 0.9), 0)

    # a interface só reescala o R$ onde o resultado é proporcional ao aporte (o bruto, nº190)
    assert p["cenario"]["aporte_reescalavel"] == (p["cenario"]["custo"] == "bruto")
    assert not erros, "\n".join(erros)

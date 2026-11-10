"""
Robustez posterior do S (nº298, achados 5 e 15; descritiva, sem veredito): o p do IC de 12 e de 36 meses calibrado
pela distribuição nula do próprio procedimento, ao lado do p de Romano-Wolf publicado. O teste registrado (nº288) é
liberal com o IC sobreposto (a auditoria A4 mediu FWER de 6,5–7,1% no IC de 12 meses e rejeição de 7,4–7,9% no de 36);
o p calibrado usa o placebo "fixo" do S (`sinal.p_calibrado_placebo`): o maior t da família nas sementes do placebo,
contra o t observado de cada sinal. Os vereditos do S ficam pelo teste registrado; se algum mudasse de lado com o p
calibrado, a tabela marca (`muda_de_lado`) e a leitura registra, sem trocar o veredito.

Lê o resultado do S pelo cache (`sinal.rodar_ou_ler`, a mesma chave da exportação) e grava em
`results/S_poder_do_sinal/robustez_p_calibrado/`: `p_calibrado.csv` e `robustez_posterior.json`.

Uso: python src/scripts/p_calibrado_s.py [--sementes 200] [--saida PASTA]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

HORIZONTES = (12, 36)


def main(argv=None) -> int:
    from engine import config, estudo, sinal

    p = argparse.ArgumentParser()
    p.add_argument("--sementes", type=int, default=None, help="sementes do placebo (padrão: as do config do S)")
    p.add_argument("--saida", type=Path, default=REPO_ROOT / "results" / "S_poder_do_sinal" / "robustez_p_calibrado")
    a = p.parse_args(argv)
    t0 = time.time()
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "S_poder_do_sinal" / "config.yaml")
    prm = sinal.parametros(cfg)
    res = sinal.rodar_ou_ler(cfg, progresso=True)
    ctx = estudo.preparar_contexto(cfg)
    dados = ctx.dados("acao")
    G = sinal.retorno_posicao(dados, ctx.cdi().to_numpy(dtype=float))
    R = {h: sinal.retorno_horizonte(G, h) for h in HORIZONTES}
    eleg = sinal.elegiveis(ctx, dados)
    mats = sinal.matrizes_sinais(ctx, res.sinais)
    quintis = {s: sinal.quintis_painel(mats[s], eleg, prm["grupos"], prm["minimo"]) for s in res.sinais}
    ic = res.ic[(res.ic["saida"] == "ultimo_preco") & res.ic["h"].isin(HORIZONTES)]
    partes = []
    for nome_fam, membros in sinal.FAMILIAS.items():
        membros = [s for s in membros if s in res.sinais]
        t_obs = {(r.sinal, int(r.h)): float(r.t) for r in ic[ic["familia"] == nome_fam].itertuples()}
        tab = sinal.p_calibrado_placebo({s: quintis[s] for s in membros}, R, t_obs,
                                        sementes=a.sementes or prm["sementes"], grupos=prm["grupos"],
                                        semente_base=cfg.seed_base)
        tab.insert(1, "familia", nome_fam)
        partes.append(tab)
        print(f"{nome_fam}: {len(membros)} sinais ({time.time() - t0:.0f}s)", flush=True)
    out = pd.concat(partes, ignore_index=True)
    pub = ic[["sinal", "h", "estimativa", "p_rw"]].rename(columns={"estimativa": "ic_medio", "p_rw": "p_rw_publicado"})
    out = out.merge(pub, on=["sinal", "h"], how="left")
    out.insert(0, "rotulo", out["sinal"].map(sinal.ROTULOS))
    out["muda_de_lado"] = (out["p_rw_publicado"] < 0.05) != (out["p_calibrado"] < 0.05)
    a.saida.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.saida / "p_calibrado.csv", index=False, encoding="utf-8")
    (a.saida / "robustez_posterior.json").write_text(json.dumps({
        "rotulo": "robustez_p_calibrado", "decisao": "nº298, achados 5 e 15",
        "sementes": int(out["sementes"].max()), "chave_do_s": sinal.chave(cfg),
        "nota": "robustez posterior aos resultados, descritiva: os vereditos do S ficam pelo teste registrado (nº288)"},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"gravado {a.saida} ({time.time() - t0:.0f}s); muda de lado: {int(out['muda_de_lado'].sum())} linha(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

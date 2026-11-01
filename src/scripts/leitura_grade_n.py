"""
Leitura de robustez da grade de N de A–K (nº273; posterior aos resultados, descritiva, sem inferência nova e sem mudar
nenhum veredito). Só lê o que a exportação já gravou; nada é re-simulado.

O QUE FAZ:
  - de `results/dados/<estudo>_<cenário>.js` (o resumo de cada N da grade): por estratégia, em N = 10, 15 e 20, o CAGR,
    o drawdown, o excesso de CAGR sobre a régua do estudo e sobre o CDI, no cenário principal e nos 30 cenários;
  - do cache da exportação (`data/cache/resultados/<estudo>.pkl`, D–K; a mesma exportação dos `.js`): a fração do
    patrimônio em caixa e as posições médias da trajetória ilustrativa em N = 10, 15 e 20, no principal — a trajetória
    nas determinísticas; a simulação da semente do config nas aleatórias (uma entre as simuladas).
Grava em `results/leitura_grade_n/`.

Régua por estudo (a da nº262, 1.2): o aleatório A em A–E e no "nunca vende" do J; a rotação sorteada no F e no G; a
`CX_` da própria variante no H, no I, no J principal e no K. As estratégias são as variantes do estudo que não são
régua nem cópia de outro estudo (as cópias só existem no N = 10).

Uso:
    python src/scripts/leitura_grade_n.py            # tabelas do resumo e o caixa do cache
    python src/scripts/leitura_grade_n.py --sem-cache
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

DADOS = REPO_ROOT / "results" / "dados"
CACHE = REPO_ROOT / "data" / "cache" / "resultados"
SAIDA = REPO_ROOT / "results" / "leitura_grade_n"
PRINCIPAL = "Q_carteira_corretagem_a12000"
NS = (10, 15, 20)
ESTUDOS = tuple("ABCDEFGHIJK")


def _carregar(caminho: Path) -> dict:
    s = caminho.read_text(encoding="utf-8")
    return json.loads(s[s.index("{"): s.rindex("}") + 1])


def _regua(estudo: str, chave: str) -> str:
    if estudo in ("F", "G"):
        return "exc_rot"
    if estudo in ("H", "I", "K") or (estudo == "J" and not chave.endswith("_NUNCA")):
        return "exc_cx"
    return "exc_a"


def _estrategia(v: dict) -> bool:
    fam = v.get("familia") or ""
    return not fam.startswith("referencia") and v["chave"] not in ("A_ref", "ROT_ref") and len(v.get("por_n", {})) > 1


def tabela_resumo_por_n() -> pd.DataFrame:
    linhas = []
    for estudo in ESTUDOS:
        for arq in sorted(DADOS.glob(f"{estudo}_*.js")):
            if arq.stem.endswith("_estudo"):
                continue
            d = _carregar(arq)
            if d.get("estudo") != estudo:
                continue
            cen = d["cenario"]["nome"]
            for v in d["variantes"]:
                if not _estrategia(v):
                    continue
                regua = _regua(estudo, v["chave"])
                for n in NS:
                    r = (v["por_n"].get(str(n)) or {}).get("resumo") or {}
                    linhas.append({"estudo": estudo, "estrategia": v["chave"], "cenario": cen, "N": n,
                                   "CAGR": r.get("cagr"), "drawdown": r.get("dd"),
                                   "excesso sobre a régua": r.get(regua), "régua": regua,
                                   "excesso sobre o CDI": r.get("exc_cdi")})
    return pd.DataFrame(linhas)


def tabela_caixa_por_n() -> pd.DataFrame:
    linhas = []
    for estudo in "DEFGHIJK":
        arq = CACHE / f"{estudo}.pkl"
        if not arq.exists():
            continue
        with open(arq, "rb") as f:
            res = pickle.load(f)["res"]
        inicio = res.inicio_efetivo.get(PRINCIPAL)
        for (chave, cen, n), r in res.resultados.items():
            if cen != PRINCIPAL or n not in NS:
                continue
            h = r.ilustrativa.historico.loc[inicio:]
            valor = h["valor_carteira"].where(h["valor_carteira"] > 0)
            linhas.append({"estudo": estudo, "variante": chave, "N": n,
                           "fração em caixa": float((h["caixa_ocioso_fim_periodo"] / valor).mean()),
                           "posições médias": float(h["n_ativos_carteira"].mean()),
                           "meses sem posição": float((h["n_ativos_carteira"] == 0).mean()),
                           "simulações": r.n_sims})
        del res
    return pd.DataFrame(linhas)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sem-cache", action="store_true")
    args = p.parse_args()
    SAIDA.mkdir(parents=True, exist_ok=True)
    t = tabela_resumo_por_n()
    t.to_csv(SAIDA / "resumo_por_n.csv", index=False, encoding="utf-8")
    med = t.groupby(["estudo", "cenario", "N"])[["CAGR", "drawdown", "excesso sobre a régua", "excesso sobre o CDI"]].median()
    med.to_csv(SAIDA / "mediana_do_estudo_por_n.csv", encoding="utf-8")
    print(f"resumo: {len(t)} linhas")
    if not args.sem_cache:
        c = tabela_caixa_por_n()
        c.to_csv(SAIDA / "caixa_por_n_principal.csv", index=False, encoding="utf-8")
        print(f"caixa: {len(c)} linhas")
    print(f"gravado em {SAIDA}")


if __name__ == "__main__":
    main()

"""
As checagens do fim das duas noites de reexportação (nº298), sem ler nenhum número de resultado:

  - todo `config_usado.json` dos estudos da noite (as pastas de cenário e as subpastas de robustez posterior) traz o sha
    da base final atual e o hash do motor atual (o motor não mudou no meio da noite);
  - noite 1: os 30 cenários de A–K; noite 2: o P, o S, a `robustez_mig` do P, as datas de início do P, o p calibrado
    do S, a (c) ao último preço de A–K (o principal e os 6 brutos) e a robustez sem imposto (F, G, H, I, J, K e P, no
    principal), além do que a noite 1 confere;
  - nenhum arquivo acima de 100 MB em `results/` (o limite do GitHub).

Sai com código 1 e a lista do que faltou ou não bateu.

Uso: python src/scripts/conferir_noites.py --noite 1|2 [--raiz PASTA] [--cenarios C ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

ESTUDOS_NOITE_1 = tuple("ABCDEFGHIJK")
ROBUSTEZ_ULTIMO_PRECO = "robustez_c_ultimo_preco"
ROBUSTEZ_SEM_IMPOSTO = "robustez_sem_imposto"
ESTUDOS_SEM_IMPOSTO = tuple("FGHIJKP")
CENARIOS_ULTIMO_PRECO = ("Q_carteira_corretagem_a12000", "Q_nenhum", "Q_acao", "Q_carteira", "M_nenhum", "M_acao", "M_carteira")
LIMITE_MB = 100


def pasta(letra: str) -> str:
    return next(p.name for p in (REPO_ROOT / "cases").iterdir() if p.name.startswith(f"{letra}_"))


def conferir(noite: int, raiz: Path, cenarios: list[str] | None = None) -> list[str]:
    from engine import config, data_io, estudo

    sha = data_io.versao_base_final()["sha256_12_base_final"]
    motor = estudo.hash_motor()
    erros: list[str] = []
    grade = cenarios or [c.nome for c in config.cenarios_da_grade(base=4000.0)]

    def confere_config(arq: Path):
        if not arq.exists():
            erros.append(f"falta {arq.relative_to(raiz)}")
            return
        c = json.loads(arq.read_text(encoding="utf-8"))
        if c.get("versao_base_final", {}).get("sha256_12_base_final") != sha:
            erros.append(f"{arq.relative_to(raiz)}: sha da base ≠ {sha}")
        if (c.get("extra") or {}).get("hash_motor") != motor:  # sem o hash é erro: o resultado é de antes da nº298
            erros.append(f"{arq.relative_to(raiz)}: hash do motor ≠ o atual {motor}")

    base = raiz / "results"
    for letra in ESTUDOS_NOITE_1 + (("P",) if noite == 2 else ()):
        for cen in grade:
            confere_config(base / pasta(letra) / cen / "config_usado.json")
    if noite == 2:
        confere_config(base / pasta("S") / "config_usado.json")
        for cen in grade:
            confere_config(base / pasta("P") / "robustez_mig" / cen / "config_usado.json")
        for letra in ESTUDOS_NOITE_1:
            for cen in (cenarios or CENARIOS_ULTIMO_PRECO):
                confere_config(base / pasta(letra) / ROBUSTEZ_ULTIMO_PRECO / cen / "config_usado.json")
        for letra in ESTUDOS_SEM_IMPOSTO:
            confere_config(base / pasta(letra) / ROBUSTEZ_SEM_IMPOSTO / "Q_carteira_corretagem_a12000" / "config_usado.json")
        for arq in (base / pasta("S") / "robustez_p_calibrado" / "p_calibrado.csv",
                    base / "sensibilidade_inicio_p"):
            if not arq.exists():
                erros.append(f"falta {arq.relative_to(raiz)}")
    if base.exists():
        erros += [f"{f.relative_to(raiz)} com {f.stat().st_size / 1e6:.0f} MB" for f in base.rglob("*")
                  if f.is_file() and f.stat().st_size > LIMITE_MB * 1e6]
    return erros


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--noite", type=int, choices=(1, 2), required=True)
    p.add_argument("--raiz", type=Path, default=REPO_ROOT, help="a raiz de results/ (a de --saida; padrão: o repositório)")
    p.add_argument("--cenarios", nargs="+", help="só estes cenários (fumaça)")
    a = p.parse_args(argv)
    erros = conferir(a.noite, a.raiz.resolve(), a.cenarios)
    if erros:
        print(f"noite {a.noite}: {len(erros)} problema(s)")
        for e in erros[:60]:
            print("  -", e)
        return 1
    print(f"noite {a.noite}: tudo presente; sha da base e hash do motor iguais em todo config_usado.json; "
          f"nenhum arquivo acima de {LIMITE_MB} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

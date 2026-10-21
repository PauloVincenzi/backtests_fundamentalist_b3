"""
Conferência de uma exportação completa (`exportar_estudo.py --estudo X`), sem ler nenhum número de resultado: o que
tem de existir e o que tem de bater. Sai com código 1 e a lista do que faltou ou não bateu.

O QUE CONFERE, para o estudo pedido:
  - `results/<pasta>/<cenário>/` nos 30 cenários da grade (nº219), cada um com `config_usado.json`, `metrics_resumo`,
    `equity_curve` e `auditoria_ilustrativa`, todos com o mesmo sha da base final — o da base final atual;
  - as tabelas do estudo (`resumo_cenarios`, `vitorias_blocos`, `robustez_vs_cdi` por aporte e as próprias de cada tipo:
    no H, `cobertura` e `comparacao_quant`; no I, `cobertura`, `comparacao_h` e `hipoteses`);
  - `results/dados/<L>_<cenário>.js` nos 30 cenários e `<L>_estudo.js`, e a entrada do estudo no `indice.js` com os 30;
  - no I (nº230, nº232): a tabela das hipóteses com Hi1–Hi4, Hi1-ord e Hi2-ord nas duas janelas, e nenhum veredito de
    critério "indisponível" (sinal de cenário ou variante faltando);
  - com `--notebook`: o notebook do estudo executado, sem célula com erro.

Uso:
    python src/scripts/conferir_exportacao.py --estudo I --notebook
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import pandas as pd  # noqa: E402

from engine import config, data_io  # noqa: E402

HIPOTESES_I = ("Hi1", "Hi1-ord", "Hi2a", "Hi2b", "Hi2", "Hi2a-ord", "Hi2b-ord", "Hi2-ord", "Hi3", "Hi4")


def _ler_js(caminho: Path) -> dict:
    t = caminho.read_text(encoding="utf-8")
    return json.loads(t[t.index("{"): t.rindex("}") + 1])


def conferir(letra: str, notebook: bool) -> list[str]:
    erros: list[str] = []
    pastas = sorted((REPO_ROOT / "cases").glob(f"{letra}_*/config.yaml"))
    if len(pastas) != 1:
        return [f"esperava 1 pasta cases/{letra}_*/ com config.yaml, achei {len(pastas)}"]
    pasta = pastas[0].parent
    cfg = config.ConfigBacktest.carregar_yaml(pasta / "config.yaml")
    dir_res = REPO_ROOT / "results" / pasta.name
    cenarios = [c.nome for c in config.cenarios_da_grade(base=cfg.aporte_anual)]
    sha_atual = data_io.versao_base_final()["sha256_12_base_final"]
    shas = set()
    for nome in cenarios:
        d = dir_res / nome
        for arq in ("config_usado.json", "metrics_resumo.csv", "equity_curve.parquet", "auditoria_ilustrativa.csv"):
            if not (d / arq).exists():
                erros.append(f"falta {d.relative_to(REPO_ROOT) / arq}")
        if (d / "config_usado.json").exists():
            c = json.loads((d / "config_usado.json").read_text(encoding="utf-8"))
            shas.add(c.get("versao_base_final", {}).get("sha256_12_base_final"))
            if c.get("estudo") != letra:
                erros.append(f"{nome}: config_usado.json do estudo {c.get('estudo')!r}")
    if len(shas) > 1:
        erros.append(f"cenários com bases finais diferentes: {sorted(map(str, shas))}")
    elif shas and shas != {sha_atual}:
        erros.append(f"sha da base final dos resultados {shas} ≠ o da base atual {sha_atual}")
    tabelas = ["resumo_cenarios.csv", "vitorias_blocos.csv", "robustez_vs_cdi.csv"]
    tabelas += [f"robustez_vs_cdi_a{int(a)}.csv" for a in config.APORTES if a != cfg.aporte_anual]
    tipo = cfg.extra.get("tipo")
    if tipo == "valor_justo":
        tabelas += ["cobertura.csv", "comparacao_quant.csv"]
    if tipo == "valor_justo_combinado":
        tabelas += ["cobertura.csv", "comparacao_h.csv", "hipoteses.csv", "robustez_vs_cx.csv", "operacional.csv"]
    erros += [f"falta {(dir_res / t).relative_to(REPO_ROOT)}" for t in tabelas if not (dir_res / t).exists()]

    dados = REPO_ROOT / "results" / "dados"
    faltam_js = [f"{letra}_{n}.js" for n in cenarios if not (dados / f"{letra}_{n}.js").exists()]
    if faltam_js:
        erros.append(f"faltam {len(faltam_js)} arquivos em results/dados: {faltam_js[:5]}")
    if not (dados / f"{letra}_estudo.js").exists():
        erros.append(f"falta results/dados/{letra}_estudo.js")
    if (dados / "indice.js").exists():
        entrada = [e for e in _ler_js(dados / "indice.js").get("estudos", []) if e.get("letra") == letra]
        if not entrada:
            erros.append(f"o indice.js não lista o estudo {letra}")
        elif sorted(entrada[0].get("cenarios", [])) != sorted(cenarios):
            erros.append(f"o indice.js lista {len(entrada[0].get('cenarios', []))} cenários do {letra}, não os 30")
    else:
        erros.append("falta results/dados/indice.js")

    if tipo == "valor_justo_combinado" and (dir_res / "hipoteses.csv").exists():
        h = pd.read_csv(dir_res / "hipoteses.csv")
        for janela in ("2001–2025 (critério)", "2008–2025 (descritiva)"):
            presentes = set(h.loc[h["janela"] == janela, "hipotese"])
            faltam = [x for x in HIPOTESES_I if x not in presentes]
            if faltam:
                erros.append(f"hipoteses.csv sem {faltam} na janela {janela}")
        criterio = h[(h["janela"] == "2001–2025 (critério)") & (h["veredito"] == "indisponível")]
        if len(criterio):
            erros.append(f"hipoteses.csv com veredito indisponível: {sorted(set(criterio['hipotese']))}")
        if (h.loc[h["janela"] == "2008–2025 (descritiva)", "veredito"] != "descritiva").any():
            erros.append("hipoteses.csv: linha da sub-janela 2008–2025 com veredito (deveria ser só descritiva)")

    if notebook:
        nbs = sorted(pasta.glob("*_backtests.ipynb"))
        if len(nbs) != 1:
            erros.append(f"esperava 1 notebook em {pasta.name}, achei {len(nbs)}")
        else:
            nb = json.loads(nbs[0].read_text(encoding="utf-8"))
            codigo = [c for c in nb["cells"] if c["cell_type"] == "code"]
            sem_execucao = [i for i, c in enumerate(codigo) if c.get("execution_count") is None]
            com_erro = [i for i, c in enumerate(codigo) if any(o.get("output_type") == "error" for o in c.get("outputs", []))]
            if sem_execucao:
                erros.append(f"{nbs[0].name}: {len(sem_execucao)} células de código não executadas")
            if com_erro:
                erros.append(f"{nbs[0].name}: células de código com erro: {com_erro}")
    return erros


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudo", required=True, help="letra do estudo (A..I)")
    p.add_argument("--notebook", action="store_true", help="confere também o notebook executado do estudo")
    args = p.parse_args(argv)
    erros = conferir(args.estudo.upper(), args.notebook)
    if erros:
        print(f"Estudo {args.estudo.upper()}: {len(erros)} problema(s)")
        for e in erros[:25]:
            print("  -", e)
        if len(erros) > 25:
            print(f"  … e mais {len(erros) - 25}")
        return 1
    print(f"Estudo {args.estudo.upper()}: exportação completa e consistente (30 cenários, results/dados e índice"
          + (", notebook executado sem erro" if args.notebook else "") + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())

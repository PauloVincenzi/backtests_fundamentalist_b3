"""
Conferência de uma exportação completa (`exportar_estudo.py --estudo X`), sem ler nenhum número de resultado: o que
tem de existir e o que tem de bater. Sai com código 1 e a lista do que faltou ou não bateu.

O QUE CONFERE, para o estudo pedido:
  - `results/<pasta>/<cenário>/` nos 30 cenários da grade (nº219), cada um com `config_usado.json`, `metrics_resumo`,
    `equity_curve` e `auditoria_ilustrativa`, todos com o mesmo sha da base final — o da base final atual;
  - as tabelas do estudo (`resumo_cenarios`, `vitorias_blocos`, `robustez_vs_cdi` por aporte e as próprias de cada tipo:
    no H, `cobertura` e `comparacao_quant`; no I, `cobertura`, `comparacao_h` e `hipoteses`; no J, `cobertura`,
    `composicao_qmj`, `comparacao_regras`, `hipoteses`, `subperiodos` e `robustez_vs_cx`; no K, `cobertura`,
    `aprovacao_k`, `hipoteses`, `robustez_vs_cx`, `robustez_vs_i`, `robustez_vs_j` e `operacional`; no P, `cobertura`,
    `hipoteses`, `comparacao_k`, `robustez_vs_cx`, `robustez_vs_qualidade`, `operacional` e as `leituras/` das duas variantes);
  - `results/dados/<L>_<cenário>.js` nos 30 cenários e `<L>_estudo.js`, e a entrada do estudo no `indice.js` com os 30;
  - no I (nº230, nº232): a tabela das hipóteses com Hi1–Hi4, Hi1-ord e Hi2-ord nas duas janelas, e nenhum veredito de
    critério "indisponível" (sinal de cenário ou variante faltando); no J (nº244), com Hj1–Hj4 e sem "indisponível"; no
    K (nº249), com Hk1–Hk4 nas duas janelas, sem "indisponível" no critério e só "descritiva" na sub-janela; no P (nº272),
    com HP1, HP2 e HP4 e sem "indisponível";
  - nenhum arquivo do estudo (em `results/<pasta>/` e `results/dados/<L>_*`) com mais de 100 MB (o limite do GitHub);
  - com `--notebook`: o notebook do estudo executado, sem célula com erro.

No S (nº288), sem cenários: as tabelas do `sinal.py`, as famílias, S1–S4, o placebo, `results/dados/S_sinal.js` e a
entrada `sinal` do índice (`conferir_sinal`).

Com `--subpasta NOME` confere, em vez disso, uma robustez posterior (`exportar_estudo.py --subpasta`, nº280, nº282):
`results/<pasta>/NOME/` com `robustez_posterior.json` (o rótulo e a opção trocada), os cenários pedidos com
`config_usado.json` (a opção trocada e o sha da base atual), `resumo_cenarios`, **sem** `hipoteses.csv` e sem
`leituras/`, `trocas.csv` não vazio quando a opção é a troca documentada, e nenhum arquivo acima de 100 MB.

Uso:
    python src/scripts/conferir_exportacao.py --estudo I --notebook
    python src/scripts/conferir_exportacao.py --estudo J --raiz /tmp/x --cenarios Q_carteira_corretagem_a12000  # fumaça
    python src/scripts/conferir_exportacao.py --estudo P --subpasta robustez_mig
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
HIPOTESES_J = ("Hj1", "Hj2", "Hj3", "Hj4")
HIPOTESES_K = ("Hk1", "Hk2", "Hk3", "Hk4")
HIPOTESES_P = ("HP1", "HP2", "HP4")
HIPOTESES_GRADE_INTEIRA = ("Hi2", "Hi2b", "Hi2-ord", "Hi2b-ord")  # pedem os 30 cenários (a dispersão entre eles)
LEITURAS_P = ("posicoes", "safras", "correlacao", "permanencia", "carteira", "contribuicao", "concentracao", "saidas")
OBSOLETAS_J = ("janela_propria.csv",)  # a leitura na própria janela da nº245, substituída por `subperiodos.csv` (nº247)
LIMITE_ARQUIVO_MB = 100  # o limite de arquivo do GitHub


def _ler_js(caminho: Path) -> dict:
    t = caminho.read_text(encoding="utf-8")
    return json.loads(t[t.index("{"): t.rindex("}") + 1])


def conferir(letra: str, notebook: bool, raiz: Path | None = None, so_cenarios: list[str] | None = None) -> list[str]:
    """`raiz`: a de `exportar_estudo.py --saida` (padrão: o repositório); `so_cenarios`: os cenários de uma fumaça."""
    erros: list[str] = []
    raiz = Path(raiz or REPO_ROOT).resolve()
    pastas = sorted((REPO_ROOT / "cases").glob(f"{letra}_*/config.yaml"))
    if len(pastas) != 1:
        return [f"esperava 1 pasta cases/{letra}_*/ com config.yaml, achei {len(pastas)}"]
    pasta = pastas[0].parent
    cfg = config.ConfigBacktest.carregar_yaml(pasta / "config.yaml")
    if cfg.extra.get("tipo") == "sinal":  # o S (nº288): sem cenários
        return conferir_sinal(pasta, cfg, notebook, raiz)
    dir_res = raiz / "results" / pasta.name
    cenarios = so_cenarios or [c.nome for c in config.cenarios_da_grade(base=cfg.aporte_anual)]
    sha_atual = data_io.versao_base_final()["sha256_12_base_final"]
    shas = set()
    for nome in cenarios:
        d = dir_res / nome
        for arq in ("config_usado.json", "metrics_resumo.csv", "equity_curve.parquet", "auditoria_ilustrativa.csv"):
            if not (d / arq).exists():
                erros.append(f"falta {d.relative_to(raiz) / arq}")
        if (d / "config_usado.json").exists():
            c = json.loads((d / "config_usado.json").read_text(encoding="utf-8"))
            shas.add(c.get("versao_base_final", {}).get("sha256_12_base_final"))
            if c.get("estudo") != letra:
                erros.append(f"{nome}: config_usado.json do estudo {c.get('estudo')!r}")
            janela = (c.get("periodo_inicio"), c.get("periodo_fim"))
            if janela != (cfg.periodo_inicio, cfg.periodo_fim):
                erros.append(f"{nome}: config_usado.json na janela {janela}, não na do config.yaml")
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
    if tipo == "qualidade":
        tabelas += ["cobertura.csv", "composicao_qmj.csv", "comparacao_regras.csv", "hipoteses.csv", "subperiodos.csv",
                    "robustez_vs_cx.csv", "operacional.csv"]
    if tipo == "qualidade_valor":  # K (nº249)
        tabelas += ["cobertura.csv", "aprovacao_k.csv", "hipoteses.csv", "robustez_vs_cx.csv", "robustez_vs_i.csv",
                    "robustez_vs_j.csv", "operacional.csv"]
    if tipo == "proprietario":  # P (nº272): as tabelas, as duas réguas de mesma agenda e as leituras de cada variante
        tabelas += ["cobertura.csv", "hipoteses.csv", "comparacao_k.csv", "robustez_vs_cx.csv", "robustez_vs_qualidade.csv",
                    "operacional.csv"] + [f"leituras/{x}_{c}.csv" for x in LEITURAS_P for c in ("P", "P_BASE")]
    if so_cenarios:  # a fumaça roda só alguns aportes: as tabelas de robustez são as desses aportes (nº219)
        aportes = {config.aporte_do_cenario(config.como_cenario(c), cfg.aporte_anual) for c in so_cenarios}
        sufixos = ["" if a == cfg.aporte_anual else f"_a{int(a)}" for a in sorted(aportes)]
        bases = sorted({t.split("_a")[0].removesuffix(".csv") for t in tabelas if t.startswith("robustez_")})
        tabelas = [t for t in tabelas if not t.startswith("robustez_")] + [f"{b}{x}.csv" for b in bases for x in sufixos]
    erros += [f"falta {(dir_res / t).relative_to(raiz)}" for t in tabelas if not (dir_res / t).exists()]
    if tipo == "qualidade":
        erros += [f"tabela obsoleta {(dir_res / t).relative_to(raiz)}" for t in OBSOLETAS_J if (dir_res / t).exists()]

    dados = raiz / "results" / "dados"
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
            erros.append(f"o indice.js lista {len(entrada[0].get('cenarios', []))} cenários do {letra}, não os {len(cenarios)}")
    else:
        erros.append("falta results/dados/indice.js")

    if tipo in ("valor_justo_combinado", "qualidade_valor") and (dir_res / "hipoteses.csv").exists():
        h = pd.read_csv(dir_res / "hipoteses.csv")
        esperadas = HIPOTESES_I if tipo == "valor_justo_combinado" else HIPOTESES_K
        for janela in ("2001–2025 (critério)", "2008–2025 (descritiva)"):
            presentes = set(h.loc[h["janela"] == janela, "hipotese"])
            faltam = [x for x in esperadas if x not in presentes]
            if faltam:
                erros.append(f"hipoteses.csv sem {faltam} na janela {janela}")
        criterio = h[(h["janela"] == "2001–2025 (critério)") & (h["veredito"] == "indisponível")]
        if so_cenarios and len(so_cenarios) < len(config.cenarios_da_grade(base=cfg.aporte_anual)):
            # a fumaça com parte dos cenários: a Hi2/Hi2b (a dispersão entre os 30 cenários) não tem como sair
            criterio = criterio[~criterio["hipotese"].isin(HIPOTESES_GRADE_INTEIRA)]
        if len(criterio):
            erros.append(f"hipoteses.csv com veredito indisponível: {sorted(set(criterio['hipotese']))}")
        if (h.loc[h["janela"] == "2008–2025 (descritiva)", "veredito"] != "descritiva").any():
            erros.append("hipoteses.csv: linha da sub-janela 2008–2025 com veredito (deveria ser só descritiva)")

    if tipo in ("qualidade", "proprietario") and (dir_res / "hipoteses.csv").exists():
        h = pd.read_csv(dir_res / "hipoteses.csv")
        faltam = [x for x in (HIPOTESES_J if tipo == "qualidade" else HIPOTESES_P) if x not in set(h["hipotese"])]
        if faltam:
            erros.append(f"hipoteses.csv sem {faltam}")
        if (h["veredito"] == "indisponível").any():
            erros.append(f"hipoteses.csv com veredito indisponível: {sorted(set(h.loc[h['veredito'] == 'indisponível', 'hipotese']))}")

    grandes = [f for f in list(dir_res.rglob("*")) + list(dados.glob(f"{letra}_*"))
               if f.is_file() and f.stat().st_size > LIMITE_ARQUIVO_MB * 1e6]
    if grandes:
        erros.append(f"arquivos com mais de {LIMITE_ARQUIVO_MB} MB: {[str(f.relative_to(raiz)) for f in grandes]}")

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


def _conferir_notebook(pasta: Path) -> list[str]:
    nbs = sorted(pasta.glob("*_backtests.ipynb"))
    if len(nbs) != 1:
        return [f"esperava 1 notebook em {pasta.name}, achei {len(nbs)}"]
    nb = json.loads(nbs[0].read_text(encoding="utf-8"))
    codigo = [c for c in nb["cells"] if c["cell_type"] == "code"]
    sem_execucao = [i for i, c in enumerate(codigo) if c.get("execution_count") is None]
    com_erro = [i for i, c in enumerate(codigo) if any(o.get("output_type") == "error" for o in c.get("outputs", []))]
    erros = []
    if sem_execucao:
        erros.append(f"{nbs[0].name}: {len(sem_execucao)} células de código não executadas")
    if com_erro:
        erros.append(f"{nbs[0].name}: células de código com erro: {com_erro}")
    return erros


BASE_PRE_REGISTRO_S = "d1d14a6f1a3d"  # a base em que o placebo e a cobertura do S foram registrados (nº289)


def conferir_pre_registro(dir_res: Path, sha_atual: str, base_pre_registro: str = BASE_PRE_REGISTRO_S) -> list[str]:
    """
    nº289: o placebo e a cobertura registrados antes de qualquer resultado do S têm de ser, na mesma base, os da
    exportação. Numa base posterior (a correção da nº298), o pré-registro fica como o registro histórico e a diferença é
    informada (o tamanho dela), não é erro: as duas tabelas dependem da base e do motor.
    """
    erros: list[str] = []
    pre = dir_res / "pre_registro"
    for nome in ("minimo_detectavel", "cobertura"):
        if not (pre / f"{nome}.csv").exists():
            continue
        novo, antigo = pd.read_csv(dir_res / f"{nome}.csv"), pd.read_csv(pre / f"{nome}.csv")
        try:
            pd.testing.assert_frame_equal(novo, antigo)
            continue
        except AssertionError:
            pass
        if sha_atual == base_pre_registro:
            erros.append(f"{nome}.csv diferente do registrado antes do resultado (pre_registro/{nome}.csv)")
            continue
        num = [c for c in antigo.columns if c in novo.columns and pd.api.types.is_numeric_dtype(antigo[c])]
        dif = (novo[num].astype(float) - antigo[num].astype(float)).abs() if len(novo) == len(antigo) else None
        tamanho = (f"maior diferença absoluta {float(dif.max().max()):.4g} em {int((dif > 1e-12).sum().sum())} célula(s)"
                   if dif is not None else f"{len(novo)} × {len(antigo)} linhas")
        print(f"  nota: {nome}.csv difere do pré-registro (base {base_pre_registro}; a atual é {sha_atual}): {tamanho}")
    return erros


def conferir_sinal(pasta: Path, cfg, notebook: bool, raiz: Path) -> list[str]:
    """
    O S (nº288), sem cenários: as tabelas de `sinal.TABELAS`, o `config_usado.json` (estudo, janela e o sha da base
    atual), os 15 sinais em cada tabela por sinal, as linhas esperadas das famílias (Q5 − Q1 e Q5 − universo × 3
    variantes; o IC × 3 horizontes × 2 saídas), S1–S3 e as 8 S4 com veredito válido, o placebo sem lacuna e igual ao
    registrado antes do resultado (`pre_registro/`, nº289, quando existe),
    `results/dados/S_sinal.js` e a entrada `sinal` do índice, e nenhum arquivo acima de 100 MB. Nenhum número de
    resultado é lido além de "existe e é finito".
    """
    from engine import sinal

    erros: list[str] = []
    letra = cfg.estudo
    dir_res = raiz / "results" / pasta.name
    prm = sinal.parametros(cfg)
    sinais = set(prm["sinais"])
    for nome in sinal.TABELAS + ("config_usado", "diagnostico"):
        arq = dir_res / (f"{nome}.json" if nome in ("config_usado", "diagnostico") else f"{nome}.csv")
        if not arq.exists():
            erros.append(f"falta {arq.relative_to(raiz)}")
    if erros:
        return erros
    c = json.loads((dir_res / "config_usado.json").read_text(encoding="utf-8"))
    if c.get("estudo") != letra or (c.get("periodo_inicio"), c.get("periodo_fim")) != (cfg.periodo_inicio, cfg.periodo_fim):
        erros.append("config_usado.json de outro estudo ou de outra janela")
    if c.get("versao_base_final", {}).get("sha256_12_base_final") != data_io.versao_base_final()["sha256_12_base_final"]:
        erros.append("o sha da base final do resultado não é o da base atual")
    ler = lambda n: pd.read_csv(dir_res / f"{n}.csv")  # noqa: E731
    for nome in ("minimo_detectavel", "monotonicidade", "giro", "subperiodos", "nao_financeiras", "financeiras"):
        if set(ler(nome)["sinal"]) != sinais:
            erros.append(f"{nome}.csv sem os {len(sinais)} sinais")
    sp, ic = ler("spreads"), ler("ic")
    if len(sp) != len(sinais) * 2 * 3:
        erros.append(f"spreads.csv com {len(sp)} linhas, esperava {len(sinais) * 6}")
    if len(ic) != len(sinais) * len(prm["horizontes"]) * 2:
        erros.append(f"ic.csv com {len(ic)} linhas, esperava {len(sinais) * len(prm['horizontes']) * 2}")
    for nome, tab in (("spreads", sp), ("ic", ic)):
        if tab["p_rw"].isna().any() or tab["estimativa"].isna().any():
            erros.append(f"{nome}.csv com estimativa ou p de Romano-Wolf faltando")
    mde = ler("minimo_detectavel")
    if mde.drop(columns=["sinal", "rotulo", "familia"]).isna().any().any():
        erros.append("minimo_detectavel.csv com lacuna")
    erros += conferir_pre_registro(dir_res, data_io.versao_base_final()["sha256_12_base_final"])
    h = ler("hipoteses")
    esperadas = [x for x, s in sinal.HIPOTESES.items() if s in sinais] + ["S4"] * len([m for m in sinal.SINAIS_QUANT if m in sinais])
    if sorted(h["hipotese"]) != sorted(esperadas):
        erros.append(f"hipoteses.csv com {sorted(h['hipotese'])}, esperava {sorted(esperadas)}")
    if not set(h["veredito"]) <= {"confirmada", "parcial", "refutada"}:
        erros.append("hipoteses.csv com veredito fora de confirmada/parcial/refutada")
    dados = raiz / "results" / "dados"
    if not (dados / f"{letra}_sinal.js").exists():
        erros.append(f"falta results/dados/{letra}_sinal.js")
    indice = dados / "indice.js"
    if not indice.exists() or (_ler_js(indice).get("sinal") or {}).get("letra") != letra:
        erros.append("o indice.js sem a entrada 'sinal' do S")
    grandes = [f for f in list(dir_res.rglob("*")) + list(dados.glob(f"{letra}_*"))
               if f.is_file() and f.stat().st_size > LIMITE_ARQUIVO_MB * 1e6]
    if grandes:
        erros.append(f"arquivos com mais de {LIMITE_ARQUIVO_MB} MB: {[str(f.relative_to(raiz)) for f in grandes]}")
    if notebook:
        erros += _conferir_notebook(pasta)
    return erros


def conferir_robustez(letra: str, subpasta: str, raiz: Path | None = None, so_cenarios: list[str] | None = None) -> list[str]:
    """Uma robustez posterior em `results/<pasta>/<subpasta>/` (nº280, nº282), sem ler nenhum número de resultado."""
    raiz = Path(raiz or REPO_ROOT).resolve()
    pastas = sorted((REPO_ROOT / "cases").glob(f"{letra}_*/config.yaml"))
    if len(pastas) != 1:
        return [f"esperava 1 pasta cases/{letra}_*/ com config.yaml, achei {len(pastas)}"]
    cfg = config.ConfigBacktest.carregar_yaml(pastas[0])
    d = raiz / "results" / pastas[0].parent.name / subpasta
    marca = d / "robustez_posterior.json"
    if not marca.exists():
        return [f"falta {marca.relative_to(raiz)}"]
    m = json.loads(marca.read_text(encoding="utf-8"))
    erros = [] if m.get("rotulo") == subpasta else [f"robustez_posterior.json com o rótulo {m.get('rotulo')!r}"]
    opcoes = ("deslistagem", "eventos_societarios", "aliquota_ganho_capital")  # a alíquota: --sem-imposto (nº298)
    if all(m.get(o, getattr(cfg, o)) == getattr(cfg, o) for o in opcoes):
        erros.append("robustez_posterior.json sem nenhuma opção diferente do config congelado")
    cenarios = so_cenarios or [c.nome for c in config.cenarios_da_grade(base=cfg.aporte_anual)]
    sha_atual = data_io.versao_base_final()["sha256_12_base_final"]
    for nome in cenarios:
        arq = d / nome / "config_usado.json"
        if not arq.exists():
            erros.append(f"falta {arq.relative_to(raiz)}")
            continue
        c = json.loads(arq.read_text(encoding="utf-8"))
        if any(c.get(o) != m.get(o, c.get(o)) for o in opcoes):
            erros.append(f"{nome}: config_usado.json com outra regra que a de robustez_posterior.json")
        if c.get("versao_base_final", {}).get("sha256_12_base_final") != sha_atual:
            erros.append(f"{nome}: sha da base final ≠ o da base atual {sha_atual}")
    if (d / "resumo_cenarios.csv").exists():
        faltam = set(cenarios) - set(pd.read_csv(d / "resumo_cenarios.csv")["cenario"])
        erros += [f"resumo_cenarios.csv sem o cenário {n}" for n in sorted(faltam)]
    else:
        erros.append(f"falta {(d / 'resumo_cenarios.csv').relative_to(raiz)}")
    erros += [f"{(d / x).relative_to(raiz)} não devia existir (robustez sem hipótese própria)"
              for x in ("hipoteses.csv", "leituras") if (d / x).exists()]
    if m.get("eventos_societarios") == "migrar":
        trocas = d / "trocas.csv"
        if not trocas.exists() or len(pd.read_csv(trocas)) == 0:
            erros.append(f"{trocas.relative_to(raiz)} ausente ou vazio")
    erros += [f"{f.relative_to(raiz)} com {f.stat().st_size / 1e6:.0f} MB" for f in d.rglob("*")
              if f.is_file() and f.stat().st_size > LIMITE_ARQUIVO_MB * 1e6]
    return erros


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudo", required=True, help="letra do estudo (A..K)")
    p.add_argument("--notebook", action="store_true", help="confere também o notebook executado do estudo")
    p.add_argument("--raiz", type=Path, help="a raiz de results/ (a de exportar_estudo.py --saida; padrão: o repositório)")
    p.add_argument("--cenarios", nargs="+", help="só estes cenários (fumaça; padrão: os 30 da grade)")
    p.add_argument("--subpasta", help="confere a robustez posterior em results/<estudo>/SUBPASTA/ (nº280, nº282)")
    args = p.parse_args(argv)
    if args.subpasta:
        erros = conferir_robustez(args.estudo.upper(), args.subpasta, raiz=args.raiz, so_cenarios=args.cenarios)
        print(f"Estudo {args.estudo.upper()} · {args.subpasta}: "
              + ("robustez posterior completa e consistente" if not erros else f"{len(erros)} problema(s)"))
        for e in erros[:25]:
            print("  -", e)
        return 1 if erros else 0
    erros = conferir(args.estudo.upper(), args.notebook, raiz=args.raiz, so_cenarios=args.cenarios)
    if erros:
        print(f"Estudo {args.estudo.upper()}: {len(erros)} problema(s)")
        for e in erros[:25]:
            print("  -", e)
        if len(erros) > 25:
            print(f"  … e mais {len(erros) - 25}")
        return 1
    if args.estudo.upper() == "S":
        print("Estudo S: exportação completa e consistente (as tabelas, as famílias, S1–S4, o placebo, o sha da base atual, "
              f"results/dados e índice, nenhum arquivo acima de {LIMITE_ARQUIVO_MB} MB"
              + (", notebook executado sem erro" if args.notebook else "") + ")")
        return 0
    n_cen = len(args.cenarios) if args.cenarios else 30
    print(f"Estudo {args.estudo.upper()}: exportação completa e consistente ({n_cen} cenários, o sha da base atual em todos, "
          f"nenhum arquivo acima de {LIMITE_ARQUIVO_MB} MB, results/dados e índice"
          + (", notebook executado sem erro" if args.notebook else "") + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())

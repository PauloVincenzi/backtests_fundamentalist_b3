"""
A correcao do buraco de demonstrativos (decisao no249, D2): os passos da extracao da variante INDIVIDUAL, para rodar
sem supervisao. Nao reimplementa o pipeline: executa as celulas de definicao dos proprios notebooks de extracao (com
os autotestes deles) e chama as funcoes que eles definem; o calculo no Excel e do `_calcular_excels_economatica.py`.

Subcomandos (rodar da raiz do repositorio):

    autotestes        definicoes + autotestes dos 2 notebooks (sem Excel e sem dado novo)
    medir SAIDA.json  avaliaveis por estudo (H, I, J) no universo, sem retorno -- antes e depois da correcao
    comparar-medicao ANTES.json DEPOIS.json
    sonda-gerar       3 tickers do buraco (SBSP3, CLSC4, UNIP6) + 4 de controle, Net Income 12m e Total Assets, nas
                      2 variantes, numa pasta separada (sonda_individual/atributos)
    sonda-conferir    a sonda calculada: o opcional funcionou e veio dado nos anos do buraco?
    gerar [--simular] os arquivos da variante individual dos 2 notebooks (nada consolidado e regerado nem apagado)
    conferir-calculo  todos os arquivos dos 2 notebooks calculados?
    checar-buraco     na extracao inteira: o individual traz dado de SBSP3, CLSC4 e UNIP6 nos anos do buraco?
    backup            copia as bases atuais (demonstrativos, indicadores financeiros, base final) para data/_backup_d2_*
    consolidar        consolidacao dos 2 notebooks com a regra por linha (no249) e exportacao
    base-final        o `_consolidar_dados.ipynb` inteiro (base final e manifest)

Codigo de saida: 0 ok; 1 erro; 2 parar sem concluir (ferramenta, login, opcional recusado ou ignorado); 3 o individual
veio vazio para os 3 tickers nos anos do buraco -- a correcao para e cai para a P3 (aceitar e registrar).
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DIR_SCRIPTS = REPO_ROOT / "src" / "scripts"
DIR_DATA = REPO_ROOT / "data"
NB_DEM = "_extrair_demonstrativos_financeiros_economatica"
NB_IFIN = "_extrair_indicadores_financeiros_economatica"
NB_BASE = "_consolidar_dados"
# o ano em que comeca o 1o demonstrativo na base (no247/no249): antes dele e o buraco
BURACO = {"SBSP3": 2023, "CLSC4": 2006, "UNIP6": 2016}
CONTROLES = ["PETR4", "VALE3", "WEGE3", "ABEV3"]   # com balanco individual em toda a serie (a sonda nao fica >50% vazia)
SERIES_SONDA = [("Net Income", "12m"), ("Total Assets", "pontual")]
# celulas de execucao dos notebooks (o fluxo real), que o executor nao roda junto com as definicoes
MARCAS_EXECUCAO = ("# 1. Geracao", "# 2. Depois", "# 1. Teste de validacao", "# 2. Geracao definitiva", "# 3. Depois",
                   "# 13. Analise")
SAIDA_P3 = 3
SAIDA_PARAR = 2


def carregar_notebook(nome: str, definicoes: bool = True, ate_marca: str | None = None) -> dict:
    """Executa as celulas de codigo do notebook num namespace e o devolve. `definicoes`: sem as celulas de execucao
    (geracao, consolidacao, analise) -- so as definicoes e os autotestes. `ate_marca`: para antes da 1a celula que
    comeca com esse texto (a simulacao do `_consolidar_dados`, sem gravar)."""
    nb = json.loads((DIR_SCRIPTS / f"{nome}.ipynb").read_text(encoding="utf-8"))
    ns: dict = {"__name__": f"notebook_{nome}", "display": print}
    for i, c in enumerate(nb["cells"]):
        if c["cell_type"] != "code":
            continue
        fonte = "".join(c["source"])
        if ate_marca and fonte.lstrip().startswith(ate_marca):
            break
        if definicoes and fonte.lstrip().startswith(MARCAS_EXECUCAO):
            continue
        fonte = "\n".join(l for l in fonte.split("\n") if not l.lstrip().startswith(("%", "!")))
        exec(compile(fonte, f"{nome}.ipynb[celula {i}]", "exec"), ns)
    return ns


def _script_calculo():
    spec = importlib.util.spec_from_file_location("_calcular_excels_economatica", DIR_SCRIPTS / "_calcular_excels_economatica.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _dir_sonda(ns: dict) -> Path:
    return ns["DIR_SAIDA"] / "sonda_individual" / "atributos"


def _planos_sonda(ns: dict) -> list[dict]:
    planos = ns["planejar_arquivos"](list(BURACO) + CONTROLES, dir_atributos=_dir_sonda(ns))
    return [p for p in planos if (p["serie"][1], p["serie"][3]) in SERIES_SONDA and p["variante"] in ("consolidado", "individual")]


def _ler(ns: dict, planos: list[dict]):
    registros, blocos, estaticos = [], [], []
    for p in planos:
        ns["ler_arquivo"](p, registros, blocos, estaticos)
    import pandas as pd
    longo = pd.DataFrame.from_records(registros, columns=ns["COLUNAS_LONGA"])
    longo["DATA_BALANCO"] = pd.to_datetime(longo["DATA_BALANCO"])
    return longo, pd.DataFrame(blocos)


def _valores_no_buraco(longo, variante: str) -> dict:
    sel = longo[(longo["VARIANTE"] == variante) & longo["VALOR"].notna()]
    return {tk: int(((sel["TICKER"] == tk) & (sel["DATA_BALANCO"].dt.year < ano)).sum()) for tk, ano in BURACO.items()}


# ----------------------------------------------------------------------------------------------------------------
def cmd_autotestes(_):
    for nome in (NB_DEM, NB_IFIN):
        print(f"== {nome}: definicoes e autotestes")
        carregar_notebook(nome)
    print("Autotestes dos 2 notebooks OK.")
    return 0


def cmd_medir(args):
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from engine import config, estudo, qualidade, valor_justo
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "J_qualidade" / "config.yaml")
    ctx = estudo.preparar_contexto(cfg)
    esc = ctx.mascara(apenas_escolhidos=True)
    q, vj, vc = ctx.qualidade(), ctx.valor_justo(), ctx.valor_combinado()
    conjuntos = {f"J {e}": q.avaliavel[e] for e in qualidade.ESTRATEGIAS}
    conjuntos.update({f"H {m}": vj.aplicavel[m] for m in valor_justo.NUCLEO})
    conjuntos.update({"I avaliavel (k >= 2)": vc.avaliavel, "I grupo com confianca": vc.grupo(True)})
    import numpy as np
    per = np.array(ctx.periodos)
    subs = {"2001-25": (per >= "2001-01"), "2001-07": (per <= "2007-12"), "2008-15": (per >= "2008-01") & (per <= "2015-12"),
            "2016-25": (per >= "2016-01")}
    saida = {"base": __import__("engine").data_io.versao_base_final()["sha256_12_base_final"],
             "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "universo": int(esc.sum()),
             "empresa_mes": {k: {s: int((esc & a)[m].sum()) for s, m in subs.items()} for k, a in conjuntos.items()}}
    Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.saida).write_text(json.dumps(saida, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Medicao (base {saida['base']}, sem retorno) gravada em {args.saida}")
    return 0


def cmd_comparar_medicao(args):
    a = json.loads(Path(args.antes).read_text(encoding="utf-8"))
    d = json.loads(Path(args.depois).read_text(encoding="utf-8"))
    print(f"Empresa-mes avaliaveis no universo, sem retorno: base {a['base']} -> {d['base']}")
    print(f"{'conjunto':<28}" + "".join(f"{s:>22}" for s in a["empresa_mes"][next(iter(a['empresa_mes']))]))
    for k in a["empresa_mes"]:
        linha = f"{k:<28}"
        for s, v in a["empresa_mes"][k].items():
            nv = d["empresa_mes"][k][s]
            linha += f"{v:>8} -> {nv:>6} ({nv - v:+5})"
        print(linha)
    return 0


def cmd_sonda_gerar(_):
    ns = carregar_notebook(NB_DEM)
    if ns["OPCIONAL_INDIVIDUAL"] is None:
        print("OPCIONAL_INDIVIDUAL = None: nada a sondar.")
        return SAIDA_PARAR
    d = _dir_sonda(ns)
    if d.parent.exists():
        shutil.rmtree(d.parent)
    planos = _planos_sonda(ns)
    for p in planos:
        ns["gerar_workbook"](p)
    print(f"Sonda: {len(planos)} arquivo(s) em {d} -- tickers {list(BURACO) + CONTROLES}, series {SERIES_SONDA}, "
          f"variantes consolidado/individual (opcional {ns['OPCIONAL_INDIVIDUAL']!r}).")
    return 0


def cmd_sonda_conferir(_):
    ns = carregar_notebook(NB_DEM)
    calc = _script_calculo()
    planos = _planos_sonda(ns)
    calculados = {p["caminho"].name: calc.ja_calculado(p["caminho"]) for p in planos}
    print("Sonda calculada:", calculados)
    cons = [p for p in planos if p["variante"] == "consolidado"]
    ind = [p for p in planos if p["variante"] == "individual"]
    if not all(calculados[p["caminho"].name] for p in cons):
        print("PARAR: os arquivos de CONTROLE (consolidado) da sonda nao foram calculados -- falha do Excel/login, "
              "nao do dado. Veja data/.../automacao_excel.jsonl.")
        return SAIDA_PARAR
    if not all(calculados[p["caminho"].name] for p in ind):
        print("PARAR: o consolidado calculou e o INDIVIDUAL nao (mais da metade das ancoras vazias ou com erro): o "
              f"opcional {ns['OPCIONAL_INDIVIDUAL']!r} pode ter sido recusado. Sem conclusao sobre o dado -- nao e P3.")
        return SAIDA_PARAR
    longo, blocos = _ler(ns, planos)
    b_ind = blocos[blocos["VARIANTE"] == "individual"]
    descricoes = sorted(set(b_ind["DESCRICAO_ECONOMATICA"].dropna().astype(str)))
    print("Cabecalho do individual:", descricoes[:4])
    erros = sorted(set(b_ind["ERRO_FORMULA"].dropna().astype(str)))
    if erros:
        print("Erros de formula no individual:", erros[:6])
    if any("consolid:sim" in s for s in descricoes):
        print("PARAR: o cabecalho do individual continua 'consolid:sim' -- o opcional foi ignorado.")
        return SAIDA_PARAR
    if (b_ind["ESTADO"] == "erro_formula").all():
        print("PARAR: todo bloco individual com erro de formula -- o opcional foi recusado.")
        return SAIDA_PARAR
    no_buraco = _valores_no_buraco(longo, "individual")
    print(f"Valores do individual nos anos do buraco (antes de {BURACO}): {no_buraco}")
    print(f"Valores do consolidado nos mesmos anos (o buraco): {_valores_no_buraco(longo, 'consolidado')}")
    if not any(no_buraco.values()):
        print("P3: o individual veio VAZIO para SBSP3, CLSC4 e UNIP6 nos anos do buraco. A correcao PARA aqui e cai para "
              "a P3 (aceitar a lacuna e registrar, no249). Nada foi gerado, consolidado nem trocado na base.")
        return SAIDA_P3
    print("Sonda OK: o opcional pede o individual e ele traz dado nos anos do buraco.")
    return 0


# candidatos do texto do 12o argumento que pede o individual: o "consolidate=N" da ajuda de outra funcao do Add-in foi
# ignorado pela ECONOMATICA (cabecalho continuou "consolid:sim*", no250); cada candidato vai num bloco da mesma planilha
CANDIDATOS_OPCIONAL = ["consolidate=N", "Consolidate=N", "CONSOLIDATE=N", "consolidate=No", "consolidated=N",
                       "consolidation=N", "consolid=N", "consolid=nao", "consolid=não", "consolid:nao", "consolid:não",
                       "Consolidado=N", "Consolidado=Nao", "Consolidado=Não", "consolidado=nao", "consolidated=false",
                       "consolidate=0", "consolid=0", "individual=Y", "Individual=S"]
TICKER_OPCOES = "SBSP3"


def _arquivos_opcoes(ns: dict) -> list[tuple[str, Path]]:
    raiz = ns["DIR_SAIDA"] / "sonda_opcoes" / "atributos"
    return [(op, raiz / f"c{k:02d}" / f"Net_Income__12m__c{k:02d}.xlsx") for k, op in enumerate(CANDIDATOS_OPCIONAL)]


def cmd_sonda_opcoes(_):
    """1 planilha por candidato do opcional: o bloco padrao (sem opcional, valido) e o do candidato, SBSP3 x Net Income
    12m -- o candidato com sintaxe invalida vira erro em metade das ancoras e a planilha ainda e salva."""
    from openpyxl import Workbook
    ns = carregar_notebook(NB_DEM)
    arquivos = _arquivos_opcoes(ns)
    raiz = arquivos[0][1].parent.parent
    if raiz.parent.exists():
        shutil.rmtree(raiz.parent)
    for opcional, f in arquivos:
        f.parent.mkdir(parents=True)
        wb = Workbook()
        pg = wb.active
        pg.title = ns["titulo_pagina"](12, "Net Income", "12m")
        pg[ns["CELULA_TERMO"]], pg[ns["CELULA_PERIODO"]], pg[ns["CELULA_NUMERO"]] = "Net Income", "12m", 12
        pg[ns["CELULA_VARIANTE"]], pg[ns["CELULA_OPCIONAL"]] = "opcoes", opcional
        for i, op in enumerate(["", opcional]):
            col_data, _ = ns["_bloco_colunas"](i)
            pg[f"{col_data}{ns['LINHA_TICKER']}"] = TICKER_OPCOES
            pg[f"{col_data}{ns['LINHA_INICIO_DADOS']}"] = ns["formula"](f"{col_data}{ns['LINHA_TICKER']}", "Net Income", "12m", op)
        wb.save(f)
    print(f"Sonda de opcoes: {len(arquivos)} planilhas em {raiz} ({TICKER_OPCOES}, Net Income 12m; padrao + candidato).")
    return 0


def cmd_sonda_opcoes_conferir(_):
    """Para cada candidato: o cabecalho que a Economatica devolveu e quantos valores vieram antes de 2023 (o buraco)."""
    import datetime as dt
    from openpyxl import load_workbook
    ns = carregar_notebook(NB_DEM)
    calc = _script_calculo()
    linha = ns["LINHA_INICIO_DADOS"]
    achados = []
    for opcional, f in _arquivos_opcoes(ns):
        if not calc.ja_calculado(f):
            print(f"  {opcional:<22} NAO CALCULADO")
            continue
        wb = load_workbook(f, data_only=True)
        pg = wb.active
        saida = []
        for i in (0, 1):
            col_data, col_valor = ns["_bloco_colunas"](i)
            cab = pg[f"{col_valor}{linha}"].value
            antes = sum(1 for r in range(linha + 2, linha + 200)
                        if isinstance(pg[f"{col_data}{r}"].value, (dt.datetime, dt.date))
                        and pg[f"{col_data}{r}"].value.year < 2023 and isinstance(pg[f"{col_valor}{r}"].value, (int, float)))
            saida.append((str(cab if cab is not None else pg[f"{col_data}{linha}"].value)[:70], antes))
        wb.close()
        print(f"  {opcional:<22} candidato: {saida[1][0]!r:<74} antes de 2023: {saida[1][1]:>3}   (padrao: {saida[0][1]})")
        if saida[1][1] and "consolid:sim" not in saida[1][0]:
            achados.append(opcional)
    if achados:
        print(f"PEDEM O INDIVIDUAL (cabecalho sem 'consolid:sim' e com dado no buraco): {achados}")
        return 0
    print("Nenhum candidato pediu o individual: capture o texto no assistente do Add-in (Consolidado = Nao).")
    return SAIDA_PARAR


def _simular_geracao(ns: dict, planos: list[dict]) -> tuple[list, list, list]:
    gerar = [p for p in planos if ns["precisa_gerar"](p["caminho"], p["tickers"], ns["identidade"](p))]
    esperados = {p["caminho"].resolve() for p in planos}
    sobras = [c for sub in ns["SUBPASTAS"] if (ns["DIR_ATRIBUTOS"] / sub).exists()
              for c in (ns["DIR_ATRIBUTOS"] / sub).rglob("*.xlsx") if not c.name.startswith("~$") and c.resolve() not in esperados]
    regerar_consolidado = [p for p in gerar if p["variante"] != "individual" and p["caminho"].exists()]
    return gerar, sobras, regerar_consolidado


def cmd_gerar(args):
    total = 0
    for nome in (NB_DEM, NB_IFIN):
        ns = carregar_notebook(nome)
        planos = ns["planejar_arquivos"](ns["TICKERS"]) if nome == NB_DEM else ns["plano_atual"]()
        if not planos:
            print(f"{nome}: plano vazio (teste de validacao nao calculado?)")
            return 1
        gerar, sobras, regerar = _simular_geracao(ns, planos)
        n_ind = sum(p["variante"] == "individual" for p in gerar)
        print(f"{nome}: {len(planos)} arquivos no plano; a gerar {len(gerar)} ({n_ind} individuais); "
              f"consolidados ja calculados que seriam regerados: {len(regerar)}; arquivos fora do plano (seriam "
              f"apagados): {len(sobras)}")
        if regerar or sobras:
            print("PARAR: a geracao regeraria ou apagaria arquivo consolidado ja calculado (universo mudou?): "
                  f"{[p['caminho'].name for p in regerar][:5]} {[c.name for c in sobras][:5]}")
            return 1
        if not args.simular:
            planos = ns["gerar_arquivos_se_necessario"]()
            ns["instrucoes_passo_manual"](planos)
        total += n_ind
    print(f"{'Simulado' if args.simular else 'Gerados'}: {total} arquivo(s) da variante individual.")
    return 0


def cmd_conferir_calculo(_):
    calc = _script_calculo()
    faltam = []
    for pasta in ("demonstrativos_financeiros_economatica", "indicadores_financeiros_economatica"):
        raiz = DIR_DATA / pasta / "atributos"
        arquivos = calc.listar_arquivos(raiz)
        nao = [c for c in arquivos if not calc.ja_calculado(c)]
        print(f"{pasta}: {len(arquivos) - len(nao)} de {len(arquivos)} calculados")
        faltam += [c.relative_to(DIR_DATA).as_posix() for c in nao]
    if faltam:
        print(f"Faltam {len(faltam)}: {faltam[:20]}")
        return 1
    return 0


def cmd_checar_buraco(_):
    ns = carregar_notebook(NB_DEM)
    planos = [p for p in ns["planejar_arquivos"](ns["TICKERS"])
              if (p["serie"][1], p["serie"][3]) == ("Net Income", "12m") and set(BURACO) & set(p["tickers"])]
    longo, _ = _ler(ns, planos)
    longo = longo[longo["TICKER"].isin(BURACO)]
    no_buraco = _valores_no_buraco(longo, "individual")
    print(f"Extracao inteira -- Net Income 12m individual nos anos do buraco: {no_buraco}; "
          f"consolidado: {_valores_no_buraco(longo, 'consolidado')}")
    if not any(no_buraco.values()):
        print("P3: o individual veio VAZIO para SBSP3, CLSC4 e UNIP6 nos anos do buraco. A correcao PARA (no249): "
              "nada e consolidado; a base fica como esta.")
        return SAIDA_P3
    print("Buraco preenchido pelo individual.")
    return 0


def cmd_backup(args):
    carimbo = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    destino = DIR_DATA / f"_backup_d2_{carimbo}"
    for pasta in ("demonstrativos_financeiros_economatica", "indicadores_financeiros_economatica", "base_final"):
        orig = DIR_DATA / pasta
        (destino / pasta).mkdir(parents=True, exist_ok=True)
        for f in orig.iterdir():
            if f.is_file():
                shutil.copy2(f, destino / pasta / f.name)
    (DIR_DATA / "_backup_d2_ultimo.txt").write_text(str(destino), encoding="utf-8")
    tamanho = sum(f.stat().st_size for f in destino.rglob("*") if f.is_file())
    print(f"Backup das bases atuais em {destino} ({tamanho / 1e6:.0f} MB); ponteiro em data/_backup_d2_ultimo.txt")
    return 0


def cmd_consolidar(_):
    for nome in (NB_DEM, NB_IFIN):
        ns = carregar_notebook(nome)
        res = ns["consolidar"]()
        if res is None:
            print(f"{nome}: consolidacao NAO feita (ver mensagens acima).")
            return 1
        ns["validar_consolidado"](res)
        ns["exportar"](res)
        longo = res["longo"]
        n_ind = int((longo["USADO_NA_LARGA"] & (longo["VARIANTE"] == "individual")).sum())
        linhas = int((res["largo"]["N_VALORES_INDIVIDUAL"] > 0).sum())
        print(f"{nome}: exportado; {n_ind:,} valores e {linhas:,} trimestres da base larga vieram do individual.")
    return 0


def cmd_base_final(args):
    if args.simular:   # ate o autoteste sintetico, sem montar nem gravar a base
        carregar_notebook(NB_BASE, definicoes=False, ate_marca="UNIVERSO, VERSAO_UNIVERSO = carregar_universo")
        print("_consolidar_dados.ipynb: definicoes e autoteste OK (simulado, nada gravado).")
        return 0
    carregar_notebook(NB_BASE, definicoes=False)
    print("Base final regravada (_consolidar_dados.ipynb).")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("autotestes")
    m = sub.add_parser("medir"); m.add_argument("saida")
    c = sub.add_parser("comparar-medicao"); c.add_argument("antes"); c.add_argument("depois")
    sub.add_parser("sonda-gerar")
    sub.add_parser("sonda-opcoes")
    sub.add_parser("sonda-opcoes-conferir")
    sub.add_parser("sonda-conferir")
    g = sub.add_parser("gerar"); g.add_argument("--simular", action="store_true")
    sub.add_parser("conferir-calculo")
    sub.add_parser("checar-buraco")
    sub.add_parser("backup")
    sub.add_parser("consolidar")
    b = sub.add_parser("base-final"); b.add_argument("--simular", action="store_true")
    args = p.parse_args(argv)
    funcoes = {"autotestes": cmd_autotestes, "medir": cmd_medir, "comparar-medicao": cmd_comparar_medicao,
               "sonda-gerar": cmd_sonda_gerar, "sonda-opcoes": cmd_sonda_opcoes,
               "sonda-opcoes-conferir": cmd_sonda_opcoes_conferir, "sonda-conferir": cmd_sonda_conferir, "gerar": cmd_gerar,
               "conferir-calculo": cmd_conferir_calculo, "checar-buraco": cmd_checar_buraco, "backup": cmd_backup,
               "consolidar": cmd_consolidar, "base-final": cmd_base_final}
    import os
    os.chdir(REPO_ROOT)   # os notebooks acham a raiz pelo diretorio atual
    return funcoes[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

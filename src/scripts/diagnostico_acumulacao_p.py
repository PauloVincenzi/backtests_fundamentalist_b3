"""
Diagnóstico de acumulação e concentração do estudo P proposto (nº269; medição de dado SEM retorno, anterior à
especificação congelada do P e posterior aos resultados de A–K). Nada aqui é regra do P nem muda o motor: serve para o
usuário decidir, antes de congelar, se aceita a concentração da fase de construção ou a variante do teto (4.8 da nº270).
O código fica fora de `src/engine/` (não muda o hash do motor nem o cache dos estudos).

O QUE FAZ: com o grupo e a entrada do K (`estudo.grupo_k`, a candidata do I com o QMJ aprovado, como em
`estudo.cobertura_k`) e a regra de alocação 1/n proposta, nunca vendendo, percorre os meses de 2001-01 a 2025-12 no
calendário trimestral do cenário principal (aporte de R$ 12.000/ano, R$ 3.000 por rodada) e mede, só com os fluxos de
aporte e de caixa:
  - por ano: empresas distintas acumuladas, candidatas novas, posições que voltam a ser candidatas;
  - por mês: número de empresas, peso da maior posição, fração em caixa e o N efetivo (1 ÷ Σ w²);
  - as aplicações de caixa acumulado numa só empresa (quanto e quando).

MÉTODO (sem preço futuro nem retorno): cada posição vale o que custou (a soma das compras) e o caixa não rende — é a
carteira avaliada com todos os preços constantes. Proventos, CDI, corretagem e imposto ficam fora (são retorno ou
dependem dele). O peso de uma posição é o custo dela ÷ (custos + caixa). Fim de série (nº180, `portfolio.separar_saidas`):
o papel renomeado leva o custo ao sucessor; a outra classe da mesma empresa devolve o custo ao caixa; a deslistagem de
verdade tira a posição e o custo (a perda total do motor), contada à parte. O peso a custo não é o peso a mercado: uma
posição que se valoriza pesa mais do que aqui; é o peso que só a regra de alocação produz.

ALOCAÇÃO 1/n (a proposta da nº270, 4.4): na rodada, o caixa (aporte + caixa parado) vai às candidatas; n = empresas na
carteira depois da compra (posições abertas ∪ candidatas); alvo = patrimônio ÷ n; (i) partes iguais às candidatas
abaixo do alvo, cada uma até o alvo (`portfolio.alocar_com_teto`, a mesma divisão do motor); (ii) a sobra em partes
iguais entre todas as candidatas. Sem candidata, o caixa espera. Com `teto` (a variante (b) da 4.8, ilustração), nenhuma
posição passa de `teto` × patrimônio pela compra, e o que não couber espera no caixa.

Uso:
    python src/scripts/diagnostico_acumulacao_p.py            # principal (P < V_cons,I), a variante (a) e o teto de 10%
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

SAIDA = REPO_ROOT / "results" / "diagnostico_p"
APORTE_ANUAL = 12000.0  # o do cenário principal; o peso a custo não depende do aporte (escala)
FREQUENCIA = "Q"
TETO_CVM = 0.10  # Resolução CVM 175, Anexo Normativo I, art. 44, II: até 10% do PL por companhia aberta (nº270)
SUBJANELAS = (("2001-07", "2001-01", "2007-12"), ("2008-15", "2008-01", "2015-12"), ("2016-25", "2016-01", "2025-12"))


def alocar_1n(caixa: float, custo: np.ndarray, candidatas: np.ndarray, teto: float | None = None) -> np.ndarray:
    """
    A compra da rodada pela regra 1/n (nº270, 4.4), com o custo como valor das posições. Devolve o valor comprado por
    ativo ([K]). n = posições abertas ∪ candidatas; alvo = (Σ custo + caixa) ÷ n; (i) partes iguais às candidatas até o
    alvo; (ii) a sobra em partes iguais entre todas as candidatas; com `teto`, ninguém passa de teto × patrimônio.
    """
    from engine.portfolio import alocar_com_teto

    compra = np.zeros(len(custo))
    cand = np.flatnonzero(candidatas)
    if caixa <= 0 or len(cand) == 0:
        return compra
    patrimonio = float(custo.sum()) + caixa
    n = int(np.count_nonzero((custo > 0) | candidatas))
    limite = np.full(len(cand), np.inf) if teto is None else teto * patrimonio - custo[cand]
    espaco1 = np.minimum(patrimonio / n - custo[cand], limite)
    d1 = alocar_com_teto(caixa, espaco1)
    sobra = caixa - float(d1.sum())
    d2 = alocar_com_teto(sobra, limite - d1) if sobra > 1e-9 else np.zeros(len(cand))
    compra[cand] = d1 + d2
    return compra


def candidatas_k(ctx) -> dict:
    """[T, K] bool: a entrada do K (P < V_cons,I) e a variante (a) (P ≤ V_base,I), no grupo do K, com preço no mês."""
    from engine import estudo as estudo_mod
    from engine.valor_justo import TETO_MARGEM

    vc = ctx.valor_combinado()
    grupo = estudo_mod.grupo_k(ctx)
    preco = ctx.dados("carteira").preco
    principal = grupo & vc.candidata(True) & (preco > 0)
    m = vc.margem()
    with np.errstate(invalid="ignore", divide="ignore"):
        ate_base = vc.preco <= vc.valores["base"]
        variante = grupo & vc.avaliavel & (vc.preco > 0) & ate_base & np.isfinite(m) & (m <= TETO_MARGEM) & (preco > 0)
    return {"principal (P < V_cons,I)": principal, "variante (a) (P ≤ V_base,I)": variante}


def percorrer(ctx, cand: np.ndarray, teto: float | None = None) -> dict:
    """A carteira a custo, mês a mês (ver o cabeçalho). Devolve as tabelas mensal, anual e de aplicações."""
    from engine import portfolio

    dados = ctx.dados("carteira")
    empresa = ctx.empresa_por_indice()
    periodos = ctx.periodos
    rodada = portfolio.calendario_rodadas(periodos, FREQUENCIA)
    aporte = APORTE_ANUAL / 4
    T, K = cand.shape
    custo = np.zeros(K)
    caixa = 0.0
    ja_teve: set = set()
    cand_anterior = np.zeros(K, dtype=bool)
    mensal, aplicacoes, eventos_ano = [], [], {}
    perdas = vendas_classe = migracoes = 0
    for t, p in enumerate(periodos):
        ano = p[:4]
        ev = eventos_ano.setdefault(ano, {"candidatas": set(), "novas": set(), "inéditas": set(), "voltam": set(),
                                          "rodadas": 0, "rodadas sem candidata": 0})
        s = portfolio.separar_saidas(dados, custo, t)
        if len(s.indices):
            for o, suc in zip(s.indices[s.migrar], dados.sucessor[s.indices[s.migrar]]):
                custo[suc] += custo[o]
                migracoes += 1
            caixa += float(custo[s.indices[s.vender]].sum())
            vendas_classe += int(s.vender.sum())
            perdas += int(s.perder.sum())
            custo[s.indices] = 0.0
        if rodada[t]:
            ev["rodadas"] += 1
            c = cand[t] & dados.presente[t]
            aberta = custo > 0
            ev["candidatas"] |= {empresa[i] for i in np.flatnonzero(c)}
            ev["novas"] |= {empresa[i] for i in np.flatnonzero(c & ~aberta)}
            ev["inéditas"] |= {empresa[i] for i in np.flatnonzero(c & ~aberta) if empresa[i] not in ja_teve}
            ev["voltam"] |= {empresa[i] for i in np.flatnonzero(c & aberta & ~cand_anterior)}
            ev["rodadas sem candidata"] += int(not c.any())
            parado = caixa
            caixa += aporte
            compra = alocar_1n(caixa, custo, c, teto)
            if compra.sum() > 0:
                recebem = np.flatnonzero(compra > 0)
                maior = int(recebem[np.argmax(compra[recebem])])
                patrimonio = float(custo.sum()) + caixa
                aplicacoes.append({"mes": p, "candidatas": int(c.sum()), "empresas que recebem": len(recebem),
                                   "caixa parado antes do aporte": parado, "aplicado": float(compra.sum()),
                                   "maior aplicação": float(compra[maior]), "empresa da maior": ctx.tickers[maior],
                                   "maior ÷ aporte da rodada": float(compra[maior]) / aporte,
                                   "maior ÷ patrimônio": float(compra[maior]) / patrimonio})
            custo += compra
            caixa -= float(compra.sum())
            ja_teve |= {empresa[i] for i in np.flatnonzero(custo > 0)}
            # a posição aberta que não é candidata nesta rodada pode "voltar" numa rodada seguinte
            cand_anterior = c.copy()
        patrimonio = float(custo.sum()) + caixa
        emp = {empresa[i] for i in np.flatnonzero(custo > 0)}
        w = custo[custo > 0] / custo.sum() if custo.sum() > 0 else np.array([])
        mensal.append({"mes": p, "empresas": len(emp), "posições": int(np.count_nonzero(custo > 0)),
                       "fração em caixa": caixa / patrimonio if patrimonio > 0 else np.nan,
                       "maior peso (patrimônio)": float(custo.max()) / patrimonio if patrimonio > 0 else np.nan,
                       "maior peso (investido)": float(w.max()) if len(w) else np.nan,
                       "N efetivo (investido)": float(1.0 / np.sum(w ** 2)) if len(w) else 0.0,
                       "empresas acumuladas": len(ja_teve), "patrimônio a custo": patrimonio, "caixa": caixa})
    m = pd.DataFrame(mensal).set_index("mes")
    anual = []
    for ano, ev in eventos_ano.items():
        fim = m.loc[m.index.str.startswith(ano)].iloc[-1]
        anual.append({"ano": ano, "empresas acumuladas (fim)": int(fim["empresas acumuladas"]),
                      "empresas em carteira (fim)": int(fim["empresas"]), "candidatas distintas": len(ev["candidatas"]),
                      "candidatas novas (fora da carteira)": len(ev["novas"]),
                      "candidatas inéditas (nunca em carteira)": len(ev["inéditas"]),
                      "em carteira que voltam a ser candidatas": len(ev["voltam"]),
                      "rodadas sem candidata": ev["rodadas sem candidata"], "rodadas": ev["rodadas"],
                      "fração em caixa (fim)": float(fim["fração em caixa"]),
                      "maior peso (fim, patrimônio)": float(fim["maior peso (patrimônio)"]),
                      "N efetivo (fim)": float(fim["N efetivo (investido)"])})
    return {"mensal": m, "anual": pd.DataFrame(anual).set_index("ano"), "aplicacoes": pd.DataFrame(aplicacoes),
            "saidas": {"migrações": migracoes, "outra classe (custo ao caixa)": vendas_classe,
                       "deslistagem (perda do custo)": perdas}}


def resumo(r: dict) -> dict:
    m, a = r["mensal"], r["aplicacoes"]
    investida = m[m["empresas"] > 0]
    linha = {"meses": len(m), "meses sem empresa": int((m["empresas"] == 0).sum())}
    for k in (1, 2, 3):
        linha[f"meses com {k}"] = int((m["empresas"] == k).sum())
    for k in (10, 15, 20):
        linha[f"meses com ≥ {k}"] = int((m["empresas"] >= k).sum())
    linha["1º mês com posição"] = investida.index[0] if len(investida) else None
    linha["1º mês com ≥ 10"] = m.index[m["empresas"] >= 10][0] if (m["empresas"] >= 10).any() else None
    linha["1º mês com ≥ 15"] = m.index[m["empresas"] >= 15][0] if (m["empresas"] >= 15).any() else None
    for rot, ini, fim in SUBJANELAS:
        sub = m.loc[ini:fim]
        linha[f"empresas médias {rot}"] = float(sub["empresas"].mean())
        linha[f"caixa médio {rot}"] = float(sub["fração em caixa"].mean())
        linha[f"maior peso mediano {rot}"] = float(sub["maior peso (patrimônio)"].median())
    linha["empresas em 2025-12"] = int(m["empresas"].iloc[-1])
    linha["N efetivo em 2025-12"] = float(m["N efetivo (investido)"].iloc[-1])
    linha["empresas acumuladas em 2025-12"] = int(m["empresas acumuladas"].iloc[-1])
    linha["meses com maior peso > 50%"] = int((m["maior peso (patrimônio)"] > 0.5).sum())
    linha["meses com maior peso > 25%"] = int((m["maior peso (patrimônio)"] > 0.25).sum())
    linha["meses com maior peso > 10%"] = int((m["maior peso (patrimônio)"] > 0.10).sum())
    if len(a):
        unica = a[a["empresas que recebem"] == 1]
        linha["rodadas com compra"] = len(a)
        linha["rodadas com compra numa só empresa"] = len(unica)
        top = a.loc[a["maior ÷ aporte da rodada"].idxmax()]
        linha["maior aplicação numa empresa (× aporte da rodada)"] = float(top["maior ÷ aporte da rodada"])
        linha["maior aplicação: mês e empresa"] = f"{top['mes']} {top['empresa da maior']}"
        linha["maior aplicação ÷ patrimônio"] = float(top["maior ÷ patrimônio"])
    linha.update(r["saidas"])
    return linha


def main():
    from engine import config as config_mod, estudo as estudo_mod

    cfg = config_mod.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "K_qualidade_valor" / "config.yaml")
    ctx = estudo_mod.preparar_contexto(cfg)
    SAIDA.mkdir(parents=True, exist_ok=True)
    resumos = {}
    for nome, cand in candidatas_k(ctx).items():
        for teto in (None, TETO_CVM):
            rotulo = nome + ("" if teto is None else f" · teto de {teto:.0%}")
            arq = ("principal" if nome.startswith("principal") else "variante_a") + ("" if teto is None else "_teto10")
            r = percorrer(ctx, cand, teto)
            r["mensal"].to_csv(SAIDA / f"mensal_{arq}.csv", encoding="utf-8")
            r["anual"].to_csv(SAIDA / f"anual_{arq}.csv", encoding="utf-8")
            r["aplicacoes"].to_csv(SAIDA / f"aplicacoes_{arq}.csv", index=False, encoding="utf-8")
            resumos[rotulo] = resumo(r)
            print(f"{rotulo}: ok")
    pd.DataFrame(resumos).to_csv(SAIDA / "resumo.csv", encoding="utf-8")
    print(f"gravado em {SAIDA}")


if __name__ == "__main__":
    main()

"""
O viés da perda total em A, E e J "nunca vende", sem retorno (nº282, a proposta da nº272 D2; POSTERIOR aos resultados).

O motor do A (`portfolio.simular_carteira`, o mesmo de A, E e J "nunca vende") roda com o **preço constante** — 1 em
toda a vida de preço do papel, sem provento, sem fator de continuidade, sem CDI e sem custo: as unidades viram custo, e
a seleção é a da simulação real (o sorteio usa as mesmas sementes, `seed_base + i`; a máscara e o ranking vêm do
contexto, que não depende do preço da simulação). Calendário trimestral, N do config, janela de cada estudo, regra de
fim de série do config (`sucessao`: a (c) é perda total). Por evento (c) que atinge uma posição: o ticker, o mês e o
peso a custo (unidades ÷ (unidades + caixa) no mês anterior).

Grava em `results/vies_perda_total/`: `eventos.csv` (um por evento e simulação), `resumo_por_variante.csv` e
`por_ticker.csv` (ordenado pelo peso a custo somado, com a classificação (i)–(iv) dos que concentram o peso, escrita à
mão em `CLASSIFICACAO`). Não lê nenhum retorno.

Uso: python src/scripts/vies_perda_total.py [--estudos A E J] [--n-sims 500] [--saida results/vies_perda_total]
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import config, deslistagem, estudo, portfolio  # noqa: E402

PASTAS = {"A": "A_aleatorio_universo", "E": "E_ranking_valuation", "J": "J_qualidade"}

# ticker: (classe, evento, fonte) — escrita à mão, como na nº276, para os tickers que concentram o peso a custo
# (preenchida depois da medição; o que não está aqui sai como "não classificado")
_OI = "https://cdn-sites-assets.mziq.com/wp-content/uploads/sites/39/2018/01/2012_06_11_2.i_PROTOCOLO_INCORPORACAO_COARI_BRT_-_Final_Protocolo.pdf"
_VIVO_2006 = "https://teletime.com.br/05/12/2005/tcp-incorpora-subsidiarias-e-vira-vivo-participacoes/"
_CESP = "https://www.suno.com.br/noticias/?p=220519"
CLASSIFICACAO: dict[str, tuple[str, str, str]] = {
    "TCOC4": ("ii", "Tele Centro Oeste incorporada pela Telesp Celular Part. (Vivo), 2006",
              "https://www.sec.gov/Archives/edgar/data/0001066114/000119312506062094/d6k.htm"),
    "ACES4": ("iii", "Acesita (ArcelorMittal Inox Brasil): OPA de cancelamento de registro da ArcelorMittal, leilão de 04/2008",
              "https://www.aist.org/arcelormittal-adjusts-offer-price-for-arcelormittal-inox-brasil-sa"),
    "CMET4": ("ii", "Caemi: incorporação de ações pela CVRD (Vale), 2006",
              "https://latinlawyer.com/article/cvrd-absorbs-iron-ore-subsidiary"),
    "CNFB4": ("iii", "Confab: OPA de cancelamento de registro da Tenaris, 2012",
              "https://ir.tenaris.com/news-releases/news-release-details/tenaris-launches-delisting-tender-offer-confab-shares"),
    "CRUZ3": ("iii", "Souza Cruz: OPA de cancelamento de registro da BAT, 2015",
              "https://country.db.com/brazil/produtos-e-servicos/ofertas/oferta-publica-aquisicao-acoes-ordinarias-emissao-souza-cruz-edital.pdf"),
    "ARCZ6": ("ii", "Aracruz: incorporação de ações pela VCP (Fibria), 2009",
              "https://www.sec.gov/Archives/edgar/data/0001110649/000110465910023771/a10-8346_120f.htm"),
    "BRTP4": ("ii", "Brasil Telecom Participações incorporada pela Brasil Telecom, 2009",
              "https://cdn-sites-assets.mziq.com/wp-content/uploads/sites/39/2018/02/2016_09_16_2009.08.12_FATO_RELEVANTE__INCORPORACAO_BRTP_BRTO.pdf"),
    "CSTB4": ("ii", "CST: incorporação de ações pela Belgo-Mineira (Arcelor Brasil), 9,32 CST por 1 ação, 2005",
              "https://www.sec.gov/Archives/edgar/data/0001334311/000129281405001500/exhibit2_1.htm"),
    "TNEP4": ("ii", "Tele Nordeste Celular incorporada pela Tele Celular Sul (TIM Participações), 2004",
              "https://teletime.com.br/27/08/2004/assembleia-discutira-a-incorporacao-da-tele-nordeste/"),
    "TNLP4": ("ii", "Tele Norte Leste incorporada pela BRT (Oi), 2012", _OI),
    "TMAR5": ("ii", "Telemar PNA: reorganização da Oi, 2012", _OI),
    "TMAR6": ("ii", "Telemar PNB: reorganização da Oi, 2012", _OI),
    "TMCP4": ("ii", "Telemig Celular Participações: incorporação de ações pela Vivo Participações, 2009",
              "https://www.sec.gov/Archives/edgar/data/0001463831/000095010309002327/dp14863_425-tcs.htm"),
    "CESP6": ("ii", "CESP: incorporação de ações pela VTRM (Auren), 2022, com ações preferenciais resgatáveis da VTRM", _CESP),
    "CESP5": ("ii", "CESP: incorporação de ações pela VTRM (Auren), 2022, com ações preferenciais resgatáveis da VTRM", _CESP),
    "CRTP5": ("ii", "Celular CRT Participações incorporada pela Telesp Celular Part. (Vivo), 2006", _VIVO_2006),
    "TLCP4": ("ii", "Tele Leste Celular Participações incorporada pela Telesp Celular Part. (Vivo), 2006", _VIVO_2006),
    "SDIA4": ("ii", "Sadia: incorporação de ações pela BRF, 2009",
              "https://www.migalhas.com.br/quentes/84990/perdigao-e-sadia-confirmam-acordo-de-associacao"),
    "JBSS3": ("ii", "JBS: reorganização para a dupla listagem (2 ações por 1 BDR JBSS32 da JBS N.V., fora da base), 06/2025",
              "https://capitalaberto.com.br/empresas/2025/06/jbs-inicia-negociacao-de-bdrs-na-b3-e-movimenta-r-9629-milhoes-em-um-dia"),
    "ENBR3": ("iii", "EDP Brasil: OPA de conversão de registro da EDP, 2023",
              "https://www.edp.com/sites/default/files/2023-05/Presentation%20on%20EDP%20BR%20Tender%20Offer_PT.pdf"),
    "ENAT3": ("ii", "Enauta: incorporação de ações pela 3R Petroleum (Brava), 2024", "https://www.suno.com.br/noticias/?p=563977"),
    "CIEL3": ("iii", "Cielo: OPA de conversão de registro (BB e Bradesco), 2024",
              "https://b3.com.br/data/files/94/70/E5/B9/57731910812F0F09AC094EA8/Resumo%20do%20Edital%20-%20OPA%20Cielo%20_CIEL_.pdf"),
    "ARTR3": ("iii", "Arteris: OPA de cancelamento de registro (Abertis e Brookfield), 2016",
              "https://www.infrapppworld.com/update/brazils-stock-market-regulator-cvm-approves-abertis-and-brookfields-tender-offer-for-arteris"),
    "VIVO4": ("ii", "Vivo Participações incorporada pela Telesp (Telefônica Brasil), 2011",
              "https://www.telefonica.com/en/wp-content/uploads/sites/5/2021/08/hr_20110325.pdf"),
    "FIBR3": ("ii", "Fibria: incorporação de ações pela Suzano, com parte em dinheiro, 2019",
              "https://www.moneytimes.com.br/suzano-recua-apos-emissao-de-acoes-para-acionistas-da-fibria"),
    "BRFS3": ("ii", "BRF: incorporação de ações pela Marfrig (MBRF), 2025",
              "https://www.moneytimes.com.br/marfrig-e-brf-marcam-data-de-fechamento-da-incorporacao-de-acoes-nova-acao-sera-negociada-como-mbrf3-kda/"),
    "SLED4": ("iv", "Saraiva: falência, 2023",
              "https://www.infomoney.com.br/mercados/saraiva-sled4-declara-falencia-o-que-acontece-com-as-acoes-e-como-ficam-os-acionistas/"),
}


def variantes_medidas(cfg: config.ConfigBacktest) -> list[estudo.Variante]:
    """A: o aleatório; E: as métricas (determinísticas); J: as estratégias "nunca vende"."""
    vs = estudo.variantes_do_estudo(cfg)
    if cfg.estudo == "J":
        return [v for v in vs if v.chave.endswith(estudo.SUFIXO_NUNCA)]
    return [v for v in vs if v.mecanismo == "nunca_vende"]


def dados_a_custo(d: portfolio.DadosPainelVetorizado) -> portfolio.DadosPainelVetorizado:
    """Preço 1 em toda a vida de preço (onde o real é > 0), sem provento e sem fator: unidade = custo."""
    T, K = d.preco.shape
    return dataclasses.replace(d, preco=np.where(d.presente & (d.preco > 0), 1.0, 0.0), dividendo_por_acao=np.zeros((T, K)),
                               fator_continuidade=np.ones((T, K)), preco_inclui_proventos=False)


def eventos_c(d: portfolio.DadosPainelVetorizado, r: portfolio.ResultadoSimulacao) -> list[dict]:
    """Os eventos (c) da trajetória a custo: a posição no mês anterior ao 1º mês fora da vida de preço."""
    pos = {t: k for k, t in enumerate(d.tickers)}
    caixa = r.historico["caixa_ocioso_fim_periodo"]
    saida = []
    for t in range(1, len(d.periodos)):
        antes = r.holdings_por_periodo.get(d.periodos[t - 1], {})
        if not antes:
            continue
        total = sum(antes.values()) + float(caixa.iloc[t - 1])
        for tk, u in antes.items():
            k = pos[tk]
            if not d.presente[t, k] and d.tipo_saida is not None and d.tipo_saida[k] == deslistagem.DESLISTADO:
                saida.append({"ticker": tk, "mes": d.periodos[t], "custo": u, "peso a custo": u / total,
                              "posições": len(antes)})
    return saida


def medir(letra: str, n_sims: int | None) -> pd.DataFrame:
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / PASTAS[letra] / "config.yaml")
    ctx = estudo.preparar_contexto(cfg)
    d = dados_a_custo(ctx.dados("carteira"))
    rod = portfolio.calendario_rodadas(ctx.periodos, "Q")
    linhas = []
    for v in variantes_medidas(cfg):
        t0 = time.time()
        mascara, sel = v.mascara(ctx), v.selecionar(ctx)
        sims = 1 if v.deterministico else (n_sims or cfg.n_sims)
        for i in range(sims):
            r = portfolio.simular_carteira(d, mascara, sel, n=cfg.n, m=1000.0, seed=cfg.seed_base + i,
                                           reinvestir_dividendos=False, guardar_holdings=True, rebalancear=rod)
            linhas += [{"estudo": letra, "variante": v.chave, "sim": i, **e} for e in eventos_c(d, r)]
        print(f"  {letra} · {v.chave}: {sims} simulação(ões), {time.time() - t0:.0f} s", flush=True)
        linhas.append({"estudo": letra, "variante": v.chave, "sim": -1, "ticker": None, "mes": None, "custo": np.nan,
                       "peso a custo": np.nan, "posições": sims})  # marca as simulações rodadas
    return pd.DataFrame(linhas)


def resumir(ev: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    marcas = ev[ev["sim"] < 0].set_index(["estudo", "variante"])["posições"]
    ev = ev[ev["sim"] >= 0]
    linhas = []
    for (e, v), n in marcas.items():
        x = ev[(ev["estudo"] == e) & (ev["variante"] == v)]
        por_sim = x.groupby("sim")["peso a custo"]
        soma = por_sim.sum().reindex(range(int(n)), fill_value=0.0)
        maior = por_sim.max().reindex(range(int(n)), fill_value=0.0)
        conta = por_sim.size().reindex(range(int(n)), fill_value=0)
        linhas.append({"estudo": e, "variante": v, "simulações": int(n), "eventos por simulação (média)": conta.mean(),
                       "fração das simulações com evento": (conta > 0).mean(),
                       "peso a custo somado por simulação (média)": soma.mean(),
                       "peso a custo somado (p50)": soma.median(), "peso a custo somado (p95)": soma.quantile(0.95),
                       "maior evento (p50)": maior.median(), "maior evento (máximo)": maior.max()})
    resumo = pd.DataFrame(linhas)
    sims_por_var = marcas.rename("simulações")
    t = ev.merge(sims_por_var.reset_index(), on=["estudo", "variante"])
    t["peso por simulação"] = t["peso a custo"] / t["simulações"]
    por_ticker = (t.groupby("ticker").agg(mes=("mes", "first"), estudos=("estudo", lambda s: "".join(sorted(set(s)))),
                                          ocorrencias=("sim", "size"), peso_somado=("peso por simulação", "sum"),
                                          maior_peso=("peso a custo", "max"))
                  .sort_values("peso_somado", ascending=False).reset_index())
    por_ticker["fração acumulada"] = por_ticker["peso_somado"].cumsum() / por_ticker["peso_somado"].sum()
    por_ticker["classe"] = por_ticker["ticker"].map(lambda tk: CLASSIFICACAO.get(tk, ("não classificado",))[0])
    por_ticker["evento"] = por_ticker["ticker"].map(lambda tk: CLASSIFICACAO.get(tk, ("", "", ""))[1])
    por_ticker["fonte"] = por_ticker["ticker"].map(lambda tk: CLASSIFICACAO.get(tk, ("", "", ""))[2])
    return resumo, por_ticker


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudos", nargs="+", default=list(PASTAS), choices=list(PASTAS))
    p.add_argument("--n-sims", type=int, help="simulações das aleatórias (padrão: o config, 500)")
    p.add_argument("--saida", type=Path, default=REPO_ROOT / "results" / "vies_perda_total")
    p.add_argument("--so-resumo", action="store_true", help="só refaz o resumo e a classificação de eventos.csv")
    args = p.parse_args(argv)
    args.saida.mkdir(parents=True, exist_ok=True)
    if args.so_resumo:
        ev = pd.read_csv(args.saida / "eventos.csv")
    else:
        ev = pd.concat([medir(e, args.n_sims) for e in args.estudos], ignore_index=True)
        ev.to_csv(args.saida / "eventos.csv", index=False)
    resumo, por_ticker = resumir(ev)
    resumo.to_csv(args.saida / "resumo_por_variante.csv", index=False)
    por_ticker.to_csv(args.saida / "por_ticker.csv", index=False)
    por_classe = por_ticker.groupby("classe").agg(tickers=("ticker", "size"), peso_somado=("peso_somado", "sum"))
    por_classe["fração do peso"] = por_classe["peso_somado"] / por_classe["peso_somado"].sum()
    por_classe.sort_values("peso_somado", ascending=False).to_csv(args.saida / "por_classe.csv")
    # por estudo e variante: o peso a custo somado por simulação, por classe (média entre as simulações)
    x = ev[ev["sim"] >= 0].copy()
    x["classe"] = x["ticker"].map(lambda tk: CLASSIFICACAO.get(tk, ("não classificado",))[0])
    sims = ev[ev["sim"] < 0].set_index(["estudo", "variante"])["posições"]
    t = x.groupby(["estudo", "variante", "classe"])["peso a custo"].sum().unstack("classe", fill_value=0.0)
    t = t.div(sims.reindex(t.index), axis=0)
    t["total"] = t.sum(axis=1)
    t.to_csv(args.saida / "por_variante_e_classe.csv")
    print(f"gravado em {args.saida}: {len(ev[ev['sim'] >= 0])} eventos, {len(por_ticker)} tickers")


if __name__ == "__main__":
    main()

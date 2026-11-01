"""
As saídas forçadas do P e da `P_BASE` (sessão 37; medição SEM retorno, POSTERIOR à exportação do P e anterior à leitura
das hipóteses). Nada aqui é regra do P nem muda o motor: serve para o usuário decidir a proposta de migrar a posição
nos eventos de troca de classe (i) e de incorporação por troca de ações (ii) em vez de vender ao último preço. O código
fica fora de `src/engine/` (não muda o hash do motor nem o cache dos estudos).

O QUE FAZ:
  1. a classificação de cada saída forçada (i)–(iv), com o papel de destino, a razão documentada e a fonte conferida
     (`EVENTOS`, escrita à mão a partir de fatos relevantes, editais e documentos à CVM/SEC — não vem da base);
  2. o que a base tem para representar a migração, point-in-time: o papel de destino com preço no último mês do antigo
     e no mês da saída, e a razão de preço bruto antigo ÷ destino no último mês (conferência da razão documentada:
     é dado de identidade do evento, não retorno), e se a tabela de proventos traz o evento;
  3. o peso a custo de cada saída: a carteira a custo do método da nº269 (`diagnostico_acumulacao_p.py`: cada posição
     vale o que custou, o caixa não rende, sem proventos, CDI, corretagem e imposto), com as regras congeladas do P
     (nº272: as candidatas de `estudo.candidatas_p`, a alocação 1/n, nunca vende, a (c) ao último preço devolve o custo
     ao caixa) no calendário trimestral do principal. Peso a custo = custo da posição ÷ (Σ custos + caixa) no mês
     anterior à saída. As saídas da carteira a custo são conferidas contra as da trajetória exportada
     (`results/P_proprietario/leituras/saidas_<P|P_BASE>.csv`: só ticker, mês e tipo).

Uso:
    python src/scripts/medir_saidas_forcadas_p.py      # grava results/diagnostico_p/saidas_forcadas_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "src" / "scripts"))

SAIDA = REPO_ROOT / "results" / "diagnostico_p"
LEITURAS = REPO_ROOT / "results" / "P_proprietario" / "leituras"
APORTE_ANUAL = 12000.0  # o do cenário principal; o peso a custo não depende do aporte (escala)

CLASSES = {"i": "troca ou unificação de classe da mesma empresa",
           "ii": "incorporação ou fusão por troca de ações, destino listado",
           "iii": "oferta de compra em dinheiro (OPA) ou resgate em dinheiro",
           "iv": "falência ou recuperação"}

# ticker: (classe, evento, destino na base, ações do destino por ação antiga, parte em dinheiro, fonte)
EVENTOS = {
    "VCPA4": ("i", "VCP: conversão das PN em ON (AGE de 30/05/2009); a ON passou a FIBR3 em 18/11/2009", "FIBR3", 0.91, "",
              "https://www.sec.gov/Archives/edgar/data/0001110649/000110465910023771/a10-8346_120f.htm"),
    "ELPL4": ("i", "Eletropaulo: migração ao Novo Mercado, conversão das PN em ON (AGE de 12/09/2017)", "ELPL3", 1.0, "",
              "https://www.moneytimes.com.br/acionistas-aprovam-ida-da-eletropaulo-ao-novo-mercado-da-b3/"),
    "VALE5": ("i", "Vale: conversão das PNA em ON (voluntária até 11/08/2017; as restantes na mesma relação)", "VALE3", 0.9342, "",
              "https://www.sec.gov/Archives/edgar/data/0000917851/000110465917032871/a17-13038_4ex99d2.htm"),
    "VVAR11": ("i", "Via Varejo: migração ao Novo Mercado (26/11/2018); a unit (1 ON + 2 PN) vira 3 ON", "BHIA3", 3.0, "",
               "https://www.b3.com.br/pt_br/noticias/novo-mercado-8AE490C9673D81960167507865404497.htm"),
    "SUZB5": ("i", "Suzano: conversão das PN em ON 1:1 (AGE de 29/09/2017; SUZB3 desde 10/11/2017)", "SUZB3", 1.0, "",
              "https://www.b3.com.br/data/files/68/04/77/0B/157AF510BD3EA5F5790D8AA8/CE%20009-2017-DN%20-%20FM%20Atua%C3%A7%C3%A3o%20SUZB5%2020171110.pdf"),
    "STBP11": ("i", "Santos Brasil: Novo Mercado (16/08/2016), PN em ON 1:1, a unit (5 ações) extinta", "STBP3", 5.0, "",
               "https://www.portosenavios.com.br/noticias/portos-e-logistica/santos-brasil-entra-no-novo-mercado-da-bm-f-bovespa-a-partir-de-22-de-agosto"),
    "VIVT4": ("i", "Telefônica Brasil: conversão das PN em ON 1:1 (concluída em 23/11/2020)", "VIVT3", 1.0, "",
              "https://www.b3.com.br/data/files/79/17/01/CC/528D5710700BFA57AC094EA8/OC%20149-2020%20PRE%20Telef%C3%B4nica%20Brasil%20VIVT4%20nas%20Carteiras%20dos%20Indices.pdf"),
    "CPLE6": ("i", "Copel: Novo Mercado, conversão das PNA/PNB em ON 1:1 (AGE de 22/08/2025, especial de 17/11/2025)", "CPLE3", 1.0,
              "resgate de ações PNC em dinheiro (R$ 0,7749 por PNC, pela proposta)",
              "https://cenarioenergia.com.br/2025/11/18/copel-conclui-etapa-decisiva-para-ingressar-no-novo-mercado-com-aprovacao-da-conversao-das-acoes-preferenciais/"),
    "TCOC4": ("ii", "Tele Centro Oeste: incorporação de ações pela Telesp Celular Participações (Vivo), 22/02/2006", "VIVO4", 3.0830, "",
              "https://www.sec.gov/Archives/edgar/data/0001066114/000119312506062094/d6k.htm"),
    "SDIA4": ("ii", "Sadia: incorporação de ações pela BRF (ex-Perdigão), fato relevante de 19/05/2009", "BRFS3", 0.132998, "",
              "https://www.migalhas.com.br/quentes/84990/perdigao-e-sadia-confirmam-acordo-de-associacao"),
    "ARCZ6": ("ii", "Aracruz: incorporação de ações pela VCP/Fibria, troca em 12/11/2009", "FIBR3", 0.1347, "",
              "https://www.sec.gov/Archives/edgar/data/0001110649/000110465910023771/a10-8346_120f.htm"),
    "TMAR5": ("ii", "Telemar: reorganização da Oi (AGE de 27/02/2012), ações da BRT/Oi PN e parte em ON", "OIBR4", 4.4537,
              "parte em ON (OIBR3) pelo limite de votantes; resgatáveis só para os acionistas da BRT",
              "https://cdn-sites-assets.mziq.com/wp-content/uploads/sites/39/2018/02/Oi_FatoRelevante_20110818_port.pdf"),
    "TNLP4": ("ii", "Tele Norte Leste: reorganização da Oi (AGE de 27/02/2012), ações da BRT/Oi PN e parte em ON", "OIBR4", 2.1428,
              "parte em ON (OIBR3) pelo limite de votantes",
              "https://cdn-sites-assets.mziq.com/wp-content/uploads/sites/39/2018/02/Oi_FatoRelevante_20110818_port.pdf"),
    "ENAT3": ("ii", "Enauta: incorporação de ações pela 3R Petroleum (hoje Brava), protocolo de 17/05/2024", "BRAV3", 0.809225, "",
              "https://www.suno.com.br/noticias/?p=563977"),
    "HGTX3": ("ii", "Hering: incorporação de ações pelo Grupo Soma (AGEs de 2021; HGTX3 até 17/09/2021)", "SOMA3", 1.625107,
              "parte em dinheiro (~30% do valor anunciado)",
              "https://static.poder360.com.br/2021/04/fato-relevante-hering-grupo-soma-16-abr-2021.pdf"),
    "BRML3": ("ii", "BR Malls: combinação com a Aliansce Sonae (hoje Allos), termos de abril de 2022, concluída em 2023", "ALOS3", 0.3940,
              "parte em dinheiro (R$ 1,25 bilhão no total)",
              "https://static.poder360.com.br/2022/04/fato-revelante.pdf"),
    "UOLL4": ("iii", "UOL: OPA de cancelamento de registro da Folhapar (edital de 16/11/2011)", "", np.nan, "dinheiro",
              "https://sistemas.cvm.gov.br/dados/LaudEditOpa/RJ-2011-10171/20111116_EDITAL_DE_OFERTA.pdf"),
    "CNFB4": ("iii", "Confab: OPA de cancelamento de registro da Tenaris, leilão de 23/04/2012 a R$ 5,90", "", np.nan, "dinheiro",
              "https://ir.tenaris.com/news-releases/news-release-details/tenaris-launches-delisting-tender-offer-confab-shares"),
    "ARTR3": ("iii", "Arteris: OPA de cancelamento de registro (Abertis e Brookfield), R$ 10,15, leilão de 17/05/2016", "", np.nan, "dinheiro",
              "https://www.infrapppworld.com/update/brazils-stock-market-regulator-cvm-approves-abertis-and-brookfields-tender-offer-for-arteris"),
    "ENBR3": ("iii", "EDP Brasil: OPA de conversão de registro da EDP, R$ 23,73 (ajustado), leilão de 11/07/2023", "", np.nan, "dinheiro",
              "https://www.edp.com/sites/default/files/2023-05/Presentation%20on%20EDP%20BR%20Tender%20Offer_PT.pdf"),
    "CIEL3": ("iii", "Cielo: OPA de conversão de registro (BB e Bradesco), R$ 5,82, leilão de 14/08/2024", "", np.nan, "dinheiro",
              "https://b3.com.br/data/files/94/70/E5/B9/57731910812F0F09AC094EA8/Resumo%20do%20Edital%20-%20OPA%20Cielo%20_CIEL_.pdf"),
    "APER3": ("iii", "Alper: OPA de cancelamento de registro (26/08/2024) e resgate compulsório a R$ 46,47", "", np.nan, "dinheiro",
              "https://b3.com.br/data/files/A9/82/7F/B2/9FA719104FE62719AC094EA8/Resumo%20do%20Edital%20-%20OPA%20ALPER%20_APER_.pdf"),
    "CRFB3": ("iii", "Carrefour Brasil: incorporação de ações pelo Carrefour S.A. (2025) com escolha entre R$ 7,70 em dinheiro e "
              "ações do Carrefour S.A. em Paris ou BDR", "", np.nan, "dinheiro ou ações estrangeiras/BDR (fora da base), à escolha",
              "https://investalk.bb.com.br/noticias/mercado/acao-do-carrefour-crfb3-da-adeus-a-b3-como-ficam-os-acionistas"),
    "SLED4": ("iv", "Saraiva: falência decretada em 06/10/2023 (em recuperação judicial desde 2018)", "", np.nan, "",
              "https://www.infomoney.com.br/mercados/saraiva-sled4-declara-falencia-o-que-acontece-com-as-acoes-e-como-ficam-os-acionistas/"),
}


def carteira_a_custo(ctx, cand: np.ndarray) -> list[dict]:
    """
    A carteira a custo do P (nº269, com as regras da nº272), e as saídas forçadas com o peso a custo no mês anterior à
    saída: custo ÷ (Σ custos + caixa). A (c) ao último preço e a (b) devolvem o custo ao caixa; a (a) migra o custo.
    """
    from diagnostico_acumulacao_p import alocar_1n
    from engine import portfolio

    dados = ctx.dados("carteira")
    rodada = portfolio.calendario_rodadas(ctx.periodos, "Q")
    custo = np.zeros(cand.shape[1])
    caixa = 0.0
    eventos = []
    for t, p in enumerate(ctx.periodos):
        s = portfolio.separar_saidas(dados, custo, t)
        if len(s.indices):
            patrimonio = float(custo.sum()) + caixa  # o do mês anterior: nada mudou desde o fim dele
            for j, i in enumerate(s.indices):
                eventos.append({"ticker": ctx.tickers[i], "mes": p, "tipo": str(dados.tipo_saida[i]),
                                "custo (a custo)": float(custo[i]), "peso a custo": float(custo[i]) / patrimonio,
                                "posições abertas": int(np.count_nonzero(custo > 0))})
            for o, suc in zip(s.indices[s.migrar], dados.sucessor[s.indices[s.migrar]]):
                custo[suc] += custo[o]
            caixa += float(custo[s.indices[s.vender]].sum())
            custo[s.indices] = 0.0
        if rodada[t]:
            caixa += APORTE_ANUAL / 4
            compra = alocar_1n(caixa, custo, cand[t] & dados.presente[t])
            custo += compra
            caixa -= float(compra.sum())
    return eventos


def base_do_evento(cot: pd.DataFrame, proventos: pd.DataFrame, ticker: str, destino: str, mes_saida: str) -> dict:
    """O que a base tem para a migração: o último mês com preço do antigo, o preço do destino nele e no mês da saída."""
    serie = cot[cot["TICKER"] == ticker].set_index("MES")["PRECO_FECHAMENTO_BRUTO"]
    u = serie.index.max()
    linha = {"último mês com preço": u, "evento na tabela de proventos": "não"}
    ev = proventos[(proventos["TICKER"] == ticker) & (proventos["DATA_EX_1"].astype(str).str[:7] >= u)]
    if len(ev):
        linha["evento na tabela de proventos"] = "; ".join(f"{r.TIPO_EVENTO} {str(r.DATA_EX_1)[:10]}" for r in ev.itertuples())
    if destino:
        d = cot[cot["TICKER"] == destino].set_index("MES")["PRECO_FECHAMENTO_BRUTO"]
        linha["destino com preço no último mês"] = bool(u in d.index)
        linha["destino com preço no mês da saída"] = bool(mes_saida in d.index)
        if u in d.index:
            linha["razão de preço antigo ÷ destino no último mês"] = float(serie[u] / d[u])
    return linha


def main():
    from engine import config as config_mod, data_io, estudo as estudo_mod

    cfg = config_mod.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "P_proprietario" / "config.yaml")
    ctx = estudo_mod.preparar_contexto(cfg)
    cot = data_io.load_cotacoes(["TICKER", "DATA", "PRECO_FECHAMENTO_BRUTO"])
    cot = cot[cot["PRECO_FECHAMENTO_BRUTO"] > 0].assign(MES=lambda x: x["DATA"].astype(str).str[:7])
    proventos = data_io.load_proventos()
    SAIDA.mkdir(parents=True, exist_ok=True)
    resumo = []
    for chave, entrada in (("P", "conservador"), ("P_BASE", "base")):
        a_custo = pd.DataFrame(carteira_a_custo(ctx, estudo_mod.candidatas_p(ctx, entrada)))
        exportada = pd.read_csv(LEITURAS / f"saidas_{chave}.csv", usecols=["ticker", "mes", "tipo"])
        confere = a_custo.merge(exportada, on=["ticker", "mes", "tipo"], how="outer", indicator=True)
        linhas = []
        for _, r in confere.iterrows():
            classe, evento, destino, razao, dinheiro, fonte = EVENTOS.get(r["ticker"], ("?", "", "", np.nan, "", ""))
            linha = {"ticker": r["ticker"], "mes": r["mes"], "tipo (nº180)": r["tipo"], "classe": classe,
                     "classe (texto)": CLASSES.get(classe, ""), "evento": evento, "destino": destino,
                     "razão documentada (destino por ação)": razao, "parte em dinheiro": dinheiro, "fonte": fonte,
                     "na trajetória exportada": r["_merge"] in ("both", "right_only"),
                     "na carteira a custo": r["_merge"] in ("both", "left_only"),
                     "peso a custo": r["peso a custo"], "posições abertas (a custo)": r["posições abertas"]}
            linha.update(base_do_evento(cot, proventos, r["ticker"], destino, r["mes"]))
            linhas.append(linha)
        t = pd.DataFrame(linhas).sort_values("mes")
        t.to_csv(SAIDA / f"saidas_forcadas_{chave}.csv", index=False, encoding="utf-8")
        for classe in ("i", "ii", "iii", "iv"):
            sub = t[t["classe"] == classe]
            resumo.append({"variante": chave, "classe": classe, "classe (texto)": CLASSES[classe], "posições": len(sub),
                           "peso a custo somado": float(sub["peso a custo"].sum()),
                           "maior peso a custo": float(sub["peso a custo"].max()) if len(sub) else np.nan,
                           "tickers": " ".join(sub["ticker"])})
        print(f"{chave}: {len(t)} saídas; só na exportada {int((~t['na carteira a custo']).sum())}, "
              f"só a custo {int((~t['na trajetória exportada']).sum())}")
    pd.DataFrame(resumo).to_csv(SAIDA / "saidas_forcadas_resumo.csv", index=False, encoding="utf-8")
    print(f"gravado em {SAIDA}")


if __name__ == "__main__":
    main()

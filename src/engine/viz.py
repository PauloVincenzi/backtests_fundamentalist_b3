"""
Paleta de cores e helpers de visualização compartilhados por todos os
notebooks de `cases/`. Ver DECISOES.md, sessão 5, para o racional completo
da escolha de cores.

## Regra de cor

- Cada **estudo** (A, B, C, ...) tem uma cor viva e forte fixa, atribuída
  em ordem -- nunca "sorteada" ou reciclada entre estudos (a mesma regra
  vale dentro de um notebook: se um gráfico mostra várias sub-séries do
  mesmo estudo, como os 10 setores de B, use `paleta_categorica_larga`
  para essas sub-séries, mas mantenha `cor_estudo("B")` como a cor do
  agregado do estudo quando ele aparece ao lado de outro estudo).
- **CDI** e **Ibovespa** têm cor fixa e constante em todo o projeto,
  reservada e nunca usada para nenhum estudo -- são sempre o mesmo
  elemento visual, em qualquer gráfico, de qualquer notebook.
- Selic **não é mais plotada** nos gráficos de rentabilidade dos estudos
  (ver DECISOES.md, sessão 5, decisão nº20) -- fica perto demais do CDI
  para justificar uma terceira linha, e sua série será usada para outro
  propósito mais à frente. A função de carregamento
  (`benchmarks.retorno_trimestral_selic`) continua disponível; só não é
  mais chamada por estes notebooks.
- Estilo de linha reforça a identidade além da cor (nunca só cor): a
  linha do estudo é sólida e mais grossa; CDI é tracejada; Ibovespa é
  pontilhada.
"""
from __future__ import annotations

from .config import CENARIOS, ler_cenario

# ---------------------------------------------------------------------------
# Paleta base (categórica, 8 tons -- ver skill de dataviz para a validação
# de contraste/daltonismo). Dois tons são reservados para os benchmarks e
# nunca usados para um estudo; os demais são atribuídos em ordem fixa.
# ---------------------------------------------------------------------------

_AZUL = "#2a78d6"
_LARANJA = "#eb6834"
_AGUA = "#1baf7a"
_AMARELO = "#eda100"
_MAGENTA = "#e87ba4"
_VERDE = "#008300"
_VIOLETA = "#4a3aa7"
_VERMELHO = "#e34948"

# 4 tons adicionados na sessão 6 (decisão nº35) para completar os 10 tons
# de PALETA_CATEGORICA_LARGA sem reciclar as cores reservadas de CDI/
# Ibovespa -- ver comentário ao lado da paleta, abaixo.
_OLIVA = "#8a9a2b"
_CIANO_PETROLEO = "#1a7f99"
_ROXO_ROSADO = "#9b4f96"
_MARROM_TERROSO = "#96551e"

# Reservados -- identidade fixa dos benchmarks em todo o projeto.
COR_CDI = _AGUA
COR_IBOVESPA = _VIOLETA

ESTILO_LINHA_ESTUDO = "-"
ESTILO_LINHA_CDI = "--"
ESTILO_LINHA_IBOVESPA = ":"

LARGURA_LINHA_ESTUDO = 2.2
LARGURA_LINHA_BENCHMARK = 1.4

# Ordem fixa de atribuição às letras dos estudos (A -> G), pulando os dois
# tons reservados aos benchmarks. Se um 8º estudo aparecer, ver o
# comentário no fim do arquivo antes de adicionar uma cor nova.
_CORES_ESTUDOS_EM_ORDEM = [_AZUL, _LARANJA, _AMARELO, _MAGENTA, _VERDE, _VERMELHO]
CORES_ESTUDOS: dict[str, str] = {
    letra: cor for letra, cor in zip("ABCDEF", _CORES_ESTUDOS_EM_ORDEM)
}


def cor_estudo(nome_estudo: str) -> str:
    """
    Cor viva fixa do estudo (primeira letra do nome, ex. 'A_aleatorio_universo'
    -> 'A'). Lança erro claro se a letra ainda não tiver cor atribuída --
    melhor falhar alto a ter dois estudos com a mesma cor sem querer.
    """
    letra = nome_estudo.strip()[0].upper()
    if letra not in CORES_ESTUDOS:
        raise KeyError(
            f"Nenhuma cor atribuída para o estudo '{letra}'. Adicione uma nova "
            "cor a CORES_ESTUDOS em src/engine/viz.py (ver comentário no fim "
            "do arquivo) e registre a escolha em DECISOES.md."
        )
    return CORES_ESTUDOS[letra]


# Paleta larga (mais tons), só para sub-séries DENTRO de um mesmo estudo
# (ex.: os 10 setores do estudo B mostrados juntos) -- não usar para
# comparar estudos diferentes entre si, nem para CDI/Ibovespa.
#
# 10 tons -- o tamanho exato de que o estudo B precisa (1 por setor macro,
# ver `universe.SETORES_B`). Até a sessão 6 esta lista incluía _AGUA e
# _VIOLETA (as cores RESERVADAS de CDI/Ibovespa) por engano -- um bug real,
# nunca notado porque B ainda não tinha chegado à profundidade de gerar um
# gráfico com as 10 sub-séries lado a lado com os benchmarks (só descoberto
# ao construir esse gráfico pela primeira vez). Corrigido: os dois tons
# reservados saíram daqui, e 4 tons novos entraram para manter 10 no total
# -- ver DECISOES.md, decisão nº35, para a lista completa e o racional das
# cores novas. Só use isto para sub-séries; o agregado do estudo B (quando
# aparece sozinho, sem quebra por setor) continua usando `cor_estudo("B")`.
PALETA_CATEGORICA_LARGA = [
    _AZUL, _LARANJA, _AMARELO, _MAGENTA, _VERDE, _VERMELHO,
    _OLIVA, _CIANO_PETROLEO, _ROXO_ROSADO, _MARROM_TERROSO,
]


# ---------------------------------------------------------------------------
# Rótulo no fim da linha -- em vez de depender só da legenda, escreve o
# valor final de cada série ao lado do seu último ponto (nunca em cima/
# embaixo, para não sobrepor a linha) e evita colisão vertical entre
# rótulos de séries que terminam com valores próximos.
# ---------------------------------------------------------------------------


def rotular_extremidades(
    ax,
    entradas: list[dict],
    dx_fracao_eixo: float = 0.012,
    fonte: int = 9,
    min_gap_px: float = 15.0,
    expandir_xlim: bool = True,
) -> None:
    """
    Escreve um rótulo de texto à direita do último ponto de cada série.

    `entradas`: lista de dicts, um por série, cada um com:
      - "x": posição (coordenada de dados) do último ponto da linha
      - "y": valor (coordenada de dados, já na escala do eixo -- funciona
        com eixo Y log ou linear) do último ponto
      - "cor": cor da série (mesma cor da linha, para o rótulo ser
        associado visualmente sem precisar de legenda)
      - "texto": string já formatada (ex. "+34%") a mostrar

    A posição vertical dos rótulos é resolvida em coordenadas de **tela**
    (pixels), não de dados -- por isso funciona igual em eixo log ou
    linear. Quando dois rótulos terminariam mais próximos que `min_gap_px`
    pixels um do outro, ambos são empurrados (mantendo a ordem relativa)
    até respeitar esse espaçamento mínimo -- a linha continua terminando
    no valor real; só o texto é deslocado, com uma linha-guia fina
    conectando rótulo deslocado ao ponto real quando o deslocamento é
    perceptível.
    """
    if not entradas:
        return

    fig = ax.figure
    trans = ax.transData
    xlim = ax.get_xlim()
    dx_dados = (xlim[1] - xlim[0]) * dx_fracao_eixo

    dispostos = []
    for e in entradas:
        x_rotulo = e["x"] + dx_dados
        xd, yd = trans.transform((x_rotulo, e["y"]))
        dispostos.append({"xd": xd, "yd": yd, "info": e, "x_rotulo": x_rotulo})

    dispostos.sort(key=lambda d: d["yd"])
    for i in range(1, len(dispostos)):
        if dispostos[i]["yd"] - dispostos[i - 1]["yd"] < min_gap_px:
            dispostos[i]["yd"] = dispostos[i - 1]["yd"] + min_gap_px

    inv = trans.inverted()
    for d in dispostos:
        e = d["info"]
        _, y_final = inv.transform((d["xd"], d["yd"]))
        deslocou = abs(d["yd"] - trans.transform((e["x"], e["y"]))[1]) > 1.0
        ax.annotate(
            e["texto"],
            xy=(e["x"], e["y"]),
            xytext=(d["x_rotulo"], y_final),
            textcoords="data",
            va="center",
            ha="left",
            fontsize=fonte,
            color=e["cor"],
            fontweight="bold",
            arrowprops=(
                dict(arrowstyle="-", color=e["cor"], lw=0.6, alpha=0.5, shrinkA=0, shrinkB=2)
                if deslocou
                else None
            ),
        )

    if expandir_xlim:
        ax.set_xlim(xlim[0], xlim[1] + dx_dados * 9)


# Nota para quando um 7º/8º estudo (F, G) precisar de cor: os dois tons que
# sobram na paleta base (_AGUA, _VIOLETA) estão reservados para CDI/
# Ibovespa e não devem ser reaproveitados para um estudo -- ao chegar
# nesse ponto, escolher e validar um novo tom (ver skill de dataviz,
# `scripts/validate_palette.js`) e documentar a escolha em DECISOES.md
# antes de usá-lo, em vez de reciclar uma cor já usada.


# ---------------------------------------------------------------------------
# Gráficos padrão dos estudos (decisão nº168) -- usados pelos notebooks de
# cases/ e pelo exportador; recebem um `estudo.ResultadoEstudo`.
# ---------------------------------------------------------------------------

COR_REFERENCIA_A = "#5b6270"  # o aleatório A como referência dentro de outro estudo (cinza, nunca a cor de um estudo)
COR_REFERENCIA_ROTACAO = "#a3a9b4"  # a rotação sorteada, régua do F (nº181): cinza claro, ao lado do A

_ROTULO_FREQ = {"Q": "trimestral", "M": "mensal"}
_ROTULO_DIV = {"nenhum": "sem reinvestir", "acao": "na própria ação", "carteira": "na carteira"}
_ROTULO_CUSTO = {"bruto": "", "corretagem": " · com corretagem"}  # nº190
CENARIO_ROTULO = {c.nome: f"{_ROTULO_FREQ[c.frequencia]} · {_ROTULO_DIV[c.tratamento]}{_ROTULO_CUSTO[c.custo]}"
                  for c in CENARIOS}


def rotulo_cenario(nome: str) -> str:
    """O rótulo do cenário, com o aporte quando ele não é o do config (nº219): "trimestral · na carteira · com corretagem · R$ 12.000/ano"."""
    c = ler_cenario(nome)
    base = f"{_ROTULO_FREQ[c.frequencia]} · {_ROTULO_DIV[c.tratamento]}{_ROTULO_CUSTO[c.custo]}"
    if c.aporte is None:
        return base
    return base + f" · R$ {int(c.aporte):,}/ano".replace(",", ".")


def _cores_variantes(res) -> dict:
    cores, i = {}, 0
    for v in res.simuladas():
        if v.chave in ("A", "A_ref"):
            cores[v.chave] = cor_estudo("A") if v.chave == "A" else COR_REFERENCIA_A
        elif v.chave == "ROT_ref":
            cores[v.chave] = COR_REFERENCIA_ROTACAO
        else:
            cores[v.chave] = PALETA_CATEGORICA_LARGA[i % len(PALETA_CATEGORICA_LARGA)]
            i += 1
    return cores


def _eixo_tempo(ax, periodos, passo_anos: int = 2):
    idx = [i for i, p in enumerate(periodos) if p.endswith("-01") and int(p[:4]) % passo_anos == 0]
    ax.set_xticks(idx)
    ax.set_xticklabels([periodos[i][:4] for i in idx], rotation=45, ha="right")


def grafico_series_mensais(df, titulo: str, ylabel: str = "", ax=None, cores: dict | None = None, sombrear=None,
                           passo_anos: int = 2):
    """Uma linha por coluna de um DataFrame mensal (índice 'AAAA-MM'); `sombrear` (bool por mês) pinta esses meses."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 3.8))
    periodos = [str(p) for p in df.index]
    x = range(len(periodos))
    cores = cores or {}
    for i, col in enumerate(df.columns):
        cor = cores.get(col, PALETA_CATEGORICA_LARGA[i % len(PALETA_CATEGORICA_LARGA)])
        ax.plot(x, df[col].to_numpy(dtype=float), linewidth=1.5, color=cor, label=str(col))
    if sombrear is not None:
        marcados = sombrear.reindex(df.index).fillna(False).to_numpy(dtype=bool)
        ax.fill_between(x, 0, 1, where=marcados, transform=ax.get_xaxis_transform(), color="grey", alpha=0.15, linewidth=0)
    _eixo_tempo(ax, periodos, passo_anos)
    ax.set_title(titulo)
    ax.set_ylabel(ylabel)
    ax.legend(fontsize=8, ncol=min(len(df.columns), 5), loc="upper left")
    return ax


def grafico_rentabilidade(res, cenario: str, chaves: list[str] | None = None, ax=None, faixa: bool = True, log: bool = True):
    """Índice de quota (mediana e faixa p10–p90) das variantes + CDI e Ibovespa, no cenário."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 5.5))
    cores = _cores_variantes(res)
    b = res.benchmarks[cenario]
    periodos = list(res.recorte(cenario, b["quota_cdi"]).index)
    x = range(len(periodos))
    rotulos = []
    for v in res.simuladas():
        if chaves is not None and v.chave not in chaves:
            continue
        r = res.resultados.get((v.chave, cenario, res.cfg.n))
        if r is None:
            continue
        q = res.recorte(cenario, r.quota["mediana"])
        if faixa and r.n_sims > 1:
            base = r.quota["mediana"].loc[periodos[0]]
            ax.fill_between(x, r.quota["p10"].loc[periodos] / base, r.quota["p90"].loc[periodos] / base, alpha=0.12, color=cores[v.chave])
        ax.plot(x, q.to_numpy(), color=cores[v.chave], linewidth=LARGURA_LINHA_ESTUDO, label=v.rotulo)
        rotulos.append({"x": len(x) - 1, "y": float(q.iloc[-1]), "cor": cores[v.chave], "texto": f"{q.iloc[-1] - 1:+.0%}"})
    for chave, cor, estilo, nome in (("quota_cdi", COR_CDI, ESTILO_LINHA_CDI, "CDI"), ("quota_ibovespa", COR_IBOVESPA, ESTILO_LINHA_IBOVESPA, "Ibovespa")):
        s = res.recorte(cenario, b[chave])
        ax.plot(x, s.to_numpy(), color=cor, linestyle=estilo, linewidth=LARGURA_LINHA_BENCHMARK, label=nome)
        rotulos.append({"x": len(x) - 1, "y": float(s.iloc[-1]), "cor": cor, "texto": f"{s.iloc[-1] - 1:+.0%}"})
    if log:
        ax.set_yscale("log")
    _eixo_tempo(ax, periodos)
    ax.set_ylabel(f"rentabilidade acumulada (base 1,0 em {periodos[0]}{', escala log' if log else ''})")
    ax.set_title(f"Estudo {res.cfg.estudo} — {rotulo_cenario(cenario)} (N={res.cfg.n})")
    rotular_extremidades(ax, rotulos)
    ax.legend(loc="upper left", fontsize=8)
    return ax


def grafico_cenarios(res, chave: str, ax=None, log: bool = True):
    """
    Os 12 cenários do aporte do config de uma variante, lado a lado (cada um medido a partir da sua 1ª rodada) + CDI; com
    corretagem, mais claros. Os outros aportes da grade (nº219) ficam na tabela `perda_corretagem_por_aporte`.
    """
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 5.5))
    estilos = {"nenhum": ":", "acao": "--", "carteira": "-"}
    cores = {"Q": cor_estudo("A"), "M": _LARANJA}
    base = set(res.cenarios_do_aporte())
    cenarios = [c for c in res.cenarios if c.nome in base]
    for c in cenarios:
        r = res.resultados.get((chave, c.nome, res.cfg.n))
        if r is None:
            continue
        q = res.recorte(c.nome, r.quota["mediana"])
        ax.plot([res.periodos.index(p) for p in q.index], q.to_numpy(), color=cores[c.frequencia], linestyle=estilos[c.tratamento],
                linewidth=1.8 if c.custo == "bruto" else 1.2, alpha=1.0 if c.custo == "bruto" else 0.55,
                label=rotulo_cenario(c.nome))
    primeiro = res.cenarios[0].nome
    cdi = res.recorte(primeiro, res.benchmarks[primeiro]["quota_cdi"])
    ax.plot([res.periodos.index(p) for p in cdi.index], cdi.to_numpy(), color=COR_CDI, linestyle=ESTILO_LINHA_CDI, linewidth=LARGURA_LINHA_BENCHMARK, label="CDI")
    if log:
        ax.set_yscale("log")
    _eixo_tempo(ax, res.periodos)
    rot = next((v.rotulo for v in res.variantes if v.chave == chave), chave)
    ax.set_title(f"Estudo {res.cfg.estudo} — {rot}: os {len(cenarios)} cenários (R$ {int(res.cfg.aporte_anual):,}/ano)".replace(",", "."))
    ax.legend(loc="upper left", fontsize=7, ncol=2)
    return ax


def grafico_excesso(res, cenario: str, ax=None):
    """Excesso acumulado sobre o aleatório A (razão entre os índices de quota), por variante."""
    import matplotlib.pyplot as plt
    from . import estudo

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 4.5))
    exc = estudo.excesso_sobre_referencia(res, cenario)
    cores = _cores_variantes(res)
    rot_para_chave = {v.rotulo: v.chave for v in res.variantes}
    x = range(len(exc))
    for col in exc.columns:
        ax.plot(x, exc[col].to_numpy(), color=cores.get(rot_para_chave.get(col), "grey"), linewidth=1.6, label=col)
    ax.axhline(1.0, color="grey", linewidth=0.8)
    ax.set_yscale("log")
    _eixo_tempo(ax, list(exc.index))
    ax.set_ylabel("quota da variante ÷ quota do aleatório A")
    ax.set_title(f"Estudo {res.cfg.estudo} — excesso sobre o aleatório A ({rotulo_cenario(cenario)})")
    ax.legend(fontsize=7, ncol=2, loc="upper left")
    return ax


def grafico_vitorias(tabela_vitorias, cenario: str, ax=None):
    """Blocos de 1 ano vencidos contra CDI, Ibovespa e o aleatório A, por variante, no cenário."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 4.5))
    t = tabela_vitorias.loc[cenario]
    t = t[[not str(i).startswith("Aleatório A x") for i in t.index]]
    colunas = [c for c in ("venceu CDI", "venceu Ibovespa", "venceu Aleatório A") if c in t.columns]
    cores = [COR_CDI, COR_IBOVESPA, COR_REFERENCIA_A][: len(colunas)]
    t[colunas].plot(kind="bar", ax=ax, color=cores)
    if len(t):
        ax.axhline(float(t["n_blocos"].iloc[0]) / 2, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylabel("blocos de 1 ano vencidos")
    ax.set_title(f"Estudo — blocos de 1 ano vencidos ({rotulo_cenario(cenario)})")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
    for container in ax.containers:
        ax.bar_label(container, fontsize=7, padding=2)
    return ax


def salvar_graficos_estudo(res, destino) -> list:
    """Grava em `destino` os gráficos padrão de um `estudo.ResultadoEstudo` (rentabilidade e vitórias por cenário, os cenários por variante)."""
    import matplotlib.pyplot as plt
    from pathlib import Path

    from . import estudo

    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    gravados = []
    vit = estudo.tabela_vitorias_blocos(res)
    # no H (nº224), o caixa espelhado de cada variante e o E/F/G rodados na janela ficam fora dos gráficos (estão nas
    # tabelas); no I (nº230, nº232), também o núcleo do H e o H_ord; no J (nº244), também o I
    fora = (estudo.FAMILIA_REFERENCIA_CX, estudo.FAMILIA_REFERENCIA_QUANT, estudo.FAMILIA_REFERENCIA_H,
            estudo.FAMILIA_REFERENCIA_H_ORD, estudo.FAMILIA_REFERENCIA_I)
    chaves = [v.chave for v in res.simuladas() if v.familia not in fora]
    for nome in res.nomes_cenarios():
        fig, ax = plt.subplots(figsize=(11, 5.5))
        grafico_rentabilidade(res, nome, chaves=chaves, ax=ax)
        fig.tight_layout()
        caminho = destino / f"rentabilidade_{nome}.png"
        fig.savefig(caminho, dpi=110)
        plt.close(fig)
        gravados.append(caminho)
        if any(v.chave == estudo.CHAVE_REFERENCIA for v in res.variantes) or res.cfg.extra.get("tipo") != "aleatorio":
            if len(vit) and nome in vit.index.get_level_values(0):
                fig, ax = plt.subplots(figsize=(11, 4.5))
                grafico_vitorias(vit, nome, ax=ax)
                fig.tight_layout()
                caminho = destino / f"vitorias_{nome}.png"
                fig.savefig(caminho, dpi=110)
                plt.close(fig)
                gravados.append(caminho)
    if len(res.cenarios) > 1:
        for v in res.simuladas():
            if v.chave in (estudo.CHAVE_REFERENCIA, estudo.CHAVE_ROTACAO) or v.familia in fora:
                continue

            fig, ax = plt.subplots(figsize=(11, 5.5))
            grafico_cenarios(res, v.chave, ax=ax)
            fig.tight_layout()
            caminho = destino / f"cenarios_{v.chave}.png"
            fig.savefig(caminho, dpi=110)
            plt.close(fig)
            gravados.append(caminho)
    return gravados

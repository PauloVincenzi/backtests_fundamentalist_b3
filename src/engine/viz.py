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

"""
Gera `css/tokens.css` a partir de `viz.py`: a cor de cada estudo, do CDI, do
Ibovespa, do aleatório A como referência e a paleta larga das variantes. É a
mesma fonte dos gráficos matplotlib dos notebooks, então um estudo tem a
mesma cor nos dois lugares (nº171).
"""
from __future__ import annotations

from pathlib import Path

from .. import viz

DESTINO = Path(__file__).resolve().parent / "css" / "tokens.css"


def gerar_tokens_css() -> str:
    linhas = [
        "/* GERADO por src/engine/interface/tokens.py a partir de src/engine/viz.py -- não editar à mão. */",
        ":root {",
    ]
    for letra, cor in viz.CORES_ESTUDOS.items():
        linhas.append(f"  --cor-estudo-{letra}: {cor};")
    linhas += [
        f"  --cor-cdi: {viz.COR_CDI};",
        f"  --cor-ibov: {viz.COR_IBOVESPA};",
        f"  --cor-ref-a: {viz.COR_REFERENCIA_A};",
        f"  --cor-ref-rot: {viz.COR_REFERENCIA_ROTACAO};",
    ]
    for i, cor in enumerate(viz.PALETA_CATEGORICA_LARGA, start=1):
        linhas.append(f"  --paleta-{i}: {cor};")
    linhas.append(f"  --paleta-n: {len(viz.PALETA_CATEGORICA_LARGA)};")
    linhas.append("}")
    return "\n".join(linhas) + "\n"


def escrever_tokens_css(destino: Path = DESTINO) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(gerar_tokens_css(), encoding="utf-8")
    return destino

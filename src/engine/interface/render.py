"""
Monta o `interface.html` da raiz do repositório (decisão nº171): template +
`tokens.css` (gerado de `viz.py`) + `base.css` + ECharts (vendorizado, versão
fixa) + os módulos JS, tudo inlinado num arquivo só. O dado não entra no HTML:
fica em `results/dados/*.js`, carregado sob demanda por `<script src>`.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import tokens

PASTA = Path(__file__).resolve().parent
REPO_ROOT = PASTA.parents[2]
DESTINO = REPO_ROOT / "interface.html"
VERSAO_ECHARTS = "6.1.0"  # npm `echarts@6.1.0`, dist/echarts.min.js (integridade sha512 conferida no download, nº171)
ORDEM_JS = ["nucleo.js", "graficos.js", "componentes.js", "estudo.js", "comparador.js", "sinal.js", "app.js"]


def _ler(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8")


def _script_seguro(js: str) -> str:
    # um "</script" literal dentro do JS fecharia a tag que o envolve
    return re.sub(r"</(script)", r"<\\/\1", js, flags=re.IGNORECASE)


def renderizar_interface(destino: Path = DESTINO) -> Path:
    """Monta o HTML em `destino`. O `css/tokens.css` versionado só é regravado na interface da raiz; com outro destino
    (a fumaça com `--saida`), os tokens entram só no HTML, sem escrever em `src/` (nº298, A7-02)."""
    destino = Path(destino)
    if destino.resolve() == DESTINO.resolve():
        tokens.escrever_tokens_css()
    html = _ler(PASTA / "templates" / "interface.html")
    css = tokens.gerar_tokens_css() + "\n" + _ler(PASTA / "css" / "base.css")
    echarts = _ler(PASTA / "vendor" / "echarts.min.js")
    js = "\n".join(f"/* ---- {nome} ---- */\n" + _ler(PASTA / "js" / nome) for nome in ORDEM_JS)
    substituicoes = {  # a versão antes dos blocos grandes, para não tocar no conteúdo deles
        "__VERSAO_ECHARTS__": VERSAO_ECHARTS,
        "/*__CSS__*/": css,
        "/*__ECHARTS__*/": _script_seguro(echarts),
        "/*__JS__*/": _script_seguro(js),
    }
    for marcador, conteudo in substituicoes.items():
        if marcador not in html:
            raise ValueError(f"marcador {marcador} ausente do template")
        html = html.replace(marcador, conteudo)
    destino = Path(destino)
    destino.write_text(html, encoding="utf-8")
    return destino

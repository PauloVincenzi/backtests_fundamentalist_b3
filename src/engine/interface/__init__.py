"""
Interface v2 (decisões nº157 e nº171): um `interface.html` só, na raiz do
repositório, com ECharts embutido; o dado de cada estudo × cenário fica em
`results/dados/*.js` e é carregado por `<script src>` (funciona aberto por
duplo clique, em `file://`, sem servidor).

- `payload.py`: monta e grava o dado (schema 2) a partir do `ResultadoEstudo`;
- `tokens.py`: gera `css/tokens.css` a partir de `viz.py`;
- `render.py`: inlina template + CSS + ECharts + JS no `interface.html`.
"""

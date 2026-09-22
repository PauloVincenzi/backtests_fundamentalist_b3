"""
Baixa o histórico diário do Ibovespa (^BVSP) via yfinance e salva um CSV
simples com apenas duas colunas: data e valor de fechamento.

Uso:
    pip install yfinance pandas
    python baixar_ibovespa.py

Gera direto em data/external/pontos_ibovespa_diario_1993-2026.csv, dentro
do repositório (mesmo caminho lido por
src/engine/data_io.load_ibovespa_diario()) — não precisa mover/copiar nada
manualmente depois de rodar. Nome alinhado à convenção dos outros 3
arquivos de `data/external/` (`percen_cdi_diario_*`, `percen_selic_diaria_*`,
`var_percen_ipca_mensal_*`) -- ver DECISOES.md, decisão nº33, para o
histórico do ajuste (o nome curto `ibovespa_diario.csv` usado até a sessão
6 ficou inconsistente com os outros três e causava um `FileNotFoundError`
silencioso -- os gráficos caíam no fallback sem Ibovespa sem nenhum aviso
visível além de uma linha impressa).
"""

from pathlib import Path

import yfinance as yf
import pandas as pd

# Este script vive em src/scripts/; a raiz do repositório é dois níveis
# acima (mesma convenção usada em src/engine/data_io.py).
REPO_ROOT = Path(__file__).resolve().parents[2]
EXTERNAL_DIR = REPO_ROOT / "data" / "external"

TICKER = "^BVSP"
INICIO = "1993-01-01"   # ^BVSP no Yahoo Finance tem histórico a partir daqui
SAIDA = EXTERNAL_DIR / "pontos_ibovespa_diario_1993-2026.csv"

EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)

df = yf.download(TICKER, start=INICIO, progress=False, auto_adjust=False)

if df.empty:
    raise SystemExit(
        "Nada retornado pelo yfinance. Verifique conexão com a internet "
        "e se o pacote yfinance está atualizado (pip install -U yfinance)."
    )

# yfinance pode retornar colunas com MultiIndex quando baixa 1 ticker só
# dependendo da versão — achata para pegar só o Close.
close = df["Close"]
if isinstance(close, pd.DataFrame):
    close = close.iloc[:, 0]

saida = pd.DataFrame({
    "data": close.index.strftime("%Y-%m-%d"),
    "ibovespa_fechamento": close.values,
})

saida.to_csv(SAIDA, index=False)
print(f"Salvo {SAIDA} com {len(saida)} linhas.")
print(saida.head())
print(saida.tail())

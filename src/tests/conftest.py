"""Configuração comum da suíte do motor (decisão nº156): põe `src/` no caminho de import."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
for caminho in (RAIZ / "src", Path(__file__).resolve().parent):
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))

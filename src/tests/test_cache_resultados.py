"""
O cache do resultado (nº249, D4): o notebook lê o que a exportação gravou com a mesma chave (config, variantes,
cenários, sha da base, hash de `src/engine/`, dado) e as tabelas saem idênticas às re-simuladas; com outra chave, o
notebook re-simula. O N padrão da grade da exportação é, bit a bit, o de uma rodada só no N padrão.
"""
from __future__ import annotations

import dataclasses
import filecmp
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, data_io, estudo

RAIZ = Path(__file__).resolve().parents[2]
CENARIOS = [config.CENARIO_PRINCIPAL, "M_nenhum"]

pytestmark = pytest.mark.dados


def _iguais(a, b, caminho: str = "", difs: list | None = None) -> list:
    difs = [] if difs is None else difs
    if isinstance(a, (pd.DataFrame, pd.Series)):
        if not (type(a) is type(b) and a.equals(b)):
            difs.append(caminho)
    elif isinstance(a, np.ndarray):
        if not (isinstance(b, np.ndarray) and a.shape == b.shape and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")):
            difs.append(caminho)
    elif dataclasses.is_dataclass(a) and not isinstance(a, type):
        for f in dataclasses.fields(a):
            _iguais(getattr(a, f.name), getattr(b, f.name), f"{caminho}.{f.name}", difs)
    elif isinstance(a, dict):
        if set(a) != set(b):
            difs.append(caminho + "{chaves}")
        else:
            for k in a:
                _iguais(a[k], b[k], f"{caminho}[{k!r}]", difs)
    elif isinstance(a, (list, tuple)):
        if len(a) != len(b):
            difs.append(caminho + "(len)")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _iguais(x, y, f"{caminho}[{i}]", difs)
    elif isinstance(a, float):
        if not (a == b or (np.isnan(a) and np.isnan(b))):
            difs.append(caminho)
    elif not callable(a) and a != b:
        difs.append(caminho)
    return difs


@pytest.fixture(scope="module")
def montado():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = dataclasses.replace(config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "A_aleatorio_universo" / "config.yaml"),
                              n_sims=20)
    ctx = estudo.preparar_contexto(cfg)
    grade = estudo.rodar_estudo(cfg, cenarios=CENARIOS, ns=[5, cfg.n], n_sims_grade=10, contexto=ctx,
                                ns_corretagem=[5, cfg.n])
    novo = estudo.rodar_estudo(cfg, cenarios=CENARIOS, contexto=ctx)
    return cfg, ctx, grade, novo


@pytest.fixture
def cache_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(estudo, "CACHE_RESULTADOS_DIR", tmp_path / "cache")
    return tmp_path


def _contar_runner(monkeypatch) -> list:
    chamadas = []
    original = estudo.rodar_estudo

    def contado(*a, **k):
        chamadas.append(1)
        return original(*a, **k)

    monkeypatch.setattr(estudo, "rodar_estudo", contado)
    return chamadas


def test_lido_da_exportacao_da_tabelas_identicas_as_re_simuladas(montado, cache_tmp, monkeypatch):
    cfg, ctx, grade, novo = montado
    chave = estudo.chave_cache(cfg, None, CENARIOS)
    assert estudo.gravar_cache_estudo(grade, chave, ns=[5, cfg.n], ns_corretagem=[5, cfg.n]) is not None
    chamadas = _contar_runner(monkeypatch)
    lido = estudo.rodar_ou_ler_estudo(cfg, estudo.variantes_do_estudo(cfg), CENARIOS, ctx)
    assert not chamadas, "com a mesma chave o notebook não pode re-simular"
    assert set(lido.resultados) == set(novo.resultados) and lido.contexto is ctx
    assert not _iguais(lido.resultados, novo.resultados) and not _iguais(lido.benchmarks, novo.benchmarks)
    assert lido.inicio_efetivo == novo.inicio_efetivo and [v.chave for v in lido.variantes] == [v.chave for v in novo.variantes]
    assert estudo.tabela_resumo(lido).equals(estudo.tabela_resumo(novo))
    assert estudo.tabela_robustez(lido, "CDI").equals(estudo.tabela_robustez(novo, "CDI"))
    assert estudo.tabela_operacional(lido).equals(estudo.tabela_operacional(novo))
    a, b = cache_tmp / "lido", cache_tmp / "novo"
    gravados = estudo.exportar_resultados(lido, a)
    estudo.exportar_resultados(novo, b)
    csvs = sorted(p.relative_to(a) for p in a.rglob("*.csv"))
    assert csvs and csvs == sorted(p.relative_to(b) for p in b.rglob("*.csv")) and gravados
    diferentes = [str(p) for p in csvs if not filecmp.cmp(a / p, b / p, shallow=False)]
    assert not diferentes, diferentes


def test_outra_chave_re_simula(montado, cache_tmp, monkeypatch):
    cfg, ctx, grade, _ = montado
    estudo.gravar_cache_estudo(grade, estudo.chave_cache(cfg, None, CENARIOS), ns=[5, cfg.n], ns_corretagem=[5, cfg.n])
    monkeypatch.setattr(estudo, "hash_motor", lambda: "outro-codigo")
    chamadas = _contar_runner(monkeypatch)
    estudo.rodar_ou_ler_estudo(cfg, None, CENARIOS, ctx)
    assert chamadas == [1], "código diferente: o notebook re-simula"
    assert estudo.ler_cache_estudo(cfg, estudo.chave_cache(cfg, None, CENARIOS)) is not None  # gravou o novo


def test_chave_muda_com_config_base_motor_dado_e_cenarios(montado, monkeypatch, tmp_path):
    cfg, _, _, _ = montado
    k = estudo.chave_cache(cfg, None, CENARIOS)
    assert k == estudo.chave_cache(cfg, estudo.variantes_do_estudo(cfg), CENARIOS)  # exportação (None) = notebook
    assert k != estudo.chave_cache(dataclasses.replace(cfg, n_sims=21), None, CENARIOS)
    assert k != estudo.chave_cache(cfg, None, CENARIOS[:1])
    with monkeypatch.context() as m:
        m.setattr(data_io, "versao_base_final", lambda: {"sha256_12_base_final": "outra-base"})
        assert k != estudo.chave_cache(cfg, None, CENARIOS)
    with monkeypatch.context() as m:
        m.setattr(estudo, "hash_motor", lambda: "outro")
        assert k != estudo.chave_cache(cfg, None, CENARIOS)
    with monkeypatch.context() as m:
        m.setattr(estudo, "impressao_dados", lambda: [["x.parquet", 1, 1]])
        assert k != estudo.chave_cache(cfg, None, CENARIOS)


def test_sem_n_padrao_ou_outra_quantidade_de_simulacoes_nao_le(montado, cache_tmp):
    cfg, _, grade, _ = montado
    chave = estudo.chave_cache(cfg, None, CENARIOS)
    estudo.gravar_cache_estudo(grade, chave, ns=[5], ns_corretagem=[5])
    assert estudo.ler_cache_estudo(cfg, chave) is None
    estudo.gravar_cache_estudo(grade, chave, ns=[5, cfg.n], ns_corretagem=[5])
    assert estudo.ler_cache_estudo(cfg, chave) is None  # o N padrão também nos cenários com corretagem
    estudo.gravar_cache_estudo(grade, chave, ns=[5, cfg.n], ns_corretagem=[5, cfg.n], guardar_holdings=False)
    assert estudo.ler_cache_estudo(cfg, chave) is None  # o notebook guarda as posições
    assert estudo.ler_cache_estudo(dataclasses.replace(cfg, n_sims=21), chave) is None


def test_hash_do_motor_cobre_todo_py_de_src_engine():
    arquivos = [f for f in estudo.MOTOR_DIR.rglob("*.py") if "__pycache__" not in f.parts]
    assert {"estudo.py", "portfolio.py", "tese.py", "qualidade.py", "valor_justo.py"} <= {f.name for f in arquivos}
    assert len(estudo.hash_motor()) == 16 and estudo.hash_motor() == estudo.hash_motor()

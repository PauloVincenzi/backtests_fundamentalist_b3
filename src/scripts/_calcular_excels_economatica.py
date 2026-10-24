"""
Automatiza o passo manual das extrações da Economatica: abre cada .xlsx de
fórmulas no Excel (visível, com o Add-in da Economatica carregado), faz o
login na Economatica, espera as fórmulas calcularem, salva e fecha — um
arquivo de cada vez (decisão nº90: vários abertos juntos = erro 35067/"Bad
Gateway").

Feito para `data/demonstrativos_financeiros_economatica/atributos/`
(8 subpastas → 1 pasta por atributo → 1 .xlsx por período × variante ×
partição), mas percorre qualquer pasta com `.xlsx` gerados pelos notebooks
`_extrair_*_economatica.ipynb` (mesmo layout de célula-âncora).

Uso (Windows, Excel + Add-in da Economatica instalados):
    pip install pywin32 pyautogui openpyxl
    python src/scripts/_calcular_excels_economatica.py --listar      # só mostra o que falta calcular
    python src/scripts/_calcular_excels_economatica.py --calibrar    # abre o Excel e mostra a posição do mouse
    python src/scripts/_calcular_excels_economatica.py --janelas     # título/botões da janela de login
    python src/scripts/_calcular_excels_economatica.py               # roda
    python src/scripts/_calcular_excels_economatica.py --subpasta 00_controle --limite 4

Login: o Add-in lembra e-mail e senha, então o script só abre o login
(cliques na aba "Economatica") e confirma em "Logar" -- não pede nem grava
credenciais (CREDENCIAIS_SALVAS = True).

Feito para rodar sozinho por horas sem quebrar: toda chamada ao Excel é
repetida enquanto ele estiver ocupado; arquivo que falha faz o script fechar
o Excel (à força, se preciso), abrir outro, logar de novo e tentar outra vez;
o Excel é reiniciado a cada REINICIAR_EXCEL_A_CADA arquivos; no fim, os
arquivos que não fecharam são tentados de novo (PASSADAS); o Windows é
impedido de suspender ou desligar a tela durante a rodada. Os tempos fixos
são folgados de propósito (computador lento/quente) -- ver CONFIGURAÇÃO.

Retomável: arquivo já calculado é pulado (use --refazer para recalcular).
Arquivo que não termina de carregar é fechado SEM salvar e fica para a
próxima execução. Parada de emergência: mouse num canto da tela
(pyautogui.FAILSAFE) ou Ctrl+C no terminal. Durante a rodada, não use o
mouse/teclado nem bloqueie a tela (o login é feito por cliques na tela).
"""

from __future__ import annotations

import argparse
import datetime
import getpass
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Este script vive em src/scripts/; a raiz do repositório é dois níveis acima.
REPO_ROOT = Path(__file__).resolve().parents[2]

# =============================================================================
# CONFIGURAÇÃO
# =============================================================================
PASTA_PADRAO = REPO_ROOT / "data" / "indicadores_mercado_economatica" / "atributos"

# --- Tempos fixos (folgados: abrir Excel/arquivo e o Add-in começar a trabalhar demoram) --------------
ESPERA_APOS_ABRIR_EXCEL = 3   # s -- Excel + suplemento da Economatica carregando
ESPERA_APOS_ABRIR_ARQUIVO = 2  # s -- depois de abrir cada .xlsx, antes de logar/calcular
ESPERA_MINIMA = 9              # s -- depois do CalculateFull, antes de começar a conferir as âncoras
PAUSA_ENTRE_ARQUIVOS = 3       # s -- respiro para o Excel e para o servidor da Economatica

# --- Quando o arquivo está pronto (conferido a cada INTERVALO_CONFERENCIA) -------------------------------
# Pronto = alguma âncora respondeu, nenhuma carregando (#GETTING_DATA), Excel sem cálculo pendente e a
# contagem PARADA por ESTABILIDADE_FINAL segundos (ESTABILIDADE_VAZIAS se ainda houver vazias; texto
# vazio "" conta como vazia). Âncoras com erro são recalculadas (só elas) até RODADAS_ERRO vezes, enquanto
# o nº de erros cair. Não salva se passar de ESPERA_MAXIMA, se os erros ainda estavam caindo, ou se mais de
# LIMITE_ERRO das âncoras terminam com erro (ou, à parte, vazias).
INTERVALO_CONFERENCIA = 2      # s
ESTABILIDADE_FINAL = 4         # s
ESTABILIDADE_VAZIAS = 120      # s -- no253: o individual responde em rajadas com pausas de 20-40 s; 15 s desistia cedo
ESPERA_MAXIMA = 900            # s -- teto por rodada de cálculo de um arquivo (no253: 400 -> 900)
RODADAS_ERRO = 3
LIMITE_ERRO = 0.5

# --- Resistência a falhas --------------------------------------------------------------------------------
PACIENCIA_COM = 300            # s -- repete uma chamada que o Excel recusou por estar ocupado
TENTATIVAS_POR_ARQUIVO = 3     # cada falha fecha o Excel, abre outro, loga de novo e tenta outra vez
PAUSA_APOS_FALHA = 30          # s
REINICIAR_EXCEL_A_CADA = 25    # arquivos -- Excel "limpo" de tempos em tempos (memória, lentidão)
FALHAS_SEGUIDAS_PARA_PAUSA = 5  # tantos arquivos seguidos falhando (servidor fora?) ...
PAUSA_LONGA = 300              # s -- ... fazem o script descansar isto antes de continuar
PASSADAS = 2                   # no fim, tenta de novo os arquivos que não foram salvos

# Como o Excel é aberto:
#   "automacao": o script cria uma instância do Excel e liga o suplemento da Economatica (COM/XLL)
#                -- o Excel aberto por automação NÃO carrega suplementos sozinho;
#   "shell":     abre o excel.exe como um usuário abriria (carrega os suplementos normalmente) e se
#                conecta a ele. Use se o modo "automacao" não achar o suplemento.
ESTRATEGIA_EXCEL = "automacao"
TEXTO_SUPLEMENTO = "economatica"   # trecho (minúsculo) do nome/descrição do suplemento

# Login na Economatica. Como o login é aberto:
#   "cliques": clica nas coordenadas de CLIQUES_ABRIR_LOGIN (aba/botão "Economatica" da faixa de opções;
#              descubra com --calibrar -- o Excel é sempre maximizado, então as coordenadas não mudam);
#   "teclas":  usa as dicas de tecla da faixa de opções (TECLAS_ABRIR_LOGIN), independe da posição;
#   "janela":  não abre nada, só espera a janela de login aparecer sozinha;
#   "nenhum":  não faz login (sessão já aberta).
LOGIN_MODO = "cliques"
LOGIN_EM_CADA_ARQUIVO = False  # False: loga 1 vez por Excel aberto e de novo se a sessão parecer ter caído
CLIQUES_ABRIR_LOGIN: list[tuple[int, int]] = [(855, 75), (50, 128)]   # aba "Economatica", botão de login
TECLAS_ABRIR_LOGIN: list[str] = []
# ex.: ["alt", "y", "1"] -- no Excel, aperte Alt: aparecem letras sobre cada aba; anote a da aba da
# Economatica, aperte-a e anote a letra do botão de login. Cada item é uma tecla (pyautogui).
PAUSA_ENTRE_CLIQUES = 2        # s -- entre os cliques de CLIQUES_ABRIR_LOGIN
ESPERA_PAINEL_LOGIN = 15       # s -- teto da espera pelo painel/janela de login
PAUSA_ANTES_LOGAR = 1.5        # s -- depois que o painel aparece, antes de clicar em "Logar"
ESPERA_APOS_LOGIN = 10         # s -- tempo para o login valer antes do primeiro cálculo

# O Add-in lembra e-mail e senha: o login já vem preenchido e basta confirmar em "Logar". Se o login for
# uma janela própria, o script clica no botão cujo texto contém TEXTO_BOTAO_LOGAR; se for um painel dentro
# do Excel, espera a cor do pixel em CLIQUE_BOTAO_LOGAR mudar (o painel apareceu) e clica nele.
CREDENCIAIS_SALVAS = True
TEXTO_BOTAO_LOGAR = "logar"
CLIQUE_BOTAO_LOGAR: tuple[int, int] | None = (1785, 585)
TITULOS_JANELA_LOGIN = ("economatica", "login", "logar")   # trechos (minúsculos) do título da janela de login
# Só se CREDENCIAIS_SALVAS = False: digita usuário/senha de ECONOMATICA_USUARIO/ECONOMATICA_SENHA
# (ou perguntados no terminal, nunca gravados).
CLIQUES_CAMPO_USUARIO: tuple[int, int] | None = None
TECLA_ENTRE_CAMPOS = "tab"

# Layout dos .xlsx gerados pelos notebooks (célula-âncora com a fórmula):
LINHA_INICIO_DADOS = 6         # arquivos de série: fórmulas na linha 6, colunas B, D, F...
# arquivos estáticos: A1 = "TICKER", fórmulas na coluna B a partir da linha 2

# Valores que o Excel devolve por COM para célula de erro (0x800A0000 + código do erro).
ERRO_GETTING_DATA = -2146826245    # #GETTING_DATA (xlErrGettingData = 2043): ainda carregando
TEXTOS_CARREGANDO = ("getting_data", "obtendo", "carregando", "loading", "calculando", "busy")

XL_CALCULATION_DONE = 0
XL_MAXIMIZED = -4137
COM_OCUPADO = (-2147418111, -2147417846)   # RPC_E_CALL_REJECTED / RPC_E_SERVERCALL_RETRYLATER


# =============================================================================
# Arquivos
# =============================================================================
def listar_arquivos(pasta: Path, subpasta: str | None = None) -> list[Path]:
    """Todos os .xlsx sob `pasta`, em ordem (subpasta -> pasta do atributo -> arquivo), sem os
    arquivos temporários do Excel (~$...)."""
    raiz = pasta / subpasta if subpasta else pasta
    if not raiz.exists():
        raise SystemExit(f"Pasta não encontrada: {raiz}")
    return sorted(c for c in raiz.rglob("*.xlsx") if not c.name.startswith("~$"))


def _valores_ancoras_salvos(caminho: Path) -> list:
    """Valores em cache das células-âncora (openpyxl, leitura sequencial -- nº89)."""
    from openpyxl import load_workbook
    wb = load_workbook(caminho, read_only=True, data_only=True)
    try:
        pagina = wb[wb.sheetnames[0]]
        primeira = next(pagina.iter_rows(min_row=1, max_row=1, values_only=True), ())
        if primeira and primeira[0] == "TICKER":        # estático: coluna B
            valores = []
            for linha in pagina.iter_rows(min_row=2, values_only=True):
                if not linha or linha[0] is None:
                    break
                valores.append(linha[1] if len(linha) > 1 else None)
            return valores
        linha = next(pagina.iter_rows(min_row=LINHA_INICIO_DADOS, max_row=LINHA_INICIO_DADOS,
                                      values_only=True), ())
        return list(linha[1::2])
    finally:
        wb.close()


def ja_calculado(caminho: Path) -> bool:
    """True se o arquivo foi salvo calculado pela mesma regra de salvar: no máximo LIMITE_ERRO das
    âncoras vazias e no máximo LIMITE_ERRO com erro. Arquivo recém-gerado pelo notebook só tem a
    fórmula (tudo None). Arquivo ilegível (salvo pela metade) conta como não calculado."""
    try:
        valores = _valores_ancoras_salvos(caminho)
    except Exception:  # noqa: BLE001
        return False
    if not valores:
        return False
    com_valor = [v for v in valores if v is not None and not (isinstance(v, str) and not v.strip())]
    erros = sum(isinstance(v, str) and v.strip().startswith("#") for v in com_valor)
    vazias = len(valores) - len(com_valor)
    return vazias <= LIMITE_ERRO * len(valores) and erros <= LIMITE_ERRO * len(valores)


def _remover_travas(pasta: Path) -> None:
    """Apaga arquivos de trava do Excel (~$...) deixados por um Excel encerrado à força -- senão o
    próximo Open abre o arquivo como somente leitura e o Save falha."""
    for trava in pasta.glob("~$*.xlsx"):
        try:
            trava.unlink()
        except OSError:
            pass


# =============================================================================
# Excel com paciência: toda chamada recusada por "Excel ocupado" é repetida
# =============================================================================
def _com(chamada, *args, **kwargs):
    """Chama o Excel repetindo enquanto ele recusar por estar ocupado (Add-in buscando dados, arquivo
    abrindo). Qualquer outro erro sobe na hora."""
    import pywintypes
    t0 = time.monotonic()
    while True:
        try:
            return chamada(*args, **kwargs)
        except pywintypes.com_error as e:
            if e.hresult not in COM_OCUPADO or time.monotonic() - t0 > PACIENCIA_COM:
                raise
            time.sleep(1)


def _cru(v):
    return v._obj if isinstance(v, _Paciente) else v


def _embrulhar(v):
    if isinstance(v, _Paciente) or not callable(v) and not hasattr(v, "_oleobj_"):
        return v
    return _Paciente(v)


class _Paciente:
    """Embrulha um objeto COM do Excel (e tudo o que sai dele): leitura de propriedade, chamada de
    método e atribuição passam por `_com`. Assim nenhuma chamada espalhada pelo script quebra a rodada
    só porque o Excel estava ocupado naquele instante."""
    __slots__ = ("_obj",)

    def __init__(self, obj):
        object.__setattr__(self, "_obj", obj)

    def __getattr__(self, nome):
        return _embrulhar(_com(getattr, self._obj, nome))

    def __setattr__(self, nome, valor):
        _com(setattr, self._obj, nome, _cru(valor))

    def __call__(self, *args, **kwargs):
        return _embrulhar(_com(self._obj, *[_cru(a) for a in args],
                               **{k: _cru(v) for k, v in kwargs.items()}))


# =============================================================================
# Sessão do Excel
# =============================================================================
def _ligar_suplemento(excel) -> list[str]:
    """Liga, na instância de automação, o suplemento cujo nome/descrição contém TEXTO_SUPLEMENTO.
    Devolve o que foi encontrado (para o log). Recebe o objeto COM cru (itera coleções)."""
    achados = []
    try:
        for ca in excel.COMAddIns:
            nome = f"{ca.Description} {ca.ProgId}"
            if TEXTO_SUPLEMENTO in nome.lower():
                if not ca.Connect:
                    ca.Connect = True
                achados.append(f"COM: {nome}")
    except Exception as e:  # noqa: BLE001 -- COMAddIns pode não existir em alguma instalação
        print(f"  (aviso) não foi possível listar COMAddIns: {e}")
    try:
        for ad in excel.AddIns:
            if TEXTO_SUPLEMENTO in f"{ad.Name} {ad.Title}".lower():
                caminho = Path(ad.FullName)
                if caminho.suffix.lower() == ".xll":
                    excel.RegisterXLL(str(caminho))
                elif not ad.Installed:
                    ad.Installed = True
                achados.append(f"AddIn: {ad.FullName}")
    except Exception as e:  # noqa: BLE001
        print(f"  (aviso) não foi possível listar AddIns: {e}")
    return achados


def _caminho_excel_exe() -> str:
    import winreg
    chave = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe"
    for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(raiz, chave) as k:
                return winreg.QueryValue(k, None)
        except OSError:
            continue
    return "excel.exe"


class SessaoExcel:
    """Uma instância do Excel aberta pelo script: objeto COM (com paciência), janela, processo e se já
    fez login. `fechar()` encerra o processo à força se o Quit não bastar."""

    def __init__(self):
        import win32com.client
        import win32process
        if ESTRATEGIA_EXCEL == "shell":
            subprocess.Popen([_caminho_excel_exe()])
            for _ in range(60):
                time.sleep(2)
                try:
                    cru = win32com.client.GetActiveObject("Excel.Application")
                    break
                except Exception:  # noqa: BLE001 -- o Excel ainda não se registrou
                    continue
            else:
                raise RuntimeError("O Excel aberto pelo shell não apareceu para automação em 2 minutos.")
            achados = ["(carregados pelo próprio Excel)"]
        else:
            cru = win32com.client.DispatchEx("Excel.Application")
            _com(setattr, cru, "Visible", True)
            _com(setattr, cru, "DisplayAlerts", False)
            achados = _ligar_suplemento(cru)
            if not achados:
                _com(cru.Quit)
                raise SystemExit(
                    f"Nenhum suplemento com '{TEXTO_SUPLEMENTO}' no nome foi encontrado nesta instância do "
                    "Excel. Use ESTRATEGIA_EXCEL = 'shell' ou ajuste TEXTO_SUPLEMENTO.")
        self.excel = _Paciente(cru)
        self.excel.Visible = True
        self.excel.DisplayAlerts = False
        self.excel.WindowState = XL_MAXIMIZED          # coordenadas de clique estáveis entre execuções
        self.hwnd = int(self.excel.Hwnd)
        self.pid = win32process.GetWindowThreadProcessId(self.hwnd)[1]
        self.logado = False
        self.arquivos = 0
        print(f"  Excel aberto (processo {self.pid}); suplemento: {achados}. "
              f"Aguardando {ESPERA_APOS_ABRIR_EXCEL}s o suplemento carregar...")
        time.sleep(ESPERA_APOS_ABRIR_EXCEL)

    def fechar(self) -> None:
        """Fecha tudo sem salvar e encerra o Excel; se ele não sair, mata o processo (só o deste script)."""
        try:
            for i in range(int(self.excel.Workbooks.Count), 0, -1):
                self.excel.Workbooks(i).Close(SaveChanges=False)
        except Exception:  # noqa: BLE001
            pass
        try:
            _com(self.excel._obj.Quit)
        except Exception:  # noqa: BLE001
            pass
        self.excel = None
        import gc
        gc.collect()                                   # solta as referências COM (senão o Excel não sai)
        for _ in range(10):
            if not _processo_vivo(self.pid):
                return
            time.sleep(1)
        subprocess.run(["taskkill", "/PID", str(self.pid), "/T", "/F"], capture_output=True)
        print(f"  Excel (processo {self.pid}) encerrado à força.")


def _processo_vivo(pid: int) -> bool:
    import win32api
    import win32con
    try:
        h = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION, False, pid)
    except Exception:  # noqa: BLE001 -- processo não existe mais
        return False
    try:
        import win32process
        return win32process.GetExitCodeProcess(h) == 259   # STILL_ACTIVE
    finally:
        win32api.CloseHandle(h)


def _manter_acordado(ligar: bool) -> None:
    """Impede o Windows de suspender ou desligar a tela durante a rodada (o login é por cliques)."""
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if ligar else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flags)


# =============================================================================
# Células-âncora
# =============================================================================
def _classificar_ancora(v) -> str:
    if v is None:
        return "vazio"
    if isinstance(v, str):
        texto = v.strip()
        if not texto:
            return "vazio"                                   # "" -- o Add-in ainda não escreveu nada
        if any(t in texto.lower() for t in TEXTOS_CARREGANDO):
            return "carregando"
        return "erro" if texto.startswith("#") else "ok"
    if isinstance(v, int) and v == ERRO_GETTING_DATA:
        return "carregando"
    if isinstance(v, int) and v < -2146820000:               # outro código de erro do Excel
        return "erro"
    return "ok"


def estado_das_ancoras(pasta_trabalho) -> tuple[dict, list[tuple[int, int]]]:
    """Conta as células-âncora por estado lendo linha/coluna inteira de uma vez (1 chamada COM).
    Devolve também (linha, coluna) das âncoras com erro, para recalcular só elas."""
    ws = pasta_trabalho.Worksheets(1)
    if ws.Cells(1, 1).Value == "TICKER":                          # estático: âncoras na coluna B
        ultima_linha = ws.Cells(ws.Rows.Count, 1).End(-4162).Row   # xlUp
        bruto = ws.Range(ws.Cells(2, 2), ws.Cells(ultima_linha, 2)).Value
        valores = [l[0] for l in bruto] if isinstance(bruto, tuple) else [bruto]
        posicoes = [(2 + i, 2) for i in range(len(valores))]
    else:                                                          # série: âncoras na linha 6, colunas B, D, F...
        ultima_coluna = ws.Cells(2, ws.Columns.Count).End(-4159).Column   # xlToLeft (linha dos tickers)
        bruto = ws.Range(ws.Cells(LINHA_INICIO_DADOS, 2), ws.Cells(LINHA_INICIO_DADOS, ultima_coluna)).Value
        valores = list(bruto[0])[0::2] if isinstance(bruto, tuple) else [bruto]
        posicoes = [(LINHA_INICIO_DADOS, 2 + 2 * i) for i in range(len(valores))]
    contagem = {"total": len(valores), "carregando": 0, "erro": 0, "vazio": 0, "ok": 0}
    com_erro = []
    for v, pos in zip(valores, posicoes):
        estado = _classificar_ancora(v)
        contagem[estado] += 1
        if estado == "erro":
            com_erro.append(pos)
    # Amostra dos valores distintos (para o log: mostra o que o Add-in devolve em cada estado).
    contagem["amostra"] = sorted({repr(v)[:40] for v in valores})[:6]
    return contagem, com_erro


def recalcular_erros(pasta_trabalho, posicoes: list[tuple[int, int]]) -> None:
    """Reescreve a fórmula de cada âncora com erro (força o Add-in a buscar de novo só essas)."""
    ws = pasta_trabalho.Worksheets(1)
    for linha, coluna in posicoes:
        celula = ws.Cells(linha, coluna)
        try:
            celula.Formula2 = celula.Formula2
        except AttributeError:                                     # Excel sem Formula2 (pré-365)
            celula.Formula = celula.Formula


def esperar_calculo(excel, pasta_trabalho, espera_min: float, espera_max: float) -> tuple[dict, list]:
    """Confere as âncoras a cada INTERVALO_CONFERENCIA e volta quando o arquivo está pronto (regra na
    configuração) ou quando `espera_max` estoura."""
    t0 = time.monotonic()
    time.sleep(espera_min)
    anterior, desde = None, time.monotonic()
    estado, com_erro = None, []
    while True:
        decorrido = time.monotonic() - t0
        estado, com_erro = estado_das_ancoras(pasta_trabalho)
        calculando = excel.CalculationState != XL_CALCULATION_DONE
        chave = (estado["carregando"], estado["vazio"], estado["erro"], estado["ok"])
        if chave != anterior:
            anterior, desde = chave, time.monotonic()
        parado = time.monotonic() - desde
        respondeu = estado["ok"] + estado["erro"]
        estabilidade = ESTABILIDADE_VAZIAS if estado["vazio"] else ESTABILIDADE_FINAL
        pronto = not calculando and estado["carregando"] == 0 and respondeu > 0 and parado >= estabilidade
        if pronto or decorrido >= espera_max:
            print(f"\r    fórmulas: {estado['ok']} ok, {estado['erro']} erro, {estado['vazio']} vazias, "
                  f"{estado['carregando']} carregando em {decorrido:.0f}s"
                  + ("" if pronto else " (ESPERA MÁXIMA)") + " " * 10)
            estado["espera_s"] = round(decorrido, 1)
            estado["excel_calculando"] = calculando
            return estado, com_erro
        print(f"\r    carregando: {respondeu}/{estado['total']} responderam, {estado['carregando']} "
              f"carregando ({decorrido:.0f}s) ", end="", flush=True)
        time.sleep(INTERVALO_CONFERENCIA)


# =============================================================================
# Login (pyautogui + win32gui)
# =============================================================================
def _janela_login(pid_excel: int):
    """Janela visível DO PROCESSO DO EXCEL (o suplemento XLL roda dentro dele), que não seja a principal,
    cujo título contém um de TITULOS_JANELA_LOGIN. Restringir ao processo evita pegar o Explorador ou o
    editor com "economatica" no título."""
    import win32gui
    import win32process
    achadas = []

    def _visitar(hwnd, _):
        if (win32gui.IsWindowVisible(hwnd) and win32gui.GetClassName(hwnd) != "XLMAIN"
                and win32process.GetWindowThreadProcessId(hwnd)[1] == pid_excel):
            titulo = win32gui.GetWindowText(hwnd).lower()
            if titulo and "excel" not in titulo and any(t in titulo for t in TITULOS_JANELA_LOGIN):
                achadas.append(hwnd)

    win32gui.EnumWindows(_visitar, None)
    return achadas[0] if achadas else None


def _controles(hwnd) -> list[tuple[int, str, str]]:
    """(hwnd, classe, texto) dos controles filhos -- para achar o botão "Logar" e para diagnóstico."""
    import win32gui
    filhos = []
    win32gui.EnumChildWindows(
        hwnd, lambda h, _: filhos.append((h, win32gui.GetClassName(h), win32gui.GetWindowText(h))), None)
    return filhos


def _focar(hwnd) -> None:
    """Traz a janela para frente. O Windows só deixa quem está em primeiro plano fazer isso: o script
    se liga momentaneamente à fila de entrada da janela da frente (AttachThreadInput)."""
    import win32api
    import win32gui
    import win32process
    if win32gui.GetForegroundWindow() == hwnd:
        return
    frente = win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())[0]
    meu = win32api.GetCurrentThreadId()
    try:
        win32process.AttachThreadInput(meu, frente, True)
    except Exception:  # noqa: BLE001 -- sem janela na frente / mesma thread
        frente = None
    try:
        win32gui.ShowWindow(hwnd, 5)                          # SW_SHOW
        win32gui.SetForegroundWindow(hwnd)
    except Exception:  # noqa: BLE001 -- se o Windows negar, o clique na tela foca do mesmo jeito
        pass
    finally:
        if frente is not None:
            win32process.AttachThreadInput(meu, frente, False)
    time.sleep(0.5)


def _cor(xy: tuple[int, int]) -> int:
    import win32gui
    dc = win32gui.GetDC(0)
    try:
        return win32gui.GetPixel(dc, *xy)
    finally:
        win32gui.ReleaseDC(0, dc)


def _confirmar_login(hwnd) -> str:
    """Aperta "Logar" na janela já preenchida. Devolve como foi feito (para o log)."""
    import pyautogui
    import win32api
    import win32con
    botoes = [h for h, _, texto in _controles(hwnd) if TEXTO_BOTAO_LOGAR in texto.lower().replace("&", "")]
    if botoes:
        win32api.PostMessage(botoes[0], win32con.BM_CLICK, 0, 0)
        return "botão Logar (BM_CLICK)"
    if CLIQUE_BOTAO_LOGAR:
        pyautogui.click(*CLIQUE_BOTAO_LOGAR)
        return f"clique em {CLIQUE_BOTAO_LOGAR}"
    pyautogui.press("enter")
    return "Enter"


def _digitar_credenciais(usuario: str, senha: str) -> str:
    import pyautogui
    if CLIQUES_CAMPO_USUARIO:
        pyautogui.click(*CLIQUES_CAMPO_USUARIO)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.write(usuario, interval=0.03)
    pyautogui.press(TECLA_ENTRE_CAMPOS)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.write(senha, interval=0.03)
    pyautogui.press("enter")
    return "credenciais digitadas + Enter"


def fazer_login(sessao: SessaoExcel, usuario: str = "", senha: str = "") -> bool:
    """Abre o login (cliques/teclas na faixa de opções do Excel) e confirma. True se foi confirmado."""
    import pyautogui
    if LOGIN_MODO == "nenhum":
        return True
    hwnd = _janela_login(sessao.pid)             # pode já estar aberta (o Add-in às vezes pede sozinho)
    cor_antes = None
    if hwnd is None and LOGIN_MODO in ("cliques", "teclas"):
        _focar(sessao.hwnd)
        if LOGIN_MODO == "cliques":
            for i, xy in enumerate(CLIQUES_ABRIR_LOGIN):
                ultimo = i == len(CLIQUES_ABRIR_LOGIN) - 1
                if ultimo and CLIQUE_BOTAO_LOGAR:
                    cor_antes = _cor(CLIQUE_BOTAO_LOGAR)   # o painel de login muda esta cor ao aparecer
                pyautogui.click(*xy)
                if not ultimo:
                    time.sleep(PAUSA_ENTRE_CLIQUES)
        else:
            for tecla in TECLAS_ABRIR_LOGIN:
                pyautogui.press(tecla)
                time.sleep(1)

    # Espera o que aparecer primeiro: uma janela de login do Excel ou o painel (pixel do "Logar" mudou).
    t0 = time.monotonic()
    painel = False
    while hwnd is None and time.monotonic() - t0 < ESPERA_PAINEL_LOGIN:
        hwnd = _janela_login(sessao.pid)
        painel = cor_antes is not None and _cor(CLIQUE_BOTAO_LOGAR) != cor_antes
        if painel:
            break
        time.sleep(0.2)

    if hwnd is None:
        if not (CLIQUE_BOTAO_LOGAR and CREDENCIAIS_SALVAS):
            print(f"    janela de login (título com {TITULOS_JANELA_LOGIN}) não apareceu em "
                  f"{ESPERA_PAINEL_LOGIN}s -- rode com --janelas enquanto ela estiver aberta.")
            return False
        if not painel:
            print(f"    (aviso) não vi o painel de login mudar a tela em {ESPERA_PAINEL_LOGIN}s; clicando "
                  "em 'Logar' mesmo assim.")
        espera_painel = time.monotonic() - t0
        time.sleep(PAUSA_ANTES_LOGAR)
        pyautogui.click(*CLIQUE_BOTAO_LOGAR)
        print(f"    'Logar' clicado (painel apareceu em {espera_painel:.1f}s); aguardando {ESPERA_APOS_LOGIN}s.")
        time.sleep(ESPERA_APOS_LOGIN)
        return True

    import win32gui
    print(f"    janela de login: '{win32gui.GetWindowText(hwnd)}'")
    _focar(hwnd)
    como = _confirmar_login(hwnd) if CREDENCIAIS_SALVAS else _digitar_credenciais(usuario, senha)
    time.sleep(ESPERA_APOS_LOGIN)
    if _janela_login(sessao.pid) == hwnd:
        print(f"    (aviso) a janela de login continua aberta depois de: {como}. Controles dela: "
              f"{[(c, t) for _, c, t in _controles(hwnd) if t]}")
        return False
    print(f"    login confirmado ({como}).")
    return True


def credenciais() -> tuple[str, str]:
    """Só usado se CREDENCIAIS_SALVAS = False."""
    usuario = os.environ.get("ECONOMATICA_USUARIO") or input("Usuário da Economatica: ").strip()
    senha = os.environ.get("ECONOMATICA_SENHA") or getpass.getpass("Senha da Economatica: ")
    return usuario, senha


def calibrar(segundos: int = 60) -> None:
    """Abre o Excel exatamente como a rodada abre (mesma estratégia, maximizado, com uma pasta em branco)
    e mostra a posição do mouse -- aponte para a aba "Economatica" e para o botão "Logar"."""
    import pyautogui
    sessao = SessaoExcel()
    try:
        sessao.excel.Workbooks.Add()
        print(f"Mostrando a posição do mouse por {segundos}s -- aponte para a aba 'Economatica' (e, se "
              "precisar, para o botão de login e para o 'Logar') e anote (x, y).")
        for _ in range(segundos * 2):
            x, y = pyautogui.position()
            print(f"\r  x={x:5d}  y={y:5d}", end="", flush=True)
            time.sleep(0.5)
        print()
    finally:
        sessao.fechar()


def listar_janelas() -> None:
    """Imprime as janelas visíveis com título e seus controles -- para descobrir o título da janela de
    login e o texto do botão (rode com a janela de login aberta na tela)."""
    import win32gui
    janelas = []
    win32gui.EnumWindows(lambda h, _: janelas.append(h) if win32gui.IsWindowVisible(h)
                         and win32gui.GetWindowText(h) else None, None)
    for h in janelas:
        print(f"'{win32gui.GetWindowText(h)}'  [classe {win32gui.GetClassName(h)}]")
        for _, classe, texto in _controles(h):
            if texto:
                print(f"      {classe}: '{texto}'")


# =============================================================================
# Execução
# =============================================================================
def registrar(log: Path, **dados) -> None:
    dados = {"timestamp": datetime.datetime.now().isoformat(timespec="seconds"), **dados}
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(dados, ensure_ascii=False, default=str) + "\n")


def calcular_arquivo(sessao: SessaoExcel, caminho: Path, args, usuario: str, senha: str) -> tuple[str, dict]:
    """Abre, (loga,) calcula, confere e salva ou descarta 1 arquivo. Devolve ("salvo" | "pendente", estado).
    Qualquer exceção sobe para o laço principal, que reinicia o Excel e tenta de novo."""
    excel = sessao.excel
    wb = excel.Workbooks.Open(str(caminho), UpdateLinks=0, ReadOnly=False)
    try:
        time.sleep(ESPERA_APOS_ABRIR_ARQUIVO)
        if not args.sem_login and (not sessao.logado or LOGIN_EM_CADA_ARQUIVO or _janela_login(sessao.pid)):
            sessao.logado = fazer_login(sessao, usuario, senha)
        excel.CalculateFull()
        estado, com_erro = esperar_calculo(excel, wb, args.espera, args.espera_max)
        erros = [estado["erro"]]
        for rodada in range(1, RODADAS_ERRO + 1):
            if not com_erro or estado["carregando"]:
                break
            print(f"    {len(com_erro)} âncora(s) com erro -- recalculando só elas (rodada {rodada}/{RODADAS_ERRO}).")
            recalcular_erros(wb, com_erro)
            estado, com_erro = esperar_calculo(excel, wb, args.espera, args.espera_max)
            erros.append(estado["erro"])
            if erros[-1] >= erros[-2]:
                break                                # erro persistente (termo/ticker sem dado): não insiste
        estado["erros_por_rodada"] = erros
        respondeu = estado["ok"] + estado["erro"]
        if estado["ok"] == 0:
            sessao.logado = False                    # nada válido: a sessão pode ter caído -- loga de novo
        ainda_caindo = len(erros) > RODADAS_ERRO and erros[-1] < erros[-2] and erros[-1] > 0
        motivo = ("ainda carregando" if estado["carregando"] else
                  "nenhuma âncora respondeu" if respondeu == 0 else
                  "erros ainda caindo a cada recálculo" if ainda_caindo else
                  f"mais de {LIMITE_ERRO:.0%} das âncoras com erro" if estado["erro"] > LIMITE_ERRO * estado["total"] else
                  f"mais de {LIMITE_ERRO:.0%} das âncoras vazias" if estado["vazio"] > LIMITE_ERRO * estado["total"] else
                  None)
        if motivo:
            estado["motivo"] = motivo
            return "pendente", estado
        wb.Save()
        return "salvo", estado
    finally:
        wb.Close(SaveChanges=False)


def processar(args) -> None:
    import pyautogui
    pyautogui.FAILSAFE = True
    pasta = Path(args.pasta).resolve()
    arquivos = listar_arquivos(pasta, args.subpasta)
    pendentes = arquivos if args.refazer else [c for c in arquivos if not ja_calculado(c)]
    if args.limite:
        pendentes = pendentes[:args.limite]
    print(f"{len(arquivos)} arquivo(s) em {pasta}; {len(pendentes)} a calcular agora.")
    if not pendentes:
        return
    precisa_credenciais = not CREDENCIAIS_SALVAS and LOGIN_MODO != "nenhum" and not args.sem_login
    usuario, senha = credenciais() if precisa_credenciais else ("", "")
    log = pasta.parent / "automacao_excel.jsonl"
    resumo = {"salvo": 0, "pendente": 0, "falha": 0}
    sessao: SessaoExcel | None = None
    falhas_seguidas = 0
    t0 = time.time()
    _manter_acordado(True)
    try:
        for passada in range(1, PASSADAS + 1):
            if passada > 1:
                pendentes = [c for c in pendentes if not ja_calculado(c)]
                if not pendentes:
                    break
                print(f"\n=== Passada {passada}: tentando de novo {len(pendentes)} arquivo(s) não salvos ===")
                resumo["pendente"] = resumo["falha"] = 0
            for k, caminho in enumerate(pendentes, start=1):
                rel = caminho.relative_to(pasta).as_posix()
                decorrido = time.time() - t0
                print(f"[{k}/{len(pendentes)}] {rel}   ({decorrido / 60:.0f} min, {resumo['salvo']} salvos)")
                for tentativa in range(1, TENTATIVAS_POR_ARQUIVO + 1):
                    try:
                        if sessao is not None and sessao.arquivos >= REINICIAR_EXCEL_A_CADA:
                            print("  reiniciando o Excel (manutenção periódica)...")
                            sessao.fechar()
                            sessao = None
                        if sessao is None:
                            _remover_travas(caminho.parent)
                            sessao = SessaoExcel()
                            sessao.logado = args.sem_login or LOGIN_MODO == "nenhum"
                        resultado, estado = calcular_arquivo(sessao, caminho, args, usuario, senha)
                        sessao.arquivos += 1
                        falhas_seguidas = 0
                        resumo[resultado] += 1
                        if resultado == "salvo":
                            print(f"    salvo ({estado['espera_s']:.0f}s): {estado['ok']} ok, "
                                  f"{estado['erro']} erro, {estado['vazio']} vazias")
                        else:
                            print(f"    NÃO salvo -- {estado['motivo']}. Fica para a próxima passada/execução.")
                        registrar(log, arquivo=rel, resultado=resultado, passada=passada, **estado)
                        break
                    except (KeyboardInterrupt, pyautogui.FailSafeException):
                        raise
                    except Exception as e:  # noqa: BLE001 -- 1 arquivo com problema não derruba a rodada
                        print(f"\n    FALHA (tentativa {tentativa}/{TENTATIVAS_POR_ARQUIVO}): {e}")
                        registrar(log, arquivo=rel, resultado="falha", passada=passada, tentativa=tentativa,
                                  erro=str(e))
                        if sessao is not None:
                            print("    fechando o Excel para recomeçar do zero...")
                            sessao.fechar()
                            sessao = None
                        _remover_travas(caminho.parent)
                        time.sleep(PAUSA_APOS_FALHA)
                else:
                    resumo["falha"] += 1
                    falhas_seguidas += 1
                    print(f"    desisti deste arquivo nesta passada ({TENTATIVAS_POR_ARQUIVO} tentativas).")
                    if falhas_seguidas >= FALHAS_SEGUIDAS_PARA_PAUSA:
                        print(f"  {falhas_seguidas} arquivos seguidos falharam -- pausa de {PAUSA_LONGA}s "
                              "(servidor da Economatica fora? sessão caiu?).")
                        time.sleep(PAUSA_LONGA)
                        falhas_seguidas = 0
                time.sleep(PAUSA_ENTRE_ARQUIVOS)
    except (KeyboardInterrupt, pyautogui.FailSafeException):
        print("\nInterrompido -- o arquivo aberto é fechado SEM salvar.")
    finally:
        if sessao is not None:
            sessao.fechar()
        _manter_acordado(False)
    minutos = (time.time() - t0) / 60
    print(f"\nFim ({minutos:.0f} min): {resumo}. Log: {log}")
    print("Rode de novo para os que faltarem (--listar mostra); depois, a célula de consolidação do notebook.")


def main() -> None:
    p = argparse.ArgumentParser(description="Abre, calcula (Economatica), salva e fecha cada .xlsx de fórmulas.")
    p.add_argument("--pasta", default=str(PASTA_PADRAO), help="pasta raiz (padrão: atributos/ dos demonstrativos)")
    p.add_argument("--subpasta", help="só esta subpasta (ex.: 00_controle)")
    p.add_argument("--limite", type=int, help="calcula no máximo N arquivos nesta execução")
    p.add_argument("--espera", type=float, default=ESPERA_MINIMA, help="espera mínima por arquivo (s)")
    p.add_argument("--espera-max", type=float, default=ESPERA_MAXIMA, help="espera máxima por arquivo (s)")
    p.add_argument("--refazer", action="store_true", help="recalcula também os arquivos que já têm valor")
    p.add_argument("--sem-login", action="store_true", help="não tenta logar (sessão já aberta)")
    p.add_argument("--listar", action="store_true", help="só lista os arquivos e se já foram calculados")
    p.add_argument("--calibrar", action="store_true", help="abre o Excel e mostra a posição do mouse (modo cliques)")
    p.add_argument("--janelas", action="store_true", help="lista as janelas abertas e seus botões (título do login)")
    args = p.parse_args()

    if sys.platform != "win32" and not args.listar:
        raise SystemExit("Este script precisa do Windows com Excel.")
    if args.calibrar:
        calibrar()
        return
    if args.janelas:
        listar_janelas()
        return
    if args.listar:
        pasta = Path(args.pasta).resolve()
        arquivos = listar_arquivos(pasta, args.subpasta)
        feitos = 0
        for c in arquivos:
            calc = ja_calculado(c)
            feitos += calc
            print(f"  {'[x]' if calc else '[ ]'} {c.relative_to(pasta).as_posix()}")
        print(f"{feitos} de {len(arquivos)} já calculados.")
        return
    if LOGIN_MODO == "teclas" and not TECLAS_ABRIR_LOGIN:
        raise SystemExit("LOGIN_MODO = 'teclas' sem TECLAS_ABRIR_LOGIN configuradas (topo do script).")
    if LOGIN_MODO == "cliques" and not CLIQUES_ABRIR_LOGIN:
        raise SystemExit("LOGIN_MODO = 'cliques' sem CLIQUES_ABRIR_LOGIN (use --calibrar para achar as coordenadas).")
    processar(args)


if __name__ == "__main__":
    main()

"""
Texto do 12o argumento (optionals) da formula ECONOMATICA para as variantes consolidado x individual
(decisoes no125 e no131; catalogo, secao 1.6). Definido SO AQUI e importado pelos notebooks que geram
variante:

    _extrair_demonstrativos_financeiros_economatica.ipynb
    _extrair_indicadores_financeiros_economatica.ipynb
    _extrair_indicadores_mercado_economatica.ipynb

OPCIONAL_CONSOLIDADO = "" e o padrao do Add-in (cabecalho "consolid:sim*"), validado com dado real
(decisoes no124/no130): consolidado quando existe; o "*" ja devolve o individual quando a empresa nao
consolida.

OPCIONAL_INDIVIDUAL = '{"jtb.opcconscontr=3"}' pede o balanco INDIVIDUAL ("Consolidado = nao" da plataforma; cabecalho
"consolid:nao"), informado pelo suporte da Economatica (decisao no252): e uma CONSTANTE DE MATRIZ do Excel, entre chaves
e sem aspas por fora -- `argumento_opcional` monta o 12o argumento (texto entre aspas; matriz como esta). Como achar o
opcional de qualquer configuracao: criar a coluna com a configuracao na plataforma (tela de Screening, "Definicao dos
parametros" > "Definicao avancada") e usar "Exportar para Excel Add-In" no menu da coluna; a formula colada no Excel
traz o atributo, o periodo e o opcional exatos (catalogo, secao 1.6). A variante individual entra na base so no
trimestre sem nenhum valor consolidado (`_variantes_economatica.py`). Com None, so a variante consolidada e gerada.
O texto fica gravado em cada .xlsx gerado (celula A6): mudar este valor faz os 3 notebooks regerarem os arquivos da
variante individual.
"""

OPCIONAL_CONSOLIDADO = ""
# no252: resposta do suporte da Economatica -- "Consolidado = nao" (a opcao estrita; "nao*" e outra coisa), como constante
# de matriz. "consolidate=N" e 19 variantes de texto foram ignorados pela funcao (no251).
OPCIONAL_INDIVIDUAL: str | None = '{"jtb.opcconscontr=3"}'


def argumento_opcional(opcional: str) -> str:
    """O 12o argumento da formula: a constante de matriz do Excel (`{"chave=valor"}`) vai como esta; o texto simples
    (`AdjustByCorporateActions=No`), entre aspas (decisoes no100 e no252)."""
    texto = opcional.strip()
    return texto if texto.startswith("{") and texto.endswith("}") else f'"{opcional}"'

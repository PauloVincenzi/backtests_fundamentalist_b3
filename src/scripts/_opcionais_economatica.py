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

OPCIONAL_INDIVIDUAL: o texto que pede o balanco INDIVIDUAL nao e documentado no guia oficial. Para
capturar: no Excel, insira pelo assistente do Add-in (editor da funcao / "Select attribute") um item
contabil -- ex. Net Income de PETR4 -- escolhendo Consolidado = Nao, e copie para OPCIONAL_INDIVIDUAL o
texto que o assistente grava no ultimo argumento da formula (ex. "Chave=Valor", sem as aspas externas).
Enquanto for None, so a variante consolidada e gerada. O texto fica gravado em cada .xlsx gerado (celula
A6): mudar este valor faz os 3 notebooks regerarem os arquivos da variante individual.
"""

OPCIONAL_CONSOLIDADO = ""
OPCIONAL_INDIVIDUAL: str | None = None

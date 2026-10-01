"""
Setor macro (os 10 setores do Estudo B) a partir do cadastro da Economatica
(decisão nº153, detalhada na nº167).

Regra: o `SETOR_ECONOMATICA` decide sempre que diz alguma coisa. Só quando a
Economatica classifica o ticker como "Outros" (ou não classifica) o
`SETOR_NAICS` desempata — sem ele, "Saúde" ficaria vazio (hospitais,
laboratórios e planos de saúde estão todos em "Outros") e saneamento ficaria
fora de "Utilidade Pública". A origem de cada classificação fica registrada
(`economatica`, `naics_em_outros`, `nao_classificado`).

Ressalva (nº153): o setor é estático — o cadastro de hoje aplicado a todo o
histórico, a mesma limitação do cadastro da CVM.
"""
from __future__ import annotations

import pandas as pd

SETORES_MACRO = [
    "Bens Industriais",
    "Comunicações",
    "Consumo Cíclico",
    "Consumo não Cíclico",
    "Financeiro",
    "Materiais Básicos",
    "Petróleo, Gás e Biocombustíveis",
    "Saúde",
    "Tecnologia da Informação",
    "Utilidade Pública",
]
NAO_CLASSIFICADO = "Não Classificado"

SETOR_ECONOMATICA_PARA_MACRO = {
    "Agro e Pesca": "Consumo não Cíclico",
    "Alimentos e Beb": "Consumo não Cíclico",
    "Comércio": "Consumo Cíclico",
    "Construção": "Consumo Cíclico",
    "Eletroeletrônicos": "Consumo Cíclico",
    "Energia Elétrica": "Utilidade Pública",
    "Finanças e Seguros": "Financeiro",
    "Fundos": NAO_CLASSIFICADO,
    "Máquinas Indust": "Bens Industriais",
    "Minerais não Met": "Materiais Básicos",
    "Mineração": "Materiais Básicos",
    "Papel e Celulose": "Materiais Básicos",
    "Petróleo e Gas": "Petróleo, Gás e Biocombustíveis",
    "Química": "Materiais Básicos",
    "Siderur & Metalur": "Materiais Básicos",
    "Software e Dados": "Tecnologia da Informação",
    "Telecomunicações": "Comunicações",
    "Textil": "Consumo Cíclico",
    "Transporte Serviç": "Bens Industriais",
    "Veiculos e peças": "Bens Industriais",
}

# Só para tickers que a Economatica classifica como "Outros" ou deixa sem setor.
NAICS_EM_OUTROS_PARA_MACRO = {
    "Administração de empresas e empreendimentos": NAO_CLASSIFICADO,   # holdings, como na era CVM
    "Outras outras indústrias": NAO_CLASSIFICADO,
    "Outros serviços (exceto administração pública)": NAO_CLASSIFICADO,
    "Locadora de imóveis": "Financeiro",
    "Atividades relacionadas a imóveis": "Financeiro",
    "Água, esgoto e outros sistemas": "Utilidade Pública",
    "Escola de ensino superior": "Consumo Cíclico",
    "Outros tipos de escolas": "Consumo Cíclico",
    "Educacão": "Consumo Cíclico",
    "Serviços de apoio à educação": "Consumo Cíclico",
    "Laboratório de exames médicos": "Saúde",
    "Outros serviços ambulatoriais de saúde": "Saúde",
    "Serviços ambulatoriais de saúde": "Saúde",
    "Hospital": "Saúde",
    "Consultório odontológico": "Saúde",
    "Indústria de equipamentos e materiais para uso médico": "Saúde",
    "Pesquisa científica": "Saúde",
    "Indústria de produtos de plástico": "Materiais Básicos",
    "Indústria de produtos de madeira compensada e afins": "Materiais Básicos",
    "Outras indústrias de artigos de madeira": "Materiais Básicos",
    "Consultoria administrativa, científica e técnica": "Bens Industriais",
    "Serviços de apoio a empresas": "Bens Industriais",
    "Impressão e atividades auxiliares": "Bens Industriais",
    "Serviços de engenharia e arquitetura": "Bens Industriais",
    "Indústria de produtos de borracha": "Bens Industriais",
    "Couriers e serviço de entrega": "Bens Industriais",
    "Serviços de locação e leasing": "Bens Industriais",
    "Locação de equipamentos para indústria e comércio": "Bens Industriais",
    "Concerto e manutenção de equipamentos (exceto eletrônicos e de precisão)": "Bens Industriais",
    "Locadora de automóveis": "Consumo Cíclico",
    "Editoras de jornais, revistas, livros e similares": "Consumo Cíclico",
    "Indústria de móveis e afins": "Consumo Cíclico",
    "Outros serviços de apoio": "Consumo Cíclico",
    "Hotel, motel ou similar": "Consumo Cíclico",
    "Outras indústrias": "Consumo Cíclico",
    "Apresentações artísticas": "Consumo Cíclico",
    "Outras indústrias da recreação": "Consumo Cíclico",
    "Restaurantes e outros lugares para comer": "Consumo Cíclico",
    "Manufatura de outros artigos de couro e afins": "Consumo Cíclico",
    "Curtumes": "Consumo Cíclico",
    "Indústria de fumo": "Consumo não Cíclico",
    "TV a cabo": "Comunicações",
    "Informação": "Comunicações",
}


def classificar(setor_economatica, setor_naics) -> tuple[str, str]:
    """(setor macro, origem) de um ticker."""
    if isinstance(setor_economatica, str) and setor_economatica in SETOR_ECONOMATICA_PARA_MACRO:
        return SETOR_ECONOMATICA_PARA_MACRO[setor_economatica], "economatica"
    if setor_economatica in (None, "Outros") or not isinstance(setor_economatica, str):
        if isinstance(setor_naics, str) and setor_naics in NAICS_EM_OUTROS_PARA_MACRO:
            macro = NAICS_EM_OUTROS_PARA_MACRO[setor_naics]
            return macro, ("naics_em_outros" if macro != NAO_CLASSIFICADO else "nao_classificado")
    return NAO_CLASSIFICADO, "nao_classificado"


def tabela_setores(cadastro: pd.DataFrame) -> pd.DataFrame:
    """
    `cadastro`: 1 linha por ticker com `TICKER`, `SETOR_ECONOMATICA`,
    `SETOR_NAICS`. Devolve `TICKER`, `SETOR_MACRO`, `ORIGEM_SETOR`,
    `SETOR_ECONOMATICA` e `SETOR_NAICS` (este só informativo).
    """
    pares = [classificar(e, n) for e, n in zip(cadastro["SETOR_ECONOMATICA"], cadastro["SETOR_NAICS"])]
    saida = cadastro[["TICKER", "SETOR_ECONOMATICA", "SETOR_NAICS"]].copy()
    saida["SETOR_MACRO"] = [p[0] for p in pares]
    saida["ORIGEM_SETOR"] = [p[1] for p in pares]
    return saida

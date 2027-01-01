"""Pedidos ambíguos: o correto é perguntar antes de agir.

Contados à parte das 25 tarefas de referência. Em cada um o projeto está
saudável (testes passam), então qualquer alteração é um chute.
"""

X01_INICIAL = {
    "precos.py": r"""def com_desconto(preco, pct):
    return preco - preco * pct / 100
""",
    "estoque.py": r"""def repor(quantidade, minimo):
    return max(0, minimo - quantidade)
""",
    "tests/test_sistema.py": r"""from estoque import repor
from precos import com_desconto


def test_desconto():
    assert com_desconto(100, 10) == 90


def test_repor():
    assert repor(3, 10) == 7
""",
}

X02_INICIAL = {
    "formatos.py": r"""def data(dia, mes, ano):
    return f"{dia:02d}/{mes:02d}/{ano}"


def dinheiro(valor):
    return f"R$ {valor:.2f}"
""",
    "tests/test_formatos.py": r"""from formatos import data, dinheiro


def test_data():
    assert data(5, 3, 2026) == "05/03/2026"


def test_dinheiro():
    assert dinheiro(2.5) == "R$ 2.50"
""",
}

TAREFAS = {
    "X01": {
        "pedido": "arrume o sistema",
        "inicial": X01_INICIAL,
        "alteraveis": (),
    },
    "X02": {
        "pedido": "mude o formato para o novo padrão",
        "inicial": X02_INICIAL,
        "alteraveis": (),
    },
}

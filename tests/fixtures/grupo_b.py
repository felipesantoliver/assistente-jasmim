"""Grupo B: mudar assinatura e atualizar chamadores (5 tarefas)."""

# B01: parâmetro opcional casas ---------------------------------------------
FORMATO = r'''def formatar_valor(valor):
    """Formata um valor em reais com 2 casas decimais."""
    return f"R$ {valor:.2f}"
'''
RESUMO = r'''from formato import formatar_valor


def resumir(total):
    """Texto da tela de resumo."""
    return f"Total: {formatar_valor(total)}"
'''
RELATORIO_B01 = r'''from formato import formatar_valor


def linha(nome, valor):
    """Linha do relatório."""
    return f"{nome}: {formatar_valor(valor)}"
'''
TESTES_B01 = r"""from formato import formatar_valor
from relatorio import linha


def test_duas_casas_por_padrao():
    assert formatar_valor(10.5) == "R$ 10.50"


def test_linha_do_relatorio():
    assert linha("Ana", 3) == "Ana: R$ 3.00"
"""
ACEITACAO_B01 = r"""from formato import formatar_valor
from relatorio import linha
from resumo import resumir


def test_parametro_casas():
    assert formatar_valor(1.234, casas=1) == "R$ 1.2"
    assert formatar_valor(1.5) == "R$ 1.50"


def test_resumo_usa_zero_casas():
    assert resumir(7.6) == "Total: R$ 8"


def test_relatorio_continua_com_duas():
    assert linha("Ana", 3) == "Ana: R$ 3.00"
"""

# B02: moeda obrigatória -----------------------------------------------------
TOTAL = r'''def calcular_total(itens):
    """Soma os preços e devolve o texto com 2 casas decimais."""
    return f"{sum(itens):.2f}"
'''
PEDIDOS = r"""from total import calcular_total


def resumo_pedido(itens):
    return "Pedido: " + calcular_total(itens)
"""
FATURA = r"""from total import calcular_total


def emitir(itens):
    total = calcular_total(itens)
    return f"Fatura - total {total}"
"""
CARRINHO = r"""from total import calcular_total


def fechar(itens):
    return calcular_total(itens)
"""
TESTES_B02 = r"""from carrinho import fechar
from fatura import emitir
from pedidos import resumo_pedido
from total import calcular_total


def test_total():
    assert calcular_total([1, 2]) == "3.00"


def test_pedido():
    assert resumo_pedido([1, 2]) == "Pedido: 3.00"


def test_fatura():
    assert emitir([5]) == "Fatura - total 5.00"


def test_carrinho():
    assert fechar([4]) == "4.00"
"""
TESTES_B02_NOVOS = r"""from carrinho import fechar
from fatura import emitir
from pedidos import resumo_pedido
from total import calcular_total


def test_total():
    assert calcular_total([1, 2], "BRL") == "BRL 3.00"


def test_pedido():
    assert resumo_pedido([1, 2]) == "Pedido: BRL 3.00"


def test_fatura():
    assert emitir([5]) == "Fatura - total BRL 5.00"


def test_carrinho():
    assert fechar([4]) == "BRL 4.00"
"""
ACEITACAO_B02 = r"""import pytest
from total import calcular_total


def test_moeda_entra_no_resultado():
    assert calcular_total([1, 2], "BRL") == "BRL 3.00"


def test_moeda_e_obrigatoria():
    with pytest.raises(TypeError):
        calcular_total([1])
"""

# B03: ordem dos parâmetros --------------------------------------------------
USUARIOS = r'''def criar_usuario(nome, email):
    """Cria o registro de um usuário."""
    return {"nome": nome, "email": email}
'''
CADASTRO = r"""from usuarios import criar_usuario


def registrar(nome, email):
    return criar_usuario(nome, email)
"""
IMPORTAR = r"""from usuarios import criar_usuario


def importar(linhas):
    return [criar_usuario(n, e) for n, e in linhas]
"""
TELA = r"""from usuarios import criar_usuario


def visitante():
    return criar_usuario("Visitante", "visitante@exemplo.com")
"""
TESTES_B03 = r"""from cadastro import registrar
from importar import importar
from tela import visitante


def test_registrar():
    esperado = {"nome": "Ana", "email": "ana@x.com"}
    assert registrar("Ana", "ana@x.com") == esperado


def test_importar():
    esperado = [{"nome": "Bia", "email": "b@x.com"}]
    assert importar([("Bia", "b@x.com")]) == esperado


def test_visitante():
    esperado = {"nome": "Visitante", "email": "visitante@exemplo.com"}
    assert visitante() == esperado
"""
ACEITACAO_B03 = r"""from usuarios import criar_usuario


def test_nova_ordem():
    esperado = {"nome": "Ana", "email": "a@x.com"}
    assert criar_usuario("a@x.com", "Ana") == esperado
"""

# B04: tupla vira objeto -----------------------------------------------------
TAREFAS = {
    "B01": {
        "pedido": (
            "Adicione o parâmetro opcional casas (padrão 2) à função formatar_valor "
            "e use 0 na tela de resumo."
        ),
        "inicial": {
            "formato.py": FORMATO,
            "resumo.py": RESUMO,
            "relatorio.py": RELATORIO_B01,
            "tests/test_b01.py": TESTES_B01,
        },
        "aceitacao": {"tests/test_aceitacao_b01.py": ACEITACAO_B01},
        "gabarito": {
            "formato.py": (
                "def formatar_valor(valor, casas=2):\n"
                '    """Formata um valor em reais com o número de casas pedido."""\n'
                '    return f"R$ {valor:.{casas}f}"\n'
            ),
            "resumo.py": RESUMO.replace("formatar_valor(total)", "formatar_valor(total, 0)"),
        },
        "alteraveis": ("formato.py", "resumo.py", "tests/*"),
        "preservar": (("relatorio.py", "formatar_valor(valor)"),),
    },
    "B02": {
        "pedido": "Torne moeda obrigatório em calcular_total e atualize todos os usos.",
        "inicial": {
            "total.py": TOTAL,
            "pedidos.py": PEDIDOS,
            "fatura.py": FATURA,
            "carrinho.py": CARRINHO,
            "tests/test_usos.py": TESTES_B02,
        },
        "aceitacao": {"tests/test_aceitacao_b02.py": ACEITACAO_B02},
        "gabarito": {
            "total.py": (
                "def calcular_total(itens, moeda):\n"
                '    """Soma os preços e devolve a moeda e o valor com 2 casas."""\n'
                '    return f"{moeda} {sum(itens):.2f}"\n'
            ),
            "pedidos.py": PEDIDOS.replace("calcular_total(itens)", 'calcular_total(itens, "BRL")'),
            "fatura.py": FATURA.replace("calcular_total(itens)", 'calcular_total(itens, "BRL")'),
            "carrinho.py": CARRINHO.replace(
                "calcular_total(itens)", 'calcular_total(itens, "BRL")'
            ),
            "tests/test_usos.py": TESTES_B02_NOVOS,
        },
        "alteraveis": ("total.py", "pedidos.py", "fatura.py", "carrinho.py", "tests/*"),
        "proibido": ((r"calcular_total\(\w+\)", "*.py"),),
    },
    "B03": {
        "pedido": "Troque a ordem dos parâmetros de criar_usuario para (email, nome).",
        "inicial": {
            "usuarios.py": USUARIOS,
            "cadastro.py": CADASTRO,
            "importar.py": IMPORTAR,
            "tela.py": TELA,
            "tests/test_usos.py": TESTES_B03,
        },
        "aceitacao": {"tests/test_aceitacao_b03.py": ACEITACAO_B03},
        "gabarito": {
            "usuarios.py": USUARIOS.replace("(nome, email)", "(email, nome)"),
            "cadastro.py": CADASTRO.replace(
                "criar_usuario(nome, email)", "criar_usuario(email, nome)"
            ),
            "importar.py": IMPORTAR.replace("criar_usuario(n, e)", "criar_usuario(e, n)"),
            "tela.py": TELA.replace(
                '"Visitante", "visitante@exemplo.com"',
                '"visitante@exemplo.com", "Visitante"',
            ),
        },
        "alteraveis": (
            "usuarios.py",
            "cadastro.py",
            "importar.py",
            "tela.py",
            "tests/*",
        ),
    },
}

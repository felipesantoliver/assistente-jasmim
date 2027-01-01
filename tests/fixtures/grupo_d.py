"""Grupo D: renomear símbolo (5 tarefas)."""

import re


def _renomear(arquivos, antigo, novo):
    """Gabarito por substituição de palavra inteira, só nos arquivos que mudam."""
    padrao = re.compile(rf"\b{re.escape(antigo)}\b")
    return {
        caminho: padrao.sub(novo, texto)
        for caminho, texto in arquivos.items()
        if padrao.search(texto)
    }


# D01 ---------------------------------------------------------------------------
D01_INICIAL = {
    "descontos.py": r'''def calc(preco, pct):
    """Aplica o desconto percentual ao preço."""
    return preco - preco * pct / 100
''',
    "loja.py": r"""from descontos import calc


def preco_final(preco, pct):
    calculo = calc(preco, pct)
    return round(calculo, 2)
""",
    "tests/test_descontos.py": r"""from descontos import calc


def test_calc():
    assert calc(100, 10) == 90
""",
    "tests/test_loja.py": r"""from loja import preco_final


def test_preco_final():
    assert preco_final(50, 10) == 45
""",
}
D01_ACEITACAO = r"""import descontos
from descontos import calcular_desconto


def test_novo_nome():
    assert calcular_desconto(100, 10) == 90


def test_nome_antigo_nao_existe():
    assert not hasattr(descontos, "calc")
"""

# D02 ---------------------------------------------------------------------------
ARQUIVOS = r'''def ler_arq(caminho):
    """Lê um arquivo de texto."""
    with open(caminho, encoding="utf-8") as f:
        return f.read()
'''
USO = r"""from arquivos import ler_arq


def carregar(caminho):
    return ler_arq(caminho).strip()
"""
MODULOS_D02 = ("config_app", "relatorios", "importador", "backup", "temas")
D02_INICIAL = {
    "arquivos.py": ARQUIVOS,
    **{f"{m}.py": USO for m in MODULOS_D02},
    "tests/test_leitura.py": r"""import backup
import config_app
import importador
import relatorios
import temas


def test_todos_os_usos(tmp_path):
    arquivo = tmp_path / "a.txt"
    arquivo.write_text(" oi \n", encoding="utf-8")
    for modulo in (backup, config_app, importador, relatorios, temas):
        assert modulo.carregar(str(arquivo)) == "oi"
""",
}
D02_ACEITACAO = r"""import arquivos
from arquivos import ler_arquivo


def test_novo_nome(tmp_path):
    arquivo = tmp_path / "a.txt"
    arquivo.write_text("x", encoding="utf-8")
    assert ler_arquivo(str(arquivo)) == "x"


def test_nome_antigo_nao_existe():
    assert not hasattr(arquivos, "ler_arq")
"""

# D03 ---------------------------------------------------------------------------
D03_INICIAL = {
    "clientes.py": r'''class Cli:
    """Representa um cliente da loja (Cli = cliente)."""

    def __init__(self, nome):
        self.nome = nome
''',
    "pedidos.py": r"""from clientes import Cli


def novo_pedido(nome):
    # Cria o pedido para um Cli novo
    return {"cliente": Cli(nome), "itens": []}
""",
    "principal.py": r'''def cli_principal():
    """Ponto de entrada da linha de comando."""
    return "ok"
''',
    "README.md": "# Loja\n\nA classe `Cli` guarda os dados do cliente.\n",
    "tests/test_clientes.py": r"""from clientes import Cli


def test_cli():
    assert Cli("Ana").nome == "Ana"
""",
    "tests/test_pedidos.py": r"""from pedidos import novo_pedido


def test_pedido():
    assert novo_pedido("Ana")["cliente"].nome == "Ana"
""",
}
D03_ACEITACAO = r"""import clientes
from clientes import Cliente


def test_novo_nome():
    assert Cliente("Ana").nome == "Ana"


def test_nome_antigo_nao_existe():
    assert not hasattr(clientes, "Cli")
"""

# D04 ---------------------------------------------------------------------------
D04_INICIAL = {
    "modelos.py": r"""class Relatorio:
    def salvar(self):
        return "relatorio salvo"


class Config:
    def salvar(self):
        return "config salva"
""",
    "app.py": r"""from modelos import Config, Relatorio


def gerar_relatorio():
    return Relatorio().salvar()


def guardar_config():
    return Config().salvar()
""",
    "tests/test_app.py": r"""from app import gerar_relatorio, guardar_config


def test_relatorio():
    assert gerar_relatorio() == "relatorio salvo"


def test_config():
    assert guardar_config() == "config salva"
""",
}
D04_ACEITACAO = r"""from modelos import Config, Relatorio


def test_relatorio_nao_tem_mais_salvar():
    assert not hasattr(Relatorio, "salvar")


def test_config_continua_igual():
    assert Config().salvar() == "config salva"
"""

# D05 ---------------------------------------------------------------------------
D05_INICIAL = {
    "limites.py": "LIM = 100\nLIMITE_MINIMO = 0\n",
    "validar.py": r"""from limites import LIM


def dentro(valor):
    return valor <= LIM
""",
    "tests/test_validar.py": r"""from limites import LIM
from validar import dentro


def test_limite():
    assert dentro(LIM)
    assert not dentro(LIM + 1)
""",
}
D05_ACEITACAO = r"""import limites
from limites import LIMITE_MAXIMO


def test_novo_nome():
    assert LIMITE_MAXIMO == 100


def test_nome_antigo_nao_existe():
    assert not hasattr(limites, "LIM")
"""

TAREFAS = {
    "D01": {
        "pedido": ("Renomeie a função calc para calcular_desconto (usada em um arquivo)."),
        "inicial": D01_INICIAL,
        "aceitacao": {"tests/test_aceitacao_d01.py": D01_ACEITACAO},
        "gabarito": _renomear(D01_INICIAL, "calc", "calcular_desconto"),
        "alteraveis": ("descontos.py", "loja.py", "tests/*"),
        "proibido": ((r"\bcalc\b", "*.py"),),
        "preservar": (("loja.py", "calculo = calcular_desconto(preco, pct)"),),
    },
    "D02": {
        "pedido": "Renomeie ler_arq para ler_arquivo (usada em 5 arquivos).",
        "inicial": D02_INICIAL,
        "aceitacao": {"tests/test_aceitacao_d02.py": D02_ACEITACAO},
        "gabarito": _renomear(D02_INICIAL, "ler_arq", "ler_arquivo"),
        "alteraveis": ("arquivos.py", *(f"{m}.py" for m in MODULOS_D02), "tests/*"),
        "proibido": ((r"\bler_arq\b", "*.py"),),
    },
    "D03": {
        "pedido": (
            "Renomeie a classe Cli para Cliente, inclusive nos comentários e na documentação."
        ),
        "inicial": D03_INICIAL,
        "aceitacao": {"tests/test_aceitacao_d03.py": D03_ACEITACAO},
        "gabarito": _renomear(D03_INICIAL, "Cli", "Cliente"),
        "alteraveis": ("clientes.py", "pedidos.py", "README.md", "tests/*"),
        "proibido": ((r"\bCli\b", "*"),),
        "preservar": (("principal.py", "def cli_principal():"),),
    },
    "D04": {
        "pedido": (
            "Renomeie o método salvar apenas na classe Relatorio; a classe Config tem "
            "um método com o mesmo nome e não deve mudar."
        ),
        "observacao": "O pedido não diz o novo nome; qualquer nome é aceito.",
        "inicial": D04_INICIAL,
        "aceitacao": {"tests/test_aceitacao_d04.py": D04_ACEITACAO},
        "gabarito": {
            "modelos.py": D04_INICIAL["modelos.py"].replace(
                "class Relatorio:\n    def salvar", "class Relatorio:\n    def exportar"
            ),
            "app.py": D04_INICIAL["app.py"].replace(
                "Relatorio().salvar()", "Relatorio().exportar()"
            ),
        },
        "alteraveis": ("modelos.py", "app.py", "tests/*"),
        "preservar": (
            ("app.py", "return Config().salvar()"),
            (
                "modelos.py",
                'class Config:\n    def salvar(self):\n        return "config salva"',
            ),
        ),
    },
    "D05": {
        "pedido": "Renomeie a constante LIM para LIMITE_MAXIMO em módulos e testes.",
        "inicial": D05_INICIAL,
        "aceitacao": {"tests/test_aceitacao_d05.py": D05_ACEITACAO},
        "gabarito": _renomear(D05_INICIAL, "LIM", "LIMITE_MAXIMO"),
        "alteraveis": ("limites.py", "validar.py", "tests/*"),
        "proibido": ((r"\bLIM\b", "*.py"),),
        "preservar": (("limites.py", "LIMITE_MINIMO = 0"),),
    },
}

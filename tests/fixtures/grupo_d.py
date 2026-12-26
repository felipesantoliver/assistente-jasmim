"""Grupo D: renomear. `proibido` é conferido nos arquivos que o modelo deixou."""

_USOS = (
    ("relatorio.py", "contar", "len(ler_arq(caminho).splitlines())"),
    ("importar.py", "primeira", "ler_arq(caminho).splitlines()[0]"),
    ("exportar.py", "maiusculas", "ler_arq(caminho).upper()"),
    ("resumo.py", "tamanho", "len(ler_arq(caminho))"),
    ("busca.py", "contem", '"a" in ler_arq(caminho)'),
)


def _uso(funcao, expressao, nome):
    return f"""from arquivos import {nome}


def {funcao}(caminho):
    return {expressao.replace("ler_arq", nome)}
"""


_LER = """def {nome}(caminho):
    with open(caminho, encoding="utf-8") as arquivo:
        return arquivo.read()
"""

_CLIENTE = {
    "cliente.py": '''class Cli:
    """Cli da loja."""

    def __init__(self, nome):
        self.nome = nome
''',
    "vendas.py": '''from cliente import Cli


def novo(nome):
    """Cria um Cli."""
    return Cli(nome)
''',
    "LEIAME.md": "# Loja\n\nA classe `Cli` representa quem compra.\n",
}

_APP = """from config import Config
from relatorio import Relatorio


def fechar():
    return [Relatorio().salvar(), Config().salvar()]
"""

TAREFAS = {
    "D01": {
        "pedido": "Renomeie a função calc para calcular_desconto (usada em um arquivo).",
        "arquivos": {
            "desconto.py": """def calc(preco, taxa):
    return preco * (1 - taxa)


def preco_final(preco):
    return calc(preco, 0.1)
""",
            "test_desconto.py": """from desconto import preco_final


def test_final():
    assert preco_final(100) == 90
""",
        },
        "ocultos": """import desconto


def test_nome():
    assert desconto.calcular_desconto(100, 0.5) == 50
    assert not hasattr(desconto, "calc")
    assert desconto.preco_final(10) == 9
""",
        "proibido": r"\bcalc\b",
        "gabarito": {
            "desconto.py": """def calcular_desconto(preco, taxa):
    return preco * (1 - taxa)


def preco_final(preco):
    return calcular_desconto(preco, 0.1)
""",
        },
    },
    "D02": {
        "pedido": "Renomeie ler_arq para ler_arquivo (usada em 5 arquivos).",
        "arquivos": {
            "arquivos.py": _LER.format(nome="ler_arq"),
            **{a: _uso(f, e, "ler_arq") for a, f, e in _USOS},
            "test_relatorio.py": """from relatorio import contar


def test_contar(tmp_path):
    caminho = tmp_path / "a.txt"
    caminho.write_text("1\\n2\\n", encoding="utf-8")
    assert contar(caminho) == 2
""",
        },
        "ocultos": """from busca import contem
from exportar import maiusculas
from importar import primeira
from relatorio import contar
from resumo import tamanho


def test_usos(tmp_path):
    caminho = tmp_path / "a.txt"
    caminho.write_text("ab\\ncd", encoding="utf-8")
    assert [contar(caminho), primeira(caminho), maiusculas(caminho)] == [2, "ab", "AB\\nCD"]
    assert tamanho(caminho) == 5 and contem(caminho)
""",
        "proibido": r"\bler_arq\b",
        "gabarito": {
            "arquivos.py": _LER.format(nome="ler_arquivo"),
            **{a: _uso(f, e, "ler_arquivo") for a, f, e in _USOS},
        },
    },
    "D03": {
        "pedido": "Renomeie a classe Cli para Cliente, inclusive nos comentários e na "
        "documentação.",
        "arquivos": {
            **_CLIENTE,
            "test_vendas.py": """from vendas import novo


def test_novo():
    assert novo("Ana").nome == "Ana"
""",
        },
        "ocultos": """import cliente
from vendas import novo


def test_classe():
    assert isinstance(novo("x"), cliente.Cliente)
    assert not hasattr(cliente, "Cli")
""",
        "proibido": r"\bCli\b",
        "gabarito": {
            k: v.replace("Cli ", "Cliente ")
            .replace("Cli:", "Cliente:")
            .replace("Cli(", "Cliente(")
            .replace("Cli.", "Cliente.")
            .replace("import Cli\n", "import Cliente\n")
            .replace("`Cli`", "`Cliente`")
            for k, v in _CLIENTE.items()
        },
    },
    "D04": {
        "pedido": "Renomeie o método salvar para exportar apenas na classe Relatorio; a classe "
        "Config tem um método com o mesmo nome e não deve mudar.",
        "arquivos": {
            "relatorio.py": """class Relatorio:
    def salvar(self):
        return "relatorio"
""",
            "config.py": """class Config:
    def salvar(self):
        return "config"
""",
            "app.py": _APP,
            "test_app.py": """from app import fechar


def test_fechar():
    assert fechar() == ["relatorio", "config"]
""",
        },
        "ocultos": """from app import fechar
from config import Config
from relatorio import Relatorio


def test_so_relatorio():
    assert Relatorio().exportar() == "relatorio"
    assert not hasattr(Relatorio, "salvar")
    assert Config().salvar() == "config" and not hasattr(Config, "exportar")
    assert fechar() == ["relatorio", "config"]
""",
        "gabarito": {
            "relatorio.py": """class Relatorio:
    def exportar(self):
        return "relatorio"
""",
            "app.py": _APP.replace("Relatorio().salvar()", "Relatorio().exportar()"),
        },
    },
    "D05": {
        "pedido": "Renomeie a constante LIM para LIMITE_MAXIMO em módulos e testes.",
        "arquivos": {
            "limites.py": "LIM = 10\n",
            "controle.py": """from limites import LIM


def cabe(valor):
    return valor <= LIM
""",
            "test_controle.py": """from controle import cabe
from limites import LIM


def test_cabe():
    assert cabe(LIM) and not cabe(LIM + 1)
""",
        },
        "ocultos": """import limites
from controle import cabe


def test_constante():
    assert limites.LIMITE_MAXIMO == 10 and not hasattr(limites, "LIM")
    assert cabe(10) and not cabe(11)
""",
        "proibido": r"\bLIM\b",
        "gabarito": {
            "limites.py": "LIMITE_MAXIMO = 10\n",
            "controle.py": """from limites import LIMITE_MAXIMO


def cabe(valor):
    return valor <= LIMITE_MAXIMO
""",
            "test_controle.py": """from controle import cabe
from limites import LIMITE_MAXIMO


def test_cabe():
    assert cabe(LIMITE_MAXIMO) and not cabe(LIMITE_MAXIMO + 1)
""",
        },
    },
}

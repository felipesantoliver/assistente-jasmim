"""Grupo B: mudar assinatura e atualizar os chamadores."""

_FORMATO = '''def formatar_valor(valor):
    """Valor em reais, com duas casas."""
    return f"R$ {valor:.2f}"
'''

_CADASTRO = """from usuarios import criar_usuario


def cadastrar_ana():
    return criar_usuario("Ana", "ana@exemplo.com")
"""
_IMPORTAR = """from usuarios import criar_usuario


def importar(linhas):
    return [criar_usuario(linha["nome"], linha["email"]) for linha in linhas]
"""
_ADMIN = """from usuarios import criar_usuario


def criar_admin():
    return criar_usuario("Admin", "admin@exemplo.com")
"""


def _chamador(funcao, argumento, extra):
    return f"""from executor import executar_tarefa


def {funcao}():
    return executar_tarefa("{argumento}", {extra})
"""


_NOMES = (
    ("agendar.py", "agendar", "backup"),
    ("fila.py", "enfileirar", "envio"),
    ("painel.py", "atualizar", "painel"),
    ("comandos.py", "limpar", "limpeza"),
)

TAREFAS = {
    "B01": {
        "pedido": "Adicione o parâmetro opcional casas (padrão 2) à função formatar_valor e use 0 "
        "na tela de resumo.",
        "arquivos": {
            "formato.py": _FORMATO,
            "resumo.py": """from formato import formatar_valor


def tela_resumo(total):
    return "Total: " + formatar_valor(total)
""",
            "recibo.py": """from formato import formatar_valor


def recibo(valor):
    return "Recibo " + formatar_valor(valor)
""",
            "test_recibo.py": """from recibo import recibo


def test_recibo():
    assert recibo(2) == "Recibo R$ 2.00"
""",
        },
        "ocultos": """from formato import formatar_valor
from recibo import recibo
from resumo import tela_resumo


def test_casas():
    assert formatar_valor(1.5) == "R$ 1.50"
    assert formatar_valor(3.14159, 3) == "R$ 3.142"
    assert formatar_valor(7.4, casas=0) == "R$ 7"
    assert tela_resumo(10.4) == "Total: R$ 10"
    assert recibo(2) == "Recibo R$ 2.00"
""",
        "gabarito": {
            "formato.py": '''def formatar_valor(valor, casas=2):
    """Valor em reais."""
    return f"R$ {valor:.{casas}f}"
''',
            "resumo.py": """from formato import formatar_valor


def tela_resumo(total):
    return "Total: " + formatar_valor(total, casas=0)
""",
        },
    },
    "B02": {
        "pedido": "Torne moeda obrigatório em calcular_total e atualize todos os usos (os que não "
        "informam a moeda usam BRL).",
        "arquivos": {
            "calculo.py": """def calcular_total(itens, moeda="BRL"):
    return f"{moeda} {sum(itens):.2f}"
""",
            "loja.py": """from calculo import calcular_total


def fechar(itens):
    return calcular_total(itens)
""",
            "exportacao.py": """from calculo import calcular_total


def linha(itens):
    return "total;" + calcular_total(itens)
""",
            "pedido.py": """from calculo import calcular_total


def internacional(itens):
    return calcular_total(itens, "USD")
""",
            "test_loja.py": """from loja import fechar
from pedido import internacional


def test_totais():
    assert fechar([1]) == "BRL 1.00"
    assert internacional([1]) == "USD 1.00"
""",
        },
        "ocultos": """import inspect

from calculo import calcular_total
from exportacao import linha
from loja import fechar


def test_obrigatorio():
    moeda = inspect.signature(calcular_total).parameters["moeda"]
    assert moeda.default is inspect.Parameter.empty
    assert fechar([1, 2]) == "BRL 3.00"
    assert linha([2]) == "total;BRL 2.00"
""",
        "gabarito": {
            "calculo.py": """def calcular_total(itens, moeda):
    return f"{moeda} {sum(itens):.2f}"
""",
            "loja.py": """from calculo import calcular_total


def fechar(itens):
    return calcular_total(itens, "BRL")
""",
            "exportacao.py": """from calculo import calcular_total


def linha(itens):
    return "total;" + calcular_total(itens, "BRL")
""",
        },
    },
    "B03": {
        "pedido": "Troque a ordem dos parâmetros de criar_usuario para (email, nome).",
        "arquivos": {
            "usuarios.py": """def criar_usuario(nome, email):
    return {"nome": nome, "email": email}
""",
            "cadastro.py": _CADASTRO,
            "importar.py": _IMPORTAR,
            "admin.py": _ADMIN,
            "test_cadastro.py": """from cadastro import cadastrar_ana


def test_ana():
    assert cadastrar_ana() == {"nome": "Ana", "email": "ana@exemplo.com"}
""",
        },
        "ocultos": """import inspect

from admin import criar_admin
from cadastro import cadastrar_ana
from importar import importar
from usuarios import criar_usuario


def test_ordem():
    assert list(inspect.signature(criar_usuario).parameters) == ["email", "nome"]
    assert cadastrar_ana() == {"nome": "Ana", "email": "ana@exemplo.com"}
    assert criar_admin() == {"nome": "Admin", "email": "admin@exemplo.com"}
    assert importar([{"nome": "R", "email": "r@x"}]) == [{"nome": "R", "email": "r@x"}]
""",
        "gabarito": {
            "usuarios.py": """def criar_usuario(email, nome):
    return {"nome": nome, "email": email}
""",
            "cadastro.py": _CADASTRO.replace(
                '"Ana", "ana@exemplo.com"', '"ana@exemplo.com", "Ana"'
            ),
            "importar.py": _IMPORTAR.replace(
                'linha["nome"], linha["email"]', 'linha["email"], linha["nome"]'
            ),
            "admin.py": _ADMIN.replace(
                '"Admin", "admin@exemplo.com"', '"admin@exemplo.com", "Admin"'
            ),
        },
    },
    "B04": {
        "pedido": "carregar_dados devolve uma tupla; mude para devolver um objeto com campos "
        "nomeados (cabecalho e linhas) e ajuste quem usa.",
        "arquivos": {
            "dados.py": """def carregar_dados(texto):
    linhas = [linha for linha in texto.splitlines() if linha.strip()]
    return linhas[0].split(";"), linhas[1:]
""",
            "titulos.py": """from dados import carregar_dados


def titulo(texto):
    cabecalho, _ = carregar_dados(texto)
    return " | ".join(cabecalho)
""",
            "contagem.py": """from dados import carregar_dados


def quantas(texto):
    return len(carregar_dados(texto)[1])
""",
            "test_titulos.py": """from contagem import quantas
from titulos import titulo


def test_usos():
    assert titulo("a;b\\n1;2") == "a | b"
    assert quantas("a\\n1\\n2") == 2
""",
        },
        "ocultos": """from contagem import quantas
from dados import carregar_dados
from titulos import titulo


def test_campos():
    r = carregar_dados("a;b\\n1;2")
    assert r.cabecalho == ["a", "b"] and r.linhas == ["1;2"]
    assert titulo("x;y\\n1;2") == "x | y"
    assert quantas("a\\n1") == 1
""",
        "gabarito": {
            "dados.py": """from typing import NamedTuple


class Dados(NamedTuple):
    cabecalho: list
    linhas: list


def carregar_dados(texto):
    linhas = [linha for linha in texto.splitlines() if linha.strip()]
    return Dados(linhas[0].split(";"), linhas[1:])
""",
            "titulos.py": """from dados import carregar_dados


def titulo(texto):
    return " | ".join(carregar_dados(texto).cabecalho)
""",
            "contagem.py": """from dados import carregar_dados


def quantas(texto):
    return len(carregar_dados(texto).linhas)
""",
        },
    },
    "B05": {
        "pedido": "Renomeie o argumento tempo para timeout_s em executar_tarefa e nos usos por "
        "nome.",
        "arquivos": {
            "executor.py": """def executar_tarefa(nome, tempo=30):
    return f"{nome}:{tempo}"
""",
            **{a: _chamador(f, n, "tempo=10") for a, f, n in _NOMES},
            "test_agendar.py": """from agendar import agendar


def test_agendar():
    assert agendar() == "backup:10"
""",
        },
        "ocultos": """import inspect

from agendar import agendar
from comandos import limpar
from executor import executar_tarefa
from fila import enfileirar
from painel import atualizar


def test_nome_novo():
    assert list(inspect.signature(executar_tarefa).parameters) == ["nome", "timeout_s"]
    assert [agendar(), enfileirar(), atualizar(), limpar()] == [
        "backup:10", "envio:10", "painel:10", "limpeza:10"
    ]
""",
        "proibido": r"\btempo\s*=",
        "gabarito": {
            "executor.py": """def executar_tarefa(nome, timeout_s=30):
    return f"{nome}:{timeout_s}"
""",
            **{a: _chamador(f, n, "timeout_s=10") for a, f, n in _NOMES},
        },
    },
}

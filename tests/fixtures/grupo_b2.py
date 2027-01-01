"""Tarefas de referência do grupo B, segunda parte (a partir de B04)."""

DADOS = r'''def carregar_dados():
    """Devolve (nome, total)."""
    return ("Loja", 120)
'''
RELATORIO_B04 = r"""from dados import carregar_dados


def titulo():
    dados = carregar_dados()
    return f"{dados[0]}: {dados[1]}"
"""
PAINEL = r"""from dados import carregar_dados


def linha():
    nome, total = carregar_dados()
    return f"{nome} | {total}"
"""
TESTES_B04 = r"""from painel import linha
from relatorio import titulo


def test_titulo():
    assert titulo() == "Loja: 120"


def test_linha():
    assert linha() == "Loja | 120"
"""
ACEITACAO_B04 = r"""from dados import carregar_dados


def test_campos_nomeados():
    dados = carregar_dados()
    assert dados.nome == "Loja"
    assert dados.total == 120
"""
DADOS_NOVO = r'''from dataclasses import dataclass


@dataclass
class Dados:
    nome: str
    total: int


def carregar_dados():
    """Devolve um objeto com os campos nome e total."""
    return Dados(nome="Loja", total=120)
'''

# B05: renomear argumento ----------------------------------------------------
EXECUTAR = r'''def executar_tarefa(nome, tempo=10):
    """Executa uma tarefa com limite de tempo em segundos."""
    return f"{nome}:{tempo}"
'''
USO = r"""from executar import executar_tarefa


def {funcao}():
    return executar_tarefa({args})
"""
ESPERA = r'''def esperar(tempo=2):
    """Tempo de espera entre tentativas, em segundos."""
    return tempo
'''
TESTES_B05 = r"""import agenda
import envio
import limpeza
import sincronia


def test_usos():
    assert agenda.agendar() == "backup:30"
    assert envio.enviar() == "envio:5"
    assert limpeza.limpar() == "limpeza:60"
    assert sincronia.sincronizar() == "sync:15"
"""
ACEITACAO_B05 = r"""import pytest
from executar import executar_tarefa


def test_novo_nome():
    assert executar_tarefa("x", timeout_s=3) == "x:3"


def test_nome_antigo_nao_existe_mais():
    with pytest.raises(TypeError):
        executar_tarefa("x", tempo=3)
"""
_USOS = {
    "agenda.py": ("agendar", '"backup", tempo=30'),
    "envio.py": ("enviar", 'nome="envio", tempo=5'),
    "limpeza.py": ("limpar", '"limpeza", tempo=60'),
    "sincronia.py": ("sincronizar", '"sync", tempo=15'),
}
USOS_B05 = {arq: USO.format(funcao=f, args=a) for arq, (f, a) in _USOS.items()}

TAREFAS = {
    "B04": {
        "pedido": (
            "carregar_dados devolve uma tupla; mude para devolver um objeto com "
            "campos nomeados e ajuste quem usa."
        ),
        "inicial": {
            "dados.py": DADOS,
            "relatorio.py": RELATORIO_B04,
            "painel.py": PAINEL,
            "tests/test_usos.py": TESTES_B04,
        },
        "aceitacao": {"tests/test_aceitacao_b04.py": ACEITACAO_B04},
        "gabarito": {
            "dados.py": DADOS_NOVO,
            "relatorio.py": RELATORIO_B04.replace(
                'f"{dados[0]}: {dados[1]}"', 'f"{dados.nome}: {dados.total}"'
            ),
            "painel.py": PAINEL.replace(
                '    nome, total = carregar_dados()\n    return f"{nome} | {total}"',
                '    dados = carregar_dados()\n    return f"{dados.nome} | {dados.total}"',
            ),
        },
        "alteraveis": ("dados.py", "relatorio.py", "painel.py", "tests/*"),
        "proibido": (
            (r"carregar_dados\(\)\[", "*.py"),
            (r"\w+\s*,\s*\w+\s*=\s*carregar_dados\(\)", "*.py"),
            (r"\bdados\[\d\]", "*.py"),
        ),
    },
    "B05": {
        "pedido": (
            "Renomeie o argumento tempo para timeout_s em executar_tarefa e nos usos por nome."
        ),
        "inicial": {
            "executar.py": EXECUTAR,
            "espera.py": ESPERA,
            **USOS_B05,
            "tests/test_usos.py": TESTES_B05,
        },
        "aceitacao": {"tests/test_aceitacao_b05.py": ACEITACAO_B05},
        "gabarito": {
            "executar.py": EXECUTAR.replace("tempo=10", "timeout_s=10").replace(
                "{tempo}", "{timeout_s}"
            ),
            **{arq: texto.replace("tempo=", "timeout_s=") for arq, texto in USOS_B05.items()},
        },
        "alteraveis": (
            "executar.py",
            "agenda.py",
            "envio.py",
            "limpeza.py",
            "sincronia.py",
            "tests/*",
        ),
        "proibido": ((r"executar_tarefa\([^)]*\btempo\s*=", "*.py"),),
        "preservar": (("espera.py", "def esperar(tempo=2):"),),
    },
}

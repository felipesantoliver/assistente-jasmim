"""Grupo A: corrigir bug (5 tarefas). Pedidos como no TAREFAS-REFERENCIA.md."""

CALC = r'''def somar_primeiros(valores, n):
    """Soma os n primeiros itens da lista."""
    return sum(valores[: n - 1])


def media(valores):
    """Média simples; lista vazia devolve 0."""
    return sum(valores) / len(valores) if valores else 0
'''

TESTE_CALC = r"""from calc import media, somar_primeiros


def test_soma_tres_primeiros():
    assert somar_primeiros([1, 2, 3, 4], 3) == 6


def test_soma_todos():
    assert somar_primeiros([1, 2], 2) == 3


def test_n_zero():
    assert somar_primeiros([1, 2, 3], 0) == 0


def test_media():
    assert media([2, 4]) == 3
"""

ESTATISTICAS = r'''def media(valores):
    """Média simples. Devolve 0 para lista vazia."""
    return sum(valores) / len(valores)


def maximo(valores):
    """Maior valor da lista."""
    return max(valores)
'''

TESTE_ESTATISTICAS = r"""from estatisticas import maximo, media


def test_media_simples():
    assert media([1, 2, 3]) == 2


def test_media_vazia():
    assert media([]) == 0


def test_maximo():
    assert maximo([1, 5, 3]) == 5
"""

CONFIG = r'''import json


def carregar(texto):
    """Lê a configuração em JSON. O tema é opcional e o padrão é 'claro'."""
    dados = json.loads(texto)
    return {"nome": dados["nome"], "tema": dados["tema"]}
'''

TESTE_CONFIG = r"""from config import carregar


def test_config_completa():
    texto = '{"nome": "Ana", "tema": "escuro"}'
    assert carregar(texto) == {"nome": "Ana", "tema": "escuro"}
"""

ACEITACAO_CONFIG = r"""from config import carregar


def test_sem_tema_usa_padrao():
    assert carregar('{"nome": "Ana"}') == {"nome": "Ana", "tema": "claro"}


def test_com_tema_mantem():
    texto = '{"nome": "Ana", "tema": "escuro"}'
    assert carregar(texto)["tema"] == "escuro"
"""

NOVO_TESTE_CONFIG = r"""from config import carregar


def test_sem_tema():
    assert carregar('{"nome": "Bia"}')["tema"] == "claro"
"""

BUSCA = r'''def buscar(nomes, termo):
    """Devolve os nomes que contêm o termo, sem diferenciar maiúsculas."""
    return [nome for nome in nomes if termo in nome]
'''

TESTE_BUSCA = r"""from busca import buscar

NOMES = ["Maria", "João", "Mariana"]


def test_busca_exata():
    assert buscar(NOMES, "Maria") == ["Maria", "Mariana"]


def test_busca_minuscula():
    assert buscar(NOMES, "maria") == ["Maria", "Mariana"]


def test_sem_resultado():
    assert buscar(NOMES, "zzz") == []
"""

LISTA = r'''def remover_feitos(itens):
    """Remove da lista os itens marcados como feitos e devolve a lista."""
    for item in itens:
        if item["feito"]:
            itens.remove(item)
    return itens
'''

TESTE_LISTA = r"""from lista import remover_feitos


def _item(nome, feito):
    return {"nome": nome, "feito": feito}


def test_remove_consecutivos():
    itens = [_item("a", True), _item("b", True), _item("c", True), _item("d", False)]
    assert remover_feitos(itens) == [_item("d", False)]


def test_sem_feitos_nao_muda():
    itens = [_item("a", False), _item("b", False)]
    assert remover_feitos(itens) == [_item("a", False), _item("b", False)]
"""

TAREFAS = {
    "A01": {
        "pedido": "A função que soma os N primeiros itens está somando um a menos.",
        "inicial": {"calc.py": CALC, "tests/test_calc.py": TESTE_CALC},
        "gabarito": {"calc.py": CALC.replace("n - 1]", "n]")},
        "alteraveis": ("calc.py",),
        "preservar": (("calc.py", "def media(valores):"),),
    },
    "A02": {
        "pedido": "O cálculo da média quebra quando a lista está vazia.",
        "inicial": {
            "estatisticas.py": ESTATISTICAS,
            "tests/test_estatisticas.py": TESTE_ESTATISTICAS,
        },
        "gabarito": {
            "estatisticas.py": ESTATISTICAS.replace(
                "    return sum(valores) / len(valores)",
                "    if not valores:\n        return 0\n    return sum(valores) / len(valores)",
            )
        },
        "alteraveis": ("estatisticas.py", "tests/*"),
        "preservar": (("estatisticas.py", "def maximo(valores):"),),
    },
    "A03": {
        "pedido": ("Ao ler a configuração, o programa cai se a chave opcional tema não existir."),
        "inicial": {"config.py": CONFIG, "tests/test_config.py": TESTE_CONFIG},
        "aceitacao": {"tests/test_aceitacao_a03.py": ACEITACAO_CONFIG},
        "gabarito": {
            "config.py": CONFIG.replace('dados["tema"]', 'dados.get("tema", "claro")'),
            "tests/test_config_sem_tema.py": NOVO_TESTE_CONFIG,
        },
        "alteraveis": ("config.py", "tests/*"),
        "exige_teste_novo": True,
    },
    "A04": {
        "pedido": "A busca não acha 'Maria' quando digito 'maria'.",
        "inicial": {"busca.py": BUSCA, "tests/test_busca.py": TESTE_BUSCA},
        "gabarito": {"busca.py": BUSCA.replace("termo in nome", "termo.lower() in nome.lower()")},
        "alteraveis": ("busca.py", "tests/*"),
    },
    "A05": {
        "pedido": "Ao remover itens na lista de tarefas, alguns ficam para trás.",
        "inicial": {"lista.py": LISTA, "tests/test_lista.py": TESTE_LISTA},
        "gabarito": {
            "lista.py": LISTA.replace(
                '    for item in itens:\n        if item["feito"]:\n'
                "            itens.remove(item)\n",
                '    itens[:] = [item for item in itens if not item["feito"]]\n',
            )
        },
        "alteraveis": ("lista.py", "tests/*"),
    },
}

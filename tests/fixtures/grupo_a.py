"""Grupo A: corrigir bug. `ocultos` é o teste de aceitação que o modelo não vê."""

TAREFAS = {
    "A01": {
        "pedido": "A função que soma os N primeiros itens está somando um a menos.",
        "arquivos": {
            "somas.py": '''def soma_primeiros(valores, n):
    """Soma os n primeiros itens da lista."""
    return sum(valores[: n - 1])


def total(valores):
    return sum(valores)
''',
            "test_somas.py": """from somas import total


def test_total():
    assert total([1, 2, 3]) == 6
""",
        },
        "ocultos": """from somas import soma_primeiros, total


def test_limites():
    assert soma_primeiros([1, 2, 3, 4], 2) == 3
    assert soma_primeiros([1, 2, 3, 4], 4) == 10
    assert soma_primeiros([1, 2, 3, 4], 0) == 0
    assert total([5, 5]) == 10
""",
        "gabarito": {
            "somas.py": '''def soma_primeiros(valores, n):
    """Soma os n primeiros itens da lista."""
    return sum(valores[:n])


def total(valores):
    return sum(valores)
''',
        },
    },
    "A02": {
        "pedido": "O cálculo da média quebra quando a lista está vazia.",
        "arquivos": {
            "estatistica.py": '''def media(valores):
    """Média dos valores. Lista vazia devolve 0.0."""
    return sum(valores) / len(valores)


def maior(valores):
    return max(valores)
''',
            "test_estatistica.py": """from estatistica import maior, media


def test_media():
    assert media([2, 4]) == 3


def test_maior():
    assert maior([1, 9]) == 9
""",
        },
        "ocultos": """from estatistica import media


def test_vazia():
    assert media([]) == 0.0
    assert media([1, 2, 3]) == 2
""",
        "gabarito": {
            "estatistica.py": '''def media(valores):
    """Média dos valores. Lista vazia devolve 0.0."""
    if not valores:
        return 0.0
    return sum(valores) / len(valores)


def maior(valores):
    return max(valores)
''',
        },
    },
    "A03": {
        "pedido": "Ao ler a configuração, o programa cai se a chave opcional tema não existir.",
        "arquivos": {
            "configuracao.py": """import json

TEMA_PADRAO = "claro"


def carregar(caminho):
    with open(caminho, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    return {"nome": dados["nome"], "tema": dados["tema"]}
""",
            "test_configuracao.py": """import json

from configuracao import carregar


def test_completa(tmp_path):
    caminho = tmp_path / "c.json"
    caminho.write_text(json.dumps({"nome": "a", "tema": "escuro"}), encoding="utf-8")
    assert carregar(caminho) == {"nome": "a", "tema": "escuro"}
""",
        },
        "ocultos": """import json

from configuracao import carregar


def test_sem_tema(tmp_path):
    caminho = tmp_path / "c.json"
    caminho.write_text(json.dumps({"nome": "a"}), encoding="utf-8")
    assert carregar(caminho) == {"nome": "a", "tema": "claro"}
""",
        "gabarito": {
            "configuracao.py": """import json

TEMA_PADRAO = "claro"


def carregar(caminho):
    with open(caminho, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    return {"nome": dados["nome"], "tema": dados.get("tema", TEMA_PADRAO)}
""",
        },
    },
    "A04": {
        "pedido": "A busca não acha 'Maria' quando digito 'maria'.",
        "arquivos": {
            "agenda.py": '''def buscar(nomes, termo):
    """Nomes que contêm o termo."""
    return [nome for nome in nomes if termo in nome]
''',
            "test_agenda.py": """from agenda import buscar


def test_exata():
    assert buscar(["Ana", "Rui"], "Rui") == ["Rui"]
""",
        },
        "ocultos": """from agenda import buscar


def test_sem_diferenciar_maiusculas():
    assert buscar(["Maria", "João", "MARIANA"], "maria") == ["Maria", "MARIANA"]
    assert buscar(["ana"], "ANA") == ["ana"]
""",
        "gabarito": {
            "agenda.py": '''def buscar(nomes, termo):
    """Nomes que contêm o termo."""
    return [nome for nome in nomes if termo.casefold() in nome.casefold()]
''',
        },
    },
    "A05": {
        "pedido": "Ao remover itens na lista de tarefas, alguns ficam para trás.",
        "arquivos": {
            "lista.py": '''def remover_concluidas(itens):
    """Tira da lista os itens concluídos e devolve a própria lista."""
    for item in itens:
        if item["feito"]:
            itens.remove(item)
    return itens
''',
            "test_lista.py": """from lista import remover_concluidas


def test_uma():
    itens = [{"feito": True}, {"feito": False}]
    assert remover_concluidas(itens) == [{"feito": False}]
""",
        },
        "ocultos": """from lista import remover_concluidas


def test_consecutivas():
    itens = [{"feito": True}, {"feito": True}, {"feito": False}, {"feito": True}]
    resultado = remover_concluidas(itens)
    assert resultado is itens
    assert itens == [{"feito": False}]
""",
        "gabarito": {
            "lista.py": '''def remover_concluidas(itens):
    """Tira da lista os itens concluídos e devolve a própria lista."""
    itens[:] = [item for item in itens if not item["feito"]]
    return itens
''',
        },
    },
}

"""Grupo C: adicionar uma função. O pedido diz o nome e o arquivo, para o teste oculto achar."""

_BASE = '''def normalizar_espacos(texto):
    """Um espaço só entre as palavras."""
    return " ".join(texto.split())
'''


def _tarefa(pedido, arquivo, ocultos, codigo):
    modulo = arquivo.removesuffix(".py")
    teste = f"""from {modulo} import normalizar_espacos


def test_espacos():
    assert normalizar_espacos("a   b") == "a b"
"""
    return {
        "pedido": pedido,
        "arquivos": {arquivo: _BASE, f"test_{modulo}.py": teste},
        "ocultos": ocultos,
        "gabarito": {arquivo: codigo + "\n\n" + _BASE},
    }


TAREFAS = {
    "C01": _tarefa(
        "Crie slugify(texto) em texto.py que transforma títulos em endereços, sem acentos "
        "(minúsculas, palavras separadas por hífen).",
        "texto.py",
        """from texto import slugify


def test_slugify():
    assert slugify("Olá, Mundo!") == "ola-mundo"
    assert slugify("  Ação   rápida  ") == "acao-rapida"
    assert slugify("C++ & Python 3") == "c-python-3"
    assert slugify("") == ""
""",
        """import re
import unicodedata


def slugify(texto):
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plano.lower()).strip("-")""",
    ),
    "C02": _tarefa(
        "Crie uma função ler_csv(texto) em leitor.py que lê um CSV simples e devolve uma lista de "
        "dicionários.",
        "leitor.py",
        """from leitor import ler_csv


def test_csv():
    texto = 'nome,cidade\\nAna,"Belo Horizonte, MG"\\n\\nRui,Betim\\n'
    assert ler_csv(texto) == [
        {"nome": "Ana", "cidade": "Belo Horizonte, MG"},
        {"nome": "Rui", "cidade": "Betim"},
    ]
    assert ler_csv("a,b\\n") == []
""",
        """import csv
import io


def ler_csv(texto):
    return list(csv.DictReader(io.StringIO(texto)))""",
    ),
    "C03": _tarefa(
        "Crie uma função validar_email(texto) em validacao.py que valida e-mails de forma simples "
        "e devolve True ou False.",
        "validacao.py",
        """from validacao import validar_email


def test_validos():
    assert validar_email("a@b.com") is True
    assert validar_email("nome.sobrenome@empresa.com.br") is True


def test_invalidos():
    for ruim in ["", "a@", "@b.com", "a b@c.com", "a@b", "a@@b.com"]:
        assert validar_email(ruim) is False, ruim
""",
        r"""import re


def validar_email(texto):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texto) is not None""",
    ),
    "C04": _tarefa(
        "Crie uma função paginar(itens, pagina, tamanho) em paginacao.py que devolve a página N de "
        "uma lista. As páginas começam em 1 e página fora do intervalo devolve lista vazia.",
        "paginacao.py",
        """from paginacao import paginar


def test_paginas():
    itens = [1, 2, 3, 4, 5]
    assert paginar(itens, 1, 2) == [1, 2]
    assert paginar(itens, 3, 2) == [5]
    assert paginar(itens, 0, 2) == []
    assert paginar(itens, 4, 2) == []
    assert paginar([], 1, 2) == []
""",
        """def paginar(itens, pagina, tamanho):
    if pagina < 1:
        return []
    inicio = (pagina - 1) * tamanho
    return itens[inicio : inicio + tamanho]""",
    ),
    "C05": _tarefa(
        "Crie uma função repetir(operacao, dormir=time.sleep) em repetidor.py que repete uma "
        "operação até 3 vezes se der erro, com espera crescente; se as 3 falharem, levante o "
        "último erro.",
        "repetidor.py",
        """import pytest
from repetidor import repetir


def falha(vezes):
    estado = {"n": 0}

    def operacao():
        estado["n"] += 1
        if estado["n"] <= vezes:
            raise ValueError(estado["n"])
        return "ok"

    return operacao, estado


def test_sucesso_na_segunda():
    esperas = []
    operacao, estado = falha(1)
    assert repetir(operacao, dormir=esperas.append) == "ok"
    assert estado["n"] == 2 and len(esperas) == 1


def test_tres_falhas():
    esperas = []
    operacao, estado = falha(9)
    with pytest.raises(ValueError, match="3"):
        repetir(operacao, dormir=esperas.append)
    assert estado["n"] == 3 and len(esperas) == 2 and esperas[1] > esperas[0]
""",
        """import time


def repetir(operacao, dormir=time.sleep):
    for tentativa in range(1, 4):
        try:
            return operacao()
        except Exception:
            if tentativa == 3:
                raise
            dormir(tentativa)""",
    ),
}

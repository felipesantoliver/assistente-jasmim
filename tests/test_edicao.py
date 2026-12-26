"""Acrescentar a um arquivo e as recusas que evitam corromper arquivos."""

import pytest

from jasmim.execucao.permissoes import Permissoes
from jasmim.ferramentas import Contexto, usar


@pytest.fixture
def ctx(projeto):
    return Contexto(projeto, permissoes=Permissoes("automatico"))


def test_acrescentar_funcao_mantem_crlf(ctx):
    arquivo = ctx.projeto / "m.py"
    arquivo.write_bytes(b"def a():\r\n    return 1")
    args = {"caminho": "m.py", "conteudo": "def b():\n    return 2\n"}
    assert usar(ctx, "acrescentar_ao_arquivo", args).ok
    esperado = b"def a():\r\n    return 1\r\n\r\n\r\ndef b():\r\n    return 2\r\n"
    assert arquivo.read_bytes() == esperado
    assert usar(ctx, "acrescentar_ao_arquivo", args).codigo_erro == "ja_no_arquivo"


def test_acrescentar_exige_arquivo_existente(ctx):
    args = {"caminho": "nao.py", "conteudo": "x = 1"}
    assert usar(ctx, "acrescentar_ao_arquivo", args).codigo_erro == "nao_existe"


@pytest.mark.parametrize("nome", ["custos.xlsx", "saidas/R.DOCX", "a.pdf"])
def test_binario_nao_se_grava_como_texto(ctx, nome):
    args = {"caminho": nome, "conteudo": "texto"}
    assert usar(ctx, "criar_arquivo", args).codigo_erro == "formato_binario"
    assert not (ctx.projeto / nome).exists()


def test_substituir_nao_corta_nome(ctx, escrever):
    escrever("m.py", "from a import ler_arquivo\n")
    args = {"caminho": "m.py", "antigo": "import ler_arq", "novo": "import ler_arquivo"}
    assert usar(ctx, "substituir_trecho", args).codigo_erro == "trecho_corta_nome"

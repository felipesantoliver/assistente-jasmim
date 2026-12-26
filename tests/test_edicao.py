"""Acrescentar a um arquivo e as recusas que evitam corromper arquivos."""

import re

import pytest
from fixtures.grupo_d import TAREFAS

from jasmim.execucao.permissoes import Permissoes
from jasmim.ferramentas import Contexto, usar
from jasmim.nucleo import acoes, analises, orfas
from jasmim.nucleo.caderno import Caderno
from jasmim.nucleo.orcamento import Repeticao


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


@pytest.mark.parametrize("tarefa", ["D02", "D03", "D05"])
def test_renomear_resolve_as_tarefas_de_referencia(ctx, escrever, tarefa):
    caso = TAREFAS[tarefa]
    for nome, texto in caso["arquivos"].items():
        escrever(nome, texto)
    antigo, novo = {"D02": ("ler_arq", "ler_arquivo"), "D03": ("Cli", "Cliente"),
                    "D05": ("LIM", "LIMITE_MAXIMO")}[tarefa]  # fmt: skip
    assert usar(ctx, "renomear", {"antigo": antigo, "novo": novo}).ok
    for nome in caso["arquivos"]:
        assert not re.search(caso["proibido"], (ctx.projeto / nome).read_text(encoding="utf-8"))


def test_renomear_recusa_nome_ambiguo(ctx, escrever):
    for nome, texto in TAREFAS["D04"]["arquivos"].items():
        escrever(nome, texto)
    r = usar(ctx, "renomear", {"antigo": "salvar", "novo": "exportar"})
    assert r.codigo_erro == "renome_ambiguo"


def test_renomear_nao_toca_metodo_de_outro_objeto(ctx, escrever):
    escrever("m.py", "def get(x):\n    return x\n\n\nprint({}.get(1), get(2))\n")
    r = usar(ctx, "renomear", {"antigo": "get", "novo": "obter"})
    assert r.codigo_erro == "renome_ambiguo"


_FUNCAO = "def f(d=time.sleep):\n    return d\n"


@pytest.mark.parametrize("conteudo", [_FUNCAO, f"import time\n\n\n{_FUNCAO}"])
def test_import_vai_para_o_topo(ctx, escrever, conteudo):
    escrever("m.py", '"""Doc."""\n\n\ndef g():\n    return 1\n')
    assert usar(ctx, "acrescentar_ao_arquivo", {"caminho": "m.py", "conteudo": conteudo}).ok
    codigo = (ctx.projeto / "m.py").read_text(encoding="utf-8")
    assert codigo.index("import time") < codigo.index("def g")
    exec(compile(codigo, "m.py", "exec"), {})


def test_criar_completa_o_import(ctx):
    args = {"caminho": "n.py", "conteudo": "def f():\n    return re.escape('a')\n"}
    assert usar(ctx, "criar_arquivo", args).ok
    assert (ctx.projeto / "n.py").read_text(encoding="utf-8").startswith("import re\n\n\ndef f")


def test_renomear_pelo_agente_registra_todos_os_arquivos(ctx, escrever):
    for nome, texto in TAREFAS["D02"]["arquivos"].items():
        escrever(nome, texto)
    caderno = Caderno("renomeie")
    args = {"antigo": "ler_arq", "novo": "ler_arquivo"}
    efeitos = acoes.aplicar(ctx, caderno, Repeticao(), [{"ferramenta": "renomear", "args": args}])
    assert efeitos.executadas == 1 and len(caderno.arquivos) == 6
    assert not orfas.usos(ctx, caderno.removidos)


@pytest.mark.parametrize("nome", ["saidas/r.docx", "saidas/r.xlsx"])
def test_verificacao_reprova_office_de_formato_errado(ctx, escrever, nome):
    escrever(nome, "isto não é um arquivo Office")
    erros = analises.sintaxe(ctx.projeto, [nome], lambda _: None)
    assert erros and nome in erros[0]


def test_verificacao_reprova_planilha_salva_como_word(ctx):
    Workbook = pytest.importorskip("openpyxl").Workbook
    Workbook().save(ctx.projeto / "r.docx")
    Workbook().save(ctx.projeto / "r.xlsx")
    erros = analises.sintaxe(ctx.projeto, ["r.docx", "r.xlsx"], lambda _: None)
    assert len(erros) == 1 and "python-docx" in erros[0]


def test_criar_reescreve_so_o_que_a_tarefa_criou(ctx, escrever):
    escrever("meu.py", "x = 1\n")
    meu = {"caminho": "meu.py", "conteudo": "x = 2\n"}
    assert usar(ctx, "criar_arquivo", meu).codigo_erro == "ja_existe"
    assert usar(ctx, "criar_arquivo", {"caminho": "g.py", "conteudo": "y = 1\n"}).ok
    r = usar(ctx, "criar_arquivo", {"caminho": "g.py", "conteudo": "y = 2\n"})
    assert r.ok and "-y = 1" in r.diff
    assert (ctx.projeto / "g.py").read_text(encoding="utf-8") == "y = 2\n"

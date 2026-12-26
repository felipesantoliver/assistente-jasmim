import os

import pytest

from jasmim.eventos import Emissor
from jasmim.execucao.permissoes import Permissoes
from jasmim.ferramentas import ESQUEMAS, Contexto, usar


@pytest.fixture
def ctx(projeto):
    return Contexto(projeto, permissoes=Permissoes("automatico"))


def test_as_oito_ferramentas():
    assert set(ESQUEMAS) == {
        "ver",
        "criar_arquivo",
        "substituir_trecho",
        "acrescentar_ao_arquivo",
        "renomear",
        "buscar",
        "executar",
        "perguntar_usuario",
        "entregar_arquivos",
    }


def test_argumentos_invalidos(ctx):
    for nome, args in (("ver", {"x": 1}), ("buscar", {}), ("executar", {"comando": "ls"})):
        assert usar(ctx, nome, args).codigo_erro == "argumentos"
    assert usar(ctx, "apagar", {}).codigo_erro == "desconhecida"


def test_ver_modos_e_limite_de_80_linhas(ctx, escrever):
    corpo = "\n".join(f"    x{i} = {i}" for i in range(100))
    escrever("m.py", f"class C:\n    def f(self):\n        pass\n\ndef longa():\n{corpo}\n")
    assert usar(ctx, "ver", {"caminho": "."}).texto.startswith("m.py (")
    longo = usar(ctx, "ver", {"caminho": "m.py"}).texto
    assert "def longa()" in longo and "x50" not in longo
    funcao = usar(ctx, "ver", {"caminho": "m.py", "modo": "funcao", "simbolo": "longa"}).texto
    assert funcao.startswith("5| def longa():") and len(funcao.split("\n")) == 81
    trecho = {"caminho": "m.py", "modo": "trecho", "linha_inicial": 2, "linha_final": 3}
    assert usar(ctx, "ver", trecho).texto.startswith("2|     def f(self):\n3| ")
    assert usar(ctx, "ver", {"caminho": "m.py", "linha_inicial": 999}).codigo_erro == "linha_fora"
    nao = {"caminho": "m.py", "modo": "funcao", "simbolo": "nada"}
    assert usar(ctx, "ver", nao).codigo_erro == "simbolo_nao_achado"


def test_buscar_modos(ctx, escrever):
    escrever("m.py", "def calc(a):\n    return a\n")
    escrever("tests/test_m.py", "from m import calc\n\ndef test_calc():\n    assert calc(1)\n")
    assert (
        "m.py:1-2: def calc(a)"
        in usar(ctx, "buscar", {"consulta": "calc", "modo": "simbolo"}).texto
    )
    refs = usar(ctx, "buscar", {"consulta": "calc", "modo": "referencias"}).texto
    assert "tests/test_m.py:4: assert calc(1)" in refs
    testes = usar(ctx, "buscar", {"consulta": "calc", "modo": "testes"}).texto
    assert "tests/" in testes and not testes.startswith("m.py")
    um = usar(ctx, "buscar", {"consulta": "calc", "limite": 1}).texto
    assert len(um.split("\n")) == 2
    assert usar(ctx, "buscar", {"consulta": "zzz"}).texto.startswith("Nada")


@pytest.mark.parametrize(
    ("caminho", "codigo"),
    [
        ("../fora.txt", "fora_do_projeto"),
        (".env", "segredo"),
        ("sub/.ENV.local", "segredo"),
        (".ssh/id_ed25519", "segredo"),
        (".git/config", "segredo"),
        (".env.", "caminho_invalido"),
        ("a.txt:fluxo", "caminho_invalido"),
        ("CON", "caminho_invalido"),
    ],
)
def test_confinamento_e_segredos(ctx, caminho, codigo):
    assert usar(ctx, "ver", {"caminho": caminho}).codigo_erro == codigo
    args = {"caminho": caminho, "conteudo": "x"}
    assert usar(ctx, "criar_arquivo", args).codigo_erro == codigo


def test_nao_escreve_em_git_nem_agente(ctx):
    for caminho in (".git/hooks/pre-commit", ".agente/x", ".GIT/x"):
        args = {"caminho": caminho, "conteudo": "x"}
        assert usar(ctx, "criar_arquivo", args).codigo_erro == "pasta_protegida"


def test_link_simbolico_nao_escapa(ctx, projeto, tmp_path):
    (tmp_path / "fora.txt").write_text("secreto")
    try:
        os.symlink(tmp_path / "fora.txt", projeto / "link.txt")
    except OSError:
        pytest.skip("sem permissão para criar link")
    assert usar(ctx, "ver", {"caminho": "link.txt"}).codigo_erro == "fora_do_projeto"


def test_chave_no_conteudo_e_mascarada(ctx, escrever):
    chave = "AIza" + "a" * 35  # montada aqui para o GitHub não acusar segredo no repositório
    escrever("c.py", f'K = "{chave}"\n')
    for resultado in (
        usar(ctx, "ver", {"caminho": "c.py"}),
        usar(ctx, "buscar", {"consulta": "AIza"}),
    ):
        assert chave not in resultado.texto and "[segredo removido]" in resultado.texto


def test_criar_e_recusar_se_existe(ctx, projeto):
    args = {"caminho": "a/b.py", "conteudo": "x = 1\n"}
    assert usar(ctx, "criar_arquivo", args).diff == "+x = 1\n+"
    assert (projeto / "a" / "b.py").read_bytes() == b"x = 1\n"
    assert usar(ctx, "criar_arquivo", args).codigo_erro == "ja_existe"


def test_substituir_mantem_crlf_e_bom(ctx, projeto):
    (projeto / "w.py").write_bytes(b"\xef\xbb\xbfa = 1\r\nb = 2\r\n")
    r = usar(
        ctx, "substituir_trecho", {"caminho": "w.py", "antigo": "a = 1\nb", "novo": "a = 9\nb"}
    )
    assert r.ok and "-a = 1" in r.diff and "+a = 9" in r.diff
    assert (projeto / "w.py").read_bytes() == b"\xef\xbb\xbfa = 9\r\nb = 2\r\n"


@pytest.mark.parametrize(
    ("antigo", "novo", "codigo"),
    [
        ("nada", "x", "trecho_nao_achado"),
        ("aa", "x", "trecho_repetido"),  # ocorrências sobrepostas em "aaa"
        ("z", "z", "sem_mudanca"),
    ],
)
def test_substituir_erros(ctx, escrever, antigo, novo, codigo):
    escrever("t.txt", "aaa z\n")
    args = {"caminho": "t.txt", "antigo": antigo, "novo": novo}
    assert usar(ctx, "substituir_trecho", args).codigo_erro == codigo


def test_substituir_nao_grava_se_o_arquivo_mudou(projeto, escrever):
    alvo = escrever("t.txt", "um\n")

    def confirmar(_):
        alvo.write_text("outro um\n", encoding="utf-8")
        return "sim"

    ctx = Contexto(projeto, permissoes=Permissoes("perguntar", confirmar))
    args = {"caminho": "t.txt", "antigo": "um", "novo": "dois"}
    assert usar(ctx, "substituir_trecho", args).codigo_erro == "arquivo_mudou"
    assert alvo.read_text(encoding="utf-8") == "outro um\n"


def test_entregar_copia_sem_sobrescrever_e_gera_entrega(projeto, escrever):
    emissor, eventos = Emissor(), []
    emissor.assinar(eventos.append)
    ctx = Contexto(projeto, emissor=emissor, permissoes=Permissoes("automatico"))
    escrever("r.txt", "versao 1\n")
    args = {"arquivos": ["r.txt"], "resumo": "Pronto."}
    assert usar(ctx, "entregar_arquivos", args).ok
    assert usar(ctx, "entregar_arquivos", args).ok  # igual: reaproveita a cópia
    escrever("r.txt", "versao 2\n")
    assert usar(ctx, "entregar_arquivos", args).ok
    saidas = sorted(p.name for p in (projeto / "saidas").iterdir())
    assert saidas == ["ENTREGA.md", "r-2.txt", "r.txt"]
    texto = (projeto / "saidas" / "ENTREGA.md").read_text(encoding="utf-8")
    assert texto.count("## Entrega de") == 3 and "`saidas/r-2.txt`" in texto
    assert [e for e in eventos if e.tipo == "entrega"][-1].dados["resumo"] == "Pronto."


def test_perguntar(projeto):
    args = {"pergunta": "Qual?", "opcoes": ["A", "B"], "texto_livre": False}
    assert usar(
        Contexto(projeto, responder=lambda _: "B"), "perguntar_usuario", args
    ).texto.endswith("B")
    for responder in (None, lambda _: "C", lambda _: ""):
        ctx = Contexto(projeto, responder=responder)
        assert usar(ctx, "perguntar_usuario", args).codigo_erro == "sem_resposta"


def test_terminal(monkeypatch, capsys):
    from jasmim.ferramentas import terminal

    monkeypatch.setattr("builtins.input", lambda _: "2")
    assert terminal.responder({"pergunta": "?", "opcoes": ["A", "B"]}) == "B"
    pedido = {"acao": "executar", "descricao": "python x.py"}
    assert terminal.confirmar(pedido) == "nao"
    monkeypatch.setattr("builtins.input", lambda _: "S")
    assert terminal.confirmar(pedido) == "sim"
    assert "python x.py" in capsys.readouterr().out

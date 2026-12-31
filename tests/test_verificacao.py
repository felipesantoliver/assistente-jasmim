"""As etapas da verificação, com ruff e pytest reais rodando pelo executor isolado."""

import json
from dataclasses import replace

import pytest

from jasmim.config import carregar_config
from jasmim.eventos import Emissor
from jasmim.execucao.processo import Execucao
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.verificacao import VerificadorProjeto

SOMA = "def somar(a, b):\n    return a + b\n"
TESTE = "from a import somar\n\n\ndef test_somar():\n    assert somar(1, 2) == 3\n"


@pytest.fixture
def cfg(dados_tmp):
    return carregar_config()


@pytest.fixture
def ctx(cfg, projeto):
    emissor = Emissor()
    contexto = criar_contexto(cfg, projeto, emissor=emissor, confirmar=lambda _: "sim")
    contexto.eventos = []
    emissor.assinar(contexto.eventos.append)
    return contexto


@pytest.fixture
def base(cfg, ctx, escrever):
    """Projeto que passa em tudo, já medido."""
    escrever("a.py", SOMA)
    escrever("test_a.py", TESTE)

    def montar():
        v = VerificadorProjeto(cfg, ctx)
        v.iniciar()
        v.linha_de_base()
        return v

    return montar


def _feitas(projeto):
    arquivo = projeto / ".agente" / "verificacao.json"
    rodada = json.loads(arquivo.read_text(encoding="utf-8"))["rodadas"][-1]
    return {e["nome"]: e["estado"] for e in rodada["etapas"]}


def test_mudanca_correta_passa_por_todas(base, escrever, projeto):
    v = base()
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    r = v.verificar()
    assert (r.estado, r.ressalvas) == ("ok", ())
    assert _feitas(projeto) == {
        "sintaxe": "ok",
        "ruff": "ok",
        "relacionados": "ok",
        "suite": "ok",
        "fumaca": "pulada",
        "impacto": "ok",
    }


def test_erro_de_sintaxe_para_na_primeira_etapa(base, escrever, projeto, ctx):
    v = base()
    ctx.eventos.clear()
    escrever("a.py", "def somar(a, b:\n    return a - b\n")
    r = v.verificar()
    assert (r.estado, r.etapa) == ("falhou", "sintaxe") and "a.py:1" in r.resumo
    assert _feitas(projeto) == {"sintaxe": "falhou"}
    assert not [e for e in ctx.eventos if e.tipo == "etapa_iniciada"]  # nada foi executado


def test_falha_do_ruff(base, escrever, projeto):
    v = base()
    escrever("a.py", "import os\n\n\n" + SOMA)
    r = v.verificar()
    assert (r.etapa, _feitas(projeto)) == ("ruff", {"sintaxe": "ok", "ruff": "falhou"})
    assert "a.py:1: F401" in r.resumo


def test_falha_em_teste_relacionado(base, escrever, projeto):
    v = base()
    escrever("a.py", "def somar(a, b):\n    return a - b\n")
    r = v.verificar()
    assert r.etapa == "testes relacionados" and "test_a.py::test_somar" in r.resumo
    assert "suite" not in _feitas(projeto)


def test_falha_so_na_suite_completa(base, escrever, projeto):
    escrever("dados.txt", "1\n")
    teste = "def test_dados():\n    assert open('dados.txt').read() == '1\\n'\n"
    escrever("test_dados.py", teste)
    v = base()
    escrever("dados.txt", "2\n")
    r = v.verificar()
    assert r.etapa == "todos os testes" and "test_dados" in r.resumo
    assert _feitas(projeto)["relacionados"] == "pulada"


def test_falha_no_teste_de_fumaca(base, escrever, projeto):
    escrever("app.py", "VALOR = 1\n")
    fumaca = '[verificacao]\nfumaca = ["python", "-c", "import app; assert app.VALOR == 1"]\n'
    escrever(".agente/projeto.toml", fumaca)
    v = base()
    escrever("app.py", "VALOR = 2\n")
    r = v.verificar()
    assert r.etapa == "teste de fumaça" and "AssertionError" in r.resumo
    assert "impacto" not in _feitas(projeto)


def test_projeto_toml_ilegivel_nao_vira_sucesso(base, escrever):
    escrever(".agente/projeto.toml", "[verificacao\n")
    v = base()
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    assert v.verificar().estado == "indisponivel"


def test_referencia_a_nome_removido(cfg, ctx, escrever):
    escrever("a.py", SOMA)
    escrever("b.py", "from a import somar\n\nX = somar(1, 2)\n")
    v = VerificadorProjeto(cfg, ctx)
    v.iniciar()
    escrever("a.py", SOMA.replace("somar", "adicionar"))
    r = v.verificar()
    assert r.etapa == "impacto" and "b.py:3" in r.resumo


def test_falhas_antigas_nao_contam_mas_sao_avisadas(base, escrever):
    escrever("test_outro.py", "def test_outro():\n    assert False\n")
    escrever("velho.py", "import os\n")
    v = base()
    escrever("velho.py", "import os\n\nY = 1\n")
    r = v.verificar()
    assert r.estado == "ok" and r.relacionado_antigo == ""
    assert any("test_outro.py::test_outro" in item for item in r.ressalvas)
    assert any("ruff" in item for item in r.ressalvas)


def test_teste_relacionado_que_ja_falhava_e_informado(base, escrever):
    escrever("a.py", "def somar(a, b):\n    return a - b\n")
    v = base()
    escrever("a.py", "def somar(a, b):\n    return a * b\n")
    r = v.verificar()
    assert r.estado == "ok" and "test_a.py::test_somar" in r.relacionado_antigo


def test_apagar_os_testes_nao_e_sucesso(base, projeto):
    v = base()
    (projeto / "test_a.py").unlink()
    r = v.verificar()
    assert r.estado == "falhou" and "apagados" in r.resumo


def test_sem_permissao_nao_executa_nem_conclui_como_verificado(base, escrever, ctx):
    pedidos = []
    ctx.permissoes.confirmar = lambda p: pedidos.append(p) or "nao"
    v = base()
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    r = v.verificar()
    assert r.estado == "indisponivel" and len(pedidos) == 1


@pytest.mark.parametrize("total, esperado", [(True, 1), (False, 5)])
def test_confirmacoes_com_e_sem_isolamento_total(base, escrever, ctx, total, esperado):
    pedidos = []
    ctx.permissoes.confirmar = lambda p: pedidos.append(p) or "sim"
    ctx.isolador().total = total
    v = base()
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    assert v.verificar().ok
    assert len(pedidos) == esperado  # base (ruff e testes) + ruff, relacionados e suíte


@pytest.mark.parametrize("modulo", ["ruff", "pytest"])
def test_ferramenta_ausente_nao_vira_sucesso(base, escrever, modulo):
    v = base()
    original = v.isolado.rodar

    def rodar(comando, etapa):
        if modulo in comando:
            return Execucao(1, "", f"python: No module named {modulo}", 0.1)
        return original(comando, etapa)

    v.isolado.rodar = rodar
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    r = v.verificar()
    assert r.estado == "indisponivel" and modulo in r.resumo


def test_teste_travado_e_falha(cfg, ctx, escrever):
    curto = replace(cfg, verificacao=replace(cfg.verificacao, tempo_s=5))
    escrever("a.py", SOMA)
    escrever("test_a.py", TESTE)
    v = VerificadorProjeto(curto, ctx)
    v.iniciar()
    escrever("a.py", "def somar(a, b):\n    while True:\n        pass\n")
    r = v.verificar()
    assert r.estado == "falhou" and r.etapa == "testes relacionados"


def test_cancelar_no_meio_fica_registrado(base, escrever, projeto):
    v = base()

    def cancelar(comando, etapa):
        raise KeyboardInterrupt

    v.isolado.rodar = cancelar
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    with pytest.raises(KeyboardInterrupt):
        v.verificar()
    registro = (projeto / ".agente" / "verificacao.json").read_text(encoding="utf-8")
    assert '"cancelada"' in registro


def test_arquivo_ignorado_pelo_git_tambem_e_conferido(cfg, ctx, escrever):
    escrever(".gitignore", "local.py\n")
    v = VerificadorProjeto(cfg, ctx)
    v.iniciar()
    escrever("local.py", "def (:\n")
    assert v.alterados() == []
    assert v.verificar(["local.py"]).etapa == "sintaxe"


def test_arquivo_criado_pelos_testes_na_medicao_nao_e_alteracao(base, escrever):
    escrever("test_grava.py", "def test_grava():\n    open('saida.txt', 'w').write('x')\n")
    v = base()
    assert v.alterados() == []

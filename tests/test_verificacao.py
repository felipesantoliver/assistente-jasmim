"""Verificação com ruff e pytest de verdade, pelo executor do computador."""

import sys

import pytest

from jasmim.config import carregar_config
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.projeto_config import comando_fumaca
from jasmim.nucleo.verificacao import VerificadorReal
from jasmim.restauracao import Restauracao

SOMA = "def somar(a, b):\n    return a + b\n"
TESTE = "from a import somar\n\n\ndef test_somar():\n    assert somar(1, 2) == 3\n"


@pytest.fixture
def ctx(dados_tmp, projeto, escrever):
    escrever("a.py", SOMA)
    escrever("test_a.py", TESTE)
    contexto = criar_contexto(carregar_config(), projeto, confirmar=lambda _: "sim")
    contexto.eventos = []
    contexto.emissor.assinar(contexto.eventos.append)
    return contexto


def verificar(ctx, mudancas: dict[str, str], **opcoes):
    r = Restauracao(ctx.projeto, ctx.projeto.parent / "dados")
    r.antes_de_alterar()
    for nome, conteudo in mudancas.items():
        (ctx.projeto / nome).write_text(conteudo, encoding="utf-8", newline="")
    return VerificadorReal(**opcoes).verificar(ctx, r)


def passos(ctx):
    return [e.dados["titulo"] for e in ctx.eventos if e.tipo == "etapa_iniciada"]


def test_mudanca_correta_passa_por_todos_os_passos(ctx):
    v = verificar(ctx, {"a.py": SOMA + "\n\ndef dobro(x):\n    return 2 * x\n"})
    assert v.ok and not v.notas, v
    assert len(passos(ctx)) == 6


@pytest.mark.parametrize(
    "conteudo, passo, trecho",
    [
        ("def somar(a, b:\n", "sintaxe", "a.py:1"),
        ("def somar(a, b):\n    return a + c\n", "ruff", "F821"),
        ("def somar(a, b):\n    return a - b\n", "testes", "test_somar"),
    ],
)
def test_para_no_primeiro_passo_que_falha(ctx, conteudo, passo, trecho):
    v = verificar(ctx, {"a.py": conteudo})
    assert (v.ok, v.passo) == (False, passo) and trecho in v.resumo, v
    assert passos(ctx)[-1] == f"verificacao.{passo}"


def test_teste_relacionado_vem_antes_da_suite(ctx, escrever):
    escrever("test_outro.py", "def test_nada():\n    pass\n")
    v = verificar(ctx, {"a.py": "def somar(a, b):\n    return a * b\n"})
    assert v.passo == "testes_relacionados" and "test_somar" in v.resumo, v


def test_falha_que_ja_existia_nao_reprova(ctx, escrever):
    escrever("test_b.py", "def test_quebrado():\n    assert False\n")
    escrever("velho.py", "x = nao_existe\n")
    v = verificar(ctx, {"velho.py": "x = nao_existe\ny = 1\n"})
    assert v.ok, v
    assert any("ruff" in n for n in v.notas) and any("pytest" in n for n in v.notas)


def test_teste_novo_que_falha_reprova(ctx):
    v = verificar(ctx, {"test_c.py": "def test_c():\n    assert 1 == 2\n"})
    assert not v.ok and "test_c" in v.resumo, v


def test_nome_removido_ainda_usado_reprova_no_impacto(ctx, projeto):
    (projeto / "test_a.py").unlink()
    (projeto / "b.py").write_text("from a import somar\n\nX = somar(1, 2)\n")
    v = verificar(ctx, {"a.py": "def adicionar(a, b):\n    return a + b\n"})
    assert (v.ok, v.passo) == (False, "impacto") and "b.py:3" in v.resumo, v


def test_fumaca_do_projeto(ctx, dados_tmp):
    dados_tmp.raiz.mkdir(exist_ok=True)
    (dados_tmp.raiz / "projetos.toml").write_text(
        f'[[projeto]]\npasta = \'{ctx.projeto}\'\nfumaca = ["python", "main.py"]\n',
        encoding="utf-8",
    )
    comando = comando_fumaca(dados_tmp.raiz, ctx.projeto)
    assert comando == ["python", "main.py"]
    (ctx.projeto / "main.py").write_text("print('ok')\n")
    v = verificar(ctx, {"main.py": "raise SystemExit(3)\n"}, fumaca=comando)
    assert (v.ok, v.passo) == (False, "fumaca"), v


def test_sem_autorizacao_so_confere_o_que_nao_executa(ctx):
    pedidos = []
    ctx.permissoes.nivel = "perguntar"
    ctx.permissoes.confirmar = lambda p: pedidos.append(p) or "nao"
    v = verificar(ctx, {"a.py": "def somar(a, b):\n    return a - b\n"})
    assert v.ok and len(pedidos) == 1 and pedidos[0]["acao"].startswith("verificar"), v
    assert v.notas and "ruff" in v.notas[0]


def test_estilo_nao_reprova_sem_configuracao_do_projeto(ctx, escrever):
    estilo = (
        SOMA
        + "\n\ndef junta(x=[]):\n    try:\n        return x\n    except Exception:\n        pass\n"
    )
    assert verificar(ctx, {"a.py": estilo}).ok
    escrever("ruff.toml", '[lint]\nselect = ["B"]\n')  # o projeto pede mais: vale o dele
    v = verificar(ctx, {"a.py": estilo + "\n"})
    assert v.ok  # B006 já existia antes desta segunda mudança
    v = verificar(ctx, {"a.py": estilo + "\n\ndef outra(y={}):\n    return y\n"})
    assert (v.ok, v.passo) == (False, "ruff") and "B006" in v.resumo, v


def test_ferramenta_ausente_vira_nota(ctx, monkeypatch):
    def falso(modulo):
        codigo = f"import sys; sys.exit('No module named {modulo}')"
        return [sys.executable, "-c", codigo]

    monkeypatch.setattr("jasmim.nucleo.verificacao.RUFF", falso("ruff"))
    monkeypatch.setattr("jasmim.nucleo.verificacao.PYTEST", falso("pytest"))
    v = verificar(ctx, {"a.py": SOMA + "\n"})
    assert v.ok and set(v.notas) == {"ruff não instalado", "pytest não instalado"}, v


def test_pytest_que_quebra_nao_vira_falha_antiga(ctx, monkeypatch):
    quebra = [sys.executable, "-c", "raise PermissionError('nul')"]
    monkeypatch.setattr("jasmim.nucleo.verificacao.PYTEST", quebra)
    v = verificar(ctx, {"a.py": SOMA + "\n"})
    assert v.ok and any("não foi possível" in n for n in v.notas), v
    assert not any("já falhava" in n for n in v.notas), v

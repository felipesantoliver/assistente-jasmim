"""ruff e pytest dentro do isolamento completo (AppContainer no Windows, bwrap no Linux).

No PC de teste, é o que confirma que a verificação roda no AppContainer.
"""

import pytest

from jasmim.config import carregar_config
from jasmim.execucao.detectar import detectar
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.verificacao import VerificadorReal
from jasmim.restauracao import Restauracao


def test_ruff_pytest_e_linha_de_base_isolados(dados_tmp, projeto, escrever):
    isolador = detectar().isolador
    if not isolador.total:
        pytest.skip("sem isolamento total neste computador")
    escrever("test_b.py", "def test_velho():\n    assert False\n")
    escrever("a.py", "def somar(a, b):\n    return a + b\n")
    escrever("test_a.py", "from a import somar\n\n\ndef test_s():\n    assert somar(1, 2) == 3\n")
    cfg = carregar_config()
    ctx = criar_contexto(cfg, projeto, confirmar=lambda _: "nao")
    ctx.permissoes.nivel = "automatico"
    saidas = []
    ctx.emissor.assinar(lambda e: saidas.append(e.dados) if e.tipo == "saida" else None)
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar()
    escrever("a.py", "def somar(a, b):\n    return a - b\n")
    v = VerificadorReal().verificar(ctx, r)
    assert (v.ok, v.passo) == (False, "testes_relacionados"), (v, saidas)
    assert "FAILED test_a.py" in v.resumo, v
    escrever("a.py", "def somar(a, b):\n    return b + a\n")
    v = VerificadorReal().verificar(ctx, r)
    # a nota só aparece se a linha de base rodou de verdade dentro do isolamento
    assert v.ok and v.notas == ("pytest já falhava antes desta tarefa",), (v, saidas)

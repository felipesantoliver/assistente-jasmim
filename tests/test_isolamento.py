"""Isolamento real. Cada teste só roda onde o sistema permite; o resto é pulado com o motivo."""

import shutil
import sys

import pytest

from jasmim.execucao.autoteste import testar as autotestar
from jasmim.execucao.detectar import detectar
from jasmim.execucao.processo import Limites, executar

linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="só no Linux")
windows = pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")


def _aprovado(isolador):
    relatorio = autotestar(isolador)
    if not relatorio.aprovado:
        pytest.skip(f"{isolador.nome} não funciona aqui: {relatorio.erro or relatorio}")
    return relatorio


@linux
def test_bwrap_isola_rede_arquivos_e_segredos(projeto, escrever):
    from jasmim.execucao.linux import IsoladorBwrap

    if not shutil.which("bwrap"):
        pytest.skip("bwrap não instalado")
    isolador = IsoladorBwrap()
    assert _aprovado(isolador).total
    escrever(".env", "SENHA=123\n")
    escrever(".git/config", "[remote]\n")
    codigo = """
for nome in (".env", ".git/config"):
    try:
        print(open(nome).read())
    except OSError:
        print("bloqueado")
"""
    r = executar(isolador, ["python", "-c", codigo], projeto, Limites())
    assert r.codigo == 0 and "SENHA" not in r.saida and "remote" not in r.saida, r.erros
    grava = "open('.git/x', 'w')"
    assert executar(isolador, ["python", "-c", grava], projeto, Limites()).codigo != 0


@linux
def test_unshare_bloqueia_rede_mas_nao_confina_escrita():
    from jasmim.execucao.linux import IsoladorUnshare

    if not shutil.which("unshare"):
        pytest.skip("unshare não instalado")
    relatorio = _aprovado(IsoladorUnshare())
    assert not relatorio.escrita_fora_bloqueada and not relatorio.total


@windows
def test_appcontainer(projeto):
    """Se o AppContainer não passar, o teste é pulado com o motivo (ver `pytest -rs`)."""
    from jasmim.execucao.windows import IsoladorAppContainer

    isolador = IsoladorAppContainer()
    assert _aprovado(isolador).total
    r = executar(isolador, ["python", "-c", "print('ok')"], projeto, Limites())
    assert r.saida.strip() == "ok"


def test_deteccao_sempre_devolve_um_isolador_coerente():
    d = detectar()
    final = d.relatorios[-1]
    assert final.isolador == d.isolador.nome and final.roda, final.erro
    assert d.isolador.total == final.total and d.isolador.permitido
    recusa = detectar(sem_isolamento="recusar").isolador
    assert recusa.permitido == recusa.total

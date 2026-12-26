"""Pastas criadas dentro do AppContainer precisam continuar acessíveis a quem as criou."""

import sys

import pytest

from jasmim.execucao.autoteste import testar as autotestar
from jasmim.execucao.processo import Limites, executar

CODIGO = """
import os, pathlib, tempfile
pasta = pathlib.Path("nova")
pasta.mkdir(mode=0o700)
(pasta / "a.txt").write_text("ok")
(pathlib.Path(tempfile.mkdtemp()) / "b.txt").write_text("ok")
print(os.listdir(pasta))
"""


@pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")
def test_appcontainer_usa_as_pastas_que_cria(projeto):
    from jasmim.execucao.windows import IsoladorAppContainer

    isolador = IsoladorAppContainer()
    if not autotestar(isolador).aprovado:
        pytest.skip("AppContainer não funciona aqui")
    r = executar(isolador, ["python", "-c", CODIGO], projeto, Limites())
    assert r.codigo == 0 and "a.txt" in r.saida, r.erros

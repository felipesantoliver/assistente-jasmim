"""Execução monitorada, pelo modo parcial (existe em todo sistema)."""

import os
import time

import psutil
import pytest

from jasmim.execucao.parcial import IsoladorParcial
from jasmim.execucao.processo import Limites, executar


def _py(projeto, codigo, **limites):
    return executar(IsoladorParcial(), ["python", "-c", codigo], projeto, Limites(**limites))


def test_roda_na_pasta_do_projeto_e_separa_saidas(projeto):
    codigo = "import os,sys; print(os.getcwd()); print('é', file=sys.stderr); sys.exit(3)"
    r = _py(projeto, codigo)
    assert (r.codigo, r.motivo) == (3, None)
    assert os.path.samefile(r.saida.strip(), projeto) and r.erros.strip() == "é"
    assert not list((projeto / ".agente" / "tmp").iterdir())


def test_variaveis_do_usuario_nao_vazam(projeto, monkeypatch):
    monkeypatch.setenv("MINHA_CHAVE", "valor")
    assert _py(projeto, "import os; print('MINHA_CHAVE' in os.environ)").saida.strip() == "False"


def test_saida_longa_fica_com_inicio_e_fim(projeto):
    r = _py(projeto, "print('A'*5000 + 'MEIO' + 'B'*5000)", saida_max_chars=200)
    assert r.saida.startswith("AAAA") and r.saida.rstrip().endswith("BBBB")
    assert "MEIO" not in r.saida and len(r.saida) < 260


def test_tempo_limite_mata_os_filhos(projeto):
    codigo = (
        "import subprocess,sys,time;"
        "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
        "print(p.pid,flush=True);time.sleep(60)"
    )
    inicio = time.monotonic()
    r = _py(projeto, codigo, tempo_s=5)
    assert r.motivo == "tempo" and time.monotonic() - inicio < 20
    filho = int(r.saida.split()[0])
    for _ in range(100):
        try:
            if psutil.Process(filho).status() == psutil.STATUS_ZOMBIE:
                break
        except psutil.NoSuchProcess:
            break
        time.sleep(0.05)
    else:
        pytest.fail("o processo filho continuou vivo")


def test_limite_de_memoria(projeto):
    codigo = "import time; x = b'a' * (800 << 20); time.sleep(5); print('passou')"
    r = _py(projeto, codigo, memoria_mib=200)
    assert "passou" not in r.saida and (r.motivo == "memoria" or "MemoryError" in r.erros)


def test_guarda_de_rede_do_modo_parcial(projeto):
    codigo = "import socket; socket.create_connection(('192.0.2.1', 9), 2)"
    assert "PermissionError" in _py(projeto, codigo).erros
    local = "import socket; a,b = socket.socketpair(); print('ok')"
    assert _py(projeto, local).saida.strip() == "ok"


def test_comando_inexistente(projeto):
    with pytest.raises(FileNotFoundError):
        executar(IsoladorParcial(), ["nao-existe-xyz"], projeto, Limites())

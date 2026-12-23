import sys
from pathlib import Path

import pytest

from jasmim import i18n
from jasmim.dados import Dados
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.servidor.gerenciador import ServidorLlama

FALSO = Path(__file__).with_name("falso_llama_server.py")


@pytest.fixture(autouse=True)
def _idioma_pt():
    i18n.definir_idioma("pt")


@pytest.fixture
def cmd_falso():
    return [sys.executable, str(FALSO)]


@pytest.fixture
def modelo_falso(tmp_path):
    caminho = tmp_path / "modelo.gguf"
    caminho.write_bytes(b"GGUF")
    return caminho


@pytest.fixture
def dados_tmp(tmp_path, monkeypatch):
    raiz = tmp_path / "dados"
    monkeypatch.setenv("JASMIM_DADOS", str(raiz))
    return Dados(raiz)


@pytest.fixture(scope="module")
def servidor_falso(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("srv")
    modelo = pasta / "m.gguf"
    modelo.write_bytes(b"GGUF")
    servidor = ServidorLlama(
        comando_base=[sys.executable, str(FALSO)],
        modelo=modelo,
        ctx=4096,
        ngl=0,
        log_path=pasta / "log.txt",
        porta=0,
        timeout_inicio_s=30,
    )
    servidor.iniciar()
    yield servidor
    servidor.parar()


@pytest.fixture
def cliente(servidor_falso):
    return ClienteLlama(servidor_falso.url_base, timeout_s=15)


@pytest.fixture
def projeto(tmp_path):
    pasta = tmp_path / "projeto"
    pasta.mkdir()
    return pasta


@pytest.fixture
def escrever(projeto):
    def _escrever(nome: str, conteudo: str = "x\n") -> Path:
        caminho = projeto / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(conteudo, encoding="utf-8", newline="")
        return caminho

    return _escrever

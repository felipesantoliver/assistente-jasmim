import os
import sys
from pathlib import Path

import pytest

from jasmim import i18n
from jasmim.config import carregar_config
from jasmim.dados import Dados
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.servidor import sessao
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


@pytest.fixture(scope="module")
def ambiente_real():
    """(cliente, cfg) com o modelo registrado de verdade. Exige JASMIM_TESTE_REAL=1."""
    if os.environ.get("JASMIM_TESTE_REAL") != "1":
        pytest.skip("defina JASMIM_TESTE_REAL=1")
    i18n.definir_idioma("pt")
    cfg = carregar_config()
    modelo, comando = sessao.modelo_registrado(cfg), sessao.comando_base(cfg)
    if modelo is None or comando is None:
        pytest.skip("modelo ou llama-server ausente (jasmim sobre)")
    ctx, ngl = sessao.parametros(cfg)
    with sessao.servidor_de_tarefa(
        cfg, modelo=modelo, comando=comando, log="llama-server-teste-real.log"
    ) as cliente:
        print(f"\nmodelo: {modelo.name} | contexto {ctx} | camadas na GPU {ngl}")
        yield cliente, cfg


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

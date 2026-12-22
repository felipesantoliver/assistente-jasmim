import hashlib
import io
import sys
import tarfile
import threading
import zipfile
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jasmim.config import carregar_config
from jasmim.servidor import binario
from jasmim.servidor.download import ErroDownload


@pytest.mark.parametrize(
    ("plataforma", "backend", "esperado"),
    [
        ("win32", "vulkan", "llama-b1-bin-win-vulkan-x64.zip"),
        ("win32", "cpu", "llama-b1-bin-win-cpu-x64.zip"),
        ("linux", "vulkan", "llama-b1-bin-ubuntu-vulkan-x64.tar.gz"),
        ("linux", "cpu", "llama-b1-bin-ubuntu-x64.tar.gz"),
    ],
)
def test_nome_do_asset(plataforma, backend, esperado):
    assert binario.nome_asset("b1", backend, plataforma=plataforma, maquina="AMD64") == esperado


def test_plataformas_sem_build_sao_recusadas():
    with pytest.raises(ErroDownload):
        binario.nome_asset("b1", "cpu", plataforma="darwin", maquina="x86_64")
    with pytest.raises(ErroDownload):
        binario.nome_asset("b1", "cpu", plataforma="linux", maquina="aarch64")


def _arquivo_falso(asset):
    exe = binario.nome_executavel()
    buffer = io.BytesIO()
    if asset.endswith(".zip"):
        with zipfile.ZipFile(buffer, "w") as zf:
            zf.writestr(f"{exe}", "binario")
    else:
        with tarfile.open(fileobj=buffer, mode="w:gz") as tf:
            info = tarfile.TarInfo(f"llama-b1/{exe}")
            info.size = len(b"binario")
            info.mode = 0o644
            tf.addfile(info, io.BytesIO(b"binario"))
    return buffer.getvalue()


def test_instala_verifica_e_localiza(dados_tmp):
    cfg = carregar_config()
    asset = binario.nome_asset("b1", "vulkan")
    conteudo = _arquivo_falso(asset)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(conteudo)))
            self.end_headers()
            self.wfile.write(conteudo)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    servidor = replace(
        cfg.servidor,
        llama_cpp_tag="b1",
        sha256_binario={asset: hashlib.sha256(conteudo).hexdigest()},
    )
    cfg = replace(cfg, servidor=servidor)
    try:
        caminho = binario.instalar(cfg, base_url=base)
    finally:
        srv.shutdown()
    assert caminho.name == binario.nome_executavel()
    assert caminho.read_text() == "binario"
    if sys.platform != "win32":
        assert caminho.stat().st_mode & 0o100
    assert binario.localizar(cfg.dados, "b1", "vulkan") == caminho
    assert binario.instalar(cfg, base_url="http://127.0.0.1:1") == caminho  # já instalado


def test_recusa_binario_sem_sha(dados_tmp):
    cfg = carregar_config()
    cfg = replace(cfg, servidor=replace(cfg.servidor, llama_cpp_tag="b999", sha256_binario={}))
    with pytest.raises(ErroDownload) as info:
        binario.instalar(cfg, base_url="http://127.0.0.1:1")
    assert info.value.codigo == "sha_binario_ausente"

import hashlib
import io
import tarfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jasmim.servidor import download
from jasmim.servidor.download import (
    ErroDownload,
    ErroRede,
    EspacoInsuficiente,
    HashInvalido,
)

CONTEUDO = bytes(range(256)) * 4096  # 1 MiB


class Opcoes:
    aceitar_range = True
    cortar_apos = None  # corta a conexão uma vez após N bytes
    requisicoes: list = []


@pytest.fixture
def servidor_http():
    Opcoes.aceitar_range, Opcoes.cortar_apos, Opcoes.requisicoes = True, None, []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == "/ausente":
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            inicio = 0
            faixa = self.headers.get("Range")
            Opcoes.requisicoes.append(faixa)
            if faixa and Opcoes.aceitar_range:
                inicio = int(faixa.split("=")[1].rstrip("-"))
                self.send_response(206)
            else:
                self.send_response(200)
            corpo = CONTEUDO[inicio:]
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            if Opcoes.cortar_apos is not None:
                corte, Opcoes.cortar_apos = Opcoes.cortar_apos, None
                self.wfile.write(corpo[:corte])
                self.wfile.flush()
                self.close_connection = True
                return
            self.wfile.write(corpo)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


SHA = hashlib.sha256(CONTEUDO).hexdigest()


def test_baixa_e_verifica(servidor_http, tmp_path):
    progresso = []
    destino = download.baixar(
        f"{servidor_http}/arq",
        tmp_path / "a.bin",
        sha256=SHA,
        tamanho_esperado=len(CONTEUDO),
        progresso=lambda f, t: progresso.append((f, t)),
    )
    assert destino.read_bytes() == CONTEUDO
    assert not (tmp_path / "a.bin.parcial").exists()
    assert progresso[-1] == (len(CONTEUDO), len(CONTEUDO))


def test_ja_baixado_nao_baixa_de_novo(servidor_http, tmp_path):
    (tmp_path / "a.bin").write_bytes(CONTEUDO)
    download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", sha256=SHA)
    assert Opcoes.requisicoes == []


def test_hash_errado_descarta(servidor_http, tmp_path):
    with pytest.raises(HashInvalido):
        download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", sha256="0" * 64)
    assert not (tmp_path / "a.bin").exists()
    assert not (tmp_path / "a.bin.parcial").exists()


def test_retoma_do_parcial(servidor_http, tmp_path):
    (tmp_path / "a.bin.parcial").write_bytes(CONTEUDO[:1000])
    download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", sha256=SHA)
    assert (tmp_path / "a.bin").read_bytes() == CONTEUDO
    assert Opcoes.requisicoes == ["bytes=1000-"]


def test_servidor_que_ignora_range_recomeca(servidor_http, tmp_path):
    Opcoes.aceitar_range = False
    (tmp_path / "a.bin.parcial").write_bytes(b"lixo antigo")
    download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", sha256=SHA)
    assert (tmp_path / "a.bin").read_bytes() == CONTEUDO


def test_queda_no_meio_continua_sozinha(servidor_http, tmp_path):
    Opcoes.cortar_apos = 5000
    download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", sha256=SHA, espera_s=0.01)
    assert (tmp_path / "a.bin").read_bytes() == CONTEUDO
    assert Opcoes.requisicoes[1] == "bytes=5000-"


def test_404_falha_na_hora(servidor_http, tmp_path):
    with pytest.raises(ErroRede):
        download.baixar(f"{servidor_http}/ausente", tmp_path / "a.bin", espera_s=0.01)
    assert Opcoes.requisicoes == []


def test_tamanho_errado_descarta(servidor_http, tmp_path):
    with pytest.raises(ErroDownload) as info:
        download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", tamanho_esperado=10)
    assert info.value.codigo == "tamanho_invalido"
    assert not (tmp_path / "a.bin.parcial").exists()


def test_espaco_insuficiente(servidor_http, tmp_path, monkeypatch):
    class Uso:
        free = 1024

    monkeypatch.setattr(download.shutil, "disk_usage", lambda _: Uso)
    with pytest.raises(EspacoInsuficiente):
        download.baixar(f"{servidor_http}/arq", tmp_path / "a.bin", tamanho_esperado=10**9)


def test_sha256_arquivo(tmp_path):
    (tmp_path / "x").write_bytes(CONTEUDO)
    assert download.sha256_arquivo(tmp_path / "x") == SHA


def test_extrai_zip_e_recusa_caminho_inseguro(tmp_path):
    ok = tmp_path / "ok.zip"
    with zipfile.ZipFile(ok, "w") as zf:
        zf.writestr("pasta/llama-server", "x")
    download.extrair_zip(ok, tmp_path / "saida")
    assert (tmp_path / "saida" / "pasta" / "llama-server").read_text() == "x"
    ruim = tmp_path / "ruim.zip"
    with zipfile.ZipFile(ruim, "w") as zf:
        zf.writestr("../fora.txt", "x")
    with pytest.raises(ErroDownload) as info:
        download.extrair_zip(ruim, tmp_path / "saida2")
    assert info.value.codigo == "zip_inseguro"


def test_extrai_tar_e_recusa_caminho_inseguro(tmp_path):
    def montar(nome_interno):
        caminho = tmp_path / f"{abs(hash(nome_interno))}.tar.gz"
        with tarfile.open(caminho, "w:gz") as tf:
            info = tarfile.TarInfo(nome_interno)
            info.size = 1
            tf.addfile(info, io.BytesIO(b"x"))
        return caminho

    download.extrair_tar(montar("b/llama-server"), tmp_path / "saida")
    assert (tmp_path / "saida" / "b" / "llama-server").exists()
    with pytest.raises(ErroDownload):
        download.extrair_tar(montar("../fora"), tmp_path / "saida2")


def test_sha_do_hugging_face(servidor_http, monkeypatch):
    import json
    import urllib.request

    resposta = {"siblings": [{"rfilename": "m.gguf", "lfs": {"sha256": "AB" * 32, "size": 7}}]}

    class Fake(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *a, **k: Fake(json.dumps(resposta).encode())
    )
    assert download.obter_sha256_hf("u/r", "m.gguf") == ("ab" * 32, 7)
    with pytest.raises(ErroRede):
        download.obter_sha256_hf("u/r", "outro.gguf")

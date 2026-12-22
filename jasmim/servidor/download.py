"""Download com retomada e SHA-256; extração segura de zip e tar; consulta ao Hugging Face."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import shutil
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

Progresso = Callable[[int, int | None], None]
BLOCO = 1 << 20
MARGEM_DISCO = 64 << 20
USER_AGENT = "assistente-jasmim"


class ErroDownload(Exception):
    """Falha ao obter ou verificar um arquivo. `codigo` e `params` alimentam o texto i18n."""

    def __init__(self, codigo: str, **params: Any) -> None:
        super().__init__(f"{codigo}: {params}")
        self.codigo = codigo
        self.params = params


class HashInvalido(ErroDownload):
    def __init__(self, esperado: str, obtido: str) -> None:
        super().__init__("hash_invalido", esperado=esperado, obtido=obtido)


class EspacoInsuficiente(ErroDownload):
    def __init__(self, pasta: Path, faltam_mib: int) -> None:
        super().__init__("espaco_insuficiente", pasta=str(pasta), faltam=faltam_mib)


class ErroRede(ErroDownload):
    def __init__(self, url: str, motivo: str) -> None:
        super().__init__("rede", url=url, motivo=motivo)


def sha256_arquivo(caminho: Path | str, progresso: Progresso | None = None) -> str:
    resumo = hashlib.sha256()
    total = Path(caminho).stat().st_size
    feito = 0
    with open(caminho, "rb") as arquivo:
        while bloco := arquivo.read(BLOCO):
            resumo.update(bloco)
            feito += len(bloco)
            if progresso:
                progresso(feito, total)
    return resumo.hexdigest()


def _checar_espaco(pasta: Path, parcial: Path, tamanho: int | None) -> None:
    if not tamanho:
        return
    ja_baixado = parcial.stat().st_size if parcial.exists() else 0
    precisa = max(tamanho - ja_baixado, 0) + MARGEM_DISCO
    livre = shutil.disk_usage(pasta).free
    if livre < precisa:
        raise EspacoInsuficiente(pasta, (precisa - livre) >> 20)


def _transferir(url: str, parcial: Path, progresso: Progresso | None, timeout_s: float) -> None:
    """Uma tentativa: continua de onde parou (Range) ou recomeça se o servidor ignorar."""
    inicio = parcial.stat().st_size if parcial.exists() else 0
    cabecalhos = {"User-Agent": USER_AGENT}
    if inicio:
        cabecalhos["Range"] = f"bytes={inicio}-"
    try:
        resposta = urllib.request.urlopen(  # noqa: S310 - URL https definida pela configuração
            urllib.request.Request(url, headers=cabecalhos), timeout=timeout_s
        )
    except urllib.error.HTTPError as erro:
        if erro.code == 416 and inicio:
            return  # o arquivo parcial já tem o tamanho todo
        raise
    with resposta:
        retomou = bool(inicio) and resposta.status == 206
        if inicio and not retomou:
            inicio = 0
        tamanho_resposta = resposta.headers.get("Content-Length")
        total = int(tamanho_resposta) + inicio if tamanho_resposta else None
        baixados = inicio
        with open(parcial, "ab" if retomou else "wb") as saida:
            while bloco := resposta.read(BLOCO):
                saida.write(bloco)
                baixados += len(bloco)
                if progresso:
                    progresso(baixados, total)
        if total is not None and baixados != total:
            raise ConnectionError(f"download incompleto: {baixados} de {total} bytes")


def baixar(
    url: str,
    destino: Path | str,
    *,
    sha256: str | None = None,
    tamanho_esperado: int | None = None,
    progresso: Progresso | None = None,
    ao_verificar: Callable[[], None] | None = None,
    timeout_s: float = 30.0,
    tentativas: int = 4,
    espera_s: float = 1.0,
) -> Path:
    """Baixa `url` para `destino` (via arquivo .parcial), com retomada e verificação."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if sha256 and destino.is_file() and sha256_arquivo(destino) == sha256.lower():
        return destino
    parcial = destino.with_name(destino.name + ".parcial")
    _checar_espaco(destino.parent, parcial, tamanho_esperado)
    for tentativa in range(tentativas):
        try:
            _transferir(url, parcial, progresso, timeout_s)
            break
        except (urllib.error.URLError, http.client.HTTPException, OSError) as erro:
            definitivo = isinstance(erro, urllib.error.HTTPError) and erro.code < 500
            if definitivo or tentativa == tentativas - 1:
                raise ErroRede(url, str(erro)) from erro
            time.sleep(espera_s * 2**tentativa)
    if tamanho_esperado and parcial.stat().st_size != tamanho_esperado:
        obtido = parcial.stat().st_size
        parcial.unlink(missing_ok=True)
        raise ErroDownload("tamanho_invalido", esperado=tamanho_esperado, obtido=obtido)
    if sha256:
        if ao_verificar:
            ao_verificar()
        obtido_sha = sha256_arquivo(parcial)
        if obtido_sha != sha256.lower():
            parcial.unlink(missing_ok=True)
            raise HashInvalido(sha256.lower(), obtido_sha)
    os.replace(parcial, destino)
    return destino


def _dentro(base: Path, alvo: Path) -> bool:
    return alvo == base or base in alvo.parents


def extrair_zip(arquivo: Path | str, destino: Path | str) -> None:
    destino = Path(destino).resolve()
    with zipfile.ZipFile(arquivo) as zf:
        for item in zf.infolist():
            if not _dentro(destino, (destino / item.filename).resolve()):
                raise ErroDownload("zip_inseguro", nome=item.filename)
        zf.extractall(destino)


def extrair_tar(arquivo: Path | str, destino: Path | str) -> None:
    destino = Path(destino).resolve()
    with tarfile.open(arquivo) as tf:
        for item in tf.getmembers():
            if not _dentro(destino, (destino / item.name).resolve()):
                raise ErroDownload("zip_inseguro", nome=item.name)
        if hasattr(tarfile, "data_filter"):
            tf.extractall(destino, filter="data")
        else:  # Python 3.11 antes da 3.11.4
            tf.extractall(destino)  # noqa: S202 - caminhos já validados acima


def obter_sha256_hf(
    repo: str, arquivo: str, *, base_url: str = "https://huggingface.co", timeout_s: float = 30.0
) -> tuple[str, int]:
    """SHA-256 e tamanho de um arquivo LFS segundo a API do Hugging Face."""
    url = f"{base_url}/api/models/{repo}?blobs=true"
    pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout_s) as resposta:  # noqa: S310
            dados = json.load(resposta)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as erro:
        raise ErroRede(url, str(erro)) from erro
    for item in dados.get("siblings", []):
        lfs = item.get("lfs") or {}
        if item.get("rfilename") == arquivo and lfs.get("sha256"):
            return str(lfs["sha256"]).lower(), int(lfs.get("size") or item.get("size") or 0)
    raise ErroRede(url, f"arquivo {arquivo} não encontrado no repositório")

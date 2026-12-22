"""Instalação do llama-server oficial (ggml-org/llama.cpp), sempre com SHA-256 verificado."""

from __future__ import annotations

import platform
import stat
import sys
from pathlib import Path

from jasmim.config import Config
from jasmim.dados import Dados, gravar_json_atomico
from jasmim.servidor import download
from jasmim.servidor.download import ErroDownload, Progresso

BASE_URL = "https://github.com/ggml-org/llama.cpp/releases/download"


def nome_asset(
    tag: str, backend: str, *, plataforma: str | None = None, maquina: str | None = None
) -> str:
    """Nome do arquivo oficial da release para esta plataforma (somente x86-64)."""
    plataforma = plataforma or sys.platform
    maquina = (maquina or platform.machine()).lower()
    if maquina not in ("amd64", "x86_64"):
        raise ErroDownload("plataforma", plataforma=f"{plataforma}/{maquina}")
    if plataforma == "win32":
        so, extensao = "win", "zip"
        sufixo = "vulkan-x64" if backend == "vulkan" else "cpu-x64"
    elif plataforma.startswith("linux"):
        so, extensao = "ubuntu", "tar.gz"
        sufixo = "vulkan-x64" if backend == "vulkan" else "x64"
    else:
        raise ErroDownload("plataforma", plataforma=plataforma)
    return f"llama-{tag}-bin-{so}-{sufixo}.{extensao}"


def nome_executavel() -> str:
    return "llama-server.exe" if sys.platform == "win32" else "llama-server"


def pasta_instalacao(dados: Dados, tag: str, backend: str) -> Path:
    return dados.binarios / f"{tag}-{backend}"


def localizar(dados: Dados, tag: str, backend: str) -> Path | None:
    """Caminho do llama-server já instalado (com marcador .ok), ou None."""
    pasta = pasta_instalacao(dados, tag, backend)
    if not (pasta / ".ok").is_file():
        return None
    for candidato in pasta.rglob(nome_executavel()):
        if candidato.is_file():
            return candidato
    return None


def instalar(cfg: Config, *, base_url: str = BASE_URL, progresso: Progresso | None = None) -> Path:
    """Baixa, verifica e extrai o llama-server da tag fixada. Recusa binário sem SHA-256."""
    tag, backend = cfg.servidor.llama_cpp_tag, cfg.servidor.backend
    existente = localizar(cfg.dados, tag, backend)
    if existente:
        return existente
    asset = nome_asset(tag, backend)
    sha = cfg.servidor.sha256_binario.get(asset)
    if not sha:
        raise ErroDownload("sha_binario_ausente", asset=asset)
    cfg.dados.garantir()
    arquivo = download.baixar(
        f"{base_url}/{tag}/{asset}", cfg.dados.cache / asset, sha256=sha, progresso=progresso
    )
    pasta = pasta_instalacao(cfg.dados, tag, backend)
    if asset.endswith(".zip"):
        download.extrair_zip(arquivo, pasta)
    else:
        download.extrair_tar(arquivo, pasta)
    executavel = next((p for p in pasta.rglob(nome_executavel()) if p.is_file()), None)
    if executavel is None:
        raise ErroDownload("binario_ausente", asset=asset)
    if sys.platform != "win32":
        executavel.chmod(executavel.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP)
    gravar_json_atomico(pasta / ".ok", {"asset": asset, "sha256": sha, "tag": tag})
    return executavel

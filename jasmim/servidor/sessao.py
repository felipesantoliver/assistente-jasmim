"""O que é preciso para subir o llama-server numa tarefa, com chave de API só em memória."""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from jasmim.config import Config
from jasmim.dados import ler_estado
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.servidor import binario
from jasmim.servidor.calibracao import ler_calibracao
from jasmim.servidor.gerenciador import ServidorLlama


def comando_base(cfg: Config) -> list[str] | None:
    if cfg.servidor.comando:
        return list(cfg.servidor.comando)
    caminho = binario.localizar(cfg.dados, cfg.servidor.llama_cpp_tag, cfg.servidor.backend)
    return [str(caminho)] if caminho else None


def pasta_do_comando(cfg: Config, comando: list[str]) -> Path | None:
    return None if cfg.servidor.comando else Path(comando[0]).parent


def modelo_registrado(cfg: Config) -> Path | None:
    caminho = ler_estado(cfg.dados).get("modelo_arquivo")
    return Path(caminho) if caminho and Path(caminho).is_file() else None


def parametros(cfg: Config) -> tuple[int, int]:
    """(contexto, camadas na GPU) da calibração; sem ela, o primeiro candidato."""
    calibracao = ler_calibracao(cfg.dados)
    if calibracao:
        return calibracao["ctx"], calibracao["ngl"]
    ctx, ngl = cfg.calibracao.candidatos[0]
    return ctx, 0 if cfg.servidor.backend == "cpu" else ngl


@contextmanager
def servidor_de_tarefa(
    cfg: Config, *, modelo: Path, comando: list[str], log: str = "llama-server-tarefa.log"
) -> Iterator[ClienteLlama]:
    """Sobe um llama-server que só aceita esta sessão e o encerra na saída."""
    chave = secrets.token_urlsafe(32)
    ctx, ngl = parametros(cfg)
    servidor = ServidorLlama(
        comando_base=comando,
        modelo=modelo,
        ctx=ctx,
        ngl=ngl,
        log_path=cfg.dados.logs / log,
        host=cfg.servidor.host,
        porta=0,
        extras=(*cfg.servidor.flags, *cfg.servidor.extras),
        timeout_inicio_s=cfg.servidor.inicio_timeout_s,
        cwd=pasta_do_comando(cfg, comando),
        env={"LLAMA_API_KEY": chave},  # pelo ambiente, para não aparecer na linha de comando
    )
    with servidor:
        yield ClienteLlama(
            servidor.url_base,
            timeout_s=cfg.cliente.timeout_s,
            formato_esquema=cfg.cliente.formato_esquema,
            chave=chave,
        )

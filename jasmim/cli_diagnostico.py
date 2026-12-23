"""Subcomandos `diagnostico` e `diagnostico-isolamento`."""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
from collections.abc import Callable

from jasmim import diagnostico
from jasmim.config import Config
from jasmim.execucao.detectar import detectar
from jasmim.i18n import t


def _imprimir(texto: str) -> None:
    """O log pode ter caracteres que o console do Windows (cp1252) não escreve."""
    codificacao = sys.stdout.encoding or "utf-8"
    print(texto.encode(codificacao, errors="replace").decode(codificacao))


def _detectar(cfg: Config):
    return detectar(sem_isolamento=cfg.execucao.sem_isolamento, python=cfg.execucao.python)


def cmd_isolamento(args: argparse.Namespace, cfg: Config) -> int:
    deteccao = _detectar(cfg)
    _imprimir(diagnostico.isolamento(deteccao))
    return 0 if deteccao.relatorios[-1].roda else 1


def registrar(sub, cmd_sobre: Callable[[argparse.Namespace, Config], int]) -> None:
    def cmd_geral(args: argparse.Namespace, cfg: Config) -> int:
        with contextlib.redirect_stdout(io.StringIO()) as sobre:
            cmd_sobre(args, cfg)
        _imprimir(diagnostico.relatorio_geral(cfg, sobre.getvalue(), _detectar(cfg)))
        return 0

    sub.add_parser("diagnostico", help=t("cli.ajuda.diagnostico")).set_defaults(func=cmd_geral)
    isolamento = sub.add_parser(
        "diagnostico-isolamento", help=t("cli.ajuda.diagnostico_isolamento")
    )
    isolamento.set_defaults(func=cmd_isolamento)

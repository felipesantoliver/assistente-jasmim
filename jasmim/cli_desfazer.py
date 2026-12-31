"""Comando `jasmim desfazer`: lista os pontos de restauração de uma pasta e volta a um deles."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from jasmim.config import Config
from jasmim.i18n import t
from jasmim.restauracao import CopiasRestaurador, ErroRestauracao, Ponto, Resultado

SIM = ("s", "sim", "y", "yes")


def _estado(ponto: Ponto) -> str:
    if ponto.desfeito:
        return t("desfazer.estado.desfeito")
    return t("desfazer.estado.pronto" if ponto.selado else "desfazer.estado.incompleto")


def _listar(restaurador: CopiasRestaurador, pontos: list[Ponto]) -> None:
    print(t("desfazer.backend", pasta=restaurador.armazem.pasta))
    for p in pontos:
        quando = datetime.fromisoformat(p.criado).astimezone().strftime("%d/%m %H:%M")
        arquivos = ", ".join(p.arquivos) or "-"
        dados = {"id": p.id, "quando": quando, "estado": _estado(p), "arquivos": arquivos}
        print(t("desfazer.item", pedido=p.pedido, **dados))


def _relatar(r: Resultado) -> int:
    if r.ok:
        restaurados = ", ".join(r.restaurados) or "-"
        apagados = ", ".join(r.removidos) or "-"
        print(t("desfazer.ok", restaurados=restaurados, apagados=apagados))
        return 0
    nomes = ", ".join(r.conflitos or r.sem_copia)
    if r.motivo == "falha":
        nomes = ", ".join(r.erros + r.sem_copia)
    print(t(f"desfazer.{r.motivo}", nomes=nomes), file=sys.stderr)
    return 1


def cmd_desfazer(args: argparse.Namespace, cfg: Config) -> int:
    pasta = Path(args.pasta).expanduser()
    if not pasta.is_dir():
        print(t("tarefa.pasta_invalida", pasta=args.pasta), file=sys.stderr)
        return 1
    restaurador = CopiasRestaurador(cfg.dados.raiz, pasta.resolve())
    try:
        pontos = restaurador.listar()
        pendentes = [p for p in pontos if not p.desfeito]
        if args.listar and pontos:
            _listar(restaurador, pontos)
            return 0
        ident = args.ponto or (pendentes[0].id if pendentes else "")
        if not ident or args.listar:
            print(t("desfazer.vazio"))
            return 0 if args.listar else 1
        if args.forcar:
            print(t("desfazer.previa", nomes=", ".join(restaurador.prever(ident)) or "-"))
            try:
                resposta = input(t("desfazer.confirmar") + " ").strip().lower()
            except EOFError:
                resposta = ""
            if resposta not in SIM:
                return 1
        return _relatar(restaurador.desfazer_ponto(ident, forcar=args.forcar))
    except ErroRestauracao as erro:
        print(t("desfazer.erro", detalhe=erro), file=sys.stderr)
        return 1


def registrar(sub: argparse._SubParsersAction) -> None:
    desfazer = sub.add_parser("desfazer", help=t("cli.ajuda.desfazer"))
    desfazer.add_argument("ponto", nargs="?", help=t("cli.ajuda.ponto"))
    desfazer.add_argument("--pasta", required=True, help=t("cli.ajuda.pasta"))
    desfazer.add_argument("--listar", action="store_true", help=t("cli.ajuda.listar"))
    desfazer.add_argument("--forcar", action="store_true", help=t("cli.ajuda.forcar"))
    desfazer.set_defaults(func=cmd_desfazer)

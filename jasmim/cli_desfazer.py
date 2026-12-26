"""Comando `jasmim desfazer`: volta os arquivos ao estado anterior a uma tarefa."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jasmim.config import Config
from jasmim.i18n import t
from jasmim.restauracao import Relatorio, abrir, listar_pontos


def _imprimir(r: Relatorio) -> None:
    grupos = (
        ("desfazer.restaurar", r.restaurados),
        ("desfazer.remover", r.removidos),
        ("desfazer.conflito", r.conflitos),
        ("desfazer.fora", r.fora),
    )
    for chave, nomes in grupos:
        for nome in nomes:
            print(t(chave, nome=nome))


def cmd_desfazer(args: argparse.Namespace, cfg: Config) -> int:
    pasta = Path(args.pasta).expanduser()
    if not pasta.is_dir():
        print(t("tarefa.pasta_invalida", pasta=args.pasta), file=sys.stderr)
        return 1
    pontos = listar_pontos(pasta, cfg.dados.raiz)
    if args.listar:
        for p in pontos:
            marca = t("desfazer.marca_desfeito") if p.desfeito else ""
            print(f"{p.id}  {p.criado}{marca}  {p.pedido}")
        if not pontos:
            print(t("desfazer.nada"))
        return 0
    escolhidos = [p for p in pontos if (p.id == args.ponto if args.ponto else not p.desfeito)]
    if not escolhidos:
        print(t("desfazer.nada"))
        return 1
    restauracao = abrir(pasta, cfg.dados.raiz, escolhidos[0])
    print(f"{escolhidos[0].id}  {escolhidos[0].pedido}")
    try:
        previsto = restauracao.desfazer(forcar=args.forcar, simular=True)
        _imprimir(previsto)
        total = len(previsto.restaurados) + len(previsto.removidos)
        if not total:
            print(t("desfazer.nada"))
            return 1 if previsto.conflitos else 0
        try:
            resposta = input(t("desfazer.confirmar") + " ").strip().lower()
        except EOFError:
            resposta = ""
        if resposta not in ("s", "sim", "y", "yes"):
            return 0
        feito = restauracao.desfazer(forcar=args.forcar)
    except OSError as erro:
        print(t("erro.restauracao", motivo=erro), file=sys.stderr)
        return 1
    print(t("desfazer.feito", n=len(feito.restaurados) + len(feito.removidos)))
    return 0


def registrar(sub: argparse._SubParsersAction) -> None:
    desfazer = sub.add_parser("desfazer", help=t("cli.ajuda.desfazer"))
    desfazer.add_argument("--pasta", required=True, help=t("cli.ajuda.pasta"))
    desfazer.add_argument("--listar", action="store_true", help=t("cli.ajuda.listar"))
    desfazer.add_argument("--ponto", help=t("cli.ajuda.ponto"))
    desfazer.add_argument("--forcar", action="store_true", help=t("cli.ajuda.forcar"))
    desfazer.set_defaults(func=cmd_desfazer)

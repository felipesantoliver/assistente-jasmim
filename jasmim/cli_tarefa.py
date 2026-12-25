"""Comandos `jasmim tarefa` (modo Oficina) e `jasmim conversa` (modo Conversa)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jasmim.config import Config
from jasmim.eventos import Emissor, Evento
from jasmim.ferramentas import criar_contexto, terminal
from jasmim.i18n import t
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.nucleo.conversa import conversar
from jasmim.nucleo.orcamento import estimativa_passo_s
from jasmim.nucleo.orquestrador import executar_tarefa
from jasmim.nucleo.papeis import CONFIGURACOES
from jasmim.nucleo.projeto_config import comando_fumaca
from jasmim.nucleo.resultado import ResultadoTarefa
from jasmim.nucleo.verificacao import VerificadorReal
from jasmim.servidor import sessao
from jasmim.servidor.calibracao import ler_calibracao
from jasmim.servidor.gerenciador import ServidorFalhou

PASSOS_TIPICOS = (2, 5)
MAX_SAIDA = 1500


def mostrar(evento: Evento) -> None:
    """Versão de terminal dos cartões de etapa da interface."""
    d = evento.dados
    if evento.tipo == "progresso":
        print(t(d["mensagem"], **d.get("params", {})), flush=True)
    elif evento.tipo == "etapa_iniciada":
        print(f"  > {t(d['titulo'])}: {d.get('comando') or ''}")
    elif evento.tipo == "saida":
        print(d["texto"][-MAX_SAIDA:])
    elif evento.tipo == "erro":
        print("  ! " + t(d["mensagem"], **d.get("params", {})))
    elif evento.tipo == "entrega":
        for arquivo in d["arquivos"]:
            print(f"  + {arquivo['caminho']} ({arquivo['tamanho']} B)")


def resumo(r: ResultadoTarefa, pasta: Path | None = None) -> None:
    print()
    print(r.texto)
    print()
    print(t("tarefa.resultado", estado=r.estado))
    print(
        t(
            "tarefa.consumo",
            tempo=r.duracao_s,
            chamadas=r.chamadas,
            entrada=r.tokens_entrada,
            saida=r.tokens_saida,
        )
    )
    if r.arquivos:
        print(t("tarefa.arquivos", nomes=", ".join(r.arquivos)))
    if r.ponto and r.arquivos:
        print(t("tarefa.como_desfazer", pasta=pasta))
    if r.trilha:
        print(t("tarefa.trilha", passos=" > ".join(f"{p}:{a}" for p, a in r.trilha)))


def _pasta(args: argparse.Namespace) -> Path | None:
    if not args.pasta:
        return None
    pasta = Path(args.pasta).expanduser()
    return pasta.resolve() if pasta.is_dir() else None


def _requisitos(cfg: Config) -> tuple[Path, list[str]] | None:
    modelo, comando = sessao.modelo_registrado(cfg), sessao.comando_base(cfg)
    if modelo is None:
        print(t("servidor.sem_modelo"), file=sys.stderr)
    elif comando is None:
        print(t("servidor.sem_binario"), file=sys.stderr)
    else:
        return modelo, comando
    return None


def _emissor() -> Emissor:
    emissor = Emissor()
    emissor.assinar(mostrar)
    return emissor


def _oficina(
    cliente: ClienteLlama, cfg: Config, pasta: Path, args: argparse.Namespace
) -> ResultadoTarefa:
    ctx = criar_contexto(
        cfg,
        pasta,
        emissor=_emissor(),
        confirmar=terminal.confirmar,
        responder=terminal.responder,
    )
    fumaca = comando_fumaca(cfg.dados.raiz, pasta)
    passo = estimativa_passo_s(ler_calibracao(cfg.dados))
    if passo:
        minimo, maximo = (round(passo * n) for n in PASSOS_TIPICOS)
        print(t("tarefa.estimativa", passo=round(passo), minimo=minimo, maximo=maximo))
    return executar_tarefa(
        cliente,
        cfg,
        ctx,
        args.pedido,
        configuracao=getattr(args, "modo", "A"),
        verificador=VerificadorReal(cfg.tarefa.tempo_verificacao_s, fumaca),
        pensar_planejador=getattr(args, "pensar_planejador", False),
    )


def _rodar(args: argparse.Namespace, cfg: Config, oficina: bool) -> int:
    pasta = _pasta(args)
    if (oficina or args.pasta) and pasta is None:
        print(t("tarefa.pasta_invalida", pasta=args.pasta), file=sys.stderr)
        return 1
    requisitos = _requisitos(cfg)
    if requisitos is None:
        return 1
    modelo, comando = requisitos
    print(t("servidor.iniciando"), flush=True)
    try:
        with sessao.servidor_de_tarefa(cfg, modelo=modelo, comando=comando) as cliente:
            if oficina:
                r = _oficina(cliente, cfg, pasta, args)
            else:
                ctx = criar_contexto(cfg, pasta, emissor=_emissor()) if pasta else None
                r = conversar(cliente, cfg, args.pedido, ctx=ctx, emissor=_emissor())
            resumo(r, pasta)
            if r.estado == "precisa_oficina":
                return _oferecer_oficina(cliente, cfg, pasta, args)
    except ServidorFalhou as erro:
        log = cfg.dados.logs / "llama-server-tarefa.log"
        print(t("servidor.falhou", causa=erro.causa, log=log), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(t("tarefa.cancelada"), file=sys.stderr)
        return 130
    return 0 if r.estado == "concluida" else 1


def _oferecer_oficina(
    cliente: ClienteLlama, cfg: Config, pasta: Path | None, args: argparse.Namespace
) -> int:
    """Nada muda sozinho: a Oficina só abre com um "s" do usuário."""
    if pasta is None:
        print(t("conversa.precisa_pasta"))
        return 0
    try:
        resposta = input(t("conversa.oferta") + " ").strip().lower()
    except EOFError:
        resposta = ""
    if resposta not in ("s", "sim", "y", "yes"):
        return 0
    r = _oficina(cliente, cfg, pasta, args)
    resumo(r, pasta)
    return 0 if r.estado == "concluida" else 1


def cmd_tarefa(args: argparse.Namespace, cfg: Config) -> int:
    return _rodar(args, cfg, oficina=True)


def cmd_conversa(args: argparse.Namespace, cfg: Config) -> int:
    return _rodar(args, cfg, oficina=False)


def registrar(sub: argparse._SubParsersAction) -> None:
    tarefa = sub.add_parser("tarefa", help=t("cli.ajuda.tarefa"))
    tarefa.add_argument("pedido")
    tarefa.add_argument("--pasta", required=True, help=t("cli.ajuda.pasta"))
    tarefa.add_argument(
        "--modo", choices=CONFIGURACOES, default="A", type=str.upper, help=t("cli.ajuda.modo")
    )
    tarefa.add_argument(
        "--pensar-planejador", action="store_true", help=t("cli.ajuda.pensar_planejador")
    )
    tarefa.set_defaults(func=cmd_tarefa)
    conversa = sub.add_parser("conversa", help=t("cli.ajuda.conversa"))
    conversa.add_argument("pedido")
    conversa.add_argument("--pasta", help=t("cli.ajuda.pasta"))
    conversa.set_defaults(func=cmd_conversa)

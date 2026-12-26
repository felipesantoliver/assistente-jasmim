"""Comando `jasmim medir`: as tarefas de referência, retomável."""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

from jasmim import __version__
from jasmim.config import Config
from jasmim.execucao.detectar import detectar
from jasmim.execucao.isolador import Isolador
from jasmim.i18n import t
from jasmim.medicao import preparo, relatorio, tarefas
from jasmim.medicao.acoes import medir_acoes
from jasmim.medicao.execucao import ModeloIndisponivel, medir_uma, rodar_isolado
from jasmim.medicao.registro import Sessao
from jasmim.nucleo.cliente import ErroCliente
from jasmim.servidor import sessao as servidor
from jasmim.servidor.calibracao import ler_calibracao
from jasmim.servidor.gerenciador import ServidorFalhou

DOCS = tarefas.TESTES.parent / "docs"


def escolher(casos: dict, grupos: list[str], idents: list[str]) -> list:
    """Sem filtro, todas. Nome que não existe é erro (ValueError)."""
    grupos = [g.upper() for g in grupos]
    idents = [i.upper() for i in idents]
    desconhecidos = [g for g in grupos if g not in {c.grupo for c in casos.values()}]
    desconhecidos += [i for i in idents if i not in casos]
    if desconhecidos:
        raise ValueError(", ".join(desconhecidos))
    return [
        c
        for c in casos.values()
        if (not grupos and not idents) or c.grupo in grupos or c.id in idents
    ]


def publicar_relatorio(sessao: Sessao, todas: list[str]) -> None:
    """Na pasta da sessão e em docs/ do repositório."""
    registros = sessao.execucoes()
    if not registros:
        return
    meta = sessao.ler_json("sessao.json") or {}
    md = relatorio.markdown(meta, registros, sessao.ler_json("acoes.json"), todas)
    destinos = [sessao.pasta, DOCS] if DOCS.is_dir() else [sessao.pasta]
    for pasta in destinos:
        (pasta / "medicao-fase0.md").write_text(md, encoding="utf-8", newline="\n")
        (pasta / "medicao-fase0.csv").write_text(
            relatorio.tabela_csv(registros), encoding="utf-8", newline="\n"
        )


def _preparar(casos: list, raiz: Path, isolador: Isolador, python: str) -> bool:
    print(t("medir.gabaritos"), flush=True)

    def avisar(ident: str, motivo: str) -> None:
        print(f"  {ident}: {motivo or 'ok'}", flush=True)

    pasta = raiz / "gabaritos"
    falhas = preparo.conferir(casos, pasta, rodar_isolado(isolador, python), avisar)
    if falhas:
        print(t("medir.gabaritos_falharam", n=len(falhas)), file=sys.stderr)
        return False
    shutil.rmtree(pasta, ignore_errors=True)
    return True


def _meta(cfg: Config, modelo: Path) -> dict:
    ctx, ngl = servidor.parametros(cfg)
    calibracao = ler_calibracao(cfg.dados) or {}
    return {
        "inicio": datetime.now().isoformat(timespec="minutes"),
        "versao": __version__,
        "modelo": modelo.name,
        "ctx": ctx,
        "ngl": ngl,
        "temperatura": cfg.amostragem.temperatura,
        "vram_mib": calibracao.get("vram_estimada_mib"),
    }


def _laco(sessao: Sessao, casos: list, modos: list[str], args, cfg, modelo, comando, isolador):
    """Alterna A e B em cada tarefa: um relatório parcial já compara os dois."""
    plano = [(c, m, r) for r in range(1, args.repeticoes + 1) for c in casos for m in modos]
    feitas = sessao.feitas()
    todas = list(tarefas.carregar())
    completo = not args.grupo and not args.tarefa
    with servidor.servidor_de_tarefa(
        cfg, modelo=modelo, comando=comando, log="llama-server-medicao.log"
    ) as cliente:
        if completo and sessao.ler_json("acoes.json") is None:
            print(t("medir.acoes"), flush=True)
            sessao.gravar_json("acoes.json", medir_acoes(cliente, cfg))
        for n, (caso, modo, repeticao) in enumerate(plano, 1):
            if (caso.id, modo, repeticao) in feitas:
                continue
            print(
                t("medir.execucao", n=n, total=len(plano), tarefa=caso.id, modo=modo, r=repeticao),
                flush=True,
            )
            pasta = sessao.pasta / "trabalho" / f"{caso.id}-{modo}-{repeticao}"
            r = medir_uma(
                caso,
                modo,
                repeticao,
                pasta=pasta,
                cliente=cliente,
                cfg=cfg,
                isolador=isolador,
            )
            sessao.anotar(r)
            publicar_relatorio(sessao, todas)
            marca = t("medir.certa") if r["sucesso"] else relatorio.limpar(r["motivo"])
            tempo = round(r["tempo_s"])
            print(t("medir.resultado", marca=marca, tempo=tempo, n=r["chamadas"]), flush=True)
    publicar_relatorio(sessao, todas)


def cmd_medir(args: argparse.Namespace, cfg: Config) -> int:
    if not (tarefas.TESTES / "fixtures").is_dir():
        print(t("medir.sem_fixtures"), file=sys.stderr)
        return 1
    try:
        casos = escolher(tarefas.carregar(), args.grupo, args.tarefa)
    except ValueError as erro:
        print(t("medir.desconhecida", nomes=erro), file=sys.stderr)
        return 1
    if ausentes := preparo.faltando(casos):
        print(t("medir.faltam", modulos=", ".join(ausentes)), file=sys.stderr)
        return 1
    isolador = detectar(sem_isolamento="recusar", python=cfg.execucao.python).isolador
    if not isolador.total:
        print(t("medir.sem_isolamento"), file=sys.stderr)
        return 1
    raiz = cfg.dados.raiz.resolve() / "medicao"
    raiz.mkdir(parents=True, exist_ok=True)
    try:
        if not _preparar(casos, raiz, isolador, cfg.execucao.python):
            return 1
        if args.so_gabaritos:
            print(t("medir.gabaritos_ok"))
            return 0
        modelo, comando = servidor.modelo_registrado(cfg), servidor.comando_base(cfg)
        if modelo is None or comando is None:
            print(t("servidor.sem_modelo" if modelo is None else "servidor.sem_binario"))
            return 1
        sessao = Sessao.ultima(raiz) if args.retomar else None
        sessao = sessao or Sessao.nova(raiz, _meta(cfg, modelo))
        print(t("medir.sessao", nome=sessao.pasta.name), flush=True)
        modos = [args.modo] if args.modo else ["A", "B"]
        _laco(sessao, casos, modos, args, cfg, modelo, comando, isolador)
    except KeyboardInterrupt:
        print(t("medir.interrompida"), file=sys.stderr)
        return 130
    except ServidorFalhou as erro:
        log = cfg.dados.logs / "llama-server-medicao.log"
        print(t("servidor.falhou", causa=erro.causa, log=log), file=sys.stderr)
        return 1
    except (ModeloIndisponivel, ErroCliente) as erro:
        print(t("medir.modelo_caiu", motivo=str(erro)[:300]), file=sys.stderr)
        return 1
    print(t("medir.fim"))
    return 0


def _positivo(texto: str) -> int:
    valor = int(texto)
    if valor < 1:
        raise argparse.ArgumentTypeError(texto)
    return valor


def registrar(sub: argparse._SubParsersAction) -> None:
    medir = sub.add_parser("medir", help=t("cli.ajuda.medir"))
    medir.add_argument("--grupo", action="append", default=[], help=t("cli.ajuda.grupo"))
    medir.add_argument("--tarefa", action="append", default=[], help=t("cli.ajuda.tarefa_id"))
    medir.add_argument("--repeticoes", type=_positivo, default=1, help=t("cli.ajuda.repeticoes"))
    medir.add_argument("--modo", choices=["A", "B"], type=str.upper, help=t("cli.ajuda.modo"))
    medir.add_argument("--retomar", action="store_true", help=t("cli.ajuda.retomar"))
    medir.add_argument("--so-gabaritos", action="store_true", help=t("cli.ajuda.so_gabaritos"))
    medir.set_defaults(func=cmd_medir)

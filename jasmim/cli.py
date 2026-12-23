"""Linha de comando da fase 1: modelo, servidor e calibração."""

from __future__ import annotations

import argparse
import platform
import shlex
import sys
import time
from collections.abc import Callable
from pathlib import Path

from jasmim import __version__, cli_diagnostico, i18n
from jasmim.config import IDIOMAS, Config, ConfigInvalida, carregar_config
from jasmim.dados import gravar_estado, ler_estado
from jasmim.eventos import Emissor, Evento
from jasmim.i18n import t
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.servidor import binario, download
from jasmim.servidor.calibracao import CalibracaoFalhou, calibrar, ler_calibracao
from jasmim.servidor.download import ErroDownload
from jasmim.servidor.gerenciador import ServidorFalhou, ServidorLlama


def _barra(rotulo: str) -> Callable[[int, int | None], None]:
    ultimo = 0.0

    def mostrar(feito: int, total: int | None) -> None:
        nonlocal ultimo
        agora = time.monotonic()
        if not total or (feito < total and agora - ultimo < 0.5):
            return
        ultimo = agora
        pct = feito * 100 / total
        texto = t(
            "download.progresso", rotulo=rotulo, pct=pct, feito=feito >> 20, total=total >> 20
        )
        print("\r" + texto, end="\n" if feito >= total else "", flush=True)

    return mostrar


def _comando_base(cfg: Config) -> list[str] | None:
    if cfg.servidor.comando:
        return list(cfg.servidor.comando)
    caminho = binario.localizar(cfg.dados, cfg.servidor.llama_cpp_tag, cfg.servidor.backend)
    return [str(caminho)] if caminho else None


def _cwd(cfg: Config, comando: list[str]) -> Path | None:
    return None if cfg.servidor.comando else Path(comando[0]).parent


def _modelo_registrado(cfg: Config) -> Path | None:
    caminho = ler_estado(cfg.dados).get("modelo_arquivo")
    return Path(caminho) if caminho and Path(caminho).is_file() else None


def _mostrar_evento(evento: Evento) -> None:
    if evento.tipo == "progresso":
        print(t(evento.dados["mensagem"], **evento.dados.get("params", {})))


def cmd_sobre(args: argparse.Namespace, cfg: Config) -> int:
    estado = ler_estado(cfg.dados)
    comando = _comando_base(cfg)
    sistema = f"{platform.system()} {platform.release()} ({platform.machine()})"
    print(t("sobre.titulo"))
    print(t("sobre.versao", valor=__version__))
    print(t("sobre.python", valor=sys.version.split()[0]))
    print(t("sobre.sistema", valor=sistema))
    print(t("sobre.dados", valor=cfg.dados.raiz))
    print(t("sobre.modelo", valor=cfg.modelo.nome))
    print(t("sobre.backend", valor=cfg.servidor.backend))
    print(t("sobre.llama", valor=cfg.servidor.llama_cpp_tag))
    print(t("sobre.estado_modelo", valor=estado.get("modelo_arquivo") or t("sobre.nao_instalado")))
    print(
        t("sobre.estado_binario", valor=" ".join(comando) if comando else t("sobre.nao_instalado"))
    )
    print(t("sobre.licenca"))
    return 0


def cmd_modelo_baixar(args: argparse.Namespace, cfg: Config) -> int:
    cfg.dados.garantir()
    destino = cfg.dados.modelos / cfg.modelo.arquivo
    url = f"https://huggingface.co/{cfg.modelo.repo}/resolve/main/{cfg.modelo.arquivo}"
    sha, tamanho = cfg.modelo.sha256, cfg.modelo.tamanho_bytes or None
    if not sha:
        sha, tamanho_hf = download.obter_sha256_hf(cfg.modelo.repo, cfg.modelo.arquivo)
        tamanho = tamanho or tamanho_hf
        print(t("modelo.sha_ausente", sha=sha))
    print(t("modelo.baixando", arquivo=cfg.modelo.arquivo))
    download.baixar(
        url,
        destino,
        sha256=sha,
        tamanho_esperado=tamanho,
        progresso=_barra(cfg.modelo.arquivo),
        ao_verificar=lambda: print(t("modelo.verificando")),
    )
    gravar_estado(cfg.dados, modelo_arquivo=str(destino))
    print(t("modelo.pronto", caminho=destino))
    return 0


def cmd_modelo_usar(args: argparse.Namespace, cfg: Config) -> int:
    caminho = Path(args.arquivo).expanduser().resolve()
    if not caminho.is_file():
        print(t("modelo.arquivo_inexistente", caminho=caminho), file=sys.stderr)
        return 1
    if args.verificar:
        print(t("modelo.verificando"))
        obtido = download.sha256_arquivo(caminho)
        print(t("modelo.hash", sha=obtido))
        if cfg.modelo.sha256 and obtido != cfg.modelo.sha256:
            esperado, obtido_ = cfg.modelo.sha256, obtido
            print(t("erro.hash_invalido", esperado=esperado, obtido=obtido_), file=sys.stderr)
            return 1
    gravar_estado(cfg.dados, modelo_arquivo=str(caminho))
    print(t("modelo.registrado", caminho=caminho))
    return 0


def cmd_modelo_hash(args: argparse.Namespace, cfg: Config) -> int:
    caminho = Path(args.arquivo).expanduser().resolve()
    if not caminho.is_file():
        print(t("modelo.arquivo_inexistente", caminho=caminho), file=sys.stderr)
        return 1
    print(t("modelo.hash", sha=download.sha256_arquivo(caminho, _barra(caminho.name))))
    return 0


def cmd_modelo_verificar_origem(args: argparse.Namespace, cfg: Config) -> int:
    origem, _ = download.obter_sha256_hf(cfg.modelo.repo, cfg.modelo.arquivo)
    if not cfg.modelo.sha256:
        print(t("modelo.sem_config_sha", origem=origem))
        return 1
    if origem == cfg.modelo.sha256:
        print(t("modelo.origem_confere"))
        return 0
    print(t("modelo.origem_difere", config=cfg.modelo.sha256, origem=origem), file=sys.stderr)
    return 1


def cmd_servidor_instalar(args: argparse.Namespace, cfg: Config) -> int:
    print(t("servidor.instalando", tag=cfg.servidor.llama_cpp_tag, backend=cfg.servidor.backend))
    caminho = binario.instalar(cfg, progresso=_barra("llama-server"))
    print(t("servidor.instalado", caminho=caminho))
    return 0


def _parametros(cfg: Config) -> tuple[int, int]:
    calibracao = ler_calibracao(cfg.dados)
    if calibracao:
        return int(calibracao["ctx"]), int(calibracao["ngl"])
    return cfg.calibracao.candidatos[0]


def cmd_servidor_iniciar(args: argparse.Namespace, cfg: Config) -> int:
    modelo, comando = _modelo_registrado(cfg), _comando_base(cfg)
    if modelo is None:
        print(t("servidor.sem_modelo"), file=sys.stderr)
        return 1
    if comando is None:
        print(t("servidor.sem_binario"), file=sys.stderr)
        return 1
    ctx, ngl = _parametros(cfg)
    servidor = ServidorLlama(
        comando_base=comando,
        modelo=modelo,
        ctx=ctx,
        ngl=ngl,
        log_path=cfg.dados.logs / "llama-server.log",
        host=cfg.servidor.host,
        porta=cfg.servidor.porta,
        extras=cfg.servidor.extras,
        timeout_inicio_s=cfg.servidor.inicio_timeout_s,
        cwd=_cwd(cfg, comando),
    )
    print(t("servidor.iniciando"))
    try:
        servidor.iniciar()
        print(t("servidor.pronto", url=servidor.url_base, ctx=ctx, ngl=ngl))
        while servidor.vivo():
            time.sleep(0.5)
    except ServidorFalhou as erro:
        print(t("servidor.falhou", causa=erro.causa, log=servidor.log_path), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    finally:
        servidor.parar()
    print(t("servidor.parado"))
    return 0


def cmd_servidor_status(args: argparse.Namespace, cfg: Config) -> int:
    url = f"http://{cfg.servidor.host}:{cfg.servidor.porta}"
    if ClienteLlama(url).saude():
        print(t("servidor.status_ok", url=url))
        return 0
    print(t("servidor.status_fora", url=url))
    return 1


def _imprimir_resultado(r: dict) -> None:
    print(
        t(
            "calibracao.resultado",
            ctx=r["ctx"],
            ngl=r["ngl"],
            tok_s=r["tok_s_geracao"],
            pp=r["tok_s_prompt"],
        )
    )
    prefixo = r["prefixo"]
    if prefixo["reaproveitado"]:
        print(t("calibracao.prefixo_sim", cache=prefixo["cache_n"] or 0))
    else:
        print(t("calibracao.prefixo_nao"))
    print(
        t(
            "calibracao.raciocinio_ok"
            if r["raciocinio_desligavel"]
            else "calibracao.raciocinio_falha"
        )
    )
    m = r["memoria"]
    print(
        t(
            "calibracao.memoria",
            livre=m["ram_livre_mib"],
            total=m["ram_total_mib"],
            rss=m["rss_servidor_mib"],
            vram=m["vram_estimada_mib"],
        )
    )
    for aviso in r["avisos"]:
        print(t(aviso["chave"], **aviso["params"]))


def cmd_calibrar(args: argparse.Namespace, cfg: Config) -> int:
    modelo, comando = _modelo_registrado(cfg), _comando_base(cfg)
    if modelo is None:
        print(t("servidor.sem_modelo"), file=sys.stderr)
        return 1
    if comando is None:
        print(t("servidor.sem_binario"), file=sys.stderr)
        return 1
    emissor = Emissor()
    emissor.assinar(_mostrar_evento)
    extras = shlex.split(args.extras or "", posix=sys.platform != "win32")
    try:
        resultado = calibrar(
            cfg,
            modelo=modelo,
            comando_base=comando,
            extras=extras,
            emissor=emissor,
            cwd=_cwd(cfg, comando),
        )
    except CalibracaoFalhou:
        print(t("calibracao.falhou", logs=cfg.dados.logs), file=sys.stderr)
        return 1
    _imprimir_resultado(resultado)
    print(t("calibracao.salvo", caminho=cfg.dados.calibracao_json))
    return 0


def _construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jasmim", description=t("cli.descricao"))
    parser.add_argument("--idioma", choices=IDIOMAS, help=t("cli.ajuda.idioma"))
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("sobre", help=t("cli.ajuda.sobre")).set_defaults(func=cmd_sobre)

    modelo = sub.add_parser("modelo", help=t("cli.ajuda.modelo"))
    acoes = modelo.add_subparsers(dest="acao", required=True)
    acoes.add_parser("baixar", help=t("cli.ajuda.modelo_baixar")).set_defaults(
        func=cmd_modelo_baixar
    )
    usar = acoes.add_parser("usar", help=t("cli.ajuda.modelo_usar"))
    usar.add_argument("arquivo")
    usar.add_argument("--verificar", action="store_true", help=t("cli.ajuda.verificar"))
    usar.set_defaults(func=cmd_modelo_usar)
    hash_ = acoes.add_parser("hash", help=t("cli.ajuda.modelo_hash"))
    hash_.add_argument("arquivo")
    hash_.set_defaults(func=cmd_modelo_hash)
    origem = acoes.add_parser("verificar-origem", help=t("cli.ajuda.modelo_verificar"))
    origem.set_defaults(func=cmd_modelo_verificar_origem)

    servidor = sub.add_parser("servidor", help=t("cli.ajuda.servidor"))
    acoes_s = servidor.add_subparsers(dest="acao", required=True)
    acoes_s.add_parser("instalar", help=t("cli.ajuda.servidor_instalar")).set_defaults(
        func=cmd_servidor_instalar
    )
    acoes_s.add_parser("iniciar", help=t("cli.ajuda.servidor_iniciar")).set_defaults(
        func=cmd_servidor_iniciar
    )
    acoes_s.add_parser("status", help=t("cli.ajuda.servidor_status")).set_defaults(
        func=cmd_servidor_status
    )

    calibra = sub.add_parser("calibrar", help=t("cli.ajuda.calibrar"))
    calibra.add_argument("--extras", help=t("cli.ajuda.extras"))
    calibra.set_defaults(func=cmd_calibrar)
    cli_diagnostico.registrar(sub, cmd_sobre)
    return parser


def _idioma_inicial(argv: list[str], cfg: Config | None) -> str:
    for i, item in enumerate(argv):
        valor = item.split("=", 1)[1] if item.startswith("--idioma=") else None
        if item == "--idioma" and i + 1 < len(argv):
            valor = argv[i + 1]
        if valor in IDIOMAS:
            return valor
    return cfg.idioma if cfg else "pt"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        cfg = carregar_config()
    except ConfigInvalida as erro:
        i18n.definir_idioma(_idioma_inicial(argv, None))
        print(t("erro.config", detalhe=erro), file=sys.stderr)
        return 2
    i18n.definir_idioma(_idioma_inicial(argv, cfg))
    args = _construir_parser().parse_args(argv)
    try:
        return int(args.func(args, cfg))
    except ErroDownload as erro:
        print(t(f"erro.{erro.codigo}", **erro.params), file=sys.stderr)
        return 1

"""As 9 ferramentas do núcleo e o despachante: valida, pede permissão, roda e emite eventos."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema

from jasmim.config import Config
from jasmim.eventos import Emissor
from jasmim.execucao.detectar import detectar
from jasmim.execucao.permissoes import Permissoes
from jasmim.execucao.processo import Limites
from jasmim.ferramentas import (
    acrescentar_ao_arquivo,
    buscar,
    criar_arquivo,
    entregar_arquivos,
    executar,
    perguntar_usuario,
    renomear,
    substituir_trecho,
    ver,
)
from jasmim.ferramentas.base import LEITURA, Contexto, ErroFerramenta, Resultado
from jasmim.i18n import t

MODULOS = {
    m.NOME: m
    for m in (
        ver,
        criar_arquivo,
        substituir_trecho,
        acrescentar_ao_arquivo,
        renomear,
        buscar,
        executar,
        perguntar_usuario,
        entregar_arquivos,
    )
}
ESQUEMAS: dict[str, dict[str, Any]] = {nome: m.ESQUEMA for nome, m in MODULOS.items()}

__all__ = [
    "ESQUEMAS",
    "MODULOS",
    "Contexto",
    "ErroFerramenta",
    "Resultado",
    "criar_contexto",
    "usar",
]


def criar_contexto(
    cfg: Config,
    projeto: Path,
    *,
    emissor: Emissor | None = None,
    confirmar: Callable[[dict[str, Any]], str] | None = None,
    responder: Callable[[dict[str, Any]], str] | None = None,
) -> Contexto:
    """Contexto com os limites e o nível de permissão da configuração."""
    e = cfg.execucao
    return Contexto(
        projeto=projeto,
        emissor=emissor or Emissor(),
        permissoes=Permissoes(e.nivel, confirmar),
        limites=Limites(e.tempo_s, e.memoria_mib, e.saida_max_chars),
        responder=responder,
        criar_isolador=lambda: detectar(sem_isolamento=e.sem_isolamento, python=e.python).isolador,
        python=e.python,
    )


def _falha(ctx: Contexto, etapa: str, erro: ErroFerramenta) -> Resultado:
    chave = f"erro.fer_{erro.codigo}"
    ctx.emissor.emitir(
        "erro", etapa_id=etapa, codigo=erro.codigo, mensagem=chave, params=erro.params
    )
    return Resultado(False, t(chave, **erro.params), codigo_erro=erro.codigo)


def usar(ctx: Contexto, nome: str, args: dict[str, Any]) -> Resultado:
    """Ponto de entrada único do orquestrador. Falha esperada vira Resultado(ok=False)."""
    etapa = ctx.nova_etapa()
    modulo = MODULOS.get(nome)
    if modulo is None:
        return _falha(ctx, etapa, ErroFerramenta("desconhecida", nome=nome))
    try:
        jsonschema.validate(args, modulo.ESQUEMA)
    except jsonschema.ValidationError as erro:
        return _falha(ctx, etapa, ErroFerramenta("argumentos", detalhe=erro.message[:300]))
    inicio = time.monotonic()
    iniciada = False
    resultado = None
    try:
        ctx.permissoes.conferir_nivel(modulo.ACAO)
        plano = modulo.preparar(ctx, args)
        ctx.emissor.emitir(
            "etapa_iniciada",
            etapa_id=etapa,
            titulo=f"ferramenta.{nome}",
            ferramenta=nome,
            comando=plano.comando,
        )
        iniciada = True
        ctx.permissoes.autorizar(ctx.emissor, etapa, modulo.ACAO, plano)
        if ctx.antes_de_alterar and modulo.ACAO != LEITURA:
            ctx.antes_de_alterar(plano.alvos)
        resultado = plano.aplicar(etapa)
    except ErroFerramenta as erro:
        resultado = _falha(ctx, etapa, erro)
    except (OSError, sqlite3.Error) as erro:
        resultado = _falha(ctx, etapa, ErroFerramenta("sistema", motivo=str(erro)))
    finally:
        if iniciada:
            ctx.emissor.emitir(
                "etapa_concluida",
                etapa_id=etapa,
                estado="ok" if resultado and resultado.ok else "erro",
                duracao_s=time.monotonic() - inicio,
                diff=resultado.diff if resultado else None,
            )
    return resultado

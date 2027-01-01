"""Harness de medição: roda as mesmas tarefas nas configurações A e B.

O harness não conhece o agente. Quem o liga ao orquestrador é um Executor, que
recebe o pedido e a pasta do projeto e devolve um ResultadoExecucao. Assim as duas
configurações partem do mesmo estado inicial e são avaliadas pelos mesmos critérios.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from jasmim.medicao.avaliacao import Avaliacao, avaliar
from jasmim.medicao.metricas import (
    AMBIGUO,
    ESTADO_ERRO,
    REFERENCIA,
    Registro,
    ResultadoExecucao,
)
from jasmim.medicao.tarefas import Tarefa, alterados_entre, materializar, snapshot

CONFIGURACOES = ("A", "B")
NOMES_CONFIGURACAO = {"A": "Agente único", "B": "Cadeia de papéis"}
REPETICOES_PADRAO = 3


class Executor(Protocol):
    """Liga o harness a um agente. 'origem' é 'real' só para o modelo de verdade."""

    origem: str

    def executar(self, pedido: str, pasta: Path, configuracao: str) -> ResultadoExecucao: ...


@dataclass(frozen=True)
class Item:
    tarefa: Tarefa
    configuracao: str
    repeticao: int


def plano(
    tarefas: Iterable[Tarefa],
    ambiguos: Iterable[Tarefa] = (),
    configuracoes: Iterable[str] = CONFIGURACOES,
    repeticoes: int = REPETICOES_PADRAO,
) -> list[Item]:
    """Ordem de execução: por repetição, tarefa e configuração (A e B alternadas)."""
    todas = [*tarefas, *ambiguos]
    cfgs = tuple(configuracoes)
    return [
        Item(tarefa, cfg, rep)
        for rep in range(1, repeticoes + 1)
        for tarefa in todas
        for cfg in cfgs
    ]


def _rodar(
    executor: Executor, tarefa: Tarefa, configuracao: str, pasta: Path
) -> tuple[ResultadoExecucao, float]:
    inicio = time.perf_counter()
    try:
        resultado = executor.executar(tarefa.pedido, pasta, configuracao)
    except Exception as exc:  # noqa: BLE001 - uma falha não derruba a medição
        resultado = ResultadoExecucao(estado=ESTADO_ERRO, erro=f"{type(exc).__name__}: {exc}")
    return resultado, time.perf_counter() - inicio


def _registro(
    item: Item,
    origem: str,
    resultado: ResultadoExecucao,
    tempo_s: float,
    alterados: list[str],
    avaliacao: Avaliacao | None,
) -> Registro:
    tarefa = item.tarefa
    if avaliacao is None:
        decisao = resultado.perguntou and not alterados
        sucesso, testes, criterios, lint = decisao, None, None, None
        extras = len(alterados)
        detalhe = "" if decisao else "não perguntou ou alterou arquivos"
    else:
        decisao = not resultado.perguntou
        sucesso = avaliacao.sucesso
        testes, criterios, lint = (
            avaliacao.testes_ok,
            avaliacao.criterios_ok,
            avaliacao.lint_ok,
        )
        extras = len(avaliacao.arquivos_extras)
        detalhe = avaliacao.detalhe
    return Registro(
        conjunto=AMBIGUO if tarefa.correto == "perguntar" else REFERENCIA,
        configuracao=item.configuracao,
        grupo=tarefa.grupo,
        tarefa=tarefa.id,
        repeticao=item.repeticao,
        origem=origem,
        estado=resultado.estado,
        sucesso=sucesso,
        testes_ok=testes,
        criterios_ok=criterios,
        lint_ok=lint,
        decisao_correta=decisao,
        perguntou=resultado.perguntou,
        tempo_s=round(tempo_s, 3),
        chamadas=resultado.chamadas,
        tokens_entrada=resultado.tokens_entrada,
        tokens_saida=resultado.tokens_saida,
        tentativas=resultado.tentativas,
        json_invalidos=resultado.json_invalidos,
        chamadas_repetidas=resultado.chamadas_repetidas,
        acoes=resultado.acoes,
        acoes_corretas=resultado.acoes_corretas,
        arquivos_alterados=len(alterados),
        arquivos_extras=extras,
        erro=resultado.erro,
        detalhe=detalhe,
    )


def executar_item(executor: Executor, item: Item, base: Path) -> Registro:
    """Restaura o projeto inicial, roda o executor e avalia o estado final."""
    tarefa = item.tarefa
    pasta = base / item.configuracao / tarefa.id / f"r{item.repeticao}"
    materializar(tarefa, pasta)
    antes = snapshot(pasta)
    resultado, tempo_s = _rodar(executor, tarefa, item.configuracao, pasta)
    if tarefa.correto == "perguntar":
        alterados = alterados_entre(antes, snapshot(pasta))
        avaliacao = None
    else:
        avaliacao = avaliar(tarefa, pasta, antes)
        alterados = list(avaliacao.alterados)
    return _registro(item, executor.origem, resultado, tempo_s, alterados, avaliacao)


def medir(
    executor: Executor,
    itens: Iterable[Item],
    base: Path,
    ao_terminar: Callable[[Registro], None] | None = None,
) -> list[Registro]:
    """Roda os itens em ordem; ao_terminar recebe cada registro (para gravar já)."""
    registros = []
    for item in itens:
        registro = executar_item(executor, item, base)
        registros.append(registro)
        if ao_terminar is not None:
            ao_terminar(registro)
    return registros

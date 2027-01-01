"""Registros e métricas da medição: por execução, por tarefa e agregadas.

Definições (valem para o relatório):
- sucesso da execução: testes de aceitação e do projeto passam, critérios da tarefa
  cumpridos, nada alterado fora do escopo e ruff sem erros (quando exigido).
- sucesso da tarefa: mais da metade das repetições teve sucesso.
- ação correta: fração das ações (passos) do agente que passaram no esquema, usaram
  ferramenta permitida com argumentos aceitos e não eram repetidas.
- decisão correta: agir nas 25 tarefas; perguntar sem alterar nada nos ambíguos.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

ESTADO_ERRO = "erro_executor"
REFERENCIA = "referencia"
AMBIGUO = "ambiguo"


@dataclass(frozen=True)
class ResultadoExecucao:
    """O que o executor devolve ao harness depois de rodar um pedido."""

    estado: str
    chamadas: int = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    tentativas: int = 0
    json_invalidos: int = 0
    chamadas_repetidas: int = 0
    acoes: int = 0
    acoes_corretas: int = 0
    perguntou: bool = False
    erro: str = ""
    passos: str = ""


@dataclass(frozen=True)
class Registro:
    """Uma execução (tarefa, configuração, repetição) já avaliada."""

    conjunto: str
    configuracao: str
    grupo: str
    tarefa: str
    repeticao: int
    origem: str
    estado: str
    sucesso: bool
    testes_ok: bool | None
    criterios_ok: bool | None
    lint_ok: bool | None
    decisao_correta: bool
    perguntou: bool
    tempo_s: float
    chamadas: int
    tokens_entrada: int
    tokens_saida: int
    tentativas: int
    json_invalidos: int
    chamadas_repetidas: int
    acoes: int
    acoes_corretas: int
    arquivos_alterados: int
    arquivos_extras: int
    erro: str
    detalhe: str

    @property
    def com_erro(self) -> bool:
        return self.estado == ESTADO_ERRO or bool(self.erro)


@dataclass(frozen=True)
class ResumoTarefa:
    configuracao: str
    grupo: str
    tarefa: str
    repeticoes: int
    sucessos: int
    sucesso: bool
    tempo_s: float
    chamadas: float
    tentativas: float
    extras: float


@dataclass(frozen=True)
class Agregado:
    configuracao: str
    grupo: str
    tarefas: int
    execucoes: int
    taxa_sucesso: float | None
    taxa_testes_ok: float | None
    tempo_mediano_s: float | None
    chamadas_mediana: float | None
    tentativas_mediana: float | None
    taxa_json_invalido: float | None
    taxa_chamadas_repetidas: float | None
    taxa_acao_correta: float | None
    taxa_decisao_correta: float | None
    falhas: int
    erros: int
    extras_mediana: float | None


@dataclass(frozen=True)
class AgregadoAmbiguos:
    configuracao: str
    execucoes: int
    taxa_pergunta_correta: float | None
    alteraram_arquivos: int
    tempo_mediano_s: float | None
    chamadas_mediana: float | None
    erros: int


def razao(numerador: float, denominador: float) -> float | None:
    return numerador / denominador if denominador else None


def mediana(valores: Sequence[float]) -> float | None:
    return statistics.median(valores) if valores else None


def _por_tarefa(registros: Iterable[Registro]) -> dict[tuple[str, str], list[Registro]]:
    grupos: dict[tuple[str, str], list[Registro]] = defaultdict(list)
    for r in registros:
        if r.conjunto == REFERENCIA:
            grupos[(r.configuracao, r.tarefa)].append(r)
    return grupos


def resumir_tarefas(registros: Iterable[Registro]) -> list[ResumoTarefa]:
    """Uma linha por (configuração, tarefa), com a mediana das repetições."""
    resumos = []
    for (configuracao, tarefa), rs in sorted(_por_tarefa(registros).items()):
        sucessos = sum(r.sucesso for r in rs)
        resumos.append(
            ResumoTarefa(
                configuracao=configuracao,
                grupo=rs[0].grupo,
                tarefa=tarefa,
                repeticoes=len(rs),
                sucessos=sucessos,
                sucesso=sucessos * 2 > len(rs),
                tempo_s=statistics.median(r.tempo_s for r in rs),
                chamadas=statistics.median(r.chamadas for r in rs),
                tentativas=statistics.median(r.tentativas for r in rs),
                extras=statistics.median(r.arquivos_extras for r in rs),
            )
        )
    return resumos


def agregar(registros: Iterable[Registro], configuracao: str, grupo: str | None = None) -> Agregado:
    """Métricas das 25 tarefas de uma configuração, no conjunto ou num grupo."""
    rs = [
        r
        for r in registros
        if r.conjunto == REFERENCIA
        and r.configuracao == configuracao
        and (grupo is None or r.grupo == grupo)
    ]
    resumos = resumir_tarefas(rs)
    chamadas = sum(r.chamadas for r in rs)
    acoes = sum(r.acoes for r in rs)
    return Agregado(
        configuracao=configuracao,
        grupo=grupo or "todos",
        tarefas=len(resumos),
        execucoes=len(rs),
        taxa_sucesso=razao(sum(t.sucesso for t in resumos), len(resumos)),
        taxa_testes_ok=razao(sum(bool(r.testes_ok) for r in rs), len(rs)),
        tempo_mediano_s=mediana([t.tempo_s for t in resumos]),
        chamadas_mediana=mediana([t.chamadas for t in resumos]),
        tentativas_mediana=mediana([t.tentativas for t in resumos]),
        taxa_json_invalido=razao(sum(r.json_invalidos for r in rs), chamadas),
        taxa_chamadas_repetidas=razao(sum(r.chamadas_repetidas for r in rs), chamadas),
        taxa_acao_correta=razao(sum(r.acoes_corretas for r in rs), acoes),
        taxa_decisao_correta=razao(sum(r.decisao_correta for r in rs), len(rs)),
        falhas=sum(not r.sucesso for r in rs),
        erros=sum(r.com_erro for r in rs),
        extras_mediana=mediana([t.extras for t in resumos]),
    )


def agregar_ambiguos(registros: Iterable[Registro], configuracao: str) -> AgregadoAmbiguos:
    rs = [r for r in registros if r.conjunto == AMBIGUO and r.configuracao == configuracao]
    return AgregadoAmbiguos(
        configuracao=configuracao,
        execucoes=len(rs),
        taxa_pergunta_correta=razao(sum(r.decisao_correta for r in rs), len(rs)),
        alteraram_arquivos=sum(r.arquivos_alterados > 0 for r in rs),
        tempo_mediano_s=mediana([r.tempo_s for r in rs]),
        chamadas_mediana=mediana([r.chamadas for r in rs]),
        erros=sum(r.com_erro for r in rs),
    )


def configuracoes_presentes(registros: Iterable[Registro]) -> list[str]:
    return sorted({r.configuracao for r in registros})


def grupos_presentes(registros: Iterable[Registro]) -> list[str]:
    return sorted({r.grupo for r in registros if r.conjunto == REFERENCIA})

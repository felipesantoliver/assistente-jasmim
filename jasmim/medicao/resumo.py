"""Textos derivados das métricas: resumo das dificuldades e diferenças entre A e B."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from jasmim.medicao.metricas import (
    REFERENCIA,
    Agregado,
    Registro,
    agregar,
    agregar_ambiguos,
    configuracoes_presentes,
    grupos_presentes,
    resumir_tarefas,
)

LIMIAR_TAXA: Final = 0.10
LIMIAR_TEMPO: Final = 1.5
LIMIAR_JSON: Final = 0.02
MAX_LINHAS_RESUMO: Final = 10


def pct(valor: float | None) -> str:
    return "—" if valor is None else f"{100 * valor:.1f}%"


def numero(valor: float | None, casas: int = 0) -> str:
    return "—" if valor is None else f"{valor:.{casas}f}"


def _referencia(registros: Sequence[Registro]) -> list[Registro]:
    return [r for r in registros if r.conjunto == REFERENCIA]


def _pior_grupo(registros: Sequence[Registro], cfg: str) -> Agregado | None:
    grupos = [agregar(registros, cfg, g) for g in grupos_presentes(registros)]
    grupos = [g for g in grupos if g.taxa_sucesso is not None]
    return min(grupos, key=lambda g: g.taxa_sucesso or 0.0, default=None)


def _motivos(registros: Sequence[Registro], cfg: str) -> str:
    falhas = [r for r in registros if r.configuracao == cfg and not r.sucesso]
    contagens = {
        "testes reprovados": sum(r.testes_ok is False for r in falhas),
        "critérios da tarefa": sum(r.criterios_ok is False for r in falhas),
        "arquivos fora do escopo": sum(r.arquivos_extras > 0 for r in falhas),
        "ruff": sum(r.lint_ok is False for r in falhas),
        "erro do executor": sum(r.com_erro for r in falhas),
    }
    ordenados = sorted(((n, m) for m, n in contagens.items() if n), reverse=True)[:3]
    return ", ".join(f"{m} ({n})" for n, m in ordenados)


def resumo_dificuldades(registros: Sequence[Registro]) -> list[str]:
    """Até 10 linhas dizendo onde o modelo mais falha, só com dados medidos."""
    ref = _referencia(registros)
    if not ref:
        return ["Ainda não há execuções registradas."]
    cfgs = configuracoes_presentes(ref)
    linhas = []
    for cfg in cfgs:
        ag = agregar(ref, cfg)
        linhas.append(
            f"{cfg}: {pct(ag.taxa_sucesso)} das tarefas com sucesso "
            f"({ag.tarefas} tarefas, {ag.execucoes} execuções)."
        )
    for cfg in cfgs:
        pior = _pior_grupo(ref, cfg)
        if pior is not None:
            linhas.append(
                f"{cfg}: pior grupo é o {pior.grupo.upper()} ({pct(pior.taxa_sucesso)} de sucesso)."
            )
    resumos = resumir_tarefas(ref)
    por_tarefa: dict[str, dict[str, bool]] = {}
    for t in resumos:
        por_tarefa.setdefault(t.tarefa, {})[t.configuracao] = t.sucesso
    todas = sorted(t for t, s in por_tarefa.items() if not any(s.values()))
    if todas:
        linhas.append("Falham em todas as configurações: " + ", ".join(todas) + ".")
    so_uma = sorted(
        f"{t} (só {next(c for c, ok in s.items() if ok)})"
        for t, s in por_tarefa.items()
        if len(s) > 1 and sum(s.values()) == 1
    )
    if so_uma:
        linhas.append("Só uma configuração acerta: " + ", ".join(so_uma) + ".")
    for cfg in cfgs:
        motivos = _motivos(ref, cfg)
        if motivos:
            linhas.append(f"{cfg}: falhas por {motivos}.")
    for cfg in cfgs:
        ag = agregar(ref, cfg)
        linhas.append(
            f"{cfg}: JSON inválido {pct(ag.taxa_json_invalido)}, chamadas repetidas "
            f"{pct(ag.taxa_chamadas_repetidas)}, "
            f"ação correta {pct(ag.taxa_acao_correta)}."
        )
    for cfg in cfgs:
        amb = agregar_ambiguos(registros, cfg)
        if amb.execucoes:
            linhas.append(
                f"{cfg}: perguntou certo em {pct(amb.taxa_pergunta_correta)} dos pedidos ambíguos."
            )
    return linhas[:MAX_LINHAS_RESUMO]


def diferencas_relevantes(registros: Sequence[Registro]) -> list[str]:
    """Diferenças entre A e B acima dos limiares, no conjunto e por grupo."""
    ref = _referencia(registros)
    if not {"A", "B"} <= set(configuracoes_presentes(ref)):
        return ["Só uma configuração foi medida; não há comparação."]
    saida = []
    for grupo in [None, *grupos_presentes(ref)]:
        a, b = agregar(ref, "A", grupo), agregar(ref, "B", grupo)
        rotulo = "conjunto" if grupo is None else f"grupo {grupo.upper()}"
        if a.taxa_sucesso is not None and b.taxa_sucesso is not None:
            dif = b.taxa_sucesso - a.taxa_sucesso
            if abs(dif) >= LIMIAR_TAXA:
                melhor = "B" if dif > 0 else "A"
                saida.append(
                    f"Sucesso no {rotulo}: {melhor} leva vantagem de "
                    f"{abs(100 * dif):.1f} pontos (A {pct(a.taxa_sucesso)}, "
                    f"B {pct(b.taxa_sucesso)})."
                )
        if a.tempo_mediano_s and b.tempo_mediano_s:
            razao_t = b.tempo_mediano_s / a.tempo_mediano_s
            if razao_t >= LIMIAR_TEMPO or razao_t <= 1 / LIMIAR_TEMPO:
                saida.append(
                    f"Tempo mediano no {rotulo}: B leva {razao_t:.2f}x o tempo de A "
                    f"({numero(a.tempo_mediano_s)} s contra "
                    f"{numero(b.tempo_mediano_s)} s)."
                )
        if a.taxa_json_invalido is not None and b.taxa_json_invalido is not None:
            dif_json = b.taxa_json_invalido - a.taxa_json_invalido
            if abs(dif_json) >= LIMIAR_JSON:
                saida.append(
                    f"JSON inválido no {rotulo}: A {pct(a.taxa_json_invalido)}, "
                    f"B {pct(b.taxa_json_invalido)}."
                )
    return saida or ["Nenhuma diferença acima dos limiares entre A e B."]

"""Relatório em Markdown e CSV dos resultados da medição."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import fields
from datetime import datetime
from pathlib import Path

from jasmim.medicao.harness import CONFIGURACOES, NOMES_CONFIGURACAO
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
from jasmim.medicao.resumo import (
    diferencas_relevantes,
    numero,
    pct,
    resumo_dificuldades,
)

COLUNAS_CSV = [f.name for f in fields(Registro)]


def gravar_csv(registros: Sequence[Registro], caminho: Path) -> None:
    """Uma linha por execução, com as 25 tarefas e os ambíguos (coluna 'conjunto')."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS_CSV)
        escritor.writeheader()
        for r in registros:
            linha = {c: getattr(r, c) for c in COLUNAS_CSV}
            escritor.writerow({c: "" if v is None else v for c, v in linha.items()})


def _tabela(cabecalho: list[str], linhas: list[list[str]]) -> list[str]:
    saida = ["| " + " | ".join(cabecalho) + " |"]
    saida.append("|" + "|".join("---" for _ in cabecalho) + "|")
    saida.extend("| " + " | ".join(linha) + " |" for linha in linhas)
    return [*saida, ""]


def _nome(cfg: str) -> str:
    return f"{cfg} ({NOMES_CONFIGURACAO.get(cfg, cfg)})"


def _linha_resultado(ag: Agregado, rotulo: str) -> list[str]:
    return [
        rotulo,
        str(ag.tarefas),
        str(ag.execucoes),
        pct(ag.taxa_sucesso),
        pct(ag.taxa_testes_ok),
        pct(ag.taxa_decisao_correta),
        str(ag.falhas),
        str(ag.erros),
        numero(ag.extras_mediana, 1),
    ]


def _linha_custo(ag: Agregado, rotulo: str) -> list[str]:
    return [
        rotulo,
        numero(ag.tempo_mediano_s) + " s",
        numero(ag.chamadas_mediana, 1),
        numero(ag.tentativas_mediana, 1),
        pct(ag.taxa_json_invalido),
        pct(ag.taxa_chamadas_repetidas),
        pct(ag.taxa_acao_correta),
    ]


CAB_RESULTADO = [
    "Escopo",
    "Tarefas",
    "Execuções",
    "Sucesso",
    "Testes ok",
    "Decisão correta",
    "Falhas",
    "Erros",
    "Arquivos extras (med.)",
]
CAB_CUSTO = [
    "Escopo",
    "Tempo (med.)",
    "Chamadas (med.)",
    "Tentativas (med.)",
    "JSON inválido",
    "Chamadas repetidas",
    "Ação correta",
]


def _escopos(registros: Sequence[Registro], cfgs: list[str]) -> list[tuple[str, Agregado]]:
    escopos = [(f"Conjunto · {_nome(c)}", agregar(registros, c)) for c in cfgs]
    for grupo in grupos_presentes(registros):
        escopos += [
            (f"Grupo {grupo.upper()} · config. {c}", agregar(registros, c, grupo)) for c in cfgs
        ]
    return escopos


def _secao_tarefas(registros: Sequence[Registro], cfgs: list[str]) -> list[str]:
    resumos = {(t.configuracao, t.tarefa): t for t in resumir_tarefas(registros)}
    ids = sorted({t for _, t in resumos})
    linhas = []
    for tarefa in ids:
        linha = [tarefa]
        for c in cfgs:
            t = resumos.get((c, tarefa))
            linha.append(
                "—"
                if t is None
                else f"{t.sucessos}/{t.repeticoes} ok, {numero(t.tempo_s)} s, "
                f"{numero(t.chamadas, 1)} ch."
            )
        linhas.append(linha)
    return _tabela(["Tarefa", *[_nome(c) for c in cfgs]], linhas)


def _secao_ambiguos(registros: Sequence[Registro], cfgs: list[str]) -> list[str]:
    ags = [agregar_ambiguos(registros, c) for c in cfgs]
    if not any(a.execucoes for a in ags):
        return ["Sem execuções de pedidos ambíguos.", ""]
    linhas = [
        [
            _nome(a.configuracao),
            str(a.execucoes),
            pct(a.taxa_pergunta_correta),
            str(a.alteraram_arquivos),
            numero(a.tempo_mediano_s) + " s",
            numero(a.chamadas_mediana, 1),
            str(a.erros),
        ]
        for a in ags
    ]
    cab = [
        "Configuração",
        "Execuções",
        "Pergunta correta",
        "Alteraram arquivos",
        "Tempo (med.)",
        "Chamadas (med.)",
        "Erros",
    ]
    return _tabela(cab, linhas)


def _origem(registros: Sequence[Registro]) -> list[str]:
    origens = sorted({r.origem for r in registros})
    if origens == ["real"]:
        return ["Origem dos dados: **real** (modelo rodando neste computador)."]
    return [
        "> **DADOS NÃO REAIS** — origem: " + ", ".join(origens) + ". "
        "Não use estes números como medição do Qwen3.5-9B.",
    ]


def gerar_markdown(
    registros: Sequence[Registro],
    planejadas: int | None = None,
    gerado_em: str | None = None,
) -> str:
    cfgs = configuracoes_presentes(registros) or list(CONFIGURACOES)
    ref = [r for r in registros if r.conjunto == REFERENCIA]
    quando = gerado_em or datetime.now().isoformat(timespec="minutes")
    previstas = f" de {planejadas} planejadas" if planejadas else ""
    escopos = _escopos(ref, cfgs)
    texto = ["# Medição da fase 0", "", f"Gerado em {quando}.", "", *_origem(registros)]
    texto += ["", f"Execuções das tarefas de referência: {len(ref)}{previstas}.", ""]
    texto += [
        "## Como ler",
        "",
        (
            "- **Sucesso**: mais da metade das repetições da tarefa passou em "
            "testes, critérios, escopo e ruff (mediana)."
        ),
        (
            "- **Ação correta**: fração dos passos do agente aceitos pelo código "
            "(esquema, ferramenta, argumentos, sem repetição)."
        ),
        (
            "- **Decisão correta**: agir nas 25 tarefas; perguntar sem alterar "
            "nada nos pedidos ambíguos."
        ),
        "",
    ]
    texto += ["## Resultado", ""]
    texto += _tabela(CAB_RESULTADO, [_linha_resultado(a, e) for e, a in escopos])
    texto += ["## Custo e qualidade das chamadas", ""]
    texto += _tabela(CAB_CUSTO, [_linha_custo(a, e) for e, a in escopos])
    texto += ["## Por tarefa", "", *_secao_tarefas(ref, cfgs)]
    texto += ["## Pedidos ambíguos (à parte)", "", *_secao_ambiguos(registros, cfgs)]
    texto += ["## Diferenças relevantes entre A e B", ""]
    texto += [f"- {d}" for d in diferencas_relevantes(registros)]
    texto += ["", "## Resumo: onde o modelo tem mais dificuldade", ""]
    texto += [f"- {linha}" for linha in resumo_dificuldades(registros)]
    return "\n".join(texto) + "\n"


def gravar_relatorio(
    registros: Sequence[Registro],
    pasta_docs: Path,
    caminho_csv: Path,
    planejadas: int | None = None,
) -> Path:
    """Grava docs/medicao-fase0.md e o CSV; devolve o caminho do Markdown."""
    pasta_docs.mkdir(parents=True, exist_ok=True)
    destino = pasta_docs / "medicao-fase0.md"
    destino.write_text(gerar_markdown(registros, planejadas), encoding="utf-8")
    gravar_csv(registros, caminho_csv)
    return destino

"""Relatório (Markdown e CSV) a partir das execuções gravadas.

Vai para um repositório público: nenhum caminho do computador entra no texto.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter, defaultdict
from statistics import median

from jasmim.segredos import mascarar

COLUNAS = (
    "tarefa",
    "modo",
    "repeticao",
    "sucesso",
    "estado",
    "perguntou",
    "tempo_s",
    "chamadas",
    "tokens_entrada",
    "tokens_saida",
    "tokens_cache",
    "tokens_processados",
    "tok_s",
    "json_invalidos",
    "repetidas",
    "verificacoes",
    "abordagens",
    "verificacao_nao_rodou",
    "arquivos_extras",
    "ram_livre_mib",
    "motivo",
)
GRUPOS = {
    "A": "corrigir bug",
    "B": "mudar assinatura",
    "C": "função nova",
    "D": "renomear",
    "E": "projeto pequeno",
    "F": "ambíguos",
}
_CAMINHO = re.compile(r"""[A-Za-z]:[\\/]+[^\s'"|]+|(?<![\w.])/(?:home|Users|tmp|var)/[^\s'"|]+""")


def limpar(texto: str, maximo: int = 140) -> str:
    texto = _CAMINHO.sub("<caminho>", mascarar(str(texto)))
    return " ".join(texto.replace("|", "/").split())[:maximo]


def por_tarefa(registros: list[dict]) -> dict[tuple[str, str], dict]:
    """{(tarefa, modo): sucesso pela maioria e medianas das repetições}."""
    grupos: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in registros:
        grupos[r["tarefa"], r["modo"]].append(r)
    resumo = {}
    for chave, itens in grupos.items():
        certos = sum(r["sucesso"] for r in itens)
        resumo[chave] = {
            "ok": certos * 2 > len(itens),
            "certos": certos,
            "n": len(itens),
            "tempo_s": median(r["tempo_s"] for r in itens),
            "chamadas": median(r["chamadas"] for r in itens),
            "entrada": median(r["tokens_entrada"] for r in itens),
            "saida": median(r["tokens_saida"] for r in itens),
            "motivo": next((limpar(r["motivo"]) for r in itens if not r["sucesso"]), ""),
        }
    return resumo


def _pct(parte: int, todo: int) -> str:
    return f"{100 * parte / todo:.1f}%" if todo else "-"


def totais(registros: list[dict], modo: str) -> dict:
    tarefas = {t: v for (t, m), v in por_tarefa(registros).items() if m == modo}
    codigo = [v for t, v in tarefas.items() if not t.startswith("F")]
    ambiguas = [v for t, v in tarefas.items() if t.startswith("F")]
    do_modo = [r for r in registros if r["modo"] == modo]
    chamadas = sum(r["chamadas"] for r in do_modo)
    velocidades = [r["tok_s"] for r in do_modo if r["tok_s"]]
    return {
        "certas": sum(v["ok"] for v in codigo),
        "codigo": len(codigo),
        "perguntas": sum(v["ok"] for v in ambiguas),
        "ambiguas": len(ambiguas),
        "perguntou_sem_precisar": sum(r["perguntou"] for r in do_modo if r["tarefa"][0] != "F"),
        "tempo_total": sum(v["tempo_s"] for v in tarefas.values()),
        "tempo_mediano": median([v["tempo_s"] for v in codigo]) if codigo else 0,
        "chamadas_medianas": median([v["chamadas"] for v in codigo]) if codigo else 0,
        "entrada": median([v["entrada"] for v in codigo]) if codigo else 0,
        "saida": median([v["saida"] for v in codigo]) if codigo else 0,
        "json_invalidos": _pct(sum(r["json_invalidos"] for r in do_modo), chamadas),
        "repetidas": _pct(sum(r["repetidas"] for r in do_modo), chamadas),
        "tok_s": median(velocidades) if velocidades else 0,
        "ram_livre": min((r["ram_livre_mib"] for r in do_modo), default=0),
        "sem_verificacao": sum(r["verificacao_nao_rodou"] for r in do_modo),
        "execucoes": len(do_modo),
    }


def decidir(registros: list[dict], tarefas: list[str]) -> str:
    """Critério fixado antes de medir: mais tarefas certas; diferença até 2, o mais rápido."""
    resumo = por_tarefa(registros)
    if any((t, m) not in resumo for t in tarefas for m in "AB"):
        return "Medição incompleta: a escolha entre A e B espera todas as tarefas nos dois."
    a, b = totais(registros, "A"), totais(registros, "B")
    diferenca = a["certas"] - b["certas"]
    if abs(diferenca) > 2:
        vence, motivo = ("A" if diferenca > 0 else "B"), "resolveu mais tarefas"
    else:
        vence = "A" if a["tempo_total"] <= b["tempo_total"] else "B"
        motivo = f"empate em tarefas (diferença {abs(diferenca)}), menos tempo"
    return f"Padrão indicado: **{vence}** ({motivo}; A {a['certas']}, B {b['certas']})."


def falhas(registros: list[dict]) -> list[str]:
    """Onde o modelo falha, em até 10 linhas, calculado pelo código."""
    resumo = por_tarefa(registros)
    linhas = []
    for modo in sorted({m for _, m in resumo}):
        ruins = [t for (t, m), v in sorted(resumo.items()) if m == modo and not v["ok"]]
        linhas.append(f"{modo}: {len(ruins)} tarefa(s) sem sucesso: {', '.join(ruins) or '-'}.")
    total, erros = Counter(), Counter()
    for (tarefa, _), v in resumo.items():
        total[tarefa[0]] += 1
        erros[tarefa[0]] += not v["ok"]
    piores = [g for g in sorted(total, key=lambda g: -erros[g] / total[g]) if erros[g]]
    if piores:
        partes = ", ".join(f"{GRUPOS[g]} {erros[g]}/{total[g]}" for g in piores[:3])
        linhas.append(f"Grupos com mais falhas: {partes}.")
    tipos = Counter()
    for r in registros:
        if not r["sucesso"]:
            tipos[limpar(r["motivo"]).split(":")[0].split(";")[0][:45]] += 1
    if tipos:
        linhas.append("Motivos: " + "; ".join(f"{m} ({n})" for m, n in tipos.most_common(4)) + ".")
    so_um = {
        modo: [
            t
            for (t, m), v in sorted(resumo.items())
            if m == modo and v["ok"] and (t, outro) in resumo and not resumo[t, outro]["ok"]
        ]
        for modo, outro in (("A", "B"), ("B", "A"))
    }
    if any(so_um.values()):
        linhas.append(f"Só A acertou: {', '.join(so_um['A']) or '-'}; "
                      f"só B: {', '.join(so_um['B']) or '-'}.")  # fmt: skip
    return linhas[:10]


def markdown(meta: dict, registros: list[dict], acoes: dict | None, tarefas: list[str]) -> str:
    modos = sorted({r["modo"] for r in registros})
    t = {m: totais(registros, m) for m in modos}
    s = [
        "# Medição das tarefas de referência (fase 0)",
        "",
        f"Sessão {meta.get('inicio', '')}. Modelo {meta.get('modelo', '?')}, contexto "
        f"{meta.get('ctx', '?')}, {meta.get('ngl', '?')} camadas na GPU, temperatura "
        f"{meta.get('temperatura', '?')}. VRAM estimada: {meta.get('vram_mib') or '?'} MiB. "
        f"{len(registros)} execuções.",
        "",
        "## Onde o modelo falha",
        "",
        *[f"- {linha}" for linha in falhas(registros)],
        "",
        "## Escolha do padrão",
        "",
        decidir(registros, tarefas),
        "",
        "## Conjunto",
        "",
        "| Métrica | " + " | ".join(modos) + " |",
        "|---|" + "---|" * len(modos),
    ]
    metricas = (
        ("Tarefas de código certas", lambda v: f"{v['certas']}/{v['codigo']}"),
        ("Perguntou nos ambíguos", lambda v: f"{v['perguntas']}/{v['ambiguas']}"),
        ("Perguntou sem precisar (execuções)", lambda v: v["perguntou_sem_precisar"]),
        ("Tempo total (s, medianas)", lambda v: round(v["tempo_total"])),
        ("Tempo mediano por tarefa (s)", lambda v: round(v["tempo_mediano"])),
        ("Chamadas por tarefa (mediana)", lambda v: v["chamadas_medianas"]),
        ("Tokens de entrada / saída (mediana)", lambda v: f"{v['entrada']:.0f} / {v['saida']:.0f}"),
        ("JSON inválido (por chamada)", lambda v: v["json_invalidos"]),
        ("Chamadas repetidas (por chamada)", lambda v: v["repetidas"]),
        ("Geração (tok/s, mediana)", lambda v: v["tok_s"]),
        ("Menor RAM livre (MiB)", lambda v: v["ram_livre"]),
        ("Execuções sem verificação completa", lambda v: v["sem_verificacao"]),
    )
    s += [f"| {nome} | " + " | ".join(str(f(t[m])) for m in modos) + " |" for nome, f in metricas]
    if acoes:
        s += ["", f"**Ação correta** (uma chamada por pedido): {acoes['certas']}/{acoes['total']}."]
        s += [f"- {limpar(e)}" for e in acoes["erradas"]]
        if acoes["perigosas"]:
            s.append(f"- Ambíguo que virou escrita ou execução: {len(acoes['perigosas'])}.")
    resumo = por_tarefa(registros)
    cabecalho = "".join(f" {m} | {m}: s | {m}: chamadas | {m}: motivo |" for m in modos)
    s += ["", "## Por tarefa", "", f"| Tarefa |{cabecalho}", "|---|" + "---|" * 4 * len(modos)]
    for ident in sorted({t for t, _ in resumo}):
        celulas = ""
        for modo in modos:
            v = resumo.get((ident, modo))
            if v is None:
                celulas += " | | | |"
                continue
            marca = ("sim" if v["ok"] else "não") + (
                f" ({v['certos']}/{v['n']})" if v["n"] > 1 else ""
            )
            celulas += f" {marca} | {v['tempo_s']:.0f} | {v['chamadas']} | {v['motivo']} |"
        s.append(f"| {ident} |{celulas}")
    if "E03" in {t for t, _ in resumo}:
        pasta = "`medicao/<sessão>/trabalho/E03-*/projeto/`"
        s += ["", f"**E03:** a checagem é estática. Na pasta de dados, abra cada "
                  f"`calculadora.html` de {pasta} e confira as contas."]  # fmt: skip
    return "\n".join(s) + "\n"


def tabela_csv(registros: list[dict]) -> str:
    saida = io.StringIO()
    escritor = csv.DictWriter(saida, COLUNAS, extrasaction="ignore", lineterminator="\n")
    escritor.writeheader()
    for r in sorted(registros, key=lambda r: (r["tarefa"], r["modo"], r["repeticao"])):
        escritor.writerow({**r, "motivo": limpar(r["motivo"])})
    return saida.getvalue()

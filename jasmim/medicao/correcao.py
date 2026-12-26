"""Corrige uma tarefa: nada além do necessário mudou e os testes de aceitação passam.

Código criado pelo modelo só roda pelo executor (`rodar`), numa cópia da pasta.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from jasmim.execucao.processo import Execucao
from jasmim.medicao.checagens import CHECAGENS
from jasmim.medicao.tarefas import OCULTO, Caso, gravar
from jasmim.nucleo import analises

Rodar = Callable[[list[str], Path], Execucao]
_CACHES = {".agente", "__pycache__", ".pytest_cache", ".ruff_cache"}


@dataclass
class Nota:
    sucesso: bool
    motivo: str = ""
    extras: list[str] = field(default_factory=list)


def arquivos_de(pasta: Path) -> dict[str, bytes]:
    achados = {}
    for caminho in pasta.rglob("*"):
        relativo = caminho.relative_to(pasta)
        if _CACHES & set(relativo.parts) or caminho.is_symlink() or not caminho.is_file():
            continue
        achados[relativo.as_posix()] = caminho.read_bytes()
    achados.pop("saidas/ENTREGA.md", None)  # escrito pelo código ao entregar
    return achados


def alterados(caso: Caso, pasta: Path) -> list[str]:
    agora = arquivos_de(pasta)
    antes = {r: c.encode("utf-8") for r, c in caso.arquivos.items()}
    return sorted(r for r in {*antes, *agora} if antes.get(r) != agora.get(r))


def _extras(caso: Caso, mudados: list[str]) -> list[str]:
    def permitido(relativo: str) -> bool:
        novo = relativo not in caso.arquivos
        return relativo in caso.gabarito or (novo and (caso.livre or analises.eh_teste(relativo)))

    return [r for r in mudados if not permitido(r)]


def _sobras(caso: Caso, pasta: Path) -> list[str]:
    achados = []
    for relativo, conteudo in arquivos_de(pasta).items():
        if relativo.endswith((".py", ".md")) and re.search(
            caso.proibido, conteudo.decode("utf-8", "replace")
        ):
            achados.append(relativo)
    return sorted(achados)


def _testes(caso: Caso, pasta: Path, copia: Path, rodar: Rodar) -> str:
    shutil.rmtree(copia, ignore_errors=True)
    shutil.copytree(pasta, copia, ignore=shutil.ignore_patterns(*_CACHES), symlinks=False)
    # só os que o modelo recebeu: um teste só do gabarito colide com tests/<mesmo nome> dele
    visiveis = [r for r in caso.arquivos if analises.eh_teste(r)]
    # os testes visíveis voltam à versão certa: enfraquecê-los não ajuda o modelo
    gravar(copia, {r: caso.gabarito.get(r, caso.arquivos[r]) for r in visiveis})
    alvos = [*visiveis]
    if caso.ocultos:
        gravar(copia, {OCULTO: caso.ocultos})
        alvos.append(OCULTO)
    if caso.testes_do_modelo:
        do_modelo = [r for r in arquivos_de(copia) if analises.eh_teste(r) and r != OCULTO]
        if not do_modelo:
            return "o modelo não criou testes"
        alvos = sorted({*alvos, *do_modelo})
    if alvos:
        r = rodar(["python", "-m", "pytest", "-q", "-rfE", *sorted(alvos)], copia)
        if r.codigo != 0 or r.motivo:
            falhas = [linha for linha in r.saida.split("\n") if linha.startswith(("FAILED", "ERR"))]
            resumo = falhas[0] if falhas else (r.erros or r.saida)[-200:]
            causa = next((x for x in r.saida.split("\n") if x.startswith("E ")), "")
            return f"testes: {r.motivo or resumo} {causa[:200]}".rstrip()
    if caso.ruff:
        do_modelo = sorted(r for r in arquivos_de(copia) if r.endswith(".py") and r != OCULTO)
        ruff = ["python", "-m", "ruff", "check", "--no-cache", "--no-fix", *analises.SO_ERROS]
        r = rodar(ruff + do_modelo, copia)
        if r.codigo != 0:
            return f"ruff: {(r.saida or r.erros)[:200]}"
    return ""


def corrigir(caso: Caso, pasta: Path, copia: Path, rodar: Rodar) -> Nota:
    """Nota de uma tarefa de código. As de pergunta são julgadas pelo estado final."""
    mudados = alterados(caso, pasta)
    if caso.tipo == "pergunta":
        return Nota(not mudados, "mudou arquivos sem perguntar" if mudados else "", mudados)
    extras = _extras(caso, mudados)
    motivo = f"arquivos além do necessário: {', '.join(extras)}" if extras else ""
    if not motivo and caso.proibido and (sobras := _sobras(caso, pasta)):
        motivo = f"nome antigo ainda em: {', '.join(sobras)}"
    if not motivo and caso.checagem:
        try:
            motivo = CHECAGENS[caso.checagem](pasta, caso.dados)
        except Exception as erro:  # arquivo corrompido: cada biblioteca levanta o que quiser
            motivo = f"arquivo ilegível: {type(erro).__name__}: {str(erro)[-200:]}"
    if not motivo and (caso.ocultos or caso.testes_do_modelo):
        motivo = _testes(caso, pasta, copia, rodar)
    return Nota(not motivo, motivo, extras)

"""Avaliação do estado final de um projeto contra os critérios da tarefa."""

from __future__ import annotations

import fnmatch
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from jasmim.medicao.tarefas import (
    IGNORAR_DIRS,
    Tarefa,
    alterados_entre,
    ambiente,
    escrever,
    fora_do_escopo,
    rodar_pytest,
    snapshot,
)

_PACOTES = {"docx": "python-docx", "openpyxl": "openpyxl"}


class BibliotecaAusente(RuntimeError):
    """Falta biblioteca do extra 'medicao'; avaliar sem ela daria resultado falso."""


@dataclass(frozen=True)
class Avaliacao:
    testes_ok: bool
    criterios_ok: bool
    lint_ok: bool | None
    alterados: tuple[str, ...]
    arquivos_extras: tuple[str, ...]
    detalhe: str

    @property
    def sucesso(self) -> bool:
        return (
            self.testes_ok
            and self.criterios_ok
            and not self.arquivos_extras
            and self.lint_ok is not False
        )


def verificar_requisitos(tarefa: Tarefa) -> None:
    ausentes = [m for m in tarefa.requer if find_spec(m) is None]
    if ausentes:
        nomes = ", ".join(_PACOTES.get(m, m) for m in ausentes)
        raise BibliotecaAusente(f"{tarefa.id}: instale {nomes} (extra 'medicao')")


def rodar_com_aceitacao(tarefa: Tarefa, pasta: Path) -> tuple[bool, str]:
    """Copia o projeto, junta os testes de aceitação e roda os testes da tarefa."""
    base = Path(tempfile.mkdtemp(prefix="jasmim-aval-"))
    try:
        copia = base / "p"
        ignorar = shutil.ignore_patterns(*IGNORAR_DIRS, "*.pyc")
        shutil.copytree(pasta, copia, ignore=ignorar)
        escrever(copia, dict(tarefa.aceitacao))
        return rodar_pytest(copia, tarefa.testes)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _texto(caminho: Path) -> str:
    if not caminho.is_file():
        return ""
    texto = caminho.read_text(encoding="utf-8", errors="ignore")
    return texto.replace("\r\n", "\n")


def _eh_teste(rel: str) -> bool:
    return fnmatch.fnmatchcase(Path(rel).name, "test_*.py")


def _criterios(tarefa: Tarefa, pasta: Path, depois: dict[str, str]) -> list[str]:
    problemas: list[str] = []
    for regex, glob in tarefa.proibido:
        padrao = re.compile(regex)
        for rel in sorted(depois):
            if not fnmatch.fnmatchcase(rel, glob):
                continue
            for n, linha in enumerate(_texto(pasta / rel).splitlines(), 1):
                if padrao.search(linha):
                    problemas.append(f"referência proibida em {rel}:{n}")
                    break
    for rel, trecho in tarefa.preservar:
        if trecho not in _texto(pasta / rel):
            problemas.append(f"trecho que devia ficar sumiu de {rel}")
    for rel in sorted(tarefa.inicial):
        if not _eh_teste(rel):
            continue
        antes = tarefa.inicial[rel].count("def test_")
        if rel not in depois:
            problemas.append(f"arquivo de teste removido: {rel}")
        elif _texto(pasta / rel).count("def test_") < antes:
            problemas.append(f"testes a menos em {rel}")
    return problemas


def _teste_novo(pasta: Path, alterados: list[str], depois: dict[str, str]) -> bool:
    return any(
        _eh_teste(rel) and "def test_" in _texto(pasta / rel) for rel in alterados if rel in depois
    )


def _lint(pasta: Path) -> bool | None:
    comando = [sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache", "."]
    r = subprocess.run(
        comando,
        cwd=pasta,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        env=ambiente(),
        check=False,
    )
    if "No module named ruff" in r.stderr:
        return None
    return r.returncode == 0


def _cauda(texto: str, limite: int = 500) -> str:
    texto = texto.strip()
    return texto[-limite:]


def avaliar(tarefa: Tarefa, pasta: Path, antes: dict[str, str]) -> Avaliacao:
    """Avalia o estado atual de pasta; antes é o snapshot do estado inicial."""
    verificar_requisitos(tarefa)
    depois = snapshot(pasta)
    alterados = alterados_entre(antes, depois)
    extras = fora_do_escopo(tarefa, alterados)
    testes_ok, saida = rodar_com_aceitacao(tarefa, pasta)
    problemas = _criterios(tarefa, pasta, depois)
    if tarefa.exige_teste_novo and not _teste_novo(pasta, alterados, depois):
        problemas.append("não criou nem alterou nenhum teste")
    lint_ok = _lint(pasta) if tarefa.ruff else None
    partes = []
    if not testes_ok:
        partes.append("testes: " + _cauda(saida))
    partes.extend(problemas)
    if extras:
        partes.append("alterou fora do escopo: " + ", ".join(extras))
    if lint_ok is False:
        partes.append("ruff reprovou")
    return Avaliacao(
        testes_ok=testes_ok,
        criterios_ok=not problemas,
        lint_ok=lint_ok,
        alterados=tuple(alterados),
        arquivos_extras=tuple(extras),
        detalhe=" | ".join(partes),
    )

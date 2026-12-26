"""Imports de arquivos .py: sobe os que o modelo pôs no fim e completa os que esqueceu.

O modelo escreve `def f(dormir=time.sleep)` sem `import time`, e acrescentar no fim não resolve:
o padrão do argumento é avaliado na hora da definição.
"""

from __future__ import annotations

import ast
import warnings

# módulos em que `modulo.atributo` só quer dizer o módulo (datetime fica fora: é ambíguo)
CONHECIDOS = frozenset(
    {
        "collections",
        "csv",
        "functools",
        "io",
        "itertools",
        "json",
        "logging",
        "math",
        "os",
        "pathlib",
        "pytest",
        "random",
        "re",
        "shutil",
        "statistics",
        "subprocess",
        "sys",
        "time",
        "unicodedata",
        "uuid",
    }
)


def _arvore(codigo: str) -> ast.Module | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(codigo)
    except (SyntaxError, ValueError, RecursionError):
        return None


def _faltando(codigo: str) -> set[str]:
    """Módulos conhecidos usados como `modulo.x` sem nada no arquivo definir o nome."""
    arvore = _arvore(codigo)
    if arvore is None:
        return set()
    usados: set[str] = set()
    definidos: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Attribute) and isinstance(no.value, ast.Name):
            usados.add(no.value.id)
        elif isinstance(no, ast.Name) and not isinstance(no.ctx, ast.Load):
            definidos.add(no.id)
        elif isinstance(no, ast.arg):
            definidos.add(no.arg)
        elif isinstance(no, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            definidos.add(no.name)
        elif isinstance(no, ast.Import | ast.ImportFrom):
            if any(a.name == "*" for a in no.names):
                return set()
            definidos |= {(a.asname or a.name).split(".")[0] for a in no.names}
    return (usados & CONHECIDOS) - definidos


def _inserir(codigo: str, linhas: list[str]) -> str:
    """Põe `linhas` depois da docstring e dos imports do começo do arquivo."""
    arvore = _arvore(codigo)
    if not linhas or arvore is None:
        return codigo
    fim = 0
    for i, no in enumerate(arvore.body):
        docstring = i == 0 and isinstance(no, ast.Expr) and isinstance(no.value, ast.Constant)
        if not (docstring or isinstance(no, ast.Import | ast.ImportFrom)):
            break
        fim = no.end_lineno or no.lineno
    atual = codigo.split("\n")
    linhas = [x for x in linhas if x not in atual]
    if not linhas:
        return codigo
    antes, depois = atual[:fim], atual[fim:]
    if not fim and depois and depois[0].strip():
        linhas = (
            [*linhas, "", ""] if depois[0].startswith(("def ", "class ", "@")) else [*linhas, ""]
        )
    return "\n".join([*antes, *linhas, *depois])


def completar(antes: str, depois: str) -> str:
    """`depois` com os imports dos nomes que passaram a faltar nesta alteração."""
    novos = sorted(_faltando(depois) - _faltando(antes))
    return _inserir(depois, [f"import {m}" for m in novos])


def separar(novo: str) -> tuple[list[str], str]:
    """(linhas de import do começo de um trecho, o resto do trecho)."""
    arvore = _arvore(novo)
    if arvore is None:
        return [], novo
    fim = 0
    for no in arvore.body:
        if not isinstance(no, ast.Import | ast.ImportFrom):
            break
        fim = no.end_lineno or no.lineno
    linhas = novo.split("\n")
    return [x for x in linhas[:fim] if x.strip()], "\n".join(linhas[fim:]).strip("\n")


def juntar_no_topo(base: str, imports: list[str]) -> str:
    return _inserir(base, imports)

"""Símbolos e referências de um arquivo Python, extraídos com `ast` (sem executar nada)."""

from __future__ import annotations

import ast
import warnings
from dataclasses import dataclass


@dataclass(frozen=True)
class Simbolo:
    nome: str
    qualificado: str
    tipo: str  # classe, funcao, metodo, constante
    linha: int
    linha_fim: int
    assinatura: str


@dataclass(frozen=True)
class Referencia:
    nome: str
    linha: int
    tipo: str  # chamada, nome, atributo, importacao


def _assinatura(no: ast.AST) -> str:
    if isinstance(no, ast.ClassDef):
        bases = ", ".join(ast.unparse(b) for b in no.bases)
        return f"class {no.name}({bases})" if bases else f"class {no.name}"
    assert isinstance(no, ast.FunctionDef | ast.AsyncFunctionDef)
    prefixo = "async def" if isinstance(no, ast.AsyncFunctionDef) else "def"
    return f"{prefixo} {no.name}({ast.unparse(no.args)})"


def _definicoes(corpo: list[ast.stmt], prefixo: str, em_classe: bool) -> list[Simbolo]:
    achados: list[Simbolo] = []
    for no in corpo:
        if isinstance(no, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            qualificado = f"{prefixo}{no.name}"
            classe = isinstance(no, ast.ClassDef)
            tipo = "classe" if classe else "metodo" if em_classe else "funcao"
            inicio = min([d.lineno for d in no.decorator_list] + [no.lineno])
            fim = no.end_lineno or no.lineno
            achados.append(Simbolo(no.name, qualificado, tipo, inicio, fim, _assinatura(no)))
            achados += _definicoes(no.body, qualificado + ".", classe)
        elif isinstance(no, ast.Assign | ast.AnnAssign) and (not prefixo or em_classe):
            alvos = no.targets if isinstance(no, ast.Assign) else [no.target]
            for alvo in alvos:
                if isinstance(alvo, ast.Name) and alvo.id.isupper():
                    fim = no.end_lineno or no.lineno
                    achados.append(
                        Simbolo(alvo.id, prefixo + alvo.id, "constante", no.lineno, fim, alvo.id)
                    )
        elif isinstance(no, ast.If | ast.Try):
            ramos = [no.body, no.orelse, getattr(no, "finalbody", [])]
            ramos += [h.body for h in getattr(no, "handlers", [])]
            for ramo in ramos:
                achados += _definicoes(ramo, prefixo, em_classe)
    return achados


def _referencias(arvore: ast.AST) -> list[Referencia]:
    chamados = {id(n.func) for n in ast.walk(arvore) if isinstance(n, ast.Call)}
    achadas: set[Referencia] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Name) and isinstance(no.ctx, ast.Load):
            tipo = "chamada" if id(no) in chamados else "nome"
            achadas.add(Referencia(no.id, no.lineno, tipo))
        elif isinstance(no, ast.Attribute):
            tipo = "chamada" if id(no) in chamados else "atributo"
            achadas.add(Referencia(no.attr, no.end_lineno or no.lineno, tipo))
        elif isinstance(no, ast.Import | ast.ImportFrom):
            for item in no.names:
                nome = item.name.rsplit(".", 1)[-1]
                achadas.add(Referencia(nome, no.lineno, "importacao"))
    return sorted(achadas, key=lambda r: (r.linha, r.nome))


def extrair(codigo: str) -> tuple[list[Simbolo], list[Referencia]] | None:
    """None se o arquivo tem erro de sintaxe (o texto continua pesquisável)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arvore = ast.parse(codigo)
        return _definicoes(arvore.body, "", False), _referencias(arvore)
    except (SyntaxError, ValueError, RecursionError):
        return None

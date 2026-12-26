"""Conferências estáticas de E02, E03 e E04: só leem o arquivo, não executam nada.

Devolvem "" quando está certo ou o motivo da reprovação. openpyxl e python-docx são do extra
`medicao`.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path


def _saidas(pasta: Path, extensao: str) -> list[Path]:
    return sorted((pasta / "saidas").rglob(f"*{extensao}"))


def planilha(pasta: Path, dados: tuple[str, ...]) -> str:
    from openpyxl import load_workbook

    arquivos = _saidas(pasta, ".xlsx")
    if not arquivos:
        return "não há .xlsx em saidas/"
    livro = load_workbook(arquivos[0])
    textos, somas = [], 0
    for plan in livro.worksheets:
        for linha in plan.iter_rows():
            for celula in linha:
                valor = celula.value
                if not isinstance(valor, str):
                    continue
                textos.append(valor.casefold())
                if not re.match(r"=\s*(SUM|SUMIFS?|SUBTOTAL)\(", valor, re.IGNORECASE):
                    continue
                somas += 1
                simples = re.fullmatch(r"=SUM\(([A-Z]+\d+:[A-Z]+\d+)\)", valor, re.IGNORECASE)
                if simples and not any(
                    isinstance(c.value, int | float) or str(c.value or "").startswith("=")
                    for faixa in plan[simples[1]]
                    for c in faixa
                ):
                    return f"a soma {valor} não tem números no intervalo"
    if not somas:
        return "não há fórmula de soma"
    faltam = [d for d in dados if not any(d.casefold() in texto for texto in textos)]
    return f"categorias ausentes: {', '.join(faltam)}" if faltam else ""


def documento(pasta: Path, dados: tuple[str, ...]) -> str:
    from docx import Document

    arquivos = _saidas(pasta, ".docx")
    if not arquivos:
        return "não há .docx em saidas/"
    doc = Document(str(arquivos[0]))
    if not any(p.style.name.startswith(("Heading", "Title")) for p in doc.paragraphs):
        return "não há título"
    celulas = " ".join(c.text for t in doc.tables for linha in t.rows for c in linha.cells)
    if not celulas:
        return "não há tabela"
    faltam = [d for d in dados if d not in celulas]
    return f"dados ausentes da tabela: {', '.join(faltam)}" if faltam else ""


class _Pagina(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.teclas: set[str] = set()
        self.externos: list[str] = []
        self.scripts = 0
        self._botao = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {chave: valor or "" for chave, valor in attrs}
        self.scripts += tag == "script"
        self._botao = tag == "button"
        if tag == "input" and a.get("type") in ("button", "submit"):
            self.teclas.add(a.get("value", "").strip())
        for chave in ("src", "href", "action"):
            if tag != "a" and re.match(r"\s*(https?:)?//", a.get(chave, "")):
                self.externos.append(a[chave])

    def handle_endtag(self, tag: str) -> None:
        self._botao = self._botao and tag != "button"

    def handle_data(self, data: str) -> None:
        if self._botao:
            self.teclas.add(data.strip())


def calculadora(pasta: Path, dados: tuple[str, ...]) -> str:
    """Botões gerados por script reprovam aqui: por isso o relatório pede conferência à mão."""
    arquivo = pasta / "calculadora.html"
    if not arquivo.is_file():
        return "não há calculadora.html"
    texto = arquivo.read_text(encoding="utf-8", errors="replace")
    pagina = _Pagina()
    pagina.feed(texto)
    if pagina.externos or re.search(r"url\(\s*['\"]?https?:|@import|\bfetch\(", texto):
        return "usa recurso externo"
    if not pagina.scripts:
        return "não há script"
    grupos = [*"0123456789", "+", "-−–", "*×xX", "/÷", "="]
    faltam = [g[0] for g in grupos if not any(k and k in g for k in pagina.teclas)]
    return f"botões ausentes: {' '.join(faltam)}" if faltam else ""


CHECAGENS = {"planilha": planilha, "documento": documento, "calculadora": calculadora}
DEPENDENCIAS = {"planilha": "openpyxl", "documento": "docx"}

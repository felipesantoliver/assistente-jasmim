"""Lê a saída do ruff e do pytest: o que falhou, em formato curto."""

from __future__ import annotations

import re
from collections import Counter

_RUFF = re.compile(r"^(.+?):(\d+):(\d+): (.+)$")
_PYTEST = re.compile(r"^(?:FAILED|ERROR) (.+?)(?: - .*)?$")
_DETALHE = re.compile(r"^(E\s|>\s|_{3,}|[^\s:][^:]*:\d+: )")


def ruff(saida: str) -> list[tuple[str, int, str]]:
    """(arquivo com '/', linha, 'CÓDIGO mensagem')."""
    achados = []
    for linha in saida.splitlines():
        casou = _RUFF.match(linha.strip())
        if casou:
            arquivo = casou[1].replace("\\", "/").removeprefix("./")
            achados.append((arquivo, int(casou[2]), casou[4]))
    return achados


def chaves_ruff(achados: list[tuple[str, int, str]]) -> Counter:
    """Sem o número da linha, que muda quando o arquivo é editado."""
    return Counter((arquivo, mensagem) for arquivo, _, mensagem in achados)


def pytest_falhas(saida: str) -> set[str]:
    """Identificadores 'arquivo::teste' (ou só o arquivo, se nem carregou)."""
    ids = set()
    for linha in saida.splitlines():
        casou = _PYTEST.match(linha)
        if casou:
            ids.add(casou[1].replace("\\", "/"))
    return ids


def resumo_pytest(saida: str, falhas: set[str], maximo: int = 1400) -> str:
    """Os testes que falharam e as linhas do traceback que explicam."""
    nomes = "\n".join(f"- {f}" for f in sorted(falhas)[:8])
    detalhes = "\n".join(x for x in saida.splitlines() if _DETALHE.match(x))
    texto = f"{nomes}\n{detalhes}".strip() or saida.strip()[-maximo:]
    return texto[:maximo]

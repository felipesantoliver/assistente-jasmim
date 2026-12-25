"""O que o índice ignora: pastas pesadas, binários, arquivos grandes e o .gitignore.

O .gitignore é interpretado aqui (sem a biblioteca pathspec, que é MPL-2.0): comentários,
negação, `/` inicial e final, `*`, `?`, `[...]` e `**`, com um .gitignore por pasta.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

PASTAS_IGNORADAS = frozenset(
    {
        ".git",
        ".agente",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
    }
)
EXTENSOES_BINARIAS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".bmp",
        ".ico",
        ".pdf",
        ".zip",
        ".gz",
        ".xz",
        ".7z",
        ".rar",
        ".tar",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".pyc",
        ".pyd",
        ".o",
        ".a",
        ".lib",
        ".bin",
        ".gguf",
        ".db",
        ".sqlite",
        ".docx",
        ".xlsx",
        ".pptx",
        ".mp3",
        ".wav",
        ".mp4",
        ".avi",
        ".ttf",
        ".otf",
        ".woff",
        ".woff2",
        ".jar",
        ".class",
        ".wasm",
    }
)
TAMANHO_MAXIMO = 1 << 20  # 1 MiB


@dataclass(frozen=True)
class Regra:
    base: str  # pasta do .gitignore, relativa à raiz ("" = raiz)
    padrao: re.Pattern[str]
    negada: bool
    so_pasta: bool


def _traduzir(glob: str) -> str:
    saida: list[str] = []
    i = 0
    while i < len(glob):
        c = glob[i]
        if glob.startswith("**/", i) and (i == 0 or glob[i - 1] == "/"):
            saida.append("(?:[^/]*/)*")
            i += 3
        elif glob.startswith("/**", i) and i + 3 == len(glob):
            saida.append("/.*")
            i += 3
        elif c == "*":
            saida.append("[^/]*")
            i += 2 if glob.startswith("**", i) else 1
        elif c == "?":
            saida.append("[^/]")
            i += 1
        elif c == "[" and (fim := glob.find("]", i + 2)) != -1:
            miolo = glob[i + 1 : fim].replace("\\", "\\\\")
            if miolo.startswith("!"):
                miolo = "^" + miolo[1:]
            saida.append(f"[{miolo}]")
            i = fim + 1
        elif c == "\\" and i + 1 < len(glob):
            saida.append(re.escape(glob[i + 1]))
            i += 2
        else:
            saida.append(re.escape(c))
            i += 1
    return "".join(saida)


def ler_regras(arquivo: Path, base: str) -> list[Regra]:
    try:
        linhas = arquivo.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return []
    regras: list[Regra] = []
    for linha in linhas:
        linha = linha if linha.endswith("\\ ") else linha.rstrip()
        if not linha or linha.startswith("#"):
            continue
        negada = linha.startswith("!")
        if negada:
            linha = linha[1:]
        so_pasta = linha.endswith("/")
        linha = linha.rstrip("/")
        ancorada = "/" in linha
        linha = linha.lstrip("/")
        if not linha:
            continue
        prefixo = "" if ancorada else "(?:.*/)?"
        try:
            padrao = re.compile(prefixo + _traduzir(linha) + r"\Z")
        except re.error:
            continue  # padrão que não sabemos traduzir: não ignora nada
        regras.append(Regra(base, padrao, negada, so_pasta))
    return regras


def _ignorado(relativo: str, eh_pasta: bool, regras: list[Regra]) -> bool:
    resultado = False
    for regra in regras:  # a última regra que casa vence
        if regra.so_pasta and not eh_pasta:
            continue
        if regra.base:
            if not relativo.startswith(regra.base + "/"):
                continue
            alvo = relativo[len(regra.base) + 1 :]
        else:
            alvo = relativo
        if regra.padrao.match(alvo):
            resultado = not regra.negada
    return resultado


def eh_binario(dados: bytes) -> bool:
    return b"\x00" in dados[:8192]


def eh_ambiente_virtual(pasta: Path) -> bool:
    return (pasta / "pyvenv.cfg").is_file()


def percorrer(
    raiz: Path, inicio: str = "", *, ignorado: Callable[[str], None] | None = None
) -> Iterator[tuple[str, Path, bool]]:
    """Gera (relativo, caminho, eh_pasta) do que não é ignorado, em ordem de nome.

    Pasta ignorada não é percorrida (como no git). Links simbólicos não são seguidos.
    `ignorado` recebe o caminho de cada item pulado.
    """
    raiz = Path(raiz)
    regras: list[Regra] = ler_regras(raiz / ".gitignore", "")
    partes = [p for p in inicio.split("/") if p]
    for n in range(1, len(partes) + 1):
        base = "/".join(partes[:n])
        regras += ler_regras(raiz / base / ".gitignore", base)

    def descer(base: str, herdadas: list[Regra]) -> Iterator[tuple[str, Path, bool]]:
        try:
            entradas = sorted(os.scandir(raiz / base), key=lambda e: e.name.lower())
        except OSError:
            return
        for entrada in entradas:
            relativo = f"{base}/{entrada.name}" if base else entrada.name
            if entrada.is_symlink():
                continue
            pasta = entrada.is_dir(follow_symlinks=False)
            caminho = Path(entrada.path)
            pesada = pasta and (entrada.name in PASTAS_IGNORADAS or eh_ambiente_virtual(caminho))
            if pesada or _ignorado(relativo, pasta, herdadas):
                if ignorado:
                    ignorado(relativo)
                continue
            yield relativo, caminho, pasta
            if pasta:
                yield from descer(relativo, herdadas + ler_regras(caminho / ".gitignore", relativo))

    yield from descer("/".join(partes), regras)

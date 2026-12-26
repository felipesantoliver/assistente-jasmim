"""Confinamento à pasta do projeto, comum a todas as ferramentas."""

from __future__ import annotations

import os
import re
from pathlib import Path, PurePosixPath

from jasmim.ferramentas.base import ErroFerramenta
from jasmim.segredos import eh_segredo

_RESERVADOS = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?\Z", re.IGNORECASE)
_PROTEGIDAS = frozenset({".git", ".agente"})


def _dentro(caminho: str, raiz: str) -> bool:
    a, b = os.path.normcase(caminho), os.path.normcase(raiz)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def resolver(projeto: Path, texto: str, *, escrita: bool = False) -> tuple[Path, str]:
    """(caminho real, caminho relativo com '/'). `projeto` já deve estar resolvido.

    Recusa o que sai do projeto (inclusive por link simbólico), os segredos e, na escrita,
    `.git/` e `.agente/`. As regras de nome do Windows valem em todo sistema.
    """
    if not texto or "\x00" in texto:
        raise ErroFerramenta("caminho_invalido", caminho=texto)
    bruto = Path(texto.replace("\\", "/"))
    for parte in bruto.parts[1:] if bruto.anchor else bruto.parts:
        if parte == "..":
            continue
        # "a:b" é fluxo alternativo do NTFS; "x. " o Windows transforma em "x"
        if ":" in parte or parte.endswith((".", " ")) or _RESERVADOS.match(parte):
            raise ErroFerramenta("caminho_invalido", caminho=texto)
    real = os.path.realpath(bruto if bruto.is_absolute() else projeto / bruto)
    if not _dentro(real, str(projeto)):
        raise ErroFerramenta("fora_do_projeto", caminho=texto)
    relativo = Path(os.path.relpath(real, projeto)).as_posix()
    relativo = "" if relativo == "." else relativo
    pedido = os.path.normpath(bruto if bruto.is_absolute() else projeto / bruto)
    nomes = [relativo]
    if _dentro(pedido, str(projeto)):  # o nome pedido também não pode ser um segredo
        nomes.append(Path(os.path.relpath(pedido, projeto)).as_posix())
    if any(eh_segredo(n) for n in nomes):
        raise ErroFerramenta("segredo", caminho=texto)
    if escrita and any(p.lower() in _PROTEGIDAS for p in PurePosixPath(relativo).parts):
        raise ErroFerramenta("pasta_protegida", caminho=relativo)
    return Path(real), relativo


# formatos que um texto gravado não produz: precisam de um programa que os gere
BINARIOS = frozenset(
    {
        ".xlsx",
        ".xls",
        ".xlsm",
        ".docx",
        ".doc",
        ".pptx",
        ".ppt",
        ".odt",
        ".ods",
        ".pdf",
        ".zip",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".exe",
        ".dll",
    }
)


def recusar_binario(caminho: Path, relativo: str) -> None:
    if caminho.suffix.lower() in BINARIOS:
        raise ErroFerramenta("formato_binario", caminho=relativo)


def ler_texto(caminho: Path, relativo: str, maximo: int = 4 << 20) -> tuple[str, str, bool]:
    """(texto com '\\n', fim de linha original, tem BOM). Só UTF-8, para não corromper."""
    if not caminho.is_file():
        raise ErroFerramenta("nao_existe", caminho=relativo)
    if caminho.stat().st_size > maximo:
        raise ErroFerramenta("arquivo_grande", caminho=relativo)
    bruto = caminho.read_bytes()
    if b"\x00" in bruto[:8192]:
        raise ErroFerramenta("binario", caminho=relativo)
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError as erro:
        raise ErroFerramenta("codificacao", caminho=relativo) from erro
    fim = "\r\n" if "\r\n" in texto else "\n"
    return texto.replace("\r\n", "\n"), fim, bruto.startswith(b"\xef\xbb\xbf")

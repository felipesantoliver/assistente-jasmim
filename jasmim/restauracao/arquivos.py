"""O que entra num ponto de restauração e a escrita segura na hora de desfazer."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from jasmim.indice import ignorar
from jasmim.segredos import eh_segredo

MAX_ARQUIVO = 10 << 20
MAX_TOTAL = 200 << 20


@dataclass
class Varredura:
    arquivos: list[str] = field(default_factory=list)
    grandes: dict[str, list[int]] = field(default_factory=dict)  # {caminho: [tamanho, mtime]}
    ignorados: list[str] = field(default_factory=list)
    pastas: list[str] = field(default_factory=list)


def varrer(projeto: Path, *, excluir: list[str] | None = None) -> Varredura:
    """Os mesmos ignorados do índice, mas com binários. Segredos nunca são copiados."""
    v = Varredura(ignorados=list(excluir or []))
    total = 0
    for relativo, caminho, pasta in ignorar.percorrer(projeto, ignorado=v.ignorados.append):
        if excluir and sob(relativo, excluir):
            continue
        if pasta:
            v.pastas.append(relativo)
            continue
        if eh_segredo(relativo) or not caminho.is_file():
            continue
        info = caminho.stat()
        if info.st_size > MAX_ARQUIVO or total + info.st_size > MAX_TOTAL:
            v.grandes[relativo] = [info.st_size, info.st_mtime_ns]
            continue
        total += info.st_size
        v.arquivos.append(relativo)
    return v


def sob(relativo: str, caminhos: list[str]) -> bool:
    return any(relativo == c or relativo.startswith(c + "/") for c in caminhos)


def _destino(projeto: Path, relativo: str) -> Path:
    """Recusa um caminho que, por link ou junção criados depois, sairia do projeto."""
    destino = projeto / relativo
    raiz = os.path.normcase(os.path.realpath(projeto))
    pai = os.path.normcase(os.path.realpath(destino.parent))
    if pai != raiz and not pai.startswith(raiz.rstrip(os.sep) + os.sep):
        raise OSError(f"caminho fora do projeto: {relativo}")
    return destino


def gravar(projeto: Path, relativo: str, dados: bytes) -> None:
    destino = _destino(projeto, relativo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    modo = None
    if destino.is_symlink():
        destino.unlink()  # remove o link, nunca escreve através dele
    elif destino.is_file():
        modo = destino.stat().st_mode
    temporario = destino.with_name(f"{destino.name}.{uuid.uuid4().hex[:8]}.jasmim-tmp")
    try:
        temporario.write_bytes(dados)
        if modo is not None:
            os.chmod(temporario, modo)
        os.replace(temporario, destino)
    finally:
        temporario.unlink(missing_ok=True)


def apagar(projeto: Path, relativo: str, pastas_antigas: list[str]) -> None:
    """Apaga o arquivo e as pastas vazias que não existiam antes da tarefa."""
    destino = _destino(projeto, relativo)
    destino.unlink(missing_ok=True)
    pai = destino.parent
    while pai != projeto and pai.relative_to(projeto).as_posix() not in pastas_antigas:
        try:
            pai.rmdir()
        except OSError:
            return
        pai = pai.parent

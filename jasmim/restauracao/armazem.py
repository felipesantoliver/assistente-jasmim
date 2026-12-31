"""Onde os pontos ficam: `<dados>/restauracao/<projeto>/{pontos,objetos}`.

Fora do projeto: o código que o executor roda não alcança os snapshots quando o isolamento é
total, e eles não vão parar no repositório do usuário. Cada conteúdo é gravado uma vez, pelo
SHA-256.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from jasmim.dados import gravar_json_atomico, ler_json
from jasmim.restauracao.base import ErroRestauracao

MANTER = 20  # pontos por projeto
_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}\Z")


def chave(projeto: Path) -> str:
    real = os.path.normcase(os.path.realpath(projeto))
    return hashlib.sha256(real.encode("utf-8", "surrogatepass")).hexdigest()[:16]


class Armazem:
    def __init__(self, dados_raiz: Path, projeto: Path) -> None:
        self.raiz = Path(dados_raiz) / "restauracao"
        self.pasta = self.raiz / chave(projeto)

    def _objeto(self, sha: str) -> Path:
        return self.pasta / "objetos" / sha

    def guardar(self, bruto: bytes) -> str:
        sha = hashlib.sha256(bruto).hexdigest()
        destino = self._objeto(sha)
        try:
            if not destino.is_file() or destino.stat().st_size != len(bruto):
                destino.parent.mkdir(parents=True, exist_ok=True)
                temporario = destino.with_name(sha + ".tmp")
                temporario.write_bytes(bruto)
                os.replace(temporario, destino)
        except OSError as erro:
            raise ErroRestauracao(str(erro)) from erro
        return sha

    def ler(self, sha: str) -> bytes:
        """Confere o SHA-256: um objeto corrompido não é restaurado."""
        try:
            bruto = self._objeto(sha).read_bytes()
        except OSError as erro:
            raise ErroRestauracao(str(erro)) from erro
        if hashlib.sha256(bruto).hexdigest() != sha:
            raise ErroRestauracao(f"objeto corrompido: {sha[:12]}")
        return bruto

    def _manifesto(self, ident: str) -> Path:
        if not _ID.match(ident):
            raise ErroRestauracao(f"id inválido: {ident[:40]}")
        return self.pasta / "pontos" / f"{ident}.json"

    def gravar(self, manifesto: dict[str, Any]) -> None:
        try:
            gravar_json_atomico(self._manifesto(manifesto["id"]), manifesto)
        except OSError as erro:
            raise ErroRestauracao(str(erro)) from erro

    def carregar(self, ident: str) -> dict[str, Any]:
        manifesto = ler_json(self._manifesto(ident))
        if not isinstance(manifesto, dict) or manifesto.get("versao") != 1:
            raise ErroRestauracao(f"ponto não encontrado ou ilegível: {ident}")
        return manifesto

    def manifestos(self) -> list[dict[str, Any]]:
        """Do mais novo para o mais antigo."""
        achados = [ler_json(a) for a in (self.pasta / "pontos").glob("*.json")]
        validos = [m for m in achados if isinstance(m, dict) and m.get("versao") == 1]
        return sorted(validos, key=lambda m: m["criado"], reverse=True)

    def apagar(self, ident: str) -> None:
        self._manifesto(ident).unlink(missing_ok=True)

    def limpar(self) -> None:
        """Mantém os pontos mais novos e apaga os objetos que ninguém mais usa."""
        todos = self.manifestos()
        for velho in todos[MANTER:]:
            self.apagar(velho["id"])
        usados = {a["digest"] for m in todos[:MANTER] for a in m["arquivos"].values()}
        for objeto in (self.pasta / "objetos").glob("*"):
            if objeto.name not in usados:
                objeto.unlink(missing_ok=True)

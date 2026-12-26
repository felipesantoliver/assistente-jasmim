"""Sessão de medição em disco: cada execução é gravada assim que termina."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


class Sessao:
    def __init__(self, pasta: Path) -> None:
        self.pasta = Path(pasta)

    @classmethod
    def nova(cls, raiz: Path, meta: dict[str, Any]) -> Sessao:
        base = f"{datetime.now():%Y%m%d-%H%M%S}"
        pasta, n = Path(raiz) / base, 1
        while pasta.exists():
            n += 1
            pasta = Path(raiz) / f"{base}-{n}"
        pasta.mkdir(parents=True)
        sessao = cls(pasta)
        sessao.gravar_json("sessao.json", meta)
        return sessao

    @classmethod
    def ultima(cls, raiz: Path) -> Sessao | None:
        pastas = sorted(p.parent for p in Path(raiz).glob("*/sessao.json"))
        return cls(pastas[-1]) if pastas else None

    def ler_json(self, nome: str) -> Any:
        try:
            return json.loads((self.pasta / nome).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def gravar_json(self, nome: str, dados: Any) -> None:
        temporario = self.pasta / f"{nome}.tmp"
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporario, self.pasta / nome)

    def anotar(self, registro: dict) -> None:
        with (self.pasta / "execucoes.jsonl").open("a", encoding="utf-8") as arquivo:
            arquivo.write("\n" + json.dumps(registro, ensure_ascii=False))

    def execucoes(self) -> list[dict]:
        """Linha cortada por uma interrupção é ignorada (e a execução é refeita)."""
        try:
            linhas = (self.pasta / "execucoes.jsonl").read_text(encoding="utf-8").split("\n")
        except OSError:
            return []
        registros = []
        for linha in linhas:
            try:
                registros.append(json.loads(linha))
            except ValueError:
                continue
        return registros

    def feitas(self) -> set[tuple[str, str, int]]:
        return {(r["tarefa"], r["modo"], r["repeticao"]) for r in self.execucoes()}

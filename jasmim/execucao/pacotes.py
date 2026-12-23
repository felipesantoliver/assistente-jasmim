"""Reconhece comandos que instalam pacotes (recusados enquanto não há Modo online).

É um filtro por texto, para dar uma mensagem clara; quem de fato impede o download é o
bloqueio de rede do isolador.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

_OPCOES = r"(?:\s+-{1,2}[^\s\"']+)*\s+"
_PADROES = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        rf"\bpipx?[\d.]*(?:\.exe)?{_OPCOES}(?:install|download|wheel)\b",
        rf"\b(?:uv|poetry|pdm){_OPCOES}(?:add|sync|install|pip\s+(?:install|sync))\b",
        rf"\b(?:npm|pnpm|yarn|bun)(?:\.cmd)?{_OPCOES}(?:i|install|add|ci)\b",
        rf"\b(?:apt|apt-get|dnf|yum|apk|brew|winget|choco|scoop){_OPCOES}(?:install|add)\b",
        r"\bpacman\s+-S",
        rf"\b(?:conda|mamba|cargo|gem){_OPCOES}(?:install|add|create)\b",
        rf"\bgo{_OPCOES}(?:get|install)\b",
        r"\binstall-(?:module|package)\b",
    )
)


def instala_pacotes(comando: Sequence[str]) -> bool:
    texto = " ".join(comando)
    return any(p.search(texto) for p in _PADROES)

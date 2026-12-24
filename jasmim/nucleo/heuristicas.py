"""Decisões do modo B tomadas pelo código: planejar, explorar, revisar."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from jasmim.indice import Indice, ignorar
from jasmim.segredos import eh_segredo

EXTENSOES_DE_CODIGO = frozenset(
    {".py", ".pyw", ".js", ".ts", ".jsx", ".tsx", ".c", ".h", ".cpp", ".hpp", ".ino", ".rs"}
    | {".go", ".java", ".cs", ".html", ".css", ".sh", ".ps1"}
)
_PROJETO_NOVO = re.compile(
    r"\b(crie|criar|faça|faca|gere|monte|construa|create|make|build|write)\b.{0,40}"
    r"\b(programa|projeto|aplicativo|aplicação|app|pacote|sistema|site|jogo|"
    r"program|project|application|package|system|website|game)\b",
    re.IGNORECASE,
)
_TAREFA_GRANDE = re.compile(
    r"projeto inteiro|todos os arquivos|todo o projeto|refator|whole project|all files|refactor",
    re.IGNORECASE,
)
_PALAVRA = re.compile(r"[\w.\-/\\]+", re.UNICODE)
MAX_PALAVRAS = 40


def _arquivos(projeto: Path) -> list[str]:
    return [r for r, _, pasta in ignorar.percorrer(projeto) if not pasta and not eh_segredo(r)]


def projeto_sem_codigo(projeto: Path) -> bool:
    return not any(Path(a).suffix.lower() in EXTENSOES_DE_CODIGO for a in _arquivos(projeto))


def precisa_planejar(projeto: Path, pedido: str) -> bool:
    """Projeto novo ou tarefa grande (pedido longo, lista de itens ou "projeto inteiro")."""
    itens = sum(1 for x in pedido.splitlines() if re.match(r"\s*(?:[-*•]|\d+[.)])\s", x))
    grande = len(pedido) > 400 or itens >= 3 or bool(_TAREFA_GRANDE.search(pedido))
    return grande or bool(_PROJETO_NOVO.search(pedido)) or projeto_sem_codigo(projeto)


def _palavras(pedido: str) -> list[str]:
    achadas = (p.strip(".,-").replace("\\", "/") for p in _PALAVRA.findall(pedido))
    return list(dict.fromkeys(p for p in achadas if len(p) >= 3))[:MAX_PALAVRAS]


def arquivos_citados(projeto: Path, pedido: str) -> list[str]:
    """Arquivos do projeto cujo caminho ou nome aparece no pedido."""
    palavras = {p.lower() for p in _palavras(pedido)}
    return [
        a for a in _arquivos(projeto) if a.lower() in palavras or Path(a).name.lower() in palavras
    ]


def alvo_claro(projeto: Path, pedido: str) -> bool:
    """O pedido cita um arquivo ou um símbolo que existe no projeto."""
    if arquivos_citados(projeto, pedido):
        return True
    try:
        indice = Indice(projeto)
        indice.atualizar()
        for palavra in _palavras(pedido):
            for _, _, _, _, assinatura in indice.buscar_simbolos(palavra, 5):
                if re.search(rf"\b(def|class)\s+{re.escape(palavra)}\b", assinatura):
                    return True
    except (OSError, sqlite3.Error):
        return False
    return False


def mudanca_grande(arquivos: list[str], linhas: int) -> bool:
    return len(arquivos) > 2 or linhas > 40

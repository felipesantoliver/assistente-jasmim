"""Textos em português e inglês. Nenhum texto visível fica fixo no código."""

from __future__ import annotations

from jasmim.i18n import en, pt

CATALOGOS: dict[str, dict[str, str]] = {"pt": pt.TEXTOS, "en": en.TEXTOS}
_idioma = "pt"


def definir_idioma(idioma: str) -> None:
    global _idioma
    if idioma not in CATALOGOS:
        raise ValueError(f"idioma não suportado: {idioma}")
    _idioma = idioma


def idioma_atual() -> str:
    return _idioma


def t(chave: str, **params: object) -> str:
    """Texto da chave no idioma atual (cai para português e, por fim, para a própria chave)."""
    texto = CATALOGOS[_idioma].get(chave) or CATALOGOS["pt"].get(chave) or chave
    try:
        return texto.format(**params)
    except (KeyError, IndexError, ValueError):
        return texto

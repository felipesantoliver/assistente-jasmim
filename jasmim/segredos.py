"""Segredos: arquivos que as ferramentas não leem e padrões de chave mascarados nas saídas."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

NOMES = frozenset(
    {
        ".git-credentials",
        ".netrc",
        "_netrc",
        ".npmrc",
        ".pypirc",
        "credentials.json",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
    }
)
SUFIXOS = (".pem", ".key", ".pfx", ".p12", ".ppk", ".kdbx", ".keystore", ".jks")
PASTAS = frozenset({".ssh", ".aws", ".gnupg"})
# modelos de .env sem valores reais podem ser lidos
ENV_DE_EXEMPLO = (".example", ".sample", ".template", ".exemplo", ".modelo")

MASCARA = "[segredo removido]"
_PADROES = tuple(
    re.compile(p, re.DOTALL)
    for p in (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
        r"AIza[0-9A-Za-z_\-]{35}",
        r"\bsk-[A-Za-z0-9_\-]{20,}",
        r"\bgh[pousr]_[A-Za-z0-9]{36,}",
        r"\bgithub_pat_[A-Za-z0-9_]{22,}",
        r"\bglpat-[A-Za-z0-9_\-]{20,}",
        r"\bAKIA[0-9A-Z]{16}\b",
        r"\bhf_[A-Za-z0-9]{30,}",
        r"\bxox[abprs]-[A-Za-z0-9\-]{10,}",
    )
)


def eh_segredo(relativo: str) -> bool:
    """True se o caminho (relativo ao projeto, com '/') não pode ser lido nem escrito.

    A comparação ignora maiúsculas: no Windows `.ENV` é o mesmo arquivo que `.env`.
    """
    partes = [p.lower() for p in PurePosixPath(relativo).parts]
    if not partes:
        return False
    if any(p in PASTAS for p in partes):
        return True
    nome = partes[-1]
    if nome == ".env" or nome.endswith(".env"):
        return True
    if nome.startswith(".env."):
        return not nome.endswith(ENV_DE_EXEMPLO)
    if nome == "config" and len(partes) >= 2 and partes[-2] == ".git":
        return True
    return nome in NOMES or nome.endswith(SUFIXOS)


def mascarar(texto: str) -> str:
    for padrao in _PADROES:
        texto = padrao.sub(MASCARA, texto)
    return texto

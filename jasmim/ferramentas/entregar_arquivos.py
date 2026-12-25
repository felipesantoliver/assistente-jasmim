"""entregar_arquivos: copia para saidas/ e gera o ENTREGA.md pelo código."""

from __future__ import annotations

import filecmp
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from jasmim.ferramentas.base import ESCRITA, Contexto, ErroFerramenta, Plano, Resultado
from jasmim.ferramentas.caminhos import resolver
from jasmim.i18n import t

NOME = "entregar_arquivos"
ACAO = ESCRITA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["arquivos", "resumo"],
    "properties": {
        "arquivos": {
            "type": "array",
            "items": {"type": "string", "minLength": 1, "maxLength": 500},
            "minItems": 1,
            "maxItems": 20,
            "uniqueItems": True,
        },
        "resumo": {"type": "string", "maxLength": 600},
    },
}
MAXIMO_BYTES = 200 << 20


def _destino(saidas: Path, origem: Path) -> Path:
    """Nunca sobrescreve: nome.ext, nome-2.ext… (reaproveita uma cópia idêntica)."""
    destino, n = saidas / origem.name, 2
    while destino.exists() or destino.name.lower() == "entrega.md":
        copia = destino.is_file() and destino.name.lower() != "entrega.md"
        if copia and filecmp.cmp(origem, destino, shallow=False):
            return destino
        destino = saidas / f"{origem.stem}-{n}{origem.suffix}"
        n += 1
    return destino


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    origens: list[tuple[Path, str]] = []
    for texto in args["arquivos"]:
        caminho, relativo = resolver(ctx.projeto, texto)
        if not caminho.is_file():
            raise ErroFerramenta("nao_existe", caminho=relativo)
        if caminho.stat().st_size > MAXIMO_BYTES:
            raise ErroFerramenta("arquivo_grande", caminho=relativo)
        origens.append((caminho, relativo))
    saidas, _ = resolver(ctx.projeto, "saidas", escrita=True)
    resumo = args["resumo"].strip()

    def aplicar(etapa: str) -> Resultado:
        saidas.mkdir(exist_ok=True)
        entregues = []
        for origem, _ in origens:
            if origem.is_relative_to(saidas):
                destino = origem
            else:
                destino = _destino(saidas, origem)
                if not destino.exists():
                    shutil.copyfile(origem, destino)
            relativo = destino.relative_to(ctx.projeto).as_posix()
            entregues.append({"caminho": relativo, "tamanho": destino.stat().st_size})
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        itens = "\n".join(f"- `{e['caminho']}` ({e['tamanho']} B)" for e in entregues)
        bloco = f"## {t('entrega.titulo', data=agora)}\n\n{resumo}\n\n{itens}\n\n"
        documento, _ = resolver(ctx.projeto, "saidas/ENTREGA.md", escrita=True)
        with documento.open("a", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write(bloco)
        ctx.emissor.emitir("entrega", etapa_id=etapa, arquivos=entregues, resumo=resumo)
        nomes = ", ".join(e["caminho"] for e in entregues)
        return Resultado(True, t("fer.entregue", nomes=nomes))

    nomes = ", ".join(r for _, r in origens)
    return Plano(
        aplicar=aplicar,
        descricao=nomes,
        comando=nomes,
        confirmacao="entregar_arquivos",
        alvos=("saidas/ENTREGA.md",),
    )

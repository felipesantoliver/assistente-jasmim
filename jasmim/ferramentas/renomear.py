"""renomear: troca o nome de uma função, classe ou constante em todos os arquivos de uma vez.

O renome arquivo a arquivo pelo modelo deixava usos para trás. Aqui o código faz a troca por
palavra inteira, inclusive em comentários e documentação, e recusa o que for ambíguo.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from jasmim.ferramentas.base import ESCRITA, Contexto, ErroFerramenta, Plano, Resultado, cortar
from jasmim.ferramentas.caminhos import ler_texto, resolver
from jasmim.ferramentas.substituir_trecho import plano_de_edicao
from jasmim.i18n import t
from jasmim.indice import ignorar, simbolos
from jasmim.segredos import eh_segredo, mascarar

NOME = "renomear"
ACAO = ESCRITA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["antigo", "novo"],
    "properties": {
        "antigo": {"type": "string", "minLength": 1, "maxLength": 200},
        "novo": {"type": "string", "minLength": 1, "maxLength": 200},
    },
}
CODIGO = (".py", ".pyw")
EXTENSOES = frozenset({*CODIGO, ".md", ".rst", ".txt", ".toml", ".cfg", ".ini"})


def _textos(projeto: Path):
    """(caminho, relativo, lido) de cada arquivo de código ou documentação editável."""
    for relativo, _, eh_pasta in ignorar.percorrer(projeto):
        if eh_pasta or eh_segredo(relativo) or Path(relativo).suffix.lower() not in EXTENSOES:
            continue
        try:
            caminho, relativo = resolver(projeto, relativo, escrita=True)
            yield caminho, relativo, ler_texto(caminho, relativo)
        except ErroFerramenta:  # binário, outra codificação ou grande demais: fica como está
            continue


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    antigo, novo = args["antigo"], args["novo"]
    # conferido aqui: "pattern" no esquema viraria gramática no llama-server
    if not (antigo.isidentifier() and novo.isidentifier()):
        raise ErroFerramenta("nome_invalido", nome=f"{antigo} -> {novo}")
    if antigo == novo:
        raise ErroFerramenta("sem_mudanca")
    arquivos = list(_textos(ctx.projeto))
    modulos = {Path(r).stem for _, r, _ in arquivos if r.endswith(CODIGO)}
    definicoes: list[tuple[str, bool]] = []  # (onde, é do topo do arquivo)
    for _, relativo, (texto, _, _) in arquivos:
        if relativo.endswith(CODIGO) and (extraido := simbolos.extrair(texto)):
            definicoes += [
                (f"{relativo}:{s.linha}", s.qualificado == s.nome)
                for s in extraido[0]
                if s.nome == antigo
            ]
    onde = ", ".join(o for o, _ in definicoes)
    # método ou nome definido mais de uma vez: a troca por palavra pegaria o que não devia
    if len(definicoes) != 1 or not definicoes[0][1]:
        raise ErroFerramenta("renome_ambiguo", nome=antigo, onde=onde or "-")

    palavra = re.compile(rf"(?<!\w){re.escape(antigo)}(?!\w)")
    atributo = re.compile(rf"(\w*)\.{re.escape(antigo)}(?!\w)")
    existe = re.compile(rf"(?<!\w){re.escape(novo)}(?!\w)")
    planos: list[tuple[str, Plano]] = []
    for caminho, relativo, lido in arquivos:
        texto = lido[0]
        if relativo.endswith(CODIGO):
            if existe.search(texto):
                raise ErroFerramenta("nome_ja_existe", nome=novo, onde=relativo)
            if any(dono not in modulos for dono in atributo.findall(texto)):
                raise ErroFerramenta("renome_ambiguo", nome=antigo, onde=relativo)
        trocado = palavra.sub(novo, texto)
        if trocado != texto:
            plano = plano_de_edicao(caminho, relativo, lido, trocado, NOME, "fer.substituido")
            planos.append((relativo, plano))

    nomes = tuple(r for r, _ in planos)

    def aplicar(etapa: str) -> Resultado:
        diffs = [plano.aplicar(etapa).diff or "" for _, plano in planos]
        texto = t("fer.renomeado", antigo=antigo, novo=novo, nomes=", ".join(nomes))
        return Resultado(True, texto, diff="".join(diffs))

    return Plano(
        aplicar=aplicar,
        descricao=cortar(mascarar("".join(p.descricao for _, p in planos))),
        comando=f"{antigo} -> {novo}",
        confirmacao=NOME,
        alvos=nomes,
    )

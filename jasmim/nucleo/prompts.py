"""Carrega prompts/<idioma>/<nome>.md e troca as variáveis {{...}}."""

from __future__ import annotations

import re
from pathlib import Path

from jasmim.config import RAIZ_REPO, Config
from jasmim.i18n import idioma_atual, t

PADRAO_VARIAVEL = re.compile(r"\{\{(\w+)\}\}")


class PromptInvalido(ValueError):
    """Arquivo de prompt ausente ou com variável sem valor."""


def variaveis(cfg: Config) -> dict[str, str]:
    perfil = cfg.perfil
    return {
        "nome_assistente": perfil.nome_assistente,
        "nome_usuario": perfil.nome_usuario or t("perfil.usuario_padrao"),
        "nivel_tecnico": t(f"perfil.nivel.{perfil.nivel_tecnico}"),
        "tom": t(f"perfil.tom.{perfil.tom}"),
        "modelo_nome": cfg.modelo.nome,
    }


class Prompts:
    def __init__(
        self, valores: dict[str, str], *, idioma: str | None = None, raiz: Path | None = None
    ) -> None:
        self.valores = dict(valores)
        self.pasta = (raiz or RAIZ_REPO / "prompts") / (idioma or idioma_atual())

    def carregar(self, nome: str) -> str:
        arquivo = self.pasta / f"{nome}.md"
        try:
            texto = arquivo.read_text(encoding="utf-8")
        except OSError as erro:
            raise PromptInvalido(str(arquivo)) from erro

        def trocar(achado: re.Match[str]) -> str:
            chave = achado[1]
            if chave not in self.valores:
                raise PromptInvalido(f"{arquivo}: {{{{{chave}}}}}")
            return self.valores[chave]  # sem recursão: o valor não é reinterpretado

        return PADRAO_VARIAVEL.sub(trocar, texto).strip()

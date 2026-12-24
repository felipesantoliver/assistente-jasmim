"""Pacote de uma chamada: [system: sistema + ferramentas] e [user: papel + parte dinâmica].

O `system` é idêntico em todos os papéis e modos: a b13563 cria um checkpoint antes da última
mensagem de usuário, e é dele que o modelo híbrido reaproveita o prefixo.
"""

from __future__ import annotations

from datetime import date

from jasmim.nucleo.caderno import CHARS_POR_TOKEN, Caderno
from jasmim.nucleo.papeis import Papel
from jasmim.nucleo.prompts import Prompts

TETO_PACOTE = 5000  # tokens estimados: prefixo + papel + parte dinâmica
TETO_DINAMICA = 3000
MINIMO_DINAMICA = 1500


def estimar_tokens(texto: str) -> int:
    return int(len(texto) / CHARS_POR_TOKEN) + 1


def montar(
    prompts: Prompts,
    papel: Papel,
    caderno: Caderno,
    *,
    aviso: str = "",
    hoje: date | None = None,
) -> list[dict[str, str]]:
    sistema = prompts.carregar("sistema")
    instrucoes = prompts.carregar(papel.nome)
    sobra = TETO_PACOTE - estimar_tokens(sistema) - estimar_tokens(instrucoes)
    limite = max(min(TETO_DINAMICA, sobra), MINIMO_DINAMICA)
    dinamica = caderno.dinamica(limite, aviso=aviso, hoje=hoje)
    return [
        {"role": "system", "content": sistema},
        {"role": "user", "content": f"{instrucoes}\n\n{dinamica}"},
    ]

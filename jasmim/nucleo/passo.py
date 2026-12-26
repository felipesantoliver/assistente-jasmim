"""Uma decisão do modelo: monta o pacote, chama, confere e tenta de novo se vier inválida."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from jasmim.config import ConfigTarefa
from jasmim.eventos import Emissor
from jasmim.i18n import t
from jasmim.nucleo.caderno import Caderno
from jasmim.nucleo.cliente import Amostragem, ClienteLlama, ErroCliente, RespostaInvalida
from jasmim.nucleo.contexto import montar
from jasmim.nucleo.esquemas import esquema_acoes
from jasmim.nucleo.orcamento import Orcamento
from jasmim.nucleo.papeis import Modo, Papel, teto_tokens
from jasmim.nucleo.prompts import Prompts


class Encerrar(Exception):
    """A tarefa acaba aqui sem conclusão. `estado` vira o texto `tarefa.estado.<estado>`."""

    def __init__(self, estado: str, detalhe: str = "") -> None:
        super().__init__(f"{estado}: {detalhe}")
        self.estado = estado
        self.detalhe = detalhe


@dataclass
class Motor:
    cliente: ClienteLlama
    prompts: Prompts
    orcamento: Orcamento
    modo: Modo
    cfg: ConfigTarefa
    amostragem: Amostragem = field(default_factory=Amostragem)
    emissor: Emissor = field(default_factory=Emissor)
    pensar_planejador: bool = False  # variante C, só para medição
    por_papel: Counter = field(default_factory=Counter)
    trilha: list[tuple[str, str]] = field(default_factory=list)  # (papel, ação)
    repetidas: int = 0  # chamadas de ferramenta recusadas por repetição

    def acoes_permitidas(self, papel: Papel) -> tuple[str, ...]:
        ultima = self.por_papel[papel.nome] >= papel.max_chamadas - 1
        return papel.ultima if ultima and papel.ultima else papel.acoes

    def decidir(self, papel: Papel, caderno: Caderno, *, aviso: str = "") -> dict[str, Any]:
        """Devolve o JSON validado de uma ação permitida ao papel."""
        acoes = self.acoes_permitidas(papel)
        teto = teto_tokens(acoes, self.cfg)
        tentativas = 0
        while True:
            motivo = self.orcamento.motivo_de_parada()
            if motivo:
                raise Encerrar(motivo)
            mensagens = montar(self.prompts, papel, caderno, aviso=aviso)
            self.orcamento.chamadas += 1
            self.por_papel[papel.nome] += 1
            self.emissor.emitir(
                "progresso",
                fase="tarefa",
                mensagem="tarefa.passo",
                params={"n": self.orcamento.chamadas, "papel": papel.nome},
            )
            try:
                resposta = self.cliente.completar(
                    mensagens,
                    esquema=esquema_acoes(acoes),
                    nome_esquema="acao",
                    max_tokens=min(teto, self.orcamento.restante_tokens()),
                    amostragem=self.amostragem,
                    pensar=self.pensar_planejador and papel.nome == "planejador",
                    timeout_s=max(min(self.orcamento.restante_s(), self.cliente.timeout_s), 1),
                )
            except RespostaInvalida as erro:
                self.orcamento.registrar_uso(erro.uso_prompt, erro.uso_saida)
                if tentativas >= self.modo.novas_tentativas:
                    raise Encerrar("resposta_invalida", erro.codigo) from erro
                tentativas += 1
                if erro.codigo in ("truncado", "formato") and "usar_ferramentas" in acoes:
                    teto = self.cfg.tokens_arquivo
                aviso = t("ctx.invalida", motivo=erro.codigo)
                continue
            except ErroCliente as erro:
                estado = "orcamento_tempo" if self.orcamento.restante_s() <= 0 else "erro_modelo"
                raise Encerrar(estado, f"{erro.codigo}: {erro.detalhes[:200]}") from erro
            self.orcamento.registrar_uso(resposta.uso_prompt, resposta.uso_saida)
            self.trilha.append((papel.nome, resposta.dados["acao"]))
            return resposta.dados

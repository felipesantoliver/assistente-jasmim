"""Verificar, corrigir e, se preciso, desfazer e tentar outra abordagem.

Falha 1 e 2: o erro resumido volta ao agente. Falha 3: as alterações são desfeitas, a busca é
ampliada e a tarefa recomeça de outro jeito. Se ainda falhar, o usuário decide.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from jasmim.ferramentas import Contexto, usar
from jasmim.i18n import t
from jasmim.nucleo.passo import Encerrar
from jasmim.nucleo.verificacao import Verificacao, Verificador

if TYPE_CHECKING:
    from jasmim.nucleo.orquestrador import Tarefa

TENTATIVAS = 3
# paradas que ainda deixam tentar outra abordagem; tempo, tokens e servidor encerram
RECUPERAVEIS = ("orcamento_chamadas", "repetida", "resposta_invalida")


class Restaurador(Protocol):
    """Desfaz o que a tarefa mudou. A implementação real é a parte 3 do lote 4."""

    disponivel: bool

    def desfazer(self, ctx: Contexto) -> bool: ...


class SemRestaurador:
    disponivel = False

    def desfazer(self, ctx: Contexto) -> bool:
        return False


def _mensagem(falhas: list[Verificacao]) -> str:
    ultima = falhas[-1]
    texto = t("correcao.tentativa", n=len(falhas), etapa=ultima.etapa, erro=ultima.resumo[:1500])
    anteriores = [
        f"{n}. {f.etapa}: {f.resumo.strip().splitlines()[0][:160] if f.resumo.strip() else ''}"
        for n, f in enumerate(falhas[:-1], 1)
    ]
    if anteriores:
        texto += "\n" + t("correcao.anteriores", linhas="\n".join(anteriores))
    return texto


def concluir(
    tarefa: Tarefa, configuracao: str, verificador: Verificador, restaurador: Restaurador
) -> tuple[str, str]:
    """Roda a tarefa até a verificação passar ou as tentativas acabarem: (estado, texto)."""
    resumo = tarefa.trabalhar(configuracao)
    falhas: list[Verificacao] = []
    tentativa, cobrado = 0, False
    while True:
        with tarefa.motor.orcamento.pausa():
            if verificador.alterados(tarefa.caderno.arquivos):
                v = verificador.verificar(tarefa.caderno.arquivos)
            elif not falhas:
                return "concluida", resumo
            else:  # depois de uma reprovação, não mudar nada não é ter resolvido
                etapa = t("verificacao.etapa.tarefa")
                v = Verificacao("falhou", etapa, t("correcao.nada_mudou"))
        if v.ok and v.relacionado_antigo and not cobrado:
            cobrado = True  # pode ser justamente o defeito pedido: avisa o agente uma vez
            aviso = t("correcao.antigo", teste=v.relacionado_antigo)
            try:
                resumo = tarefa.corrigir(configuracao, aviso)
            except Encerrar as fim:
                if fim.estado not in RECUPERAVEIS:
                    raise
            continue
        if v.ok:
            if not v.ressalvas:
                return "concluida", resumo
            itens = "\n".join(f"- {r}" for r in v.ressalvas)
            return "concluida_com_ressalvas", f"{resumo}\n{t('verificacao.ressalvas', itens=itens)}"
        if v.estado == "indisponivel":
            motivo = t("verificacao.nao_verificada", etapa=v.etapa, erro=v.resumo)
            return "nao_verificada", f"{resumo}\n{motivo}"
        falhas.append(v)
        tentativa += 1
        try:
            if tentativa < TENTATIVAS:
                resumo = tarefa.corrigir(configuracao, _mensagem(falhas))
            elif tentativa == TENTATIVAS and _nova_abordagem(
                tarefa, verificador, restaurador, falhas
            ):
                resumo = tarefa.trabalhar(configuracao)
            else:
                break
        except Encerrar as fim:
            if fim.estado not in RECUPERAVEIS:
                detalhe = f"{fim.detalhe}\n[{v.etapa}] {v.resumo[:600]}".strip()
                raise Encerrar(fim.estado, detalhe) from fim
            if tentativa >= TENTATIVAS:
                break
            tentativa = TENTATIVAS - 1  # sem chamadas nesta abordagem: passa para a próxima
    return _desistir(tarefa, verificador, restaurador, falhas)


def _desfazer(ctx: Contexto, verificador: Verificador, restaurador: Restaurador) -> bool:
    """Só vale se, depois, nada mais aparecer como alterado."""
    return restaurador.desfazer(ctx) and not verificador.alterados()


def _nova_abordagem(
    tarefa: Tarefa,
    verificador: Verificador,
    restaurador: Restaurador,
    falhas: list[Verificacao],
) -> bool:
    if not restaurador.disponivel:
        return False
    with tarefa.motor.orcamento.pausa():
        usos = verificador.ampliar()
        if not _desfazer(tarefa.ctx, verificador, restaurador):
            return False
    ultima = falhas[-1]
    tarefa.reiniciar(
        t("correcao.nova", etapa=ultima.etapa, erro=ultima.resumo[:1000], usos=usos[:1000])
    )
    return True


def _desistir(
    tarefa: Tarefa,
    verificador: Verificador,
    restaurador: Restaurador,
    falhas: list[Verificacao],
) -> tuple[str, str]:
    """Explica em linguagem simples e deixa o usuário decidir pelos botões."""
    ultima = falhas[-1]
    mudados = verificador.alterados(tarefa.caderno.arquivos)
    arquivos = ", ".join(mudados) or t("ctx.nenhum")
    texto = t("correcao.falhou", etapa=ultima.etapa, erro=ultima.resumo[:600], arquivos=arquivos)
    manter, detalhes = t("correcao.manter"), t("correcao.detalhes")
    opcoes = [manter, detalhes]
    if mudados and restaurador.disponivel:
        opcoes.append(t("correcao.desfazer"))
    elif mudados:
        texto += "\n" + t("correcao.sem_desfazer")
    ctx = tarefa.ctx
    if ctx.responder is None:
        return "verificacao_falhou", texto + "".join(f"\n- {o}" for o in opcoes)
    pergunta = {"pergunta": t("correcao.pergunta"), "opcoes": opcoes, "texto_livre": False}
    resposta = usar(ctx, "perguntar_usuario", pergunta)
    if resposta.ok and t("correcao.desfazer") in resposta.texto:
        chave = "correcao.desfeito"
        if not _desfazer(ctx, verificador, restaurador):
            chave = "correcao.nao_desfez"
        texto += "\n" + t(chave)
    elif resposta.ok and detalhes in resposta.texto:
        texto += "".join(f"\n\n[{f.etapa}]\n{f.resumo}" for f in falhas)
    return "verificacao_falhou", texto

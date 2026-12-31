"""Backend de cópias: guarda o conteúdo dos arquivos antes de a tarefa mudar o projeto."""

from __future__ import annotations

import contextlib
import os
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jasmim.ferramentas.base import Contexto, ErroFerramenta
from jasmim.ferramentas.caminhos import resolver
from jasmim.restauracao import aplicar, foto
from jasmim.restauracao.armazem import Armazem
from jasmim.restauracao.base import ErroRestauracao, Ponto, Resultado
from jasmim.segredos import mascarar

MAXIMO_TOTAL = 200 << 20  # por ponto; o que passar fica sem cópia e é informado


class CopiasRestaurador:
    disponivel = True
    nome = "copias"

    def __init__(self, dados_raiz: Path, projeto: Path, pedido: str = "") -> None:
        self.projeto = Path(os.path.realpath(projeto))
        self.pedido = pedido
        self.armazem = Armazem(dados_raiz, self.projeto)
        self.excluir = [self.armazem.raiz]
        dados = Path(dados_raiz)
        if foto.dentro(dados, self.projeto) and not foto.dentro(self.projeto, dados):
            self.excluir.append(dados)
        self.ponto: dict[str, Any] | None = None
        self._usado = 0

    # --- durante a tarefa ---

    def marcar(self) -> None:
        if self.ponto is not None:
            return
        arquivos, pastas = foto.visiveis(self.projeto, self.excluir)
        agora = datetime.now(UTC)
        ponto = {
            "versao": 1,
            "id": f"{agora:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}",
            "projeto": str(self.projeto),
            "criado": agora.isoformat(),
            "pedido": mascarar(self.pedido)[:200],
            "arquivos": {},
            "sem_copia": {},
            "ausentes": [],
            "pastas": sorted(pastas),
            "fim": None,
            "desfeito": False,
        }
        self._usado = 0
        for relativo, caminho in arquivos.items():
            self._copiar(ponto, relativo, caminho)
        self.armazem.gravar(ponto)
        self.ponto = ponto

    def _copiar(self, ponto: dict[str, Any], relativo: str, caminho: Path) -> None:
        digest = foto.resumo(caminho)
        if digest is None:
            return
        motivo, modo = "", 0o644
        try:
            info = caminho.stat()
            modo = info.st_mode & 0o777
            if info.st_size > foto.MAXIMO_ARQUIVO:
                motivo = "grande"
            else:
                bruto = caminho.read_bytes()
                texto = bruto.decode("utf-8", "replace")
                if mascarar(texto) != texto:
                    motivo = "segredo"
                elif self._usado + len(bruto) > MAXIMO_TOTAL:
                    motivo = "total"
                else:
                    digest = self.armazem.guardar(bruto)
                    self._usado += len(bruto)
        except OSError:
            motivo = "ilegivel"
        ponto["arquivos"][relativo] = {"digest": digest, "modo": modo}
        if motivo:
            ponto["sem_copia"][relativo] = motivo

    def guardar(self, caminho: str) -> None:
        """Cobre o que a foto não viu (.gitignore, saidas/) e a ferramenta vai gravar."""
        if self.ponto is None:
            return
        try:
            real, relativo = resolver(self.projeto, caminho, escrita=True)
        except ErroFerramenta:
            return  # a ferramenta também vai recusar
        ponto = self.ponto
        if relativo in ponto["arquivos"] or relativo in ponto["ausentes"]:
            return
        if not real.is_file():
            ponto["ausentes"].append(relativo)
        elif relativo not in foto.visiveis(self.projeto, self.excluir)[0]:
            self._copiar(ponto, relativo, real)
        else:
            return  # visível e fora do ponto: a própria tarefa criou
        self.armazem.gravar(ponto)

    def desfazer(self, ctx: Contexto) -> bool:
        if self.ponto is None:
            return True  # nada foi marcado porque nada mudou
        try:
            return self._restaurar(self.ponto, None).ok
        except ErroRestauracao:
            return False

    def selar(self) -> str:
        """Registra como a tarefa deixou os arquivos; é o que protege as edições posteriores."""
        ponto = self.ponto
        if ponto is None:
            return ""
        fim = self._diferencas(ponto)
        if not fim:
            self.armazem.apagar(ponto["id"])
            ident = ""
        else:
            ponto["fim"] = fim
            self.armazem.gravar(ponto)
            ident = ponto["id"]
        with contextlib.suppress(OSError):  # a limpeza não pode perder o ponto já gravado
            self.armazem.limpar()
        return ident

    # --- depois da tarefa ---

    def listar(self) -> list[Ponto]:
        return [
            Ponto(
                m["id"],
                m["criado"],
                m["pedido"],
                tuple(sorted(m["fim"] or ())),
                m["fim"] is not None,
                m["desfeito"],
            )
            for m in self.armazem.manifestos()
        ]

    def prever(self, ident: str) -> list[str]:
        """O que um Desfazer deste ponto tocaria agora."""
        ponto = self.armazem.carregar(ident)
        donos = ponto["fim"]
        return sorted(c for c in self._diferencas(ponto) if donos is None or c in donos)

    def desfazer_ponto(self, ident: str, *, forcar: bool = False) -> Resultado:
        """Tudo ou nada: com conflito ou falta de cópia, só muda algo se `forcar`."""
        ponto = self.armazem.carregar(ident)
        if ponto["desfeito"]:
            return Resultado(False, "ja_desfeito")
        fim = ponto["fim"]
        if fim is None and not forcar:
            return Resultado(False, "sem_fim")
        atuais = self._diferencas(ponto)
        alvo = sorted(c for c in atuais if fim is None or c in fim)
        conflitos = tuple(c for c in alvo if fim is not None and atuais[c] != fim[c])
        faltam = tuple(c for c in alvo if c in ponto["sem_copia"])
        if (conflitos or faltam) and not forcar:
            motivo = "conflito" if conflitos else "sem_copia"
            return Resultado(False, motivo, conflitos=conflitos, sem_copia=faltam)
        resultado = self._restaurar(ponto, None if fim is None else set(fim))
        if resultado.ok:
            ponto["desfeito"] = True
            self.armazem.gravar(ponto)
        return resultado

    # --- comum ---

    def _diferencas(self, ponto: dict[str, Any]) -> dict[str, str | None]:
        """Caminho -> resumo atual (None: apagado) do que difere do ponto."""
        visiveis = foto.visiveis(self.projeto, self.excluir)[0]
        candidatos = set(ponto["arquivos"]) | set(ponto["ausentes"]) | set(visiveis)
        achados: dict[str, str | None] = {}
        for relativo in candidatos:
            atual = foto.resumo(self.projeto / relativo)
            antes = ponto["arquivos"].get(relativo, {}).get("digest")
            if atual != antes:
                achados[relativo] = atual
        return achados

    def _restaurar(self, ponto: dict[str, Any], donos: set[str] | None) -> Resultado:
        return aplicar.restaurar(
            self.projeto, ponto, self.armazem, lambda: self._diferencas(ponto), donos
        )

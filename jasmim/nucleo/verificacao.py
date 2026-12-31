"""Verificação automática do que a tarefa mudou: seis etapas, parando no primeiro erro.

Ordem: sintaxe, ruff, testes relacionados, suíte, teste de fumaça e impacto. Falha que já
existia antes da primeira ação não conta, mas é informada. O que não pôde rodar nunca é sucesso.
"""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, replace
from typing import Protocol

from jasmim.config import Config
from jasmim.dados import gravar_json_atomico
from jasmim.ferramentas.base import Contexto
from jasmim.i18n import t
from jasmim.indice.indice import pasta_agente
from jasmim.nucleo import etapas, leitura, relacionados, retrato
from jasmim.nucleo.isolado import Indisponivel, Isolado
from jasmim.segredos import mascarar


@dataclass(frozen=True)
class Verificacao:
    estado: str  # ok, falhou, indisponivel
    etapa: str = ""  # a primeira que falhou
    resumo: str = ""
    ressalvas: tuple[str, ...] = ()
    relacionado_antigo: str = ""  # teste ligado à mudança que já falhava e continua

    @property
    def ok(self) -> bool:
        return self.estado == "ok"


class Verificador(Protocol):
    def iniciar(self) -> None: ...

    def linha_de_base(self) -> None: ...

    def alterados(self, tocados: list[str] = ...) -> list[str]: ...

    def verificar(self, tocados: list[str] = ...) -> Verificacao: ...

    def ampliar(self) -> str: ...


class VerificadorProjeto:
    """Um por tarefa. `iniciar` roda antes de o modelo agir."""

    def __init__(self, cfg: Config, ctx: Contexto) -> None:
        self.ctx = ctx
        self.isolado = Isolado(cfg, ctx)
        self.antes: dict[str, retrato.Item] = {}
        self.base: etapas.LinhaDeBase | None = None
        self.fumaca: tuple[str, ...] = ()
        self.erro_projeto = ""
        self.rodadas: list[dict] = []

    def iniciar(self) -> None:
        self.antes = retrato.tirar(self.ctx.projeto)
        self._ler_projeto()

    def _ler_projeto(self) -> None:
        """.agente/projeto.toml, lido antes de o modelo agir (um comando não o troca)."""
        arquivo = pasta_agente(self.ctx.projeto) / "projeto.toml"
        if not arquivo.is_file():
            return
        try:
            bruto = tomllib.loads(arquivo.read_text(encoding="utf-8-sig"))
            comando = bruto.get("verificacao", {}).get("fumaca", [])
            if not isinstance(comando, list) or not all(isinstance(a, str) for a in comando):
                raise ValueError("verificacao.fumaca")
        except (OSError, ValueError, AttributeError) as erro:
            self.erro_projeto = t("verificacao.projeto_invalido", motivo=str(erro)[:200])
            return
        self.fumaca = tuple(comando)

    def _alvo(self, depois: dict[str, retrato.Item]) -> etapas.Alvo:
        return etapas.Alvo(
            self.ctx,
            self.isolado,
            self.antes,
            depois,
            retrato.alterados(self.antes, depois),
            self.base or etapas.LinhaDeBase(),
            self.fumaca,
            self.erro_projeto,
        )

    def linha_de_base(self) -> None:
        """Mede ruff, testes e fumaça antes da primeira ação. Só na primeira chamada."""
        if self.base is not None:
            return
        self.base = base = etapas.LinhaDeBase()
        alvo = self._alvo(self.antes)
        try:
            if any(c.endswith((".py", ".pyw")) for c in self.antes):
                r = etapas.rodar_etapa(alvo, "base", [*etapas.RUFF, "."])
                if r.codigo in (0, 1) and not etapas.falta_modulo(r.saida + r.erros, "ruff"):
                    base.ruff = leitura.chaves_ruff(leitura.ruff(r.saida))
            if etapas.tem_testes(self.antes):
                r = etapas.rodar_etapa(alvo, "base", etapas.PYTEST)
                if not r.motivo and not etapas.falta_modulo(r.saida + r.erros, "pytest"):
                    base.testes = leitura.pytest_falhas(r.saida)
            if self.fumaca:
                r = etapas.rodar_etapa(alvo, "base", list(self.fumaca))
                base.fumaca_falhava = r.codigo != 0 or bool(r.motivo)
        except Indisponivel:
            pass  # as etapas vão se declarar indisponíveis
        # o que os próprios testes gravam na medição não é alteração da tarefa
        self.antes = retrato.tirar(self.ctx.projeto)

    def alterados(self, tocados: list[str] = ()) -> list[str]:
        return retrato.alterados(self.antes, retrato.tirar(self.ctx.projeto, tocados))

    def verificar(self, tocados: list[str] = ()) -> Verificacao:
        alvo = self._alvo(retrato.tirar(self.ctx.projeto, tocados))
        feitas: list[etapas.ResultadoEtapa] = []
        try:
            for etapa in etapas.ORDEM:
                feitas.append(etapas.executar_etapa(etapa, alvo))
                if feitas[-1].estado == etapas.FALHOU:
                    break
        except KeyboardInterrupt:
            self._registrar(alvo.mudados, Verificacao("cancelada"), feitas)
            raise
        self._diagnosticar(alvo, feitas)
        resultado = self._juntar(feitas)
        self._registrar(alvo.mudados, resultado, feitas)
        linha = " · ".join(
            f"{t(f'verificacao.etapa.{e.nome}')}: {t(f'verificacao.estado.{e.estado}')}"
            for e in feitas
        )
        self.ctx.emissor.emitir(
            "progresso", fase="verificacao", mensagem="verificacao.linha", params={"etapas": linha}
        )
        return resultado

    def _diagnosticar(self, alvo: etapas.Alvo, feitas: list[etapas.ResultadoEtapa]) -> None:
        """Falha antes do impacto: os usos do nome antigo vão junto, todos de uma vez."""
        ultima = feitas[-1]
        if ultima.estado != etapas.FALHOU or ultima.nome == "impacto":
            return
        aviso = etapas.pendencias(alvo)
        if aviso:
            feitas[-1] = replace(ultima, resumo=f"{aviso}\n\n{ultima.resumo}")

    def _juntar(self, feitas: list[etapas.ResultadoEtapa]) -> Verificacao:
        ressalvas = tuple(dict.fromkeys(r for e in feitas for r in e.ressalvas))
        for estado in (etapas.FALHOU, etapas.INDISPONIVEL):
            for e in feitas:
                if e.estado == estado:
                    nome = t(f"verificacao.etapa.{e.nome}")
                    return Verificacao(estado, nome, mascarar(e.resumo), ressalvas)
        antigo = next((r for e in feitas if e.nome == "relacionados" for r in e.ressalvas), "")
        return Verificacao("ok", ressalvas=ressalvas, relacionado_antigo=antigo)

    def _registrar(self, mudados, resultado, feitas) -> None:
        """.agente/verificacao.json: o que rodou, o resultado e os erros desta tarefa."""
        etapas_ = [asdict(e) | {"resumo": mascarar(e.resumo)} for e in feitas]
        rodada = {"arquivos": mudados, "estado": resultado.estado, "etapas": etapas_}
        self.rodadas.append(rodada)
        destino = pasta_agente(self.ctx.projeto) / "verificacao.json"
        gravar_json_atomico(destino, {"rodadas": self.rodadas})

    def ampliar(self) -> str:
        """Onde mais o que mudou é usado: material para a abordagem seguinte."""
        depois = retrato.tirar(self.ctx.projeto)
        mudados = retrato.alterados(self.antes, depois)
        return "\n".join(relacionados.usos(self.ctx, mudados, self.antes, depois))

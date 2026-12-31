"""Caderno da tarefa: o estado que sobrevive entre chamadas. Quem escreve é o código."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from jasmim.i18n import t
from jasmim.indice.indice import pasta_agente
from jasmim.segredos import mascarar

CHARS_POR_TOKEN = 3.5  # estimativa conservadora; o uso real vem em `usage`
MAX_PEDIDO = 4000
CORTE = "\n…\n"


@dataclass
class Observacao:
    rotulo: str  # ex.: ver {"caminho": "a.py"}
    texto: str
    ok: bool
    assinatura: str = ""
    inteira: bool = True  # se o texto completo ainda vai no prompt

    def linha(self) -> str:
        return f"- {self.rotulo[:120]}: {t('ctx.ok' if self.ok else 'ctx.falhou')}"


def _cortar_meio(texto: str, maximo: int) -> str:
    if len(texto) <= maximo:
        return texto
    metade = max((maximo - len(CORTE)) // 2, 0)
    return texto[:metade] + CORTE + texto[len(texto) - metade :]


@dataclass
class Caderno:
    objetivo: str
    plano: list[str] = field(default_factory=list)  # próximos passos (planejador)
    achados: str = ""  # explorador
    arquivos: list[str] = field(default_factory=list)
    observacoes: list[Observacao] = field(default_factory=list)
    removidos: set[str] = field(default_factory=set)  # definições que sumiram
    novos: set[str] = field(default_factory=set)  # definições que apareceram
    erro: str = ""  # por que a verificação reprovou; fica até a próxima abordagem

    def __post_init__(self) -> None:
        self.objetivo = self.objetivo.strip()[:MAX_PEDIDO]

    def anotar(self, observacao: Observacao) -> None:
        observacao.texto = mascarar(observacao.texto)
        self.observacoes.append(observacao)

    def tocar(self, caminho: str) -> None:
        if caminho not in self.arquivos:
            self.arquivos.append(caminho)

    def visivel(self, assinatura: str) -> bool:
        return any(o.assinatura == assinatura and o.inteira for o in self.observacoes)

    def _cabecalho(self, hoje: date) -> list[str]:
        partes = [t("ctx.data", data=hoje.isoformat()), t("ctx.pedido", pedido=self.objetivo)]
        if self.plano:
            passos = "\n".join(f"{n}. {p}" for n, p in enumerate(self.plano, 1))
            partes.append(t("ctx.plano") + "\n" + passos)
        if self.achados:
            partes.append(t("ctx.achados") + "\n" + self.achados)
        if self.arquivos:
            partes.append(t("ctx.arquivos", arquivos=", ".join(self.arquivos)))
        if self.erro:
            partes.append(mascarar(self.erro[:2500]))
        return partes

    def dinamica(self, max_tokens: int, *, aviso: str = "", hoje: date | None = None) -> str:
        """Parte dinâmica do prompt. As observações recentes vão inteiras enquanto couberem;
        as antigas viram uma linha."""
        cabecalho = self._cabecalho(hoje or date.today())
        sobra = int(max_tokens * CHARS_POR_TOKEN) - sum(len(p) for p in cabecalho) - len(aviso)
        inteiras: list[str] = []
        resumidas: list[str] = []
        cabe = True
        for numero, obs in enumerate(reversed(self.observacoes)):
            bloco = f"### {obs.rotulo[:200]} → {t('ctx.ok' if obs.ok else 'ctx.falhou')}\n"
            if numero == 0:
                bloco += _cortar_meio(obs.texto, max(sobra - len(bloco), 500))
            else:
                bloco += obs.texto
            cabe = cabe and (numero == 0 or len(bloco) <= sobra)
            obs.inteira = cabe
            if cabe:
                inteiras.insert(0, bloco)
                sobra -= len(bloco)
            else:
                resumidas.insert(0, obs.linha())
        if resumidas:
            cabecalho.append(t("ctx.anteriores") + "\n" + "\n".join(resumidas[-12:]))
        if inteiras:
            cabecalho.append(t("ctx.observacoes") + "\n" + "\n\n".join(inteiras))
        if aviso:
            cabecalho.append(aviso)
        cabecalho.append(t("ctx.proxima"))
        return "\n\n".join(cabecalho)

    def markdown(self) -> str:
        nenhum = t("ctx.nenhum")
        achados = [o.linha() for o in self.observacoes[-20:]]
        if self.achados:
            achados.insert(0, self.achados)
        secoes = (
            (t("cad.objetivo"), mascarar(self.objetivo)),
            (t("cad.achados"), "\n".join(achados) or nenhum),
            (t("cad.arquivos"), "\n".join(f"- {a}" for a in self.arquivos) or nenhum),
            (t("cad.proximos"), "\n".join(f"- {p}" for p in self.plano) or nenhum),
        )
        return f"# {t('cad.titulo')}\n\n" + "".join(f"## {n}\n\n{c}\n\n" for n, c in secoes)

    def gravar(self, projeto: Path) -> None:
        """.agente/caderno.md; o código grava direto (as ferramentas não alcançam .agente/)."""
        destino = pasta_agente(projeto) / "caderno.md"
        destino.write_text(self.markdown(), encoding="utf-8", newline="\n")

"""Um ponto por tarefa: o estado antes, o estado depois e o caminho de volta.

Desfazer só mexe no que mudou durante a tarefa. Arquivo editado pelo usuário depois dela
vira conflito e fica como está.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from jasmim.restauracao.armazem import Armazem, escolher
from jasmim.restauracao.arquivos import apagar, gravar, sob, varrer
from jasmim.segredos import eh_segredo, mascarar


@dataclass
class Ponto:
    id: str
    criado: str
    pedido: str
    armazem: str
    antes: dict[str, str]
    grandes: dict[str, list[int]] = field(default_factory=dict)
    ignorados: list[str] = field(default_factory=list)
    pastas: list[str] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)  # alvos de ferramenta fora de `antes`
    depois: dict[str, str] | None = None
    desfeito: bool = False


@dataclass
class Relatorio:
    restaurados: list[str] = field(default_factory=list)
    removidos: list[str] = field(default_factory=list)
    conflitos: list[str] = field(default_factory=list)  # editados depois da tarefa
    fora: list[str] = field(default_factory=list)  # grandes demais para o ponto


def pasta_dos_pontos(raiz_dados: Path, projeto: Path) -> Path:
    """Fica na pasta de dados: o código executado só escreve dentro do projeto."""
    real = os.path.normcase(os.path.realpath(projeto))
    nome = re.sub(r"[^A-Za-z0-9_-]", "_", Path(projeto).resolve().name)[:30] or "projeto"
    marca = hashlib.sha256(real.encode("utf-8")).hexdigest()[:12]
    return Path(raiz_dados) / "restauracao" / f"{nome}-{marca}"


def dentro_do_projeto(caminho: Path, projeto: Path) -> list[str]:
    """[caminho relativo] se a pasta de dados estiver dentro do projeto; senão []."""
    try:
        relativo = Path(caminho).resolve().relative_to(Path(projeto).resolve())
    except ValueError:
        return []
    return [relativo.as_posix()] if relativo.parts else []


class Restauracao:
    """O ponto só é criado antes da primeira escrita ou execução."""

    def __init__(
        self, projeto: Path, raiz_dados: Path, pedido: str = "", *, armazem: str | None = None
    ) -> None:
        self.projeto = Path(projeto).resolve()
        self.raiz_dados = Path(raiz_dados)
        self.raiz = pasta_dos_pontos(self.raiz_dados, self.projeto)
        self._excluir = dentro_do_projeto(self.raiz_dados, self.projeto)
        self.pedido = mascarar(pedido.strip())[:200]
        self._preferido = armazem
        self._armazem: Armazem | None = None
        self._vistos: set[str] = set()
        self.ponto: Ponto | None = None

    @property
    def armazem(self) -> Armazem:
        if self._armazem is None:
            preferido = self.ponto.armazem if self.ponto else self._preferido
            self._armazem = escolher(self.raiz, preferido)
        return self._armazem

    def antes_de_alterar(self, alvos: Iterable[str] = ()) -> None:
        """Chamado pelo despachante antes de gravar ou executar. Falhou, não grava."""
        if self.ponto is None:
            v = varrer(self.projeto, excluir=self._excluir)
            agora = datetime.now()
            self.ponto = Ponto(
                id=f"{agora:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}",
                criado=agora.isoformat(timespec="seconds"),
                pedido=self.pedido,
                armazem=self.armazem.nome,
                antes=self.armazem.guardar(self.projeto, v.arquivos),
                grandes=v.grandes,
                ignorados=v.ignorados,
                pastas=v.pastas,
            )
            self.armazem.selar(f"{self.ponto.id}-antes", self.ponto.antes)
            self._salvar()
        p = self.ponto
        for alvo in alvos:
            if alvo in self._vistos or eh_segredo(alvo):
                continue
            self._vistos.add(alvo)  # só a primeira vez vale: ainda não foi alterado
            if alvo in p.antes or alvo in p.grandes:
                continue
            p.extras.append(alvo)  # visto mesmo que o .gitignore o esconda
            # só guarda o que já existia numa área ignorada; o resto foi criado pela tarefa
            if sob(alvo, p.ignorados) and (self.projeto / alvo).is_file():
                p.antes |= self.armazem.guardar(self.projeto, [alvo])
            self._salvar()

    def atual(self) -> dict[str, str]:
        p = self.ponto
        if p is None:
            return {}
        varridos = varrer(self.projeto, excluir=self._excluir).arquivos
        novos = [r for r in varridos if not sob(r, p.ignorados)]
        estado = {}
        for relativo in {*p.antes, *p.extras, *novos}:
            caminho = self.projeto / relativo
            if caminho.is_symlink():
                estado[relativo] = "link"
            elif caminho.is_file() and relativo not in p.grandes:
                estado[relativo] = self.armazem.chave(caminho.read_bytes())
        return estado

    def alterados(self) -> list[str]:
        """Arquivos criados, mudados ou apagados desde o início da tarefa."""
        if self.ponto is None:
            return []
        antes, agora = self.ponto.antes, self.atual()
        return sorted(r for r in {*antes, *agora} if antes.get(r) != agora.get(r))

    def conteudo_antes(self, relativo: str) -> bytes | None:
        chave = self.ponto.antes.get(relativo) if self.ponto else None
        return None if chave is None else self.armazem.ler(chave)

    def reverter_em(self, pasta: Path) -> None:
        """Leva uma cópia do projeto ao estado anterior (linha de base da verificação)."""
        pasta = Path(pasta).resolve()
        for relativo in self.alterados():
            dados = self.conteudo_antes(relativo)
            if dados is None:
                apagar(pasta, relativo, self.ponto.pastas)
            else:
                gravar(pasta, relativo, dados)

    def fechar(self) -> None:
        """Registra o estado final; sem mudança nenhuma, o ponto é descartado."""
        if self.ponto is None:
            return
        depois = self.atual()
        if depois == self.ponto.antes and not self._grandes_mudados():
            (self.raiz / "pontos" / f"{self.ponto.id}.json").unlink(missing_ok=True)
            self.ponto = None
            return
        self.ponto.depois = depois
        self._salvar()

    def _grandes_mudados(self) -> list[str]:
        antes = self.ponto.grandes
        agora = varrer(self.projeto, excluir=self._excluir).grandes
        nomes = {*antes, *(r for r in agora if not sob(r, self.ponto.ignorados))}
        return sorted(r for r in nomes if antes.get(r) != agora.get(r))

    def desfazer(self, *, forcar: bool = False, simular: bool = False) -> Relatorio:
        r = Relatorio()
        p = self.ponto
        if p is None:
            return r
        agora = self.atual()
        referencia = agora if p.depois is None else p.depois
        for relativo in sorted({*p.antes, *referencia, *agora}):
            antes = p.antes.get(relativo)
            if antes == referencia.get(relativo) or antes == agora.get(relativo):
                continue  # a tarefa não mexeu, ou já está como antes
            if relativo in p.grandes:
                continue
            if not forcar and agora.get(relativo) != referencia.get(relativo):
                r.conflitos.append(relativo)
                continue
            if antes is None:
                if not simular:
                    apagar(self.projeto, relativo, p.pastas)
                r.removidos.append(relativo)
            else:
                if not simular:
                    gravar(self.projeto, relativo, self.armazem.ler(antes))
                r.restaurados.append(relativo)
        r.fora = self._grandes_mudados()
        if not simular and p.depois is not None:
            p.desfeito = not r.conflitos
            self._salvar()
        return r

    def _salvar(self) -> None:
        destino = self.raiz / "pontos" / f"{self.ponto.id}.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(json.dumps(asdict(self.ponto), ensure_ascii=False), encoding="utf-8")
        os.replace(temporario, destino)


def listar_pontos(projeto: Path, raiz_dados: Path) -> list[Ponto]:
    """Do mais novo ao mais antigo. Arquivo ilegível é ignorado."""
    pontos = []
    for arquivo in (pasta_dos_pontos(raiz_dados, projeto) / "pontos").glob("*.json"):
        try:
            pontos.append(Ponto(**json.loads(arquivo.read_text(encoding="utf-8"))))
        except (OSError, ValueError, TypeError):
            continue
    return sorted(pontos, key=lambda p: (p.criado, p.id), reverse=True)


def abrir(projeto: Path, raiz_dados: Path, ponto: Ponto) -> Restauracao:
    r = Restauracao(projeto, raiz_dados, ponto.pedido)
    r.ponto = ponto
    return r

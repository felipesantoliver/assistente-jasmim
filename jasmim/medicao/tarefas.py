"""Carrega as tarefas de referência de `tests/fixtures/grupo_*.py`."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import jasmim

TESTES = Path(jasmim.__file__).resolve().parents[1] / "tests"
OCULTO = "test_aceitacao_oculto.py"


@dataclass(frozen=True)
class Caso:
    """Uma tarefa de referência. `arquivos` é o estado inicial; `ocultos`, a aceitação."""

    id: str
    pedido: str
    arquivos: dict[str, str]
    gabarito: dict[str, str] = field(default_factory=dict)
    ocultos: str = ""
    tipo: str = "codigo"  # ou "pergunta"
    livre: bool = False  # criação: arquivos novos são esperados
    proibido: str = ""  # expressão que não pode sobrar nos .py e .md
    checagem: str = ""  # planilha, documento ou calculadora
    dados: tuple[str, ...] = ()  # nomes que o arquivo gerado precisa conter
    executa: str = ""  # script do gabarito que gera o arquivo binário
    testes_do_modelo: bool = False  # os testes criados pelo modelo precisam passar
    ruff: bool = False

    @property
    def grupo(self) -> str:
        return self.id[0]


def carregar_modulo(caminho: Path) -> ModuleType:
    """Importa um arquivo de `tests/` sem transformar a pasta em pacote."""
    nome = f"jasmim_medicao_{caminho.stem}"
    spec = importlib.util.spec_from_file_location(nome, caminho)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(caminho)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nome] = modulo  # o dataclass consulta o módulo durante a definição
    spec.loader.exec_module(modulo)
    return modulo


def carregar(testes: Path = TESTES) -> dict[str, Caso]:
    casos: dict[str, Caso] = {}
    for arquivo in sorted((testes / "fixtures").glob("grupo_*.py")):
        for ident, bruto in carregar_modulo(arquivo).TAREFAS.items():
            dados = dict(bruto)
            dados["dados"] = tuple(dados.get("dados", ()))
            # pytest.ini fixa a raiz do pytest na pasta da tarefa
            dados["arquivos"] = {"pytest.ini": "[pytest]\n", **dados["arquivos"]}
            casos[ident] = Caso(id=ident, **dados)
    return casos


def gravar(pasta: Path, arquivos: dict[str, str]) -> None:
    for relativo, conteudo in arquivos.items():
        destino = pasta / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8", newline="")

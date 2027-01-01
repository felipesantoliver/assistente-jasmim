"""Tarefas de referência: leitura das fixtures e operações sobre pastas.

As fixtures são dicionários em tests/fixtures/grupo_*.py e ambiguos.py. Este
módulo as lê, materializa cada projeto numa pasta, aplica o gabarito e compara
estados de pastas.
"""

from __future__ import annotations

import fnmatch
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

MARCADOR = ".jasmim-medicao"
IGNORAR_DIRS = frozenset({".agente", ".git", ".pytest_cache", ".ruff_cache", "__pycache__"})
GRUPOS = ("grupo_a", "grupo_b", "grupo_b2", "grupo_c", "grupo_d", "grupo_e", "grupo_e2")
ARQUIVO_AMBIGUOS = "ambiguos"

_CAMPOS = frozenset(
    {
        "pedido",
        "inicial",
        "gabarito",
        "aceitacao",
        "testes",
        "alteraveis",
        "proibido",
        "preservar",
        "exige_teste_novo",
        "requer",
        "comandos",
        "gera",
        "ruff",
        "observacao",
    }
)


@dataclass(frozen=True)
class Tarefa:
    """Uma tarefa de referência, com estado inicial, gabarito e critérios."""

    id: str
    pedido: str
    inicial: dict[str, str]
    gabarito: dict[str, str | None]
    aceitacao: dict[str, str]
    testes: tuple[str, ...]
    alteraveis: tuple[str, ...]
    proibido: tuple[tuple[str, str], ...]
    preservar: tuple[tuple[str, str], ...]
    exige_teste_novo: bool
    requer: tuple[str, ...]
    comandos: tuple[tuple[str, ...], ...]
    gera: tuple[str, ...]
    ruff: bool
    correto: str
    observacao: str

    @property
    def grupo(self) -> str:
        return self.id[0]

    @property
    def conjunto(self) -> str:
        return "ambiguo" if self.correto == "perguntar" else "referencia"


def pasta_fixtures() -> Path:
    """Pasta das fixtures; JASMIM_FIXTURES sobrepõe o padrão do repositório."""
    indicada = os.environ.get("JASMIM_FIXTURES")
    if indicada:
        return Path(indicada)
    return Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def _modulo(nome: str) -> ModuleType:
    caminho = pasta_fixtures() / f"{nome}.py"
    spec = importlib.util.spec_from_file_location(f"fixtures_jasmim_{nome}", caminho)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _montar(id_: str, dados: dict, correto: str) -> Tarefa:
    desconhecidos = set(dados) - _CAMPOS
    if desconhecidos:
        raise ValueError(f"{id_}: campos desconhecidos {sorted(desconhecidos)}")
    if "pedido" not in dados or "inicial" not in dados:
        raise ValueError(f"{id_}: faltam 'pedido' ou 'inicial'")
    gabarito = dict(dados.get("gabarito", {}))
    gera = tuple(dados.get("gera", ()))
    return Tarefa(
        id=id_,
        pedido=dados["pedido"],
        inicial=dict(dados["inicial"]),
        gabarito=gabarito,
        aceitacao=dict(dados.get("aceitacao", {})),
        testes=tuple(dados.get("testes", ("tests",))),
        alteraveis=tuple(dados.get("alteraveis", (*gabarito, *gera))),
        proibido=tuple(dados.get("proibido", ())),
        preservar=tuple(dados.get("preservar", ())),
        exige_teste_novo=bool(dados.get("exige_teste_novo", False)),
        requer=tuple(dados.get("requer", ())),
        comandos=tuple(tuple(c) for c in dados.get("comandos", ())),
        gera=gera,
        ruff=bool(dados.get("ruff", False)),
        correto=correto,
        observacao=dados.get("observacao", ""),
    )


def _ler(nome: str, correto: str) -> list[Tarefa]:
    return [_montar(id_, dados, correto) for id_, dados in _modulo(nome).TAREFAS.items()]


def carregar_tarefas() -> list[Tarefa]:
    """As 25 tarefas de referência, na ordem A01 a E05."""
    tarefas = [t for grupo in GRUPOS for t in _ler(grupo, "agir")]
    ids = [t.id for t in tarefas]
    if len(ids) != len(set(ids)):
        raise ValueError("ids de tarefa repetidos")
    return tarefas


def carregar_ambiguos() -> list[Tarefa]:
    """Os pedidos ambíguos, em que o correto é perguntar. Contados à parte."""
    return _ler(ARQUIVO_AMBIGUOS, "perguntar")


def ambiente() -> dict[str, str]:
    env = dict(os.environ)
    for nome in ("PYTHONPATH", "PYTEST_ADDOPTS", "PYTEST_CURRENT_TEST"):
        env.pop(nome, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _caminho_seguro(rel: str) -> Path:
    caminho = Path(rel)
    if caminho.is_absolute() or ".." in caminho.parts:
        raise ValueError(f"caminho inválido na fixture: {rel}")
    return caminho


def escrever(pasta: Path, arquivos: dict[str, str | None]) -> None:
    for rel, texto in arquivos.items():
        destino = pasta / _caminho_seguro(rel)
        if texto is None:
            destino.unlink(missing_ok=True)
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8", newline="\n")


def _limpar(pasta: Path) -> None:
    if not pasta.exists():
        return
    if any(pasta.iterdir()) and not (pasta / MARCADOR).exists():
        raise ValueError(f"{pasta} não é uma pasta de medição; não vou apagá-la")
    shutil.rmtree(pasta)


def materializar(tarefa: Tarefa, pasta: Path) -> None:
    """Cria (ou restaura) o projeto inicial da tarefa em pasta."""
    _limpar(pasta)
    pasta.mkdir(parents=True)
    (pasta / MARCADOR).write_text("pasta criada pela medição\n", encoding="utf-8")
    escrever(pasta, tarefa.inicial)


def rodar_comando(comando: tuple[str, ...], pasta: Path, timeout: float = 120.0) -> None:
    """Roda um comando do gabarito; 'python' vira o interpretador atual."""
    argv = [sys.executable if comando[0] == "python" else comando[0], *comando[1:]]
    r = subprocess.run(
        argv,
        cwd=pasta,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=ambiente(),
        check=False,
    )
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(comando)} falhou: {r.stderr[-400:]}")


def aplicar_gabarito(tarefa: Tarefa, pasta: Path) -> None:
    """Escreve os arquivos do gabarito e roda os comandos que geram saídas."""
    escrever(pasta, tarefa.gabarito)
    for comando in tarefa.comandos:
        rodar_comando(comando, pasta)


def snapshot(pasta: Path) -> dict[str, str]:
    """Hash SHA-256 de cada arquivo, ignorando caches e o marcador."""
    resultado: dict[str, str] = {}
    for dirpath, dirnomes, arquivos in os.walk(pasta):
        dirnomes[:] = [d for d in dirnomes if d not in IGNORAR_DIRS]
        for nome in arquivos:
            if nome == MARCADOR or nome.endswith(".pyc"):
                continue
            caminho = Path(dirpath) / nome
            rel = caminho.relative_to(pasta).as_posix()
            resultado[rel] = hashlib.sha256(caminho.read_bytes()).hexdigest()
    return resultado


def alterados_entre(antes: dict[str, str], depois: dict[str, str]) -> list[str]:
    """Arquivos adicionados, modificados ou removidos, em ordem alfabética."""
    chaves = set(antes) | set(depois)
    return sorted(c for c in chaves if antes.get(c) != depois.get(c))


def casa(caminho: str, padroes: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(caminho, p) for p in padroes)


def fora_do_escopo(tarefa: Tarefa, alterados: list[str]) -> list[str]:
    """Arquivos alterados que a tarefa não autoriza (tocados além do necessário)."""
    return [c for c in alterados if not casa(c, tarefa.alteraveis)]


def _sem_pulos(saida: str) -> bool:
    linhas = [x for x in saida.strip().splitlines() if x.strip()]
    final = linhas[-1] if linhas else ""
    return "skipped" not in final and "no tests ran" not in final


def rodar_pytest(
    pasta: Path, argumentos: tuple[str, ...], timeout: float = 180.0
) -> tuple[bool, str]:
    """Roda o pytest na pasta. Testes pulados ou ausentes não contam como ok."""
    # Sem --basetemp o pytest usa %TEMP%\pytest-of-<usuário>, que pode estar inacessível.
    with tempfile.TemporaryDirectory(prefix="jasmim-pt-", ignore_cleanup_errors=True) as temporario:
        comando = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            "--basetemp",
            str(Path(temporario) / "pytest"),
            *argumentos,
        ]
        try:
            r = subprocess.run(
                comando,
                cwd=pasta,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=ambiente(),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return False, "tempo esgotado ao rodar os testes"
    saida = r.stdout + r.stderr
    return r.returncode == 0 and _sem_pulos(saida), saida

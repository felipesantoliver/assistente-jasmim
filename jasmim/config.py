"""Configuração: padrao.toml, sobreposto por usuario.toml (na pasta de dados)."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jasmim.dados import Dados, diretorio_dados
from jasmim.execucao.permissoes import NIVEIS

RAIZ_REPO = Path(__file__).resolve().parents[1]
IDIOMAS = ("pt", "en")
BACKENDS = ("vulkan", "cpu")
FORMATOS_ESQUEMA = ("openai", "plano")
SEM_ISOLAMENTO = ("parcial", "recusar")


class ConfigInvalida(ValueError):
    """Valor inválido na configuração; `chave` diz qual."""

    def __init__(self, chave: str, motivo: str) -> None:
        super().__init__(f"{chave}: {motivo}")
        self.chave = chave
        self.motivo = motivo


@dataclass(frozen=True)
class ConfigModelo:
    nome: str
    repo: str
    arquivo: str
    tamanho_bytes: int
    sha256: str


@dataclass(frozen=True)
class ConfigServidor:
    backend: str
    llama_cpp_tag: str
    host: str
    porta: int
    inicio_timeout_s: float
    extras: tuple[str, ...]
    comando: tuple[str, ...]
    sha256_binario: dict[str, str]
    cache_ram_mib: int = 512
    ctx_checkpoints: int = 8

    @property
    def flags(self) -> tuple[str, ...]:
        """Flags fixas do app: limitam a RAM do cache e fecham o CORS. `extras` vem depois."""
        return (
            "--cache-ram", str(self.cache_ram_mib),
            "--ctx-checkpoints", str(self.ctx_checkpoints),
            "--cors-origins", "localhost",
        )  # fmt: skip


@dataclass(frozen=True)
class ConfigCalibracao:
    candidatos: tuple[tuple[int, int], ...]  # (contexto, camadas na GPU)
    tok_s_minimo_aviso: float
    prefixo_chars: int


@dataclass(frozen=True)
class ConfigCliente:
    timeout_s: float
    formato_esquema: str


@dataclass(frozen=True)
class ConfigExecucao:
    nivel: str  # leitura, perguntar, automatico
    tempo_s: float
    memoria_mib: int
    saida_max_chars: int
    sem_isolamento: str  # parcial, recusar
    python: str  # "" = o interpretador do app


@dataclass(frozen=True)
class ConfigTarefa:
    max_chamadas: int = 8
    tempo_s: float = 600.0
    tokens_saida_total: int = 12000
    tokens_acao: int = 512
    tokens_arquivo: int = 2048
    tokens_conversa: int = 1024
    max_tentativas: int = 3  # verificações por abordagem
    max_abordagens: int = 2
    tempo_verificacao_s: float = 120.0  # por comando de ruff, pytest ou fumaça


@dataclass(frozen=True)
class ConfigAmostragem:
    temperatura: float = 0.0
    top_p: float = 0.95
    top_k: int = 40
    presence_penalty: float = 0.0


@dataclass(frozen=True)
class ConfigPerfil:
    nome_assistente: str = "Jasmim"
    nome_usuario: str = ""  # "" = texto padrão do idioma
    nivel_tecnico: str = "intermediario"  # iniciante | intermediario | avancado
    tom: str = "direto"  # direto | equilibrado | didatico


@dataclass(frozen=True)
class Config:
    idioma: str
    modelo: ConfigModelo
    servidor: ConfigServidor
    calibracao: ConfigCalibracao
    cliente: ConfigCliente
    execucao: ConfigExecucao
    dados: Dados
    tarefa: ConfigTarefa = ConfigTarefa()
    amostragem: ConfigAmostragem = ConfigAmostragem()
    perfil: ConfigPerfil = ConfigPerfil()


def _mesclar(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    saida = dict(base)
    for chave, valor in extra.items():
        if isinstance(valor, dict) and isinstance(saida.get(chave), dict):
            saida[chave] = _mesclar(saida[chave], valor)
        else:
            saida[chave] = valor
    return saida


def _ler_toml(caminho: Path) -> dict[str, Any]:
    if not caminho.is_file():
        return {}
    try:
        # utf-8-sig: o PowerShell 5.1 e alguns editores gravam UTF-8 com BOM
        return tomllib.loads(caminho.read_text(encoding="utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as erro:
        raise ConfigInvalida(str(caminho), str(erro)) from erro


def _campo(bruto: dict[str, Any], secao: str, chave: str, tipos: type | tuple[type, ...]) -> Any:
    valor = bruto.get(secao, {}).get(chave)
    aceitos = tipos if isinstance(tipos, tuple) else (tipos,)
    if isinstance(valor, bool) and bool not in aceitos:
        valor = None
    if not isinstance(valor, aceitos):
        nomes = "/".join(t.__name__ for t in aceitos)
        raise ConfigInvalida(f"{secao}.{chave}", f"esperado {nomes}")
    return valor


def _lista_texto(bruto: dict[str, Any], secao: str, chave: str) -> tuple[str, ...]:
    valor = _campo(bruto, secao, chave, list)
    if not all(isinstance(item, str) for item in valor):
        raise ConfigInvalida(f"{secao}.{chave}", "esperada lista de textos")
    return tuple(valor)


def _candidatos(bruto: dict[str, Any]) -> tuple[tuple[int, int], ...]:
    valor = _campo(bruto, "calibracao", "candidatos", list)
    pares: list[tuple[int, int]] = []
    for item in valor:
        ok = isinstance(item, list) and len(item) == 2
        ok = ok and all(isinstance(n, int) and not isinstance(n, bool) for n in item)
        if not ok or item[0] < 1024 or item[1] < 0:
            raise ConfigInvalida("calibracao.candidatos", "use pares [contexto>=1024, camadas>=0]")
        pares.append((item[0], item[1]))
    if not pares:
        raise ConfigInvalida("calibracao.candidatos", "lista vazia")
    return tuple(pares)


def _escolha(valor: str, validos: tuple[str, ...], chave: str) -> str:
    if valor not in validos:
        raise ConfigInvalida(chave, f"use um de {', '.join(validos)}")
    return valor


def _positivo(bruto: dict[str, Any], secao: str, chave: str) -> int:
    valor = _campo(bruto, secao, chave, int)
    if valor <= 0:
        raise ConfigInvalida(f"{secao}.{chave}", "deve ser maior que zero")
    return valor


def _execucao(bruto: dict[str, Any]) -> ConfigExecucao:
    nivel = _campo(bruto, "execucao", "nivel", str)
    sem = _campo(bruto, "execucao", "sem_isolamento", str)
    return ConfigExecucao(
        nivel=_escolha(nivel, NIVEIS, "execucao.nivel"),
        tempo_s=float(_positivo(bruto, "execucao", "tempo_s")),
        memoria_mib=_positivo(bruto, "execucao", "memoria_mib"),
        saida_max_chars=_positivo(bruto, "execucao", "saida_max_chars"),
        sem_isolamento=_escolha(sem, SEM_ISOLAMENTO, "execucao.sem_isolamento"),
        python=_campo(bruto, "execucao", "python", str),
    )


def _numero(bruto: dict[str, Any], secao: str, chave: str, minimo: float, maximo: float) -> float:
    valor = _campo(bruto, secao, chave, (int, float))
    if not minimo <= valor <= maximo:
        raise ConfigInvalida(f"{secao}.{chave}", f"use um valor entre {minimo} e {maximo}")
    return float(valor)


def _tarefa(bruto: dict[str, Any]) -> ConfigTarefa:
    return ConfigTarefa(
        max_chamadas=_positivo(bruto, "tarefa", "max_chamadas"),
        tempo_s=float(_positivo(bruto, "tarefa", "tempo_s")),
        tokens_saida_total=_positivo(bruto, "tarefa", "tokens_saida_total"),
        tokens_acao=_positivo(bruto, "tarefa", "tokens_acao"),
        tokens_arquivo=_positivo(bruto, "tarefa", "tokens_arquivo"),
        tokens_conversa=_positivo(bruto, "tarefa", "tokens_conversa"),
        max_tentativas=_positivo(bruto, "tarefa", "max_tentativas"),
        max_abordagens=_positivo(bruto, "tarefa", "max_abordagens"),
        tempo_verificacao_s=float(_positivo(bruto, "tarefa", "tempo_verificacao_s")),
    )


def _amostragem(bruto: dict[str, Any]) -> ConfigAmostragem:
    return ConfigAmostragem(
        temperatura=_numero(bruto, "amostragem", "temperatura", 0, 2),
        top_p=_numero(bruto, "amostragem", "top_p", 0, 1),
        top_k=int(_numero(bruto, "amostragem", "top_k", 0, 1000)),
        presence_penalty=_numero(bruto, "amostragem", "presence_penalty", -2, 2),
    )


def _perfil(bruto: dict[str, Any]) -> ConfigPerfil:
    def texto(chave: str) -> str:
        return _campo(bruto, "perfil", chave, str).strip()[:60]

    niveis, tons = ("iniciante", "intermediario", "avancado"), ("direto", "equilibrado", "didatico")
    return ConfigPerfil(
        nome_assistente=texto("nome_assistente") or "Jasmim",
        nome_usuario=texto("nome_usuario"),
        nivel_tecnico=_escolha(texto("nivel_tecnico"), niveis, "perfil.nivel_tecnico"),
        tom=_escolha(texto("tom"), tons, "perfil.tom"),
    )


def _montar(bruto: dict[str, Any], dados: Dados) -> Config:
    sha_bin = bruto.get("servidor", {}).get("sha256_binario", {})
    if not isinstance(sha_bin, dict):
        raise ConfigInvalida("servidor.sha256_binario", "esperada tabela")
    modelo = ConfigModelo(
        nome=_campo(bruto, "modelo", "nome", str),
        repo=_campo(bruto, "modelo", "repo", str),
        arquivo=_campo(bruto, "modelo", "arquivo", str),
        tamanho_bytes=_campo(bruto, "modelo", "tamanho_bytes", int),
        sha256=_campo(bruto, "modelo", "sha256", str).lower(),
    )
    servidor = ConfigServidor(
        backend=_escolha(_campo(bruto, "servidor", "backend", str), BACKENDS, "servidor.backend"),
        llama_cpp_tag=_campo(bruto, "servidor", "llama_cpp_tag", str),
        host=_campo(bruto, "servidor", "host", str),
        porta=_campo(bruto, "servidor", "porta", int),
        inicio_timeout_s=float(_campo(bruto, "servidor", "inicio_timeout_s", (int, float))),
        extras=_lista_texto(bruto, "servidor", "extras"),
        comando=_lista_texto(bruto, "servidor", "comando"),
        sha256_binario={str(k): str(v).lower() for k, v in sha_bin.items()},
        cache_ram_mib=_positivo(bruto, "servidor", "cache_ram_mib"),
        ctx_checkpoints=_positivo(bruto, "servidor", "ctx_checkpoints"),
    )
    calibracao = ConfigCalibracao(
        candidatos=_candidatos(bruto),
        tok_s_minimo_aviso=float(_campo(bruto, "calibracao", "tok_s_minimo_aviso", (int, float))),
        prefixo_chars=_campo(bruto, "calibracao", "prefixo_chars", int),
    )
    cliente = ConfigCliente(
        timeout_s=float(_campo(bruto, "cliente", "timeout_s", (int, float))),
        formato_esquema=_escolha(
            _campo(bruto, "cliente", "formato_esquema", str), FORMATOS_ESQUEMA, "cliente.formato"
        ),
    )
    idioma = _escolha(_campo(bruto, "geral", "idioma", str), IDIOMAS, "geral.idioma")
    return Config(
        idioma,
        modelo,
        servidor,
        calibracao,
        cliente,
        _execucao(bruto),
        dados,
        _tarefa(bruto),
        _amostragem(bruto),
        _perfil(bruto),
    )


def carregar_config(*, dados: Path | None = None, padrao: Path | None = None) -> Config:
    """Lê padrao.toml e aplica por cima o usuario.toml da pasta de dados."""
    pasta_padrao = Path(os.environ.get("JASMIM_CONFIG_DIR", RAIZ_REPO / "config"))
    arquivo_padrao = padrao or pasta_padrao / "padrao.toml"
    if not arquivo_padrao.is_file():
        raise ConfigInvalida(str(arquivo_padrao), "arquivo não encontrado")
    pasta_dados = Dados(dados or diretorio_dados())
    bruto = _mesclar(_ler_toml(arquivo_padrao), _ler_toml(pasta_dados.usuario_toml))
    return _montar(bruto, pasta_dados)

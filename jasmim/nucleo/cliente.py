"""Cliente HTTP do llama-server (API compatível com OpenAI), só com a biblioteca padrão."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

import jsonschema


class ErroCliente(RuntimeError):
    """Falha ao falar com o servidor. `codigo`: conexao, http_<n>, resposta_invalida."""

    def __init__(self, codigo: str, detalhes: str = "") -> None:
        super().__init__(f"{codigo}: {detalhes[:300]}")
        self.codigo = codigo
        self.detalhes = detalhes


class RespostaInvalida(ErroCliente):
    """O modelo respondeu, mas não no formato pedido. `codigo`: conteudo_vazio,
    truncado, json_invalido, esquema_invalido, formato."""

    uso_prompt = 0
    uso_saida = 0


# A b13563 devolve HTTP 500 quando a saída não fecha o formato pedido (ex.: corte por tokens).
_ERRO_DE_FORMATO = "does not match the expected"


@dataclass(frozen=True)
class Amostragem:
    temperatura: float = 0.0
    top_p: float | None = None
    top_k: int | None = None
    presence_penalty: float | None = None
    semente: int | None = None

    def campos(self) -> dict[str, Any]:
        """Só o que foi definido; o resto fica no padrão do servidor."""
        valores = {
            "temperature": self.temperatura,
            "top_p": self.top_p,
            "top_k": self.top_k,
            "presence_penalty": self.presence_penalty,
            "seed": self.semente,
        }
        return {chave: valor for chave, valor in valores.items() if valor is not None}


@dataclass(frozen=True)
class Timings:
    prompt_n: int = 0
    prompt_ms: float = 0.0
    prompt_per_second: float = 0.0
    predicted_n: int = 0
    predicted_ms: float = 0.0
    predicted_per_second: float = 0.0
    cache_n: int | None = None


@dataclass(frozen=True)
class Resposta:
    texto: str
    dados: Any  # JSON já validado, quando houve esquema
    raciocinio: str
    timings: Timings
    uso_prompt: int
    uso_saida: int
    bruto: dict[str, Any] = field(repr=False, default_factory=dict)


def _timings(bruto: dict[str, Any]) -> Timings:
    t = bruto.get("timings") or {}
    cache = t.get("cache_n")
    return Timings(
        prompt_n=int(t.get("prompt_n") or 0),
        prompt_ms=float(t.get("prompt_ms") or 0.0),
        prompt_per_second=float(t.get("prompt_per_second") or 0.0),
        predicted_n=int(t.get("predicted_n") or 0),
        predicted_ms=float(t.get("predicted_ms") or 0.0),
        predicted_per_second=float(t.get("predicted_per_second") or 0.0),
        cache_n=int(cache) if cache is not None else None,
    )


class ClienteLlama:
    def __init__(
        self,
        base_url: str,
        *,
        timeout_s: float = 600.0,
        formato_esquema: str = "openai",
        chave: str = "",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.formato_esquema = formato_esquema
        self._chave = chave  # chave de sessão do llama-server local; só em memória

    def saude(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/health", timeout=3) as resposta:
                return resposta.status == 200
        except (urllib.error.URLError, http.client.HTTPException, OSError):
            return False

    def _formato(self, esquema: dict[str, Any], nome: str) -> dict[str, Any]:
        if self.formato_esquema == "plano":
            return {"type": "json_schema", "schema": esquema}
        return {
            "type": "json_schema",
            "json_schema": {"name": nome, "strict": True, "schema": esquema},
        }

    def _enviar(self, carga: dict[str, Any], timeout_s: float) -> dict[str, Any]:
        cabecalhos = {"Content-Type": "application/json"}
        if self._chave:
            cabecalhos["Authorization"] = f"Bearer {self._chave}"
        pedido = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(carga).encode("utf-8"),
            headers=cabecalhos,
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido, timeout=timeout_s) as resposta:
                return json.load(resposta)
        except urllib.error.HTTPError as erro:
            corpo = erro.read().decode("utf-8", "replace")
            if erro.code == 500 and _ERRO_DE_FORMATO in corpo:
                raise RespostaInvalida("formato", corpo) from erro
            raise ErroCliente(f"http_{erro.code}", corpo) from erro
        except ValueError as erro:
            raise ErroCliente("resposta_invalida", str(erro)) from erro
        except (urllib.error.URLError, http.client.HTTPException, OSError) as erro:
            raise ErroCliente("conexao", str(erro)) from erro

    def completar(
        self,
        mensagens: list[dict[str, str]],
        *,
        esquema: dict[str, Any] | None = None,
        nome_esquema: str = "resposta",
        max_tokens: int = 512,
        temperatura: float = 0.0,
        pensar: bool = False,
        amostragem: Amostragem | None = None,
        timeout_s: float | None = None,
    ) -> Resposta:
        """Uma chamada ao modelo. Com `esquema`, exige JSON válido (duas camadas de checagem)."""
        carga: dict[str, Any] = {
            "messages": mensagens,
            "max_tokens": max_tokens,
            **(amostragem or Amostragem(temperatura)).campos(),
            "stream": False,
            "cache_prompt": True,
            "chat_template_kwargs": {"enable_thinking": pensar},
        }
        if esquema is not None:
            carga["response_format"] = self._formato(esquema, nome_esquema)
        bruto = self._enviar(carga, timeout_s or self.timeout_s)
        try:
            escolha = bruto["choices"][0]
            mensagem = escolha["message"]
        except (KeyError, IndexError, TypeError) as erro:
            raise ErroCliente("resposta_invalida", json.dumps(bruto)[:300]) from erro
        texto = mensagem.get("content") or ""
        raciocinio = mensagem.get("reasoning_content") or ""
        uso = bruto.get("usage") or {}
        dados = None
        if esquema is not None:
            try:
                dados = self._validar(texto, escolha.get("finish_reason"), esquema)
            except RespostaInvalida as erro:
                erro.uso_prompt = int(uso.get("prompt_tokens") or 0)
                erro.uso_saida = int(uso.get("completion_tokens") or 0)
                raise
        return Resposta(
            texto=texto,
            dados=dados,
            raciocinio=raciocinio,
            timings=_timings(bruto),
            uso_prompt=int(uso.get("prompt_tokens") or 0),
            uso_saida=int(uso.get("completion_tokens") or 0),
            bruto=bruto,
        )

    @staticmethod
    def _validar(texto: str, motivo_fim: str | None, esquema: dict[str, Any]) -> Any:
        if not texto.strip():
            raise RespostaInvalida("conteudo_vazio", "o modelo não devolveu conteúdo")
        try:
            dados = json.loads(texto)
        except ValueError as erro:
            codigo = "truncado" if motivo_fim == "length" else "json_invalido"
            raise RespostaInvalida(codigo, texto) from erro
        try:
            jsonschema.validate(dados, esquema)
        except jsonschema.ValidationError as erro:
            raise RespostaInvalida("esquema_invalido", erro.message) from erro
        return dados

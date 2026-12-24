"""llama-server simulado para os testes. Não é coletado pelo pytest (nome sem 'test_')."""

import argparse
import contextlib
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ESTADO = {"pronto": False, "ultimo_prompt": "", "chamadas": 0}
TOK_S = float(os.environ.get("FALSO_TOK_S", "12.5"))
CACHE = os.environ.get("FALSO_CACHE", "1") == "1"
# respostas em sequência para os pedidos com esquema (testes de ponta a ponta)
ROTEIRO: list = []
if os.environ.get("FALSO_ROTEIRO"):
    with open(os.environ["FALSO_ROTEIRO"], encoding="utf-8") as arquivo:
        ROTEIRO = json.load(arquivo)


def tokens(texto: str) -> int:
    return max(1, len(texto) // 4)


def comum(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, codigo, objeto):
        corpo = json.dumps(objeto).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path != "/health":
            self._json(404, {"error": "nao encontrado"})
        elif ESTADO["pronto"]:
            self._json(200, {"status": "ok"})
        else:
            self._json(503, {"error": {"message": "Loading model", "code": 503}})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._json(404, {"error": "nao encontrado"})
            return
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        chave = os.environ.get("LLAMA_API_KEY")
        if chave and self.headers.get("Authorization") != f"Bearer {chave}":
            self._json(401, {"error": {"message": "Invalid API Key"}})
            return
        mensagens = corpo["messages"]
        ultimo = mensagens[-1]["content"]
        ESTADO["chamadas"] += 1
        if ultimo.startswith("@@http500"):
            self._json(500, {"error": {"message": "falha simulada"}})
            return
        if ultimo.startswith("@@morrer"):
            print(
                "ggml_vulkan: Device memory allocation failed (ErrorOutOfDeviceMemory)",
                file=sys.stderr,
                flush=True,
            )
            os._exit(1)
        conteudo = "1, 2, 3"
        if "response_format" in corpo and ROTEIRO:
            conteudo = json.dumps(ROTEIRO.pop(0), ensure_ascii=False)
        elif ultimo.startswith("@@resposta:"):
            conteudo = ultimo[len("@@resposta:") :]
        elif "response_format" in corpo:
            formato = corpo["response_format"]
            esquema = formato.get("schema") or formato.get("json_schema", {}).get("schema", {})
            if "oneOf" in esquema:  # esquema de ações do orquestrador (teste com modelo real)
                conteudo = '{"acao": "concluir", "resumo": "ok"}'
            else:
                conteudo = '{"ok": true}'
        raciocinio = ""
        if ultimo.startswith("@@vazio"):
            conteudo, raciocinio = "", "pensando..."
        if os.environ.get("FALSO_RACIOCINIO_TEIMOSO") == "1":
            raciocinio = "pensando mesmo desligado"
        prompt = "\n".join(m["content"] for m in mensagens)
        total = tokens(prompt)
        em_cache = min(comum(prompt, ESTADO["ultimo_prompt"]) // 4, total - 1) if CACHE else 0
        processar = total - em_cache
        ESTADO["ultimo_prompt"] = prompt
        mensagem = {"role": "assistant", "content": conteudo}
        if raciocinio:
            mensagem["reasoning_content"] = raciocinio
        self._json(
            200,
            {
                "choices": [{"index": 0, "message": mensagem, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": total, "completion_tokens": 16},
                "timings": {
                    "cache_n": em_cache,
                    "prompt_n": processar,
                    "prompt_ms": processar * 2.0,
                    "prompt_per_second": 500.0,
                    "predicted_n": 16,
                    "predicted_ms": 16 / TOK_S * 1000,
                    "predicted_per_second": TOK_S,
                },
                "eco": {
                    "chat_template_kwargs": corpo.get("chat_template_kwargs"),
                    "response_format": corpo.get("response_format"),
                },
            },
        )


def ler_args(argv: list[str]) -> argparse.Namespace:
    """Lê só as flags que o simulado usa. (argparse confundiria '-cms' com '-c ms'.)"""
    valores = {"-m": None, "-c": "4096", "-ngl": "0", "--host": "127.0.0.1", "--port": "8080"}
    for i, item in enumerate(argv[:-1]):
        if item in valores:
            valores[item] = argv[i + 1]
    return argparse.Namespace(
        m=valores["-m"],
        c=int(valores["-c"]),
        ngl=int(valores["-ngl"]),
        host=valores["--host"],
        port=int(valores["--port"]),
    )


def main() -> int:
    args = ler_args(sys.argv[1:])
    if not args.m or not os.path.exists(args.m):
        print("llama_model_load: failed to load model", file=sys.stderr, flush=True)
        return 1
    if args.c > int(os.environ.get("FALSO_MAX_CTX", "10000000")) or args.ngl > int(
        os.environ.get("FALSO_MAX_NGL", "1000")
    ):
        print(
            "ggml_vulkan: Device memory allocation of size 123 failed", file=sys.stderr, flush=True
        )
        print("vk::Device::allocateMemory: ErrorOutOfDeviceMemory", file=sys.stderr, flush=True)
        return 1
    for linha in (
        "load_tensors:      Vulkan0 model buffer size =  5433.57 MiB",
        "load_tensors:  Vulkan_Host model buffer size =   300.00 MiB",
        "llama_kv_cache:    Vulkan0 KV buffer size =   256.00 MiB",
        "llama_context:    Vulkan0 compute buffer size =   400.25 MiB",
    ):
        print(linha, file=sys.stderr, flush=True)
    servidor = ThreadingHTTPServer((args.host, args.port), Handler)
    carga = float(os.environ.get("FALSO_CARGA_S", "0.3"))
    threading.Timer(carga, lambda: ESTADO.update(pronto=True)).start()
    with contextlib.suppress(KeyboardInterrupt):
        servidor.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

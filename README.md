# Assistente Jasmim

Assistente de IA **local, offline por padrão**, no estilo do Claude Code: conversa, escreve e executa código, edita projetos e gera arquivos no seu computador, com o modelo **Qwen3.5-9B** rodando no **llama-server** (llama.cpp). Os dados ficam na sua máquina; a internet só entra quando você permite. Gratuito, sem conta, sem telemetria. Licença MIT.

*English: a local, offline-by-default AI assistant (Qwen3.5-9B on llama-server). Free, no account, no telemetry, MIT. Phase 1 (core, command line) is in progress; the UI comes in phase 2.*

## Estado

Fase 1 (Núcleo, por linha de comando), lotes 1 e 2: configuração, download com SHA-256, instalação do llama-server, gerenciador, calibração e cliente do modelo. O orquestrador, as ferramentas e a medição das 25 tarefas vêm nos lotes 3 e 4. Detalhes em `docs/ESTADO.md`.

Alvo: Ryzen 5 5500, 16 GB de RAM, RX 580 8 GB (Vulkan). Windows 10/11 ou Linux x86-64.

## Instalar (desenvolvimento)

Precisa de Python 3.11 ou mais novo e de um driver de GPU com Vulkan (para o backend `vulkan`).

```
git clone https://github.com/felipesantoliver/assistente-jasmim
cd assistente-jasmim
python -m venv .venv
.venv\Scripts\activate          # Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

A instalação precisa ser editável (`-e`): a configuração (`config/`) e os prompts (`prompts/`) são lidos da pasta do repositório.

## Primeiros passos

```
jasmim sobre                    # versão, pastas e o que está instalado
jasmim servidor instalar        # baixa o llama-server da versão fixada (SHA-256 verificado)
jasmim modelo baixar            # ~5,7 GB, com retomada e SHA-256
jasmim modelo usar ARQUIVO.gguf # alternativa: usa um arquivo local, sem internet
jasmim calibrar                 # mede tokens/s e memória e escolhe contexto e camadas na GPU
```

Use `--idioma en` para a saída em inglês. Os arquivos baixados ficam na pasta de dados (`%LOCALAPPDATA%\Jasmim` no Windows, `~/.local/share/jasmim` no Linux; mude com `JASMIM_DADOS`). Seus ajustes ficam em `usuario.toml` nessa pasta e sobrescrevem `config/padrao.toml`.

## Desenvolvimento

```
pytest -q
ruff check .
ruff format --check .
```

A CI roda o mesmo em Linux e Windows. Os testes usam um llama-server simulado (`tests/falso_llama_server.py`); `tests/test_llama_server_real.py` confere as flags no binário oficial e só roda com `JASMIM_TESTE_REAL=1`.

## Licenças

Código sob licença MIT (arquivo `LICENSE`). Dependências, o llama.cpp e o modelo estão listados em `NOTICE.md`.

# Contrato núcleo ↔ interface (versão 0.1)

Este documento vale mais que os `PLANO-*.md`. Versão 0.1 (lote 2 da fase 1): define os **eventos**, os **arquivos de dados** e o **uso do llama-server**. Os esquemas das ações do modelo, as ferramentas e os endpoints locais para a interface entram nos lotes 3 e 4 e serão acrescentados aqui antes da fase 2. O que o código implementa está em `jasmim/eventos.py` (esquemas em `ESQUEMAS_DADOS`).

## 1. Eventos

Cada evento é um objeto JSON:

| Campo | Tipo | Observação |
|---|---|---|
| `tipo` | texto | um dos tipos abaixo |
| `ts` | texto | ISO 8601 em UTC, com milissegundos |
| `tarefa_id` | texto ou nulo | tarefa à qual o evento pertence |
| `etapa_id` | texto ou nulo | etapa (cartão recolhível) à qual pertence |
| `dados` | objeto | depende do tipo; campos extras são recusados |

Textos para o usuário nunca vão prontos: `titulo` e `mensagem` são **chaves i18n** (catálogos `jasmim/i18n`), e `params` traz os valores. A interface traduz.

| Tipo | Campos de `dados` (obrigatórios em negrito) |
|---|---|
| `etapa_iniciada` | **titulo**, params, ferramenta (texto ou nulo), comando (texto ou nulo) |
| `saida` | **texto**, **fluxo** (`stdout`, `stderr` ou `info`) |
| `etapa_concluida` | **estado** (`ok` ou `erro`), **duracao_s** (≥ 0), diff (texto ou nulo) |
| `entrega` | **arquivos** (lista de `{caminho, tamanho}`), **resumo** |
| `erro` | **codigo**, **mensagem** (chave), params, detalhes (texto ou nulo), acoes (lista de textos) |
| `pedido_confirmacao` | **id**, **acao**, **descricao**, **opcoes** (≥ 1) |
| `progresso` | **fase**, **mensagem** (chave), params, fracao (0 a 1 ou nulo) |

`progresso` é uma extensão em relação ao `PLANO-nucleo.md` (seção 15): serve à splash screen ("Carregando modelo", "Calibrando") e aos downloads.

## 2. Arquivos de dados

Ficam na pasta de dados: `JASMIM_DADOS`, senão `%LOCALAPPDATA%\Jasmim` (Windows) ou `~/.local/share/jasmim` (Linux). Subpastas: `bin/`, `modelos/`, `cache/`, `logs/`. Gravações são atômicas (arquivo temporário e troca).

**`estado.json`**: `modelo_arquivo` (caminho absoluto do modelo registrado).

**`usuario.toml`**: mesmas tabelas e chaves de `config/padrao.toml`; só o que for escrito aqui sobrescreve o padrão.

**`calibracao.json`** (`versao_esquema` 1):

| Campo | Conteúdo |
|---|---|
| `data`, `backend`, `llama_cpp_tag`, `modelo` | quando e com o quê foi medido |
| `ctx`, `ngl` | combinação escolhida (contexto, camadas na GPU) |
| `extras` | flags extras do llama-server usadas |
| `tok_s_geracao`, `tok_s_prompt` | velocidade medida |
| `raciocinio_desligavel` | `false` se o modelo devolveu raciocínio com `enable_thinking=false` |
| `prefixo` | `reaproveitado`, `prompt_tokens`, `cache_n`, `primeira_ms`, `segunda_ms` |
| `memoria` | `ram_total_mib`, `ram_livre_mib`, `rss_servidor_mib`, `vram_estimada_mib`, `ram_buffers_mib`, `buffers` |
| `tentativas` | lista de `{ctx, ngl, resultado, detalhe}`; resultado: `ok`, `oom`, `saiu`, `timeout`, `nao_iniciou`, `erro_cliente` |
| `avisos` | lista de `{chave, params}` |

`vram_estimada_mib` soma as linhas `... buffer size = N MiB` do log do llama-server. É uma estimativa e o formato do log precisa ser confirmado no binário real.

## 3. Uso do llama-server

Linha de comando: `-m`, `-c`, `-ngl`, `--host`, `--port`, `-np 1`, `--no-webui`, mais `servidor.extras`. Todas conferidas na ajuda do binário oficial da tag fixada (`tests/test_llama_server_real.py`).

Endpoints: `GET /health` (200 quando o modelo carregou; 503 enquanto carrega) e `POST /v1/chat/completions`, sempre sem streaming nesta versão.

Campos enviados: `messages`, `max_tokens`, `temperature`, `stream=false`, `cache_prompt=true`, `chat_template_kwargs.enable_thinking` e, quando há esquema, `response_format`. Formato `openai`: `{"type":"json_schema","json_schema":{"name","strict":true,"schema"}}`; formato `plano`: `{"type":"json_schema","schema"}` (escolha em `cliente.formato_esquema`). **Ainda não conferidos contra um servidor real** com o modelo.

Campos lidos: `choices[0].message.content`, `reasoning_content`, `finish_reason`, `usage` e `timings` (`prompt_n`, `prompt_ms`, `prompt_per_second`, `predicted_n`, `predicted_ms`, `predicted_per_second`, `cache_n`).

## 4. Códigos de erro

- **Download** (`ErroDownload.codigo`, texto em `erro.<codigo>`): `hash_invalido`, `tamanho_invalido`, `espaco_insuficiente`, `rede`, `plataforma`, `sha_binario_ausente`, `zip_inseguro`, `binario_ausente`.
- **Servidor** (`ServidorFalhou.causa`): `oom`, `saiu`, `timeout`, `nao_iniciou`.
- **Cliente** (`ErroCliente.codigo`): `conexao`, `http_<n>`, `resposta_invalida`. Subtipo `RespostaInvalida`: `conteudo_vazio`, `truncado`, `json_invalido`, `esquema_invalido`.
- **CLI**: 0 sucesso, 1 falha, 2 configuração inválida.

## 5. A definir (lotes 3 e 4)

Esquemas JSON das ações do modelo (`usar_ferramentas`, `precisa`, `concluir`, `perguntar`), argumentos das 7 ferramentas, endpoints locais da interface, formato do caderno da tarefa e do relatório de medição.

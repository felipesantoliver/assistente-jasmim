# Contrato núcleo ↔ interface (versão 0.2)

Este documento vale mais que os `PLANO-*.md`. Versão 0.2 (lote 3A da fase 1): define os **eventos**, os **arquivos de dados**, o **uso do llama-server**, as **ferramentas**, as **permissões** e o **executor**. Os esquemas das ações do modelo e os endpoints locais para a interface entram nos lotes 3B e 4. O que o código implementa está em `jasmim/eventos.py` (esquemas em `ESQUEMAS_DADOS`).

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
| `pergunta` | **id**, **pergunta**, **opcoes** (2 a 4), **texto_livre** |
| `progresso` | **fase**, **mensagem** (chave), params, fracao (0 a 1 ou nulo) |

`pergunta` e `progresso` são extensões em relação ao `PLANO-nucleo.md` (seção 15). `progresso`: serve à splash screen ("Carregando modelo", "Calibrando") e aos downloads.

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

`vram_estimada_mib` soma as linhas `... buffer size = N MiB` do log do llama-server. É uma estimativa. Na b13563 essas linhas só saem com `-lv 4`, que a calibração passa (sem isso o valor dá 0).

## 3. Uso do llama-server

Linha de comando: `-m`, `-c`, `-ngl`, `--host`, `--port`, `-np 1`, `--no-webui`, mais `servidor.extras` (e `-lv 4` só na calibração). Todas conferidas na ajuda do binário oficial da tag fixada (`tests/test_llama_server_real.py`).

Endpoints: `GET /health` (200 quando o modelo carregou; 503 enquanto carrega) e `POST /v1/chat/completions`, sempre sem streaming nesta versão.

Campos enviados: `messages`, `max_tokens`, `temperature`, `stream=false`, `cache_prompt=true`, `chat_template_kwargs.enable_thinking` e, quando há esquema, `response_format`. Formato `openai`: `{"type":"json_schema","json_schema":{"name","strict":true,"schema"}}`; formato `plano`: `{"type":"json_schema","schema"}` (escolha em `cliente.formato_esquema`). **Ainda não conferidos contra um servidor real** com o modelo.

Campos lidos: `choices[0].message.content`, `reasoning_content`, `finish_reason`, `usage` e `timings` (`prompt_n`, `prompt_ms`, `prompt_per_second`, `predicted_n`, `predicted_ms`, `predicted_per_second`, `cache_n`).

## 4. Códigos de erro

- **Download** (`ErroDownload.codigo`, texto em `erro.<codigo>`): `hash_invalido`, `tamanho_invalido`, `espaco_insuficiente`, `rede`, `plataforma`, `sha_binario_ausente`, `zip_inseguro`, `binario_ausente`.
- **Servidor** (`ServidorFalhou.causa`): `oom`, `saiu`, `timeout`, `nao_iniciou`.
- **Cliente** (`ErroCliente.codigo`): `conexao`, `http_<n>`, `resposta_invalida`. Subtipo `RespostaInvalida`: `conteudo_vazio`, `truncado`, `json_invalido`, `esquema_invalido`.
- **CLI**: 0 sucesso, 1 falha, 2 configuração inválida.

## 5. Ferramentas

Ponto de entrada: `jasmim.ferramentas.usar(ctx, nome, args) -> Resultado(ok, texto, diff, codigo_erro)`. `texto` é o que volta para o modelo. Os esquemas JSON completos estão em `ferramentas.ESQUEMAS`; campos extras são recusados. `criar_contexto(cfg, projeto, ...)` monta o contexto a partir da configuração.

| Ferramenta | Argumentos (obrigatórios em negrito) | Comportamento |
|---|---|---|
| `ver` | caminho, modo (`auto`, `outline`, `funcao`, `trecho`, `pasta`), simbolo, linha_inicial, linha_final | máximo 80 linhas, no formato `12| texto` (o prefixo não é do arquivo) |
| `buscar` | **consulta**, modo (`texto`, `simbolo`, `referencias`, `testes`), limite (1 a 80, padrão 40) | pelo índice; texto é trecho literal, sem diferenciar maiúsculas |
| `criar_arquivo` | **caminho**, **conteudo** | recusa se existir; grava UTF-8 com LF |
| `substituir_trecho` | **caminho**, **antigo**, **novo** | `antigo` único e exato; mantém CRLF e BOM; devolve o diff |
| `executar` | **comando** (lista, sem shell), tempo_s (só reduz o limite) | `python` vira o interpretador configurado |
| `perguntar_usuario` | **pergunta**, **opcoes** (2 a 4), texto_livre (padrão sim) | resposta por `ctx.responder`; no terminal, `ferramentas.terminal` |
| `entregar_arquivos` | **arquivos** (1 a 20), **resumo** | copia para `saidas/` sem sobrescrever; acrescenta em `saidas/ENTREGA.md` |

**Confinamento:** só dentro do projeto (links simbólicos resolvidos). Segredos (`.env*` menos os de exemplo, chaves SSH, `*.pem`, `*.key`, `.git/config` e semelhantes) não são lidos nem escritos; `.git/` e `.agente/` não são escritos. Padrões conhecidos de chave viram `[segredo removido]` nas saídas.

**Índice:** `.agente/indice.db` (SQLite, FTS5 trigram), incremental por data e tamanho. Ignora `.git`, `.agente`, `node_modules`, ambientes virtuais, binários, arquivos acima de 1 MiB, segredos e o que o `.gitignore` excluir. Símbolos e referências só de Python (`ast`).

**Eventos:** `etapa_iniciada` (titulo `ferramenta.<nome>`) → `pedido_confirmacao`, `saida`, `pergunta`, `entrega` ou `erro` → `etapa_concluida`. Falha na validação gera só `erro`, com mensagem `erro.fer_<codigo>`.

## 6. Permissões

`execucao.nivel`: `leitura` (recusa o que escreve ou executa), `perguntar` (padrão) e `automatico`. O índice em `.agente/` é atualizado em qualquer nível. O `pedido_confirmacao` tem `opcoes` `["sim","nao"]` e só `sim` autoriza; sem quem responda, recusa. `acao`: `criar_arquivo`, `substituir_trecho`, `entregar_arquivos`, `executar`, `executar_sem_isolamento`. Na edição, `descricao` é o diff, antes de gravar.

Sem isolamento total, `executar` **pede confirmação mesmo no automático**. Com `execucao.sem_isolamento = "recusar"`, não executa.

## 7. Executor

Interface `Isolador`. A escolha vem de um auto-teste, não da presença do programa.

| Isolador | Rede | Escrita fora do projeto | Leitura fora do projeto | Modo |
|---|---|---|---|---|
| `bwrap` (Linux) | bloqueada | bloqueada | bloqueada (só sistema, Python e projeto) | total |
| `unshare` (Linux) | bloqueada | **livre** | **livre** | parcial |
| `appcontainer` (Windows) | bloqueada se o auto-teste passar | idem | idem | total se passar |
| `parcial` | só o Python comum é bloqueado | **livre** | **livre** | parcial |

Limites: tempo, memória (Linux: `prlimit` e vigia da árvore; Windows: Job Object), saída (início e fim; acima de 5 MiB em disco o processo é encerrado). O ambiente é mínimo: variáveis do usuário não são repassadas. Instalar pacotes é recusado.

**Limitações conhecidas**
- No Windows e no modo parcial, um comando confirmado consegue ler o `.env` do projeto e escrever em `.git/`; a máscara só pega padrões conhecidos de chave. No `bwrap` os segredos ficam escondidos.
- No AppContainer, o `icacls` dá leitura permanente às pastas do Python e escrita ao projeto só durante a execução. Se o app for morto no meio, a permissão do projeto fica até a próxima execução.
- O auto-teste tenta conectar em `192.0.2.1` (endereço de documentação); só sai um pacote da máquina se o isolamento falhar.
- Projeto na raiz do disco ou na pasta do usuário: `executar` recusa.

**Diagnóstico:** `jasmim diagnostico-isolamento` (0 se o executor roda, mesmo parcial) e `jasmim diagnostico` (sistema, calibração, isolamento e início do log, com a pasta do usuário trocada por `~`).

## 8. A definir (lotes 3B e 4)

Esquemas das ações do modelo (`usar_ferramentas`, `precisa`, `concluir`, `perguntar`), endpoints locais da interface, formato do caderno da tarefa e do relatório de medição.

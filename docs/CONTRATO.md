# Contrato núcleo ↔ interface (versão 0.5)

Este documento vale mais que os `PLANO-*.md`. Versão 0.5 (lote 4, parte 3: pontos de restauração e Desfazer): eventos, arquivos de dados, uso do llama-server, ferramentas, permissões, executor, **modos de uso**, **ações do modelo**, **pacote de contexto**, **caderno** e **orçamentos**, **verificação** e **restauração**. Endpoints locais para a interface e relatório de medição ainda faltam. Eventos: `jasmim/eventos.py`; ações: `jasmim/nucleo/esquemas.py`.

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
| `tarefa_concluida` | **estado**, **texto**, **modo** (`conversa` ou `oficina`), **chamadas**, **tokens_entrada**, **tokens_saida**, **duracao_s**, arquivos, ponto |

`tarefa_concluida` leva a resposta final; é o último evento de cada pedido. Seu `texto` é pronto (do modelo, ou já traduzido pelo código quando a tarefa para). No modo Conversa, `estado=precisa_oficina` pede à interface o botão de troca de modo, e `texto` diz o que precisa ser feito.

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

Linha de comando: `-m`, `-c`, `-ngl`, `--host`, `--port`, `-np 1`, `--no-webui`, mais as flags fixas `--cache-ram` (`servidor.cache_ram_mib`, 512), `--ctx-checkpoints` (`servidor.ctx_checkpoints`, 8) e `--cors-origins localhost`, depois `servidor.extras` (e `-lv 4` só na calibração). Todas conferidas na ajuda do binário oficial da tag fixada (`tests/test_llama_server_real.py`).

Endpoints: `GET /health` (200 quando o modelo carregou; 503 enquanto carrega) e `POST /v1/chat/completions`, sempre sem streaming nesta versão.

**Chave de sessão:** `jasmim tarefa` e `jasmim conversa` sobem o próprio servidor, numa porta livre, com uma chave aleatória em `LLAMA_API_KEY` (variável de ambiente só do processo do servidor; fica em memória) e a mandam em `Authorization: Bearer`. `jasmim servidor iniciar` continua sem chave.

Campos enviados: `messages`, `max_tokens`, `temperature`, `top_p`, `top_k`, `presence_penalty`, `seed` (os quatro últimos só quando definidos), `stream=false`, `cache_prompt=true`, `chat_template_kwargs.enable_thinking` e, quando há esquema, `response_format`. Formato `openai`: `{"type":"json_schema","json_schema":{"name","strict":true,"schema"}}`; formato `plano`: `{"type":"json_schema","schema"}` (escolha em `cliente.formato_esquema`). No PC de teste, os dois formatos deram JSON válido em 10 de 10 (b13563).

Na b13563, a saída que não fecha o formato pedido (cortada por tokens, por exemplo) pode vir como **HTTP 500** `does not match the expected ... format`; o cliente trata como `RespostaInvalida("formato")`. Na gramática, `maxLength` acima de 2000 vira "sem limite"; o limite real é cobrado pelo `jsonschema`.

Campos lidos: `choices[0].message.content`, `reasoning_content`, `finish_reason`, `usage` e `timings` (`prompt_n`, `prompt_ms`, `prompt_per_second`, `predicted_n`, `predicted_ms`, `predicted_per_second`, `cache_n`).

## 4. Códigos de erro

- **Download** (`ErroDownload.codigo`, texto em `erro.<codigo>`): `hash_invalido`, `tamanho_invalido`, `espaco_insuficiente`, `rede`, `plataforma`, `sha_binario_ausente`, `zip_inseguro`, `binario_ausente`.
- **Servidor** (`ServidorFalhou.causa`): `oom`, `saiu`, `timeout`, `nao_iniciou`.
- **Cliente** (`ErroCliente.codigo`): `conexao`, `http_<n>`, `resposta_invalida`. Subtipo `RespostaInvalida`: `conteudo_vazio`, `truncado`, `json_invalido`, `esquema_invalido`, `formato`.
- **Tarefa** (`estado`): `concluida`, `concluida_com_ressalvas`, `nao_verificada`, `precisa_oficina`, `verificacao_falhou`, `pergunta`, `sem_resposta`, `repetida`, `resposta_invalida`, `erro_modelo`, `orcamento_chamadas`, `orcamento_tempo`, `orcamento_tokens`.
- **CLI**: 0 sucesso (`concluida` e `concluida_com_ressalvas`), 1 falha, 2 configuração inválida.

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

`execucao.nivel`: `leitura` (recusa o que escreve ou executa), `perguntar` (padrão) e `automatico`. O índice em `.agente/` é atualizado em qualquer nível. O `pedido_confirmacao` tem `opcoes` `["sim","nao"]` e só `sim` autoriza; sem quem responda, recusa. `acao`: `criar_arquivo`, `substituir_trecho`, `entregar_arquivos`, `executar`, `executar_sem_isolamento`, `verificar` (seção 13). Na edição, `descricao` é o diff, antes de gravar.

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

## 8. Modos de uso e configurações

O usuário escolhe o **modo**; nada troca de modo sozinho.

| Modo | Comando | Ações | Chamadas |
|---|---|---|---|
| `conversa` (padrão da interface) | `jasmim conversa "<pedido>" [--pasta P]` | `responder`, `oficina` | 1 (mais 1 nova tentativa só se vier fora do formato) |
| `oficina` | `jasmim tarefa "<pedido>" --pasta P [--modo A\|B]` | conforme o papel | 8 por abordagem (até 2) |

**Conversa** não escreve nem executa: o esquema não tem essas ações e a validação as recusa. O código anexa, só para leitura, até 2 arquivos citados no pedido. Com `oficina`, o resultado é `precisa_oficina` e o programa pergunta se deve trocar.

**Oficina** é o laço do orquestrador: escolher ação, executar, observar, repetir até concluir ou estourar o orçamento. `--modo A|B` é a **configuração**: A = um agente único; B = papéis.

| Papel | Ações | Chamadas | Última chamada |
|---|---|---|---|
| `agente` (A) | precisa, usar_ferramentas, perguntar, concluir | 8 | |
| `planejador` | precisa, perguntar, plano | 4 | só plano |
| `explorador` | precisa, achados | 3 | só achados |
| `editor` | precisa, usar_ferramentas, perguntar, concluir | 8 | |
| `revisor` | precisa, usar_ferramentas, concluir | 2 | só concluir |

O limite de 8 vale para a soma dos papéis, em cada abordagem (seção 13). Heurísticas do B (no código): **planejador** se a pasta não tem código, o pedido é criar programa ou projeto, ou é grande (mais de 400 caracteres, 3 itens de lista, "projeto inteiro", "refatore"); senão **explorador** se o pedido não cita arquivo nem função ou classe existente; **editor** sempre; **revisor** se mudaram mais de 2 arquivos ou mais de 40 linhas.

## 9. Ações do modelo

Cada chamada devolve um objeto com `acao` primeiro; o esquema (`oneOf`) só contém as ações permitidas e é o mesmo usado na gramática e na validação.

| `acao` | Campos | Efeito no código |
|---|---|---|
| `precisa` | `consultas`: 1 a 3 `{ferramenta: ver\|buscar, args}` | roda as consultas |
| `usar_ferramentas` | `chamadas`: 1 a 3 `{ferramenta: criar_arquivo\|substituir_trecho\|executar\|entregar_arquivos, args}` | roda em ordem; se uma falhar, pula as seguintes |
| `perguntar` | `pergunta` (até 300), `opcoes` (2 a 4, até 100, sem repetir) | chama `perguntar_usuario` |
| `concluir` | `resumo` (até 1200) | verifica o que mudou (seção 13) e encerra |
| `plano` | `passos`: 1 a 8 textos | vão para o caderno |
| `achados` | `resumo` (até 2000) | vão para o caderno |
| `responder` | `texto` (até 8000) | resposta do modo Conversa |
| `oficina` | `motivo` (até 300) | oferta de troca de modo |

`args` segue o esquema de cada ferramenta (seção 5). **Repetição:** chamada igual, sem nada gravado desde a anterior e com o resultado ainda visível no prompt, não roda; duas ações seguidas só de repetidas encerram (`repetida`). **Resposta inválida:** uma nova tentativa com aviso; se veio cortada onde há `criar_arquivo`, com o teto maior.

## 10. Pacote de contexto

Duas mensagens: `system` = `prompts/<idioma>/sistema.md` (regras e ferramentas), **idêntico em todos os papéis e modos**; `user` = `prompts/<idioma>/<papel>.md` + parte dinâmica. A b13563 cria um checkpoint antes da última mensagem de usuário, o que permite ao modelo híbrido reaproveitar o `system`.

Parte dinâmica, nesta ordem: data, pedido, plano, achados, arquivos alterados, erro da verificação, passos antigos (uma linha cada), observações recentes inteiras, aviso, pedido de JSON. Orçamento estimado (3,5 caracteres por token): parte dinâmica até 3000 tokens, pacote até ~5000.

Variáveis dos prompts: `{{nome_assistente}}`, `{{nome_usuario}}`, `{{nivel_tecnico}}`, `{{tom}}`, `{{modelo_nome}}` (tabelas `[perfil]` e `[modelo]`).

## 11. Caderno da tarefa

`.agente/caderno.md`, reescrito pelo código a cada passo, sem segredos conhecidos, com quatro seções: **Objetivo** (o pedido, até 4000 caracteres), **Achados** (do explorador e uma linha por observação, as 20 últimas), **Arquivos tocados** e **Próximos passos** (o plano). Os títulos saem no idioma escolhido.

## 12. Orçamentos e amostragem

`[tarefa]`: 8 chamadas por abordagem, 600 s, 12000 tokens gerados; por chamada, 2048 onde `criar_arquivo` é permitido, 512 nas demais e 1024 na Conversa. A espera por resposta do usuário e a verificação não contam nos 600 s. O tempo é conferido entre chamadas; uma ferramenta em andamento termina pelo próprio limite. A estimativa por passo vem de `calibracao.json`.

`[amostragem]`: temperatura 0 até o resultado de `tests/test_modelo_amostragem.py`. Raciocínio desligado em todos os papéis (`--pensar-planejador` liga só no planejador, para medição).

## 13. Verificação automática

Roda quando a tarefa conclui e algo mudou. A mudança é medida pelo conteúdo dos arquivos (o que `executar` grava ou apaga também conta), sem `saidas/` nem o que o índice ignora; o que as ferramentas gravaram entra mesmo se estiver no `.gitignore`.

**Linha de base:** antes da primeira ação (`criar_arquivo`, `substituir_trecho` ou `executar`), o código roda ruff, os testes e a fumaça. Falha que já existia não reprova, mas vira ressalva.

**Etapas**, nesta ordem, parando na primeira que falhar:

| Etapa | O que faz |
|---|---|
| `sintaxe` | `.py`, `.json` e `.toml` alterados, sem executar nada (JSON ou TOML que já não abria é ignorado) |
| `ruff` | `ruff check` nos `.py` alterados |
| `relacionados` | testes que mudaram ou que usam o que mudou (índice de referências e nome `test_<módulo>.py`) |
| `suite` | `pytest` inteiro; apagar todos os testes reprova |
| `fumaca` | comando do projeto, se configurado |
| `impacto` | nome removido ou renomeado que ainda é usado |

Estado de cada etapa: `ok`, `falhou`, `pulada` (não se aplica) ou `indisponivel` (não pôde rodar: sem permissão, sem ruff ou pytest, sem executor). Com alguma `indisponivel` e nenhuma falha, a tarefa termina `nao_verificada`.

**Teste de fumaça:** `.agente/projeto.toml`, tabela `[verificacao]`, chave `fumaca` (lista, sem shell). É lido antes de o modelo agir.

**Execução:** tudo que executa passa pelo `Isolador` (seção 7), com `verificacao.tempo_s` (300 s) por comando. Com isolamento total há uma confirmação `verificar` por tarefa (nenhuma no `automatico`); sem ele, cada comando é confirmado.

**Tentativas:** nas falhas 1 e 2 o erro resumido volta ao agente (no B, ao editor). Na falha 3 as alterações são desfeitas, a busca é ampliada e a tarefa recomeça, com mais 8 chamadas. Se falhar de novo, `perguntar_usuario` oferece "Manter as alterações", "Ver detalhes" e "Desfazer as alterações", e o estado é `verificacao_falhou`. Parar por chamadas, repetição ou resposta inválida durante a correção passa à abordagem seguinte; por tempo, tokens ou servidor, encerra.

**Usos do nome antigo:** se uma etapa anterior ao `impacto` falha e a tarefa removeu ou renomeou uma definição, o resumo do erro começa com todos os pontos que ainda a usam. Um `import novo as antigo` de um nome criado pela tarefa é apontado como apelido; um `as` de outro nome não reprova.

**Desfazer:** ver a seção 14.

**Registro:** eventos `etapa_iniciada`, `saida` e `etapa_concluida` (titulo `verificacao.etapa.<nome>`), um `progresso` (fase `verificacao`) com o resultado de cada etapa e `.agente/verificacao.json` com as rodadas da tarefa. Ctrl+C encerra o processo em andamento e registra a rodada como `cancelada`.

## 14. Restauração e Desfazer

**Interface** (`jasmim/restauracao/base.py`): `Restaurador(disponivel, nome, marcar(), guardar(caminho), desfazer(ctx) -> bool, selar() -> id)`. Único backend: `copias`.

**Quando:** `marcar` roda depois da linha de base e antes da primeira ação que muda o projeto; `guardar`, antes de cada `criar_arquivo` e `substituir_trecho`; `selar`, no fim da tarefa (também no Ctrl+C). Se o ponto não puder ser criado, a tarefa para com `estado=sem_restauracao` sem alterar nada.

**Onde:** `<dados>/restauracao/<16 hex do caminho do projeto>/`, com `pontos/<id>.json` (versão 1) e `objetos/<sha256>`. Ficam os 20 pontos mais novos de cada projeto. `id`: `AAAAMMDD-HHMMSS-xxxxxx` (UTC).

**O que é copiado:** os arquivos visíveis (fora `.gitignore`, segredos e `saidas/`) mais os que uma ferramenta vai gravar. Sem cópia: acima de 20 MiB, conteúdo com padrão de chave, o que passar de 200 MiB por ponto. Arquivos sem cópia são informados, nunca tratados como restaurados.

**Depois da tarefa:** `jasmim desfazer --pasta P [ID] [--listar] [--forcar]`. Tudo ou nada: se um arquivo mudou depois da tarefa (`conflito`), não há cópia (`sem_copia`) ou a tarefa não foi selada (`sem_fim`), nada muda sem `--forcar`, que mostra a lista e pede confirmação. Motivos: `conflito`, `sem_copia`, `sem_fim`, `ja_desfeito`, `falha`.

**Durante a tarefa:** o Desfazer volta tudo o que difere do ponto; não edite o projeto enquanto uma tarefa roda.

**Na interface (fase 2):** `tarefa_concluida.ponto` (vazio se nada mudou) habilita o botão Desfazer; `CopiasRestaurador.listar`, `prever` e `desfazer_ponto` dão a lista, a prévia e o resultado.

## 15. A definir

Endpoints locais da interface e formato do relatório de medição (lote 4).

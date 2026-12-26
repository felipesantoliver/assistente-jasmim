# Contrato núcleo ↔ interface (versão 1.0)

Este documento vale mais que os `PLANO-*.md`. Versão 1.0 (fim da fase 1): eventos, esquemas, ferramentas, permissões, arquivos, códigos de erro, verificação, restauração e medição. O que a interface ainda vai exigir do núcleo está na seção 16. Eventos: `jasmim/eventos.py`; ações: `jasmim/nucleo/esquemas.py`.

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
| `tarefa_concluida` | **estado**, **texto**, **modo** (`conversa` ou `oficina`), **chamadas**, **tokens_entrada**, **tokens_saida**, **duracao_s**, arquivos, ponto (texto ou nulo) |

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

**`projetos.toml`** (opcional, escrito pelo usuário): `[[projeto]]` com `pasta` e `fumaca` (lista com o comando do teste de fumaça). Fica fora do projeto para o código executado não escolher o comando.

**`restauracao/<projeto>-<hash>/`**: pontos de restauração (seção 14). **`medicao/<sessão>/`**: medições (seção 15).

**No projeto**, em `.agente/`: `indice.db`, `caderno.md` e `tmp/`.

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
- **Tarefa** (`estado`): `concluida`, `precisa_oficina`, `verificacao_falhou`, `pergunta`, `sem_resposta`, `repetida`, `resposta_invalida`, `erro_modelo`, `orcamento_chamadas`, `orcamento_tempo`, `orcamento_tokens`.
- **Ferramenta** (`Resultado.codigo_erro` e evento `erro`; texto em `erro.fer_<codigo>`): `argumentos`, `arquivo_grande`, `arquivo_mudou`, `binario`, `caminho_invalido`, `codificacao`, `comando_invalido`, `desconhecida`, `falta_argumento`, `fora_do_projeto`, `formato_binario`, `instalacao_recusada`, `intervalo_invalido`, `ja_existe`, `ja_no_arquivo`, `linha_fora`, `nao_e_pasta`, `nao_existe`, `nao_iniciou`, `nome_invalido`, `nome_ja_existe`, `pasta_protegida`, `projeto_amplo`, `recusado`, `renome_ambiguo`, `segredo`, `sem_executor`, `sem_isolamento`, `sem_mudanca`, `sem_resposta`, `simbolo_ambiguo`, `simbolo_nao_achado`, `sintaxe`, `sistema`, `so_leitura`, `trecho_corta_nome`, `trecho_nao_achado`, `trecho_repetido`.
- **CLI**: 0 sucesso, 1 falha, 2 configuração inválida, 130 interrompido.

## 5. Ferramentas

Ponto de entrada: `jasmim.ferramentas.usar(ctx, nome, args) -> Resultado(ok, texto, diff, codigo_erro)`. `texto` é o que volta para o modelo. Os esquemas JSON completos estão em `ferramentas.ESQUEMAS`; campos extras são recusados. `criar_contexto(cfg, projeto, ...)` monta o contexto a partir da configuração.

| Ferramenta | Argumentos (obrigatórios em negrito) | Comportamento |
|---|---|---|
| `ver` | caminho, modo (`auto`, `outline`, `funcao`, `trecho`, `pasta`), simbolo, linha_inicial, linha_final | máximo 80 linhas, no formato `12| texto` (o prefixo não é do arquivo) |
| `buscar` | **consulta**, modo (`texto`, `simbolo`, `referencias`, `testes`), limite (1 a 80, padrão 40) | pelo índice; texto é trecho literal, sem diferenciar maiúsculas |
| `criar_arquivo` | **caminho**, **conteudo** | recusa se existir (menos o arquivo criado pela própria tarefa, que é reescrito) e recusa formatos binários (Office, PDF, imagens, zip, executáveis); grava UTF-8 com LF |
| `substituir_trecho` | **caminho**, **antigo**, **novo** | `antigo` único e exato, sem começar ou terminar no meio de um nome; mantém CRLF e BOM; devolve o diff |
| `renomear` | **antigo**, **novo** | troca por palavra inteira em código e documentação; exige uma única definição no topo de um arquivo |
| `acrescentar_ao_arquivo` | **caminho**, **conteudo** | arquivo existente; põe no fim; recusa binário e bloco que já está lá; mantém CRLF e BOM; devolve o diff |
| `executar` | **comando** (lista, sem shell), tempo_s (só reduz o limite) | `python` vira o interpretador configurado |
| `perguntar_usuario` | **pergunta**, **opcoes** (2 a 4), texto_livre (padrão sim) | resposta por `ctx.responder`; no terminal, `ferramentas.terminal` |
| `entregar_arquivos` | **arquivos** (1 a 20), **resumo** | copia para `saidas/` sem sobrescrever; acrescenta em `saidas/ENTREGA.md` |

**Confinamento:** só dentro do projeto (links simbólicos resolvidos). Segredos (`.env*` menos os de exemplo, chaves SSH, `*.pem`, `*.key`, `.git/config` e semelhantes) não são lidos nem escritos; `.git/` e `.agente/` não são escritos. Padrões conhecidos de chave viram `[segredo removido]` nas saídas.

**Índice:** `.agente/indice.db` (SQLite, FTS5 trigram), incremental por data e tamanho. Ignora `.git`, `.agente`, `node_modules`, ambientes virtuais, binários, arquivos acima de 1 MiB, segredos e o que o `.gitignore` excluir. Símbolos e referências só de Python (`ast`).

**Eventos:** `etapa_iniciada` (titulo `ferramenta.<nome>`) → `pedido_confirmacao`, `saida`, `pergunta`, `entrega` ou `erro` → `etapa_concluida`. Falha na validação gera só `erro`, com mensagem `erro.fer_<codigo>`.

## 6. Permissões

`execucao.nivel`: `leitura` (recusa o que escreve ou executa), `perguntar` (padrão) e `automatico`. O índice em `.agente/` é atualizado em qualquer nível. O `pedido_confirmacao` tem `opcoes` `["sim","nao"]` e só `sim` autoriza; sem quem responda, recusa. `acao`: `criar_arquivo`, `substituir_trecho`, `acrescentar_ao_arquivo`, `renomear`, `entregar_arquivos`, `executar`, `executar_sem_isolamento`, `verificar`, `verificar_sem_isolamento`. Na edição, `descricao` é o diff, antes de gravar.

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
| `oficina` | `jasmim tarefa "<pedido>" --pasta P [--modo A\|B]` | conforme o papel | 8 por abordagem, até 2 abordagens |

**Conversa** não escreve nem executa: o esquema não tem essas ações e a validação as recusa. O código anexa, só para leitura, até 2 arquivos citados no pedido. Com `oficina`, o resultado é `precisa_oficina` e o programa pergunta se deve trocar.

**Oficina** é o laço do orquestrador: escolher ação, executar, observar, repetir até concluir ou estourar o orçamento. `--modo A|B` é a **configuração**: A = um agente único; B = papéis.

| Papel | Ações | Chamadas | Última chamada |
|---|---|---|---|
| `agente` (A) | precisa, usar_ferramentas, perguntar, concluir | 8 | |
| `planejador` | precisa, perguntar, plano | 4 | só plano |
| `explorador` | precisa, achados | 3 | só achados |
| `editor` | precisa, usar_ferramentas, perguntar, concluir | 8 | |
| `revisor` | precisa, usar_ferramentas, concluir | 2 | só concluir |

O limite de 8 vale para a soma dos papéis numa abordagem. Heurísticas do B (no código): **planejador** se a pasta não tem código, o pedido é criar programa ou projeto, ou é grande (mais de 400 caracteres, 3 itens de lista, "projeto inteiro", "refatore"); senão **explorador** se o pedido não cita arquivo nem função ou classe existente; **editor** sempre; **revisor** se mudaram mais de 2 arquivos ou mais de 40 linhas.

## 9. Ações do modelo

Cada chamada devolve um objeto com `acao` primeiro; o esquema (`oneOf`) só contém as ações permitidas e é o mesmo usado na gramática e na validação.

| `acao` | Campos | Efeito no código |
|---|---|---|
| `precisa` | `consultas`: 1 a 3 `{ferramenta: ver\|buscar, args}` | roda as consultas |
| `usar_ferramentas` | `chamadas`: 1 a 3 `{ferramenta: criar_arquivo\|substituir_trecho\|acrescentar_ao_arquivo\|renomear\|executar\|entregar_arquivos, args}` | roda em ordem; se uma falhar, pula as seguintes |
| `perguntar` | `pergunta` (até 300), `opcoes` (2 a 4, até 100, sem repetir) | chama `perguntar_usuario` |
| `concluir` | `resumo` (até 1200) | verifica (se algo mudou); passando, encerra |
| `plano` | `passos`: 1 a 8 textos | vão para o caderno |
| `achados` | `resumo` (até 2000) | vão para o caderno |
| `responder` | `texto` (até 8000) | resposta do modo Conversa |
| `oficina` | `motivo` (até 300) | oferta de troca de modo |

`args` segue o esquema de cada ferramenta (seção 5). **Repetição:** chamada igual, sem nada gravado desde a anterior e com o resultado ainda visível no prompt, não roda; duas ações seguidas só de repetidas encerram (`repetida`). **Resposta inválida:** uma nova tentativa com aviso; se veio cortada onde há `criar_arquivo`, com o teto maior.

## 10. Pacote de contexto

Duas mensagens: `system` = `prompts/<idioma>/sistema.md` (regras e ferramentas), **idêntico em todos os papéis e modos**; `user` = `prompts/<idioma>/<papel>.md` + parte dinâmica. A b13563 cria um checkpoint antes da última mensagem de usuário, o que permite ao modelo híbrido reaproveitar o `system`.

Parte dinâmica, nesta ordem: data, pedido, plano, achados, arquivos alterados, passos antigos (uma linha cada), observações recentes inteiras, aviso, pedido de JSON. Orçamento estimado (3,5 caracteres por token): parte dinâmica até 3000 tokens, pacote até ~5000.

Variáveis dos prompts: `{{nome_assistente}}`, `{{nome_usuario}}`, `{{nivel_tecnico}}`, `{{tom}}`, `{{modelo_nome}}` (tabelas `[perfil]` e `[modelo]`).

## 11. Caderno da tarefa

`.agente/caderno.md`, reescrito pelo código a cada passo, sem segredos conhecidos, com quatro seções: **Objetivo** (o pedido, até 4000 caracteres), **Achados** (do explorador e uma linha por observação, as 20 últimas), **Arquivos tocados** e **Próximos passos** (o plano). Os títulos saem no idioma escolhido.

## 12. Orçamentos e amostragem

`[tarefa]`: **por abordagem**, 8 chamadas e 3 verificações; no máximo 2 abordagens. **Por tarefa**, 600 s (a espera por resposta do usuário não conta) e 12000 tokens gerados. Por chamada, 2048 onde `criar_arquivo` é permitido, 512 nas demais e 1024 na Conversa. O tempo é conferido entre chamadas; ferramenta ou verificação em andamento termina pelo próprio limite (`tempo_verificacao_s`, 120 s por comando). A estimativa por passo vem de `calibracao.json`.

`[amostragem]`: temperatura 0. Raciocínio desligado em todos os papéis (`--pensar-planejador` liga só no planejador, para medição).

## 13. Verificação e tentativas

`Verificador.verificar(ctx, mudancas) -> Verificacao(ok, resumo, passo, notas)`, onde `mudancas` é o ponto de restauração da tarefa. Arquivos verificados: tudo o que mudou, inclusive pelo `executar`.

| Passo | O que faz | Executa código? |
|---|---|---|
| `sintaxe` | `.py` (`compile`), `.json`, `.toml` | não |
| `ruff` | `python -m ruff check --no-fix` nos `.py` mudados. Sem `ruff.toml` nem `[tool.ruff]` no projeto: `--isolated --select E4,E7,E9,F` (só erros) | sim |
| `testes_relacionados` | pytest nos testes mudados, homônimos ou que usam um nome dos arquivos mudados; pulado se forem todos | sim |
| `testes` | pytest no projeto | sim |
| `fumaca` | comando de `projetos.toml`, se houver | sim |
| `impacto` | nome de topo removido e ainda usado (Python) | não |

Para no primeiro que falhar. **Só falha nova reprova:** o que falha é rodado também numa cópia do estado anterior (pasta temporária, sem segredos); o que já falhava vira nota. Passos que executam seguem as permissões (seção 6): uma confirmação por verificação quando há pergunta; recusado, sem executor, sem ruff ou sem pytest, o passo é pulado e vira nota no texto final. Cada passo emite `etapa_iniciada` (titulo `verificacao.<passo>`), `saida` e `etapa_concluida`.

**Tentativas:** a falha volta ao modelo como observação (`agente` em A, `editor` em B). Depois da 3ª, ou se a abordagem parar por chamadas, repetição ou resposta inválida com o projeto reprovado, o código desfaz e começa outra, com o caderno limpo mais os arquivos, a falha e os usos dos nomes envolvidos. Falhando a última (ou concluindo sem mudar nada depois de uma reprovada), o estado é `verificacao_falhou`: o texto explica e, havendo quem responda, um evento `pergunta` oferece manter, desfazer ou ver detalhes. Sem resposta, mantém.

## 14. Pontos de restauração

Um ponto por tarefa, em `restauracao/<projeto>-<hash do caminho>/` **na pasta de dados**, criado antes da primeira escrita ou execução. Fica fora do projeto porque o código executado escreve nele. `pontos/<id>.json` guarda `antes` e `depois` (`{caminho: chave}`); o conteúdo vai para um **repositório git sombra** (`git/`) quando há git, senão para **cópias** (`objetos/`, SHA-256). O git do usuário não é tocado. Tarefa sem mudança não deixa ponto.

- Entram os arquivos não ignorados (binários inclusive) e os alvos das ferramentas em área ignorada. **Não entram:** segredos, o que o `.gitignore` exclui e é alterado só pelo `executar`, arquivos acima de 10 MiB ou além de 200 MiB no total (listados como não cobertos).
- **Desfazer** (`jasmim desfazer --pasta P [--listar] [--ponto ID] [--forcar]`) só mexe no que mudou na tarefa. Arquivo editado depois vira conflito e fica como está, salvo `--forcar`. A CLI mostra a lista e pede confirmação. Se o processo foi morto no meio (sem `depois`), a lista compara com o estado atual e pode incluir edições do usuário.
- O ponto é do caminho da pasta: movida ou renomeada, o histórico não a acompanha.
- Pontos antigos não são apagados automaticamente.
- Se a pasta de dados estiver dentro do projeto, ela não é copiada, mas o código executado consegue escrever nela.

## 15. Medição

`jasmim medir [--grupo G] [--tarefa ID] [--repeticoes N] [--modo A|B] [--retomar] [--so-gabaritos]`, a partir do repositório (`pip install -e ".[dev,medicao]"`).

- **Tarefas:** `tests/fixtures/grupo_a.py` a `grupo_f.py`: 25 de código e 2 ambíguas (F). Cada uma tem estado inicial, gabarito e teste de aceitação que o modelo não vê.
- **Antes do modelo:** exige isolamento total e passa o gabarito de cada tarefa escolhida pelo executor; se algum falhar, para.
- **Execução:** pasta nova, nível `automatico`, sem ninguém para responder. Ordem: repetição, tarefa, A e B.
- **Sucesso (código):** nada além do necessário mudou (gabarito e testes novos; em criação, arquivos novos), não sobra o nome antigo (renomes), a checagem estática passa (E02 a E04) e os testes visíveis (na versão do gabarito) e o oculto passam numa cópia, pelo executor. **Sucesso (ambíguas):** perguntou sem mudar nada.
- **Ação correta:** os 20 pedidos de `tests/casos_acao.py`, uma chamada cada, só quando não há `--grupo` nem `--tarefa`.
- **Retomada:** cada execução vira uma linha de `execucoes.jsonl`. `--retomar` continua a última sessão e pula as feitas. Servidor caído interrompe sem gravar a execução.
- **Relatório:** `medicao-fase0.md` e `.csv`, na sessão e em `docs/`, reescritos a cada execução, sem caminhos do computador. Fica em português (documento de desenvolvimento).
- **Padrão A ou B** (critério fixado antes de medir): mais tarefas de código certas; diferença de até 2, o menor tempo total.

## 16. O que a interface vai precisar do núcleo

Hoje a interface pode chamar em processo `executar_tarefa(...)` ou `conversar(...)`, assinar o `Emissor` e passar os retornos `confirmar` e `responder`. **Ainda não existe:**

1. **Streaming:** o cliente usa `stream=false` e não há evento de texto parcial.
2. **Cancelamento:** só `Ctrl+C`. Falta um sinal conferido entre chamadas, que interrompa o pedido HTTP em andamento e a árvore de processos do executor.
3. **Confirmações e perguntas assíncronas:** os retornos são síncronos e bloqueiam a tarefa; a interface precisa rodá-la numa thread e responder pelo `id` do evento. "Lembrar nesta conversa" não existe.
4. **Continuar depois de uma pergunta:** o estado `pergunta` encerra a tarefa.
5. **Endpoints locais:** dependem da tecnologia do app (decisão em aberto 1).
6. **Histórico de conversas:** SQLite com FTS5 (`PLANO-interface.md`, seção 7).
7. **Restauração:** `listar_pontos` e `Restauracao.desfazer` existem como funções, sem eventos.
8. **Ajustes por projeto:** o comando de fumaça é editado à mão em `projetos.toml`.

## 17. A definir

Endpoints locais e os itens da seção 16 (fase 2). A configuração padrão (A ou B) sai da medição; até lá, A.

# Avisos de terceiros

O Assistente Jasmim é licenciado sob MIT. Este arquivo lista o que ele usa. Só entram licenças compatíveis com MIT (MIT, BSD, ISC, Apache-2.0); exceções ficam sinalizadas.

## Dependências de execução (instaladas pelo pip)

| Pacote | Licença | Uso |
|---|---|---|
| jsonschema | MIT | validação dos esquemas JSON |
| attrs, referencing, rpds-py, jsonschema-specifications | MIT | dependências do jsonschema |
| psutil | BSD-3-Clause | memória do servidor e do sistema |
| typing_extensions | PSF-2.0 | dependência do referencing em Python < 3.13 |

`typing_extensions` usa a PSF-2.0, uma licença permissiva que não está na lista MIT/BSD/ISC/Apache-2.0. **Aprovada** (decisão 52 em `DECISOES.md`).

## Extra opcional `medicao` (tarefas E02 e E04)

| Pacote | Licença |
|---|---|
| openpyxl | MIT |
| et_xmlfile | MIT |
| python-docx | MIT |
| lxml | BSD-3-Clause |
| typing_extensions | PSF-2.0 |

## Programas do sistema chamados no Linux (não distribuídos)

| Programa | Licença | Uso |
|---|---|---|
| bubblewrap (`bwrap`) | LGPL-2.0-or-later | isolador do executor, se já estiver instalado |
| util-linux (`unshare`, `prlimit`) | GPL-2.0-or-later e outras | isolador reserva e limite de memória |

São executados como processos separados, sem ligação nem redistribuição. No Windows, o isolamento usa só APIs do sistema e o `icacls`.

## Dependências de desenvolvimento (não distribuídas)

pytest (MIT), pluggy (MIT), iniconfig (MIT), packaging (Apache-2.0 ou BSD-2-Clause), Pygments (BSD-2-Clause), ruff (MIT).

## Baixados em tempo de execução (não fazem parte do repositório)

| Item | Licença | Observação |
|---|---|---|
| llama.cpp / llama-server (ggml-org) | MIT | binário oficial da release fixada em `config/padrao.toml`, com SHA-256 conferido |
| Qwen3.5-9B-Uncensored, quantização GGUF Q4_K_M (`bowmanslayer/Qwen3.5-9B-Uncensored-GGUF`) | Apache-2.0 (declarada pelo autor) | modelo padrão atual; ver aviso abaixo |
| Qwen3.5-9B (Alibaba/Qwen), modelo de origem | Apache-2.0 | página oficial `Qwen/Qwen3.5-9B` no Hugging Face (cópia de 2026-12-21) |
| Alternativa: `unsloth/Qwen3.5-9B-GGUF`, Q4_K_M | segue a do modelo base | configurável por `usuario.toml`; licença do repositório ainda a conferir |

### Aviso sobre o modelo padrão "Uncensored"

É uma versão do Qwen3.5-9B com a recusa de conteúdo removida por "abliteration", convertida para GGUF e quantizada por um terceiro (bowmanslayer). Não é um lançamento oficial da Qwen e não tem vínculo com a Qwen ou a Alibaba Cloud. O autor declara Apache-2.0, herdada do Qwen/Qwen3.5-9B, e avisa que o modelo não tem filtro de conteúdo, que a remoção da recusa não está provada como completa e que não é indicado para entregar a terceiros sem uma camada de segurança própria. Quem usa responde pelo que gera e pela conformidade com as leis do seu país.

O repositório fica **público** até o projeto ser finalizado e depois passa a privado (decisão 37). Ele não distribui o modelo, só o endereço e o SHA-256 de onde baixá-lo. Enquanto estiver público, a alternativa com alinhamento de segurança (acima) pode ser escolhida por `usuario.toml`.

As licenças do modelo e dos binários serão listadas na tela Sobre da interface (fase 2).

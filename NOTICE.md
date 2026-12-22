# Avisos de terceiros

O Assistente Jasmim é licenciado sob MIT. Este arquivo lista o que ele usa. Só entram licenças compatíveis com MIT (MIT, BSD, ISC, Apache-2.0); exceções ficam sinalizadas.

## Dependências de execução (instaladas pelo pip)

| Pacote | Licença | Uso |
|---|---|---|
| jsonschema | MIT | validação dos esquemas JSON |
| attrs, referencing, rpds-py, jsonschema-specifications | MIT | dependências do jsonschema |
| psutil | BSD-3-Clause | memória do servidor e do sistema |
| typing_extensions | PSF-2.0 | dependência do referencing em Python < 3.13 |

`typing_extensions` usa a PSF-2.0, uma licença permissiva que não está na lista MIT/BSD/ISC/Apache-2.0. **Sinalizada para aprovação** (decisão em aberto 7 em `DECISOES.md`).

## Dependências de desenvolvimento (não distribuídas)

pytest (MIT), pluggy (MIT), iniconfig (MIT), packaging (Apache-2.0 ou BSD-2-Clause), Pygments (BSD-2-Clause), ruff (MIT).

## Baixados em tempo de execução (não fazem parte do repositório)

| Item | Licença | Observação |
|---|---|---|
| llama.cpp / llama-server (ggml-org) | MIT | binário oficial da release fixada em `config/padrao.toml`, com SHA-256 conferido |
| Qwen3.5-9B (Alibaba/Qwen) | Apache-2.0 | a página do 9B-Base cita Apache-2.0; **a licença do modelo instruct ainda precisa ser confirmada** antes da tela Sobre |
| Quantização GGUF Q4_K_M (unsloth/Qwen3.5-9B-GGUF) | segue a do modelo base | confirmar no repositório de origem |

As licenças do modelo e dos binários serão listadas na tela Sobre da interface (fase 2).

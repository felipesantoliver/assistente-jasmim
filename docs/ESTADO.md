# Estado da fase 1 (Núcleo), 2026-12-21

## Feito (lotes 1 e 2)
- Esqueleto: pyproject (Python >= 3.11; só jsonschema e psutil), CI (ruff + pytest em Linux e Windows), config/padrao.toml, README, NOTICE, prompts/sistema em pt e en.
- Configuração (padrao.toml + usuario.toml), pasta de dados, i18n pt/en, eventos validados por esquema.
- Download com retomada e SHA-256, extração segura, instalador do llama-server b13563, gerenciador do servidor, calibração, cliente com json_schema.
- CLI: sobre, modelo (baixar, usar, hash, verificar-origem), servidor (instalar, iniciar, status), calibrar.
- Verificado no Linux: ruff limpo; 86 testes passam (llama-server simulado); instalação real do llama-server (CPU) com SHA-256; flags conferidas no binário real.

## Não verificado (só no seu PC)
- Windows (CI e ambiente), Vulkan na RX 580, modelo real, download do Hugging Face.
- Formato json_schema e raciocínio desligado com o Qwen3.5 real; formato do log de buffers (VRAM).

## Decisões novas
18 a 27 em DECISOES.md (Windows nativo; Isolador com AppContainer; raciocínio desligado; nomes das ferramentas; fixtures por dicionário; dependências mínimas; tag b13563).

## Pendências
1. Você: rodar `pip install -e ".[dev]"`, `pytest -q`, `ruff check .` no Windows.
2. Você: `jasmim servidor instalar`, `jasmim modelo baixar` (ou `usar`), `jasmim calibrar`; trazer a saída e o calibracao.json.
3. Você: `jasmim modelo verificar-origem` (SHA-256 do modelo só foi conferido em espelhos).
4. Se o prefixo não for reaproveitado: `jasmim calibrar --extras "-cms 0"`.
5. Aprovar typing_extensions (PSF-2.0) e confirmar a licença do Qwen3.5-9B instruct.

## Próximo passo
Lote 3: orquestrador, esquemas das ações, 7 ferramentas, executor isolado, índice FTS5.

## Arquivos tocados
Raiz: README, NOTICE, pyproject, .github/workflows/ci.yml. config/padrao.toml. prompts/pt e en/sistema.md. docs/CONTRATO.md e ESTADO.md. jasmim/: cli, config, dados, eventos, i18n/, nucleo/cliente, servidor/ (download, binario, gerenciador, calibracao). tests/ (12 arquivos).

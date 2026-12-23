# Estado da fase 1 (Núcleo), 2026-12-23

## Lotes 1 e 2: prontos e validados no Windows 11
Modelo padrão: Qwen3.5-9B-Uncensored-Q4_K_M (decisão 28). Medido: ~16,7 tok/s, prefill ~72 a ~94 tok/s, prefixo reaproveitado.

## Lote 3A: feito, verificado só no Linux
- Índice (FTS5 + ast, incremental, .gitignore), 7 ferramentas, três níveis de permissão, eventos.
- Executor: bwrap, unshare, AppContainer, modo parcial; escolha por auto-teste.
- `jasmim diagnostico-isolamento` e `jasmim diagnostico`. CONTRATO.md 0.2.
- VRAM 0 MiB: causa achada (linhas de buffer exigem `-lv 4` na b13563); a calibração passa a flag.
- Linux: ruff limpo; pytest 143 passed, 5 skipped (Python 3.12 e 3.11).

## Não verificado
- AppContainer, Job Object, icacls e o resto de `execucao/windows.py` e `win_api.py`: nunca executados (o Wine falhou no ambiente). Só checagem de tipos e tamanho das estruturas.
- Testes no Windows e a CI nova.
- VRAM com Vulkan na RX 580 (provado só com o binário CPU e um modelo minúsculo).

## Pendências
1. **O repositório está PÚBLICO**. Torne-o privado ou troque o modelo padrão (decisão 28 e NOTICE.md).
2. Rodar no Windows: pytest, diagnostico-isolamento, calibrar, diagnostico; ver a CI.
3. Aprovar typing_extensions (PSF-2.0).
4. Confirmar a decisão 32 (sem isolamento total: parcial com confirmação, ou recusar).
5. README ainda descreve só os lotes 1 e 2.

## Achados que entram no lote 3B
- Nos dois modelos só 4 de 10 ações foram as esperadas: prompts de papel com regras e exemplos.
- Prefixo estável <= ~2K tokens, parte dinâmica <= ~3K; prefixo comum primeiro, papel depois.

## Próximo passo
Fechar o 3A no Windows. Depois 3B (orquestrador, papéis, caderno) e lote 4 (verificação e medição).

## Arquivos tocados
jasmim/{indice,ferramentas,execucao}/, segredos.py, erros.py, diagnostico.py, cli*.py, config.py,
eventos.py, i18n/, servidor/calibracao.py, config/padrao.toml, tests/, ci.yml, docs/, DECISOES.md, NOTICE.md.

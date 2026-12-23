# Estado da fase 1 (Núcleo), 2026-12-22

## Feito (lotes 1 e 2), validado no Windows 11
- Esqueleto, configuração, i18n pt/en, eventos, download com SHA-256, instalador do llama-server b13563, gerenciador, calibração, cliente com json_schema, CLI, teste com o modelo real.
- No seu PC: 88 passed, 4 skipped; ruff limpo; teste real das flags e do esquema passam com JASMIM_TESTE_REAL=1.
- Dados em D:\Downloads\Jasmim\dados (JASMIM_DADOS). Repositório privado.

## Decisão 28 aceita: modelo padrão Qwen3.5-9B-Uncensored-Q4_K_M
Testes A/B no seu PC (RX 580, llama.cpp b13563 Vulkan, contexto 12288, 99 camadas):
- Geração: 16,66 tok/s (Uncensored) e 16,14 (unsloth). Prefill a ~5K tokens: 71,9 e 71,8 tok/s.
- Prefixo reaproveitado nos dois (5076 de 5094 tokens em cache); raciocínio desligável nos dois.
- json_schema válido 10/10 (formato openai) e 4/4 (plano) nos dois.
- SHA-256 confere com o Hugging Face; arquivo com 5780090720 bytes (fixado no padrao.toml).
- Prefill cai com o tamanho: ~94 tok/s a 1,3K tokens e ~72 a 5K; 8 a 12K não foi medido.

## Achados que entram no lote 3
- Validade não é acerto: nos dois modelos só 4 de 10 ações foram as esperadas (respondeu concluir em vez de usar ferramenta; "Arrume o sistema" não gerou pergunta). Prompts de papel com regras e exemplos; medir a ação correta.
- Pacote de contexto: prefixo estável <= ~2K tokens, parte dinâmica <= ~3K, teto ~5K.
- Prefixo comum (sistema + ferramentas) primeiro; texto do papel depois, para trocar de papel não invalidar o cache.

## Pendências
1. Início do log do llama-server (VRAM estimada segue 0 MiB; formato do log a conferir).
2. CI do GitHub (Linux e Windows): resultado ainda não visto.
3. Aprovar typing_extensions (PSF-2.0).
4. Apagar o usuario.toml de teste (prefixo_chars = 24000) e, se quiser, o modelo unsloth (5,4 GB; é o plano B).

## Próximo passo
Lote 3A: índice, 7 ferramentas e executor isolado. Depois 3B (orquestrador) e lote 4 (verificação e medição).

## Arquivos tocados nesta sessão
config/padrao.toml (tamanho_bytes), docs/ESTADO.md, DECISOES.md.

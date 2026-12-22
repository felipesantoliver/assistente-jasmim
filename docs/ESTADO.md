# Estado da fase 1 (Núcleo), 2026-12-22

## Feito (lotes 1 e 2), validado no Windows 11
- Esqueleto, configuração, i18n pt/en, eventos, download com SHA-256, instalador do llama-server b13563, gerenciador, calibração, cliente com json_schema, CLI.
- No seu PC: 86 passed, 1 skipped; 87 passed com o teste real das flags (JASMIM_TESTE_REAL=1); ruff limpo.
- Modelo anterior (unsloth Q4_K_M): SHA-256 confere com o Hugging Face; calibração real na RX 580: contexto 12288, 99 camadas, 16,1 tokens/s, prefill ~94 tokens/s a 1,3K tokens, prefixo reaproveitado (1273 em cache; 13,7 s caiu para 0,56 s), raciocínio desligável.
- Dados do app agora em D:\Downloads\Jasmim\dados (JASMIM_DADOS).

## Decisão 28: modelo padrão Qwen3.5-9B-Uncensored-Q4_K_M
- bowmanslayer/Qwen3.5-9B-Uncensored-GGUF (abliteration por terceiro; Apache-2.0 declarada). SHA-256 lido na página do arquivo; tamanho "5.78 GB".
- Repositório será privado (aviso do autor sobre terceiros). Texto do aviso no NOTICE.md.
- Aceite final depende dos testes abaixo; o modelo anterior volta por usuario.toml.

## Pendências
1. Testes A/B no seu PC: calibração com prefixo de ~5K tokens e tests/test_modelo_real.py nos dois modelos.
2. Fixar tamanho_bytes do arquivo novo depois do download.
3. Ver o início do log do llama-server (VRAM estimada deu 0 MiB; nenhuma linha de buffer foi achada).
4. CI do GitHub (Linux e Windows): resultado ainda não visto.
5. Aprovar typing_extensions (PSF-2.0).

## Não verificado
- Formato json_schema e raciocínio desligado com o modelo novo.
- Reaproveitamento de prefixo a 5 a 12K tokens.
- Repositório privado: o download do ZIP por Invoke-WebRequest deixa de funcionar.

## Próximo passo
Lote 3 (orquestrador, ferramentas, executor isolado, índice), depois dos testes.
Prefixo comum (sistema + ferramentas) primeiro, texto do papel depois, para trocar de papel não invalidar o cache.

## Arquivos tocados nesta sessão
config/padrao.toml, jasmim/config.py (aceita BOM), tests/ (falso_llama_server, test_config, test_modelo_real), NOTICE.md, docs/ESTADO.md, DECISOES.md.

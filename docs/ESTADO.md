# Estado da fase 1 (Núcleo), 2026-12-26

## Feito
- Lotes 1 a 3B e 4A: validados no Windows 11 (4A: 208 passed, 11 skipped; ruff e pytest no AppContainer).
- Lote 4B (falta validar no Windows): 27 fixtures, `jasmim medir` retomável, relatório, CONTRATO 1.0,
  pontos de restauração na pasta de dados, ruff só com erros em projeto sem configuração.
- No Linux: 252 passed, 8 skipped (Python 3.11 e 3.12, com bwrap); ruff limpo.

## Medido no PC (Windows 11, RX 580), até o lote 3B
- AppContainer com isolamento completo. Ação correta 9/10 e 10/10.
- 3 pedidos: bug (3 chamadas, 39 s), função com teste (4, 78 s), renome (8, 98 s). Temperatura 0.

## Decisões novas (57 a 61 no DECISOES.md)
- Pontos fora do projeto; ruff só com erros; pedidos com nome e arquivo; critério A/B fixado.

## Pendências
1. No PC: `jasmim medir --so-gabaritos`, depois `jasmim medir` (1 repetição); enviar o relatório.
2. Escolher A ou B pelo relatório; ajustar prompts, esquemas ou orçamentos se houver falha sistemática.
3. E03: conferir as contas no navegador.
4. `jasmim servidor iniciar` sem chave de API.
5. Repositório público com o modelo "Uncensored" como padrão (NOTICE.md).

## Próximo passo
Rodar a medição e fechar a fase 1 com os números. Depois, fase 2 (interface), em conversa nova.

## Arquivos tocados
jasmim/medicao/ (novo), jasmim/cli_medir.py, jasmim/restauracao/, jasmim/nucleo/, i18n/, tests/,
pyproject.toml, ci.yml, NOTICE.md, docs/.

# Estado da fase 1 (Núcleo), 2026-12-25

## Feito
- Lotes 1 a 3B: validados no Windows 11; CI verde no commit 3735ff7.
- Lote 4A (falta validar no Windows): verificação (sintaxe, ruff, testes, fumaça, impacto), só falha
  nova reprova, 3 tentativas e 2ª abordagem, pontos de restauração e `jasmim desfazer`,
  CONTRATO.md 0.4.
- No Linux: 210 passed, 8 skipped (Python 3.11 e 3.12, com bwrap); ruff limpo.

## Medido no PC (Windows 11, RX 580), até o lote 3B
- AppContainer com isolamento completo. Ação correta 9/10 e 10/10.
- 3 pedidos: bug (3 chamadas, 39 s), função com teste (4, 78 s), renome (8, 98 s). Temperatura 0.

## Decisões novas (49 a 56 no DECISOES.md)
- 2 abordagens de 8 chamadas, 12000 tokens; fumaça em `projetos.toml`; só falha nova reprova.

## Pendências
1. Rodar no PC: pytest e `tests/test_verificacao_isolada.py` (ruff e pytest no AppContainer).
2. No AppContainer o código executado escreve em `.agente/`: decidir se os pontos saem do projeto.
3. Renome de 2 arquivos usou 8 chamadas; reprocessamento do texto do papel: medir no 4B.
4. `jasmim servidor iniciar` sem chave de API.
5. Repositório público com o modelo "Uncensored" como padrão (NOTICE.md).

## Próximo passo
Lote 4B: 27 fixtures, `jasmim medir` retomável, extra `medicao`, CONTRATO 1.0, escolha entre A e B.

## Arquivos tocados
jasmim/restauracao/ (novo), jasmim/nucleo/, jasmim/ferramentas/, jasmim/indice/ignorar.py, cli*.py,
config.py, eventos.py, i18n/, config/padrao.toml, tests/, docs/.

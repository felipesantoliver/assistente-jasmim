# Estado da fase 1 (Núcleo), 2026-12-30

## Feito
- Lotes 1, 2 e 3A: validados no Windows 11.
- Lote 3B: ações por esquema, prompts pt/en, caderno, orçamento, orquestrador A/B, modos Conversa
  e Oficina, chave de sessão, CONTRATO.md 0.3. A conclusão é recusada se sobrar uso de nome removido.

## Medido no PC (Windows 11, RX 580)
- pytest 180 passed, 9 skipped; ruff limpo; AppContainer com isolamento completo.
- CI do commit 3735ff7 verde (Windows 3.12; Ubuntu 3.11 e 3.12). Pasta local conferida em 2026-12-30.
- Ação correta: 9/10 nos originais, 10/10 nos inéditos. Cache do `system` entre papéis funciona.
- 3 pedidos resolvidos: bug (3 chamadas, 39 s), função com teste (4, 78 s), renome (8, 98 s).
- Amostragem: temperatura 0 deu ação 19/20, repetição 0/4, cópia exata 3/4; a da Qwen (com e sem
  penalidade) deu 57/60, 1/12 e 9/12. Fica temperatura 0.

## Pendências
1. Renome de 2 arquivos usou as 8 chamadas do limite: medir no lote 4.
2. Texto do papel parece ser reprocessado a cada chamada: medir se separar poupa prefill.
3. Decisão 32 e typing_extensions.
4. `jasmim servidor iniciar` sem chave de API.
5. Repositório público com o modelo "Uncensored" como padrão (NOTICE.md).

## Próximo passo
Lote 4 (verificação em 3 tentativas, desfazer e medição das 25 tarefas), recomeçado a partir do 3B:
o `main` voltou ao commit 3735ff7, e nada do código posterior é aproveitado.

## Arquivos tocados
jasmim/nucleo/, jasmim/servidor/, jasmim/execucao/{windows,isolador}.py, cli*.py, config*, eventos.py,
i18n/, prompts/, tests/, docs/, README.md, NOTICE.md.

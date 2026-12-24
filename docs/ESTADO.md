# Estado da fase 1 (Núcleo), 2026-12-24

## Feito
- Lotes 1 e 2: validados no Windows 11. Lote 3A: validado no Windows (DECISOES.md, 2026-12-23).
- Lote 3B: esquemas das ações, prompts pt/en por papel, pacote de contexto, caderno, orçamento,
  orquestrador A/B, modos Conversa e Oficina, `jasmim tarefa` e `jasmim conversa`, chave de sessão,
  evento `tarefa_concluida`, CONTRATO.md 0.3.
- Linux: ruff limpo; pytest 178 passed, 9 skipped. CLI e gramática conferidas no llama-server
  b13563 (CPU) com um modelo de pesos aleatórios.

## Não verificado
- Lote 3B no Windows, na CI e com o modelo real: ação correta, 3 pedidos, amostragem, cache entre papéis.
- AppContainer: reprovado no PC de teste (pendência 9).

## Decisões novas (38 a 46)
Modos Conversa e Oficina; ações sem sobreposição; system/user para o cache; tetos de saída; caderno
escrito pelo código; heurísticas do B; flags e chave do llama-server; temperatura 0 até medir;
evento `tarefa_concluida`.

## Pendências
1. Rodar no PC: pytest, test_modelo_real, os 3 pedidos, test_modelo_amostragem; ver a CI.
2. Escolher a amostragem padrão pelo resultado.
3. AppContainer (pendência 9), decisão 32 e typing_extensions.
4. `jasmim servidor iniciar` ainda sem chave de API.
5. Repositório público com o modelo "Uncensored" como padrão: ver NOTICE.md.

## Próximo passo
Trazer as saídas do PC, ajustar prompts e amostragem, e então o lote 4 (verificação em 3 tentativas,
desfazer e medição das 25 tarefas).

## Arquivos tocados
jasmim/nucleo/, jasmim/servidor/{sessao,calibracao}.py, cli.py, cli_tarefa.py, config.py, eventos.py,
i18n/, config/padrao.toml, prompts/, tests/, docs/, README.md, NOTICE.md.

## Validação no Windows e correções (2026-12-24)

- Renome: o modelo trocava só a definição e concluía. O código agora recusa a conclusão uma vez, listando os usos que sobraram.
- `executar`: o isolamento apareceu como total, mas o pytest falhou ao consultar a pasta acima do projeto. Correção em `windows.py` **a validar no PC**.
- `test_llama_server_real.py` passa a pular sem `JASMIM_LLAMA_SERVER`.

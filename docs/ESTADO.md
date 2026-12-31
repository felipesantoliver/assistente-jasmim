# Estado da fase 1 (Núcleo), 2026-12-31

## Feito
- Lotes 1, 2, 3A e 3B: validados no Windows 11.
- Lote 4, parte 2 (verificação automática): 6 etapas, parando no primeiro erro, com linha de base;
  2 correções e uma abordagem nova; `perguntar_usuario` na falha final. CONTRATO.md 0.4.
  **Ainda não testada no Windows nem com o modelo real.**

## Testado no Linux (31/12)
- pytest 213 passed, 9 skipped; ruff limpo. Isolamento parcial (sem bwrap), llama-server simulado.

## Medido no PC (Windows 11, RX 580 2048SP)
- Lote 3B: pytest 180 passed, 9 skipped; ação correta 9/10 e 10/10; 3 pedidos resolvidos
  (bug 39 s, função com teste 78 s, renome 98 s com as 8 chamadas).
- Calibração de 30/12: contexto 12288, 99 camadas, 16,72 tok/s, RAM livre 4,5 GB, AppContainer total.
- Temperatura 0: ação 19/20, repetição 0/4, cópia exata 3/4.

## Decisões novas (ver DECISOES.md 49 a 54)
- 8 chamadas por abordagem (até 2), 12000 tokens, 600 s sem contar a verificação.
- Uma confirmação por tarefa para os testes, com isolamento total.
- Falha que já existia não reprova: `concluida_com_ressalvas`.

## Pendências
1. Até a parte 3 não há Desfazer: a tarefa para depois de duas correções.
2. Parte 3: o ponto de restauração deve conviver com arquivos que os testes criam na linha de base.
3. Escolher 1A/1B (libiconv no extra de medição) e 2A/2B (endpoints no contrato 1.0).
4. Texto do papel reprocessado a cada chamada: medir.
5. Decisão 32 e typing_extensions; `jasmim servidor iniciar` sem chave de API.
6. Repositório público com o modelo "Uncensored" como padrão (NOTICE.md).

## Próximo passo
Testar a parte 2 no PC (pytest e 2 pedidos no mini-projeto). Depois, parte 3 (restauração e Desfazer).

## Arquivos tocados
jasmim/nucleo/{correcao,etapas,isolado,leitura,relacionados,retrato,verificacao}.py (novos),
{caderno,orcamento,orquestrador}.py, cli_tarefa.py, config.py, i18n/, config/padrao.toml,
tests/{test_verificacao,test_correcao,test_orquestrador,restaurador_falso}.py, docs/.
Removido: jasmim/nucleo/verificador.py.

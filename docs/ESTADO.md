# Estado da fase 1 (Núcleo), 2026-12-31

## Feito
- Lotes 1, 2, 3A e 3B: validados no Windows 11.
- Lote 4, parte 2 (verificação automática): testada no PC (212 passed, 10 skipped; bug resolvido;
  renome reprovado por apelido `as calc_desc`).
- Lote 4, parte 3 (restauração por cópias e `jasmim desfazer`) e correção da mensagem do apelido.
  CONTRATO.md 0.5. **Ainda não testada no Windows nem com o modelo real.**

## Testado no Linux (31/12)
- pytest 229 passed, 9 skipped; ruff e format limpos. Sem bwrap, llama-server simulado.

## Medido no PC (Windows 11, RX 580 2048SP)
- Calibração de 30/12: contexto 12288, 99 camadas, 16,72 tok/s, RAM livre 4,5 GB, AppContainer total.
- Parte 2: bug em 56 s e 4 chamadas; renome em 162 s e 8 chamadas (`verificacao_falhou`).

## Decisões novas (ver DECISOES.md 55 a 58)
- Restauração só por cópias na pasta de dados (substitui o git sombra da decisão 15).
- Desfazer é tudo ou nada; sobrescrever mudanças posteriores só com `--forcar`.
- Falha com nome removido leva a lista de usos; apelido legítimo não reprova.

## Pendências
1. **CI vermelha em `windows-latest`** desde a parte 2: falta o trecho do log.
2. Apagar `jasmim/nucleo/verificador.py` no GitHub.
3. Escolher 1A/1B (libiconv no extra de medição) e 2A/2B (endpoints no contrato 1.0).
4. Texto do papel reprocessado a cada chamada: medir.
5. Decisão 32 e typing_extensions; `jasmim servidor iniciar` sem chave de API.
6. Repositório público com o modelo "Uncensored" como padrão (NOTICE.md).

## Próximo passo
Testar a parte 3 no PC (pytest, renome no mini-projeto, `jasmim desfazer`). Depois, parte 4 (harness).

## Arquivos tocados
jasmim/restauracao/ e cli_desfazer.py (novos); nucleo/{acoes,caderno,correcao,etapas,orfas,
orquestrador,resultado,retrato,verificacao}.py; cli.py, cli_tarefa.py, eventos.py, i18n/;
tests/{test_restauracao,test_desfazer_e2e} (novos), {restaurador_falso,test_correcao,
test_orquestrador}.py; docs/.

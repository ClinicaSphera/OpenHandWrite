---
id: ohw-procedure-gerar-relatorios
title: "Procedimento — Gerar Relatórios e Rodar a Regressão"
type: procedure
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [relatorios, tsv, cli, lote, regressao, pytest]
relations:
  depends_on: ["[[02-procedimentos/SETUP_NUCLEO_PY3]]"]
  related_to:
    - "[[01-arquitetura/ARQUITETURA_WEB]]"
    - "[[03-referencia/DECISOES_PORT]]"
  supersedes: []
---

# Gerar relatórios e rodar a regressão

Todos os comandos a partir de `web/`, com a venv de [[02-procedimentos/SETUP_NUCLEO_PY3]].

## Relatório avulso

```bash
.venv/bin/python -m markwrite_core.cli relatorio <arquivo> --tipo amostras|segmentos \
  [--saida DIR] [--ordem-colunas embutida|customreports] [--cond-inicio VAR --cond-fim VAR]
```

Sem `--saida`, escreve em stdout — o que permite `diff` direto contra uma referência. A saída em
stdout é byte a byte igual ao arquivo gravado: os dois caminhos passam pelo mesmo gerador.

## Ordem das colunas

O desktop tem duas versões do Relatório de Amostras que se sobrescrevem. Ambas estão implementadas:

```bash
# condition variables no fim (reports/sample.py)
--ordem-colunas embutida

# condition variables no início (customreports.py:514) — é a que vence no app desktop
--ordem-colunas customreports
```

`customreports.py` **não** é importado — a ordenação foi reimplementada. O import original era
`importlib.import_module` a partir do CWD, ou seja, execução de código arbitrário.

## Lote sobre um diretório

```bash
.venv/bin/python -m markwrite_core.cli lote ../distribution/MarkWrite/test_data --saida /tmp/rel
```

Varre recursivamente, em ordem estável, e **não aborta** em erro: cada falha vira uma linha no
resumo final. Código de saída 0 se tudo passou, 2 se houve qualquer falha.

Resultado atual no corpus: **45 sucessos, 1 falha**. A falha é `python_exp_template.hdf5`, que tem
três candidatas a variável de início. O subcomando `relatorio` resolve isso com
`--cond-inicio`/`--cond-fim`; em modo lote não há como um único par de nomes servir a um diretório
heterogêneo de HDF5 — limitação conhecida, herdada do desenho do `batchreportgen.py`.

### Colisão de nome

O `batchreportgen.py` legado nomeia a saída só pelo nome do projeto, então dois arquivos homônimos em
subpastas diferentes sobrescreviam um ao outro em silêncio. O lote acrescenta sufixo `_2`, `_3` na
colisão.

## Rede de regressão

```bash
.venv/bin/python -m pytest -q tests/
```

72 testes. `tests/test_regressao.py` é parametrizado por arquivo do corpus e compara byte a byte
contra `tests/ref/` (87 arquivos, 23 MB). Em divergência, aponta a primeira linha que diferiu e o
número dela — não despeja 40 mil linhas.

> **Estas referências foram geradas pelo port Python 3, não pelo desktop Python 2.7.** São
> auto-consistência: pegam qualquer refatoração que mude um valor. **Não** são prova de equivalência
> com o desktop — isso é a Fase 3, contra o oráculo
> `distribution/MarkWrite/parsing_sandbox/input/5101_New.txt`. Ver
> [[03-referencia/DECISOES_PORT]].

## Avisos esperados durante o processamento

| Mensagem | Significado |
|---|---|
| `Aviso: falha ao aplicar o filtro Butterworth; a serie NAO foi filtrada` | Série curta demais para a ordem do filtro. Comportamento herdado do legado — as colunas derivadas saem do sinal cru |
| `Aviso: nenhum minimo de velocidade detectado na serie` | Nenhuma fronteira de traço detectável naquela série |
| `Duplicate timestamps found in series N` | Correção de timestamps duplicados, feita pelo importador de texto |

Os dois primeiros ocorreram em 5 séries do corpus. Confirmar na Fase 3 se o desktop filtrava essas
mesmas séries com sucesso — se filtrava, as colunas de velocidade e aceleração divergem em silêncio.

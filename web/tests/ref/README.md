---
id: openhandwrite-reference-tests-ref
title: "Referencias de Regressao — Saidas Congeladas do Port Python 3"
type: reference
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [regressao, fase-2, corpus, relatorios, port-python3, formatacao-float]
relations:
  depends_on: []
  related_to: []
  supersedes: []
---

# Referencias de Regressao

## ⚠️ ISTO E REGRESSAO, NAO EQUIVALENCIA

**Estes arquivos foram gerados pelo PORT PYTHON 3 (`web/markwrite_core/`), rodando
neste repositorio, em 2026-07-31. NAO foram gerados pelo MarkWrite desktop
Python 2.7 (`src/markwrite/`).**

O que eles provam e o que nao provam:

| Provam | Nao provam |
| --- | --- |
| Que o port continua produzindo exatamente a mesma saida que produzia hoje. Qualquer refactor que mude um valor, uma coluna ou uma linha faz o teste falhar. | Que os numeros do port batem com os numeros do desktop Python 2. Isso e **Fase 3**, contra o oraculo `distribution/MarkWrite/parsing_sandbox/input/5101_New.txt`. |

Ninguem deve citar estes arquivos como evidencia de paridade com o desktop.
Enquanto a Fase 3 nao rodar, a paridade numerica port-vs-desktop e **nao
verificada**.

## Divergencia conhecida e deliberada com o desktop

Estas referencias **ja incorporam a correcao dos 3 bugs de segmentacao**
(`markwrite_core/segment.py`, commit no working tree apos `67d7850`):

1. `contains(tag=...)` — comparacao errada, respondia `False` para todo segmento.
2. `contains(position=...)` — levantava `ValueError`; e casava X e Y de forma
   independente, aceitando um ponto que nao existe.
3. `getLeveledSegments()` — vazava segmentos de fora da sub-arvore consultada,
   visivel a partir do nivel 2.

Logo, **no Relatorio de Segmentos estas referencias divergem do desktop por
construcao**. A divergencia e a correcao, nao um defeito. Na Fase 3 os bugs
precisam ser repostos por monkeypatch (sem tocar no working tree) para comparar
com o desktop em condicoes iguais.

Nota de escopo medido: sobre **este** corpus a diferenca observada e zero. Dos
43 relatorios de segmentos, 42 tem so o cabecalho e 1 (`session.txyp`) tem 2
linhas de dados — segmento so nasce automaticamente de `trial_boundaries`, e
TXYP/EPTXYP/XML praticamente nao tem trial. Os fixes so sao alcancaveis por API
direta e a partir do nivel 2 da arvore.

## Regeneracao de 2026-07-31 — formatacao de float

As referencias foram **regeradas** depois da correcao de
`markwrite_core/reports/__init__.py` (`_float_como_no_py2`). Motivo: o formato
vazio de float (`u"{}"`, o padrao de coluna) mudou de significado entre o
Python 2.7 (`str(x)`, 12 digitos significativos) e o Python 3.2+ (`repr(x)`,
ate 17 digitos). O port estava alongando toda coluna float sem formato proprio.

Escopo real da mudanca sobre este corpus: **1 arquivo de 86**,
`segmentos/Segment_Level_Report_session.txt`, unica referencia com linhas de
dados de segmento. Os outros 85 sao byte a byte identicos aos de antes.

```
- session	2	...	11.419999999999998	21.342	9.922	977	1828	1051	0	6.825700000000001	20.4145
+ session	2	...	11.42	21.342	9.922	977	1828	1051	0	6.8257	20.4145
```

Os relatorios de amostras nao mudaram porque a unica coluna float deles
(`time`) ja declarava `formating={'time': u'{:.3f}'}`, e nenhum arquivo
TXYP/EPTXYP/XML deste corpus tem variavel de condicao float. Em HDF5 (Fase 4)
a mudanca aparece em toda linha: medido em `builder_exp_example.hdf5`,
`DV_TRIAL_START` volta a sair como `45.321225498` (12 digitos) em vez do
`45.3212254980...` alongado que o port produzia.

## Conteudo

43 arquivos de entrada, 43 relatorios por tipo, 86 arquivos no total (19 MB).

| Formato | Entradas | Origem |
| --- | --- | --- |
| TXYP | 19 | `distribution/MarkWrite/test_data/TXYP/` |
| EPTXYP | 7 | `distribution/MarkWrite/test_data/EPTXYP/` |
| XML | 17 | `distribution/MarkWrite/test_data/XML/` (raiz, `complete/`, `with_gaps/`) |

O plano estimava 44 entradas; o numero real e **43**. A diferenca e
`XML/66.txt`, que esta na pasta mas nao tem extensao que o
`MarkWriteProject` saiba abrir, entao o `lote` nao o processa.

Os 3 arquivos de `test_data/HDF5/` ficam **fora** desta rede: sao Fase 4, e dois
deles exigem `--cond-inicio`/`--cond-fim` para abrir.

| Pasta | Relatorio | Tamanho |
| --- | --- | --- |
| `amostras/` | `PenSampleReportExporter` — uma linha por amostra de caneta | 19 MB |
| `segmentos/` | `SegmentLevelReportExporter` — uma linha por segmento | 172 KB |

## Como foram geradas

```sh
cd web
for t in amostras segmentos; do
  for f in TXYP EPTXYP XML; do
    .venv/bin/python -m markwrite_core.cli lote \
      ../distribution/MarkWrite/test_data/$f --saida tests/ref/$t --tipo $t
  done
done
```

Ambiente: Python 3.13.7, `web/.venv` (numpy<2, scipy, tables, pytest).
Opcoes de relatorio: todas no padrao (`--ordem-colunas embutida`, sem
`--cond-inicio`/`--cond-fim`).

## Como sao verificadas

```sh
cd web && .venv/bin/python -m pytest tests/test_regressao.py -q
```

44 testes (43 arquivos + a contagem), ~9 s. A comparacao e **binaria**, byte a
byte — modo texto traduziria `\r\n` para `\n` e esconderia uma mudanca de
fim-de-linha. Em caso de divergencia o teste imprime a **primeira linha
divergente** e o numero dela, nao o diff inteiro. Referencia ausente **falha**
com o caminho que faltou; nunca pula em silencio.

## Como atualizar

**So depois de decidir que a mudanca de saida e intencional.** Rode o bloco de
geracao acima, confira o `git diff` linha a linha e registre no commit **por que**
a saida mudou. Regenerar para "fazer o teste passar" anula a rede inteira.

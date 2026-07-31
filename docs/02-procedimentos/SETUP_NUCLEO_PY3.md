---
id: ohw-procedure-setup-nucleo-py3
title: "Procedimento — Instalar e Rodar o Núcleo Python 3"
type: procedure
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [setup, cli, pytest, python3, venv]
relations:
  depends_on: ["[[01-arquitetura/ARQUITETURA_WEB]]"]
  related_to: ["[[03-referencia/DECISOES_PORT]]"]
  supersedes: []
---

# Instalar e rodar o núcleo Python 3

Requer Python >= 3.11.

## Instalação

```bash
cd web
python3 -m venv .venv
.venv/bin/pip install -e .
```

Dependências pinadas em `web/pyproject.toml`: `numpy<2`, `scipy`, `tables`, `pytest`.

O pin de `numpy<2` está documentado com um comentário `ponytail:` no próprio arquivo — ele neutraliza
`np.int`, `np.in1d` e `percentile(interpolation=)` de uma vez. Destravar só quando os quatro pontos
estiverem migrados e o oráculo da Fase 3 estiver verde.

## Verificar que o núcleo é mesmo headless

```bash
cd web
.venv/bin/python -c "import markwrite_core.project; print('IMPORT OK')"
.venv/bin/python -X importtime -c "import markwrite_core.project" 2>&1 | grep -ci qt   # tem que ser 0
```

## Resumo de um arquivo

```bash
cd web
.venv/bin/python -m markwrite_core.cli resumo ../distribution/MarkWrite/test_data/TXYP/02_Kind.txyp
```

Saída:

```
amostras:        1027
series:          6
runs:            3
strokes:         23
trials:          0
timebase_offset: 2.73
```

### Arquivos HDF5 com variáveis de condição ambíguas

Quando o filtro automático encontra mais de um candidato a variável de início ou fim, o CLI recusa
escolher e lista os candidatos:

```
Erro: Nao foi possivel escolher 'Start Time Variable' automaticamente.
Candidatos: ['DV_INST_START', 'DV_GO_START', 'DV_STOP_START'].
Dica: informe --cond-inicio e --cond-fim.
```

Informe explicitamente:

```bash
.venv/bin/python -m markwrite_core.cli resumo \
  ../distribution/MarkWrite/test_data/HDF5/python_exp_template.hdf5 \
  --cond-inicio DV_INST_START --cond-fim DV_STOP_START
```

No desktop esse ponto era um diálogo Qt. Sem GUI, escolher o primeiro de N candidatos seria um chute
silencioso sobre qual intervalo de tempo define o ensaio — daí o erro explícito.

## Testes

```bash
cd web
.venv/bin/python -m pytest -q tests/
```

Dois testes de fumaça: um verifica que o pacote importa sem Qt e que o pipeline completo produz
`series/run/stroke_boundaries` não vazios com `time[0] == 0.0`; o outro abre dois arquivos no mesmo
processo e trava a correção do contador de ids de segmento (ver [[03-referencia/DECISOES_PORT]]).

## Cobertura de formatos verificada

| Arquivo | Amostras |
|---|---|
| `TXYP/02_Kind.txyp` | 1.027 |
| `EPTXYP/98.tab.eptxyp` | 45.659 |
| `XML/66.xml` | 10.655 |
| `HDF5/builder_exp_example.hdf5` | 27.831 |
| `HDF5/testwintab_drawing.hdf5` | 30.997 |
| `HDF5/python_exp_template.hdf5` | 28.793 (exige `--cond-inicio`/`--cond-fim`) |

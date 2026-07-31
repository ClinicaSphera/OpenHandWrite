---
id: ohw-index-home
title: "OpenHandWrite Web — Mapa de Navegação"
type: index
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [openhandwrite, markwrite, port-web, pt-br]
relations:
  depends_on: []
  related_to:
    - "[[01-arquitetura/ARQUITETURA_WEB]]"
    - "[[02-procedimentos/SETUP_NUCLEO_PY3]]"
    - "[[03-referencia/DECISOES_PORT]]"
  supersedes: []
---

# OpenHandWrite Web

Port do [MarkWrite](https://github.com/isolver/OpenHandWrite/wiki/MarkWrite-Walkthrough) — hoje uma
aplicação desktop Python 2.7 + PyQt4 restrita ao Windows — para uma aplicação web com interface em
português do Brasil.

## Navegação

| Documento | Tipo | Conteúdo |
|---|---|---|
| [[01-arquitetura/ARQUITETURA_WEB\|Arquitetura Web]] | `concept` | Decisão de arquitetura, as 7 fases e por que Pyodide foi descartado |
| [[02-procedimentos/SETUP_NUCLEO_PY3\|Setup do Núcleo Py3]] | `procedure` | Instalar, rodar o CLI e os testes |
| [[02-procedimentos/GERAR_RELATORIOS\|Gerar Relatórios]] | `procedure` | Relatório avulso, lote sobre o corpus e a rede de regressão |
| [[03-referencia/DECISOES_PORT\|Decisões do Port]] | `reference` | Divergências deliberadas em relação ao desktop e sua justificativa |

## Estado das fases

| Fase | Título | Estado |
|---|---|---|
| 1 | Núcleo Python 3 headless, sem Qt | ✅ concluída |
| 2 | Relatórios + CLI em lote + regressão congelada | ✅ concluída |
| 3 | Fidelidade numérica contra o oráculo do desktop | pendente |
| 4 | HDF5 ioHub: poda de trials e contrato de ingestão | parcialmente antecipada na Fase 1 |
| 5 | Persistência `.mwz` + API HTTP de leitura | pendente |
| 6 | Interface pt-BR: 3 vistas sincronizadas + i18n | pendente |
| 7 | Segmentação, relatórios e configurações na interface | pendente |
| 8 | Atalhos de teclado de navegação | pendente |

## Layout do repositório

```
src/           legado Python 2.7 + PyQt4 — INTOCADO, referência de comparação
distribution/  corpus de dados (47 arquivos), oráculos numéricos e prior art
web/           todo o código novo
docs/          esta documentação
```

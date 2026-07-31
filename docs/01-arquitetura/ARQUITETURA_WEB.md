---
id: ohw-concept-arquitetura-web
title: "Arquitetura — Port Web do MarkWrite em pt-BR"
type: concept
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [arquitetura, port-web, python3, fastapi, canvas, i18n]
relations:
  depends_on: []
  related_to:
    - "[[02-procedimentos/SETUP_NUCLEO_PY3]]"
    - "[[03-referencia/DECISOES_PORT]]"
  supersedes: []
---

# Arquitetura — Port Web do MarkWrite

## Decisão

**Núcleo Python 3 headless reaproveitado + API HTTP fina + front em Canvas 2D**, entregue em fatias
verticais onde cada fase deixa o repositório funcional.

A decisão saiu de três propostas independentes avaliadas por um painel de três juízes com lentes
distintas (viabilidade técnica, esforço/retrabalho, fidelidade científica). Vencedora unânime, 8,5/10
contra 7,0 e 6,5.

## O que foi descartado, e por quê

**Pyodide (rodar o núcleo no navegador, sem servidor).** Não economiza uma linha de interface — a UI
teria que ser escrita do mesmo jeito — e tira o controle sobre a versão do `scipy`, que é justamente
a biblioteca que produz os números publicáveis. `pytables` também não existe no Pyodide, o que
forçaria reescrever a leitura de HDF5.

**WebGL.** O maior arquivo real do corpus é `distribution/MarkWrite/test_data/EPTXYP/98.tab.eptxyp`,
com 45.659 amostras. Canvas 2D desenha isso com folga.

**Reescrever os algoritmos em TypeScript.** O valor científico do projeto está exatamente nesses
~700 linhas de `sigproc/`. Reescrever é assumir risco numérico sem ganho.

## Camadas

```
web/markwrite_core/     domínio puro — numpy/scipy/pytables, zero Qt, zero texto para humano
web/api/                FastAPI fino (Fase 5)
web/frontend/           SPA Canvas 2D + i18n pt-BR (Fase 6)
```

### Regra de i18n

O núcleo **nunca** devolve texto para humano. Devolve códigos estáveis em maiúsculas
(`TAXA_AMOSTRAGEM_INFERIDA`, `FILTRO_BUTTER_FALHOU`, `SEM_MINIMOS_DETECTADOS`). Quem traduz é a
camada de apresentação. Isso mantém o núcleo testável por igualdade e a tradução fora do caminho
crítico dos números.

Foram catalogadas **272 strings visíveis** do desktop, com tradução pt-BR proposta e `file:line` de
origem — a maior concentração está nos 24 nomes de atalho de teclado e nas 4 colunas do relatório de
amostras.

## Por que o núcleo headless veio primeiro

É a fatia que carrega o risco irrecuperável. Se o pipeline `Series → Runs → Strokes` não reproduzir
os números do desktop, nenhuma quantidade de interface salva o projeto. A Fase 1 provou que ele roda
sem Qt e produz números para os 5 formatos de entrada; as Fases 2 e 3 provam que são os números
*certos*.

Ver [[03-referencia/DECISOES_PORT]] para as divergências deliberadas em relação ao desktop.

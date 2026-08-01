---
type: "design-overview"
title: "ClinicaSphera Grafo — Visão Geral e Decisões"
description: "Contexto, decisões de produto e requisitos da ferramenta moderna de avaliação grafomotora derivada do OpenHandWrite."
tags: [okf, grafo, design, clinicasphera]
timestamp: 2026-07-31T00:00:00Z
---

# ClinicaSphera Grafo — Visão Geral

Plataforma clínica de **avaliação grafomotora** para tablets e celulares modernos, derivada conceitualmente do OpenHandWrite (GetWrite + MarkWrite). Captura o movimento da caneta/dedo durante tarefas de escrita, processa o sinal (velocidade, strokes, pausas) e produz relatórios interpretáveis pelo profissional de saúde.

## Decisões de produto (brainstorming 2026-07-31)

| Decisão | Escolha |
|---|---|
| Propósito | Avaliação clínica (não pesquisa) — o app **mede e reporta, não diagnostica** |
| Hardware | Misto adaptativo: stylus quando disponível, dedo como fallback; capacidades do dispositivo detectadas e registradas por sessão |
| Públicos | Crianças (triagem grafomotora, TO/fono) **e** adultos/idosos (neurológico: Parkinson, tremor, micrografia) — protocolos distintos |
| Profundidade de análise | Pipeline automático **+ segmentação manual** em árvore (nível MarkWrite) |
| Topologia | Offline-first: tablet autônomo, sincronização quando houver rede; revisão no tablet **e** no navegador desktop |
| Contexto | Greenfield sob o guarda-chuva ClinicaSphera — inclui backend, pacientes e consentimento próprios |
| Abordagem técnica | Monorepo TypeScript, web-first (PWA única) — ver [architecture.md](./architecture.md) |

## O que herda do OpenHandWrite

A análise detalhada do código original (sessão de 2026-07-31) identificou o núcleo científico a preservar:

1. **Amostra rica**: tempo (relógio monotônico), x, y, pressão, tilt, estados (enter/hover/press) — incluindo o traço com **pressão zero** (caneta no ar), que revela planejamento cognitivo.
2. **Pipeline em 3 níveis**: Series (lacunas temporais) → Runs (contato contínuo) → Strokes (mínimos de velocidade + curvatura, limiar de 40° de mudança de direção; classificação movimento/pausa).
3. **Filtragem** Savitzky-Golay (sem defasagem) e Butterworth 5/10 Hz para o parser.
4. **Anotação manual** como árvore estrita de contenção temporal (aninha livre; irmãos não se sobrepõem).
5. **Métricas de pesquisa**: tempo no papel/no ar/fora de alcance, pausa anterior ao segmento, comprimento de traço no papel e no ar, histograma de pausas por faixa (50 ms–240 s).
6. **Princípio de dados**: bruto imutável; derivado sempre recomputável com outros parâmetros.

Correção deliberada de uma limitação do original: a segmentação manual referencia **intervalos de tempo**, nunca índices nem um `segment_id` escalar por amostra.

## Requisitos não funcionais

- **Idioma: português (pt-BR) em todo o produto** — decisão do usuário (2026-07-31): interface da PWA, relatórios (PDF e export), nomes de tarefas/protocolos, mensagens de erro ao usuário e documentação. Commits e comentários de código também em português; identificadores de código permanecem em inglês.

- **Nunca perder dado de sessão** — persistência incremental durante a captura; anomalias viram eventos registrados, não falhas.
- **LGPD desde o início** — dados de saúde, inclusive de menores: criptografia em repouso, consentimento registrado, residência de dados no Brasil.
- **Honestidade de capacidade** — métricas dependentes de pressão/hover/tilt são omitidas (e declaradas como indisponíveis) quando o hardware não as fornece; nunca exibir zero como se fosse medida.
- **Validação numérica** — o motor de análise é validado por regressão contra as saídas do MarkWrite original sobre `distribution/MarkWrite/test_data/`.

## Documentos do design

- [Arquitetura](./architecture.md)
- [Modelo de dados](./data-model.md)
- [Protocolos clínicos e relatórios](./protocols-reports.md)
- [Fases de implementação, erros e testes](./implementation-phases.md)

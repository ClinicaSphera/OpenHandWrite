---
type: "data-model-spec"
title: "ClinicaSphera Grafo — Modelo de Dados"
description: "SampleData, SessionRecording, AnalysisResult, segmentação manual por intervalos de tempo e entidades clínicas."
tags: [okf, grafo, modelo-de-dados]
timestamp: 2026-07-31T00:00:00Z
---

# Modelo de dados

## Amostras (`SampleData`)

Colunas em arrays tipados paralelos (estilo do `pendata` original):

```ts
interface SampleData {
  time: Float64Array;      // segundos, relógio monotônico (performance.now), t0 = início da tarefa
  x: Float64Array;         // px CSS × devicePixelRatio (coordenada física da tela)
  y: Float64Array;
  pressure: Float32Array;  // 0..1 normalizada (Pointer Events); 0 = hover
  tiltX: Int8Array;        // graus, -90..90 (0 se não suportado)
  tiltY: Int8Array;
  state: Uint8Array;       // bitmask: FIRST_ENTER|FIRST_HOVER|HOVERING|FIRST_PRESS|PRESSED
}
```

Diferenças conscientes vs. o original: pressão já normalizada 0–1; coordenadas em px físicos com `pxPorCm` nos metadados (para as métricas em cm do parser de strokes; obtido por calibração única por aparelho — régua na tela na primeira configuração — com fallback para estimativa via API de tela); sem eixo z — hover é `pressure === 0` com stylus presente.

## `SessionRecording` (bruto, imutável após finalizada)

```
SessionRecording
├── deviceCapabilities   # pointerType, temPressao, temTilt, temHover, taxaHzMedida,
│                        # pxPorCm, userAgent, resolução — por sessão, imutável
├── protocol             # id + versão do protocolo aplicado (ex.: infantil-v1)
├── tasks[]              # uma por tarefa executada (equivale a um trial do original)
│   ├── taskId           # ex.: "copia-frase", "espiral", "assinatura"
│   ├── timeline[]       # eventos com timestamp: onset de estímulo, instrução, fim
│   └── samples          # SampleData da tarefa
└── events[]             # pausas da sessão, trocas stylus↔dedo, anomalias de captura
```

Os três estados do experimento original (INST → GO → STOP) viram a `timeline` da tarefa — preserva *quando o estímulo apareceu* e *quando a escrita valeu*, para latência de início.

## `AnalysisResult` (derivado, recomputável)

```
AnalysisResult
├── params               # thresholds do parser (dalpha 40°, vel mín 0.5 cm/s, ...) + versão do core
├── filtered / velocity  # séries derivadas
├── series[], runs[], strokes[]   # fronteiras automáticas (intervalos de tempo)
└── metrics              # por tarefa: durações press/hover/ar, pausas por faixa,
                         # comprimento de traço, velocidade média/pico, nº strokes...
```

## Segmentação manual

Árvore estrita de contenção (regra do MarkWrite: aninhamento livre; irmãos não se sobrepõem). Cada segmento:

```ts
{ id, parentId, label, tStart, tEnd, locked }
```

**Intervalos de tempo, nunca índices** — a associação amostra↔segmento é derivada por consulta de intervalo; reprocessar ou reparametrizar jamais corrompe a marcação. Tarefas viram segmentos de nível 1 travados (como os Trials do original). Labels sugeridos por protocolo (palavra, letra, sílaba...), lista configurável.

## Entidades clínicas (backend)

```
Patient (demografia mínima + consentimento LGPD)
└── Assessment (paciente, profissional, protocolo, data)
    └── SessionRecording (1+)
        ├── AnalysisResult
        ├── ManualSegmentation
        └── Report
```

Sincronização offline-first: `SessionRecording` é upload-only (imutável ⇒ sem conflito); segmentação manual usa last-write-wins com aviso — na prática, um único profissional revisa cada avaliação.

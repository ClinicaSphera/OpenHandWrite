---
type: "architecture-spec"
title: "ClinicaSphera Grafo — Arquitetura"
description: "Monorepo TypeScript web-first: core de análise puro, módulo de captura, PWA única (tablet + desktop) e backend fino."
tags: [okf, grafo, arquitetura, typescript, pwa]
timestamp: 2026-07-31T00:00:00Z
---

# Arquitetura

Abordagem escolhida: **monorepo TypeScript, web-first (PWA)** — uma única base de código serve captura no tablet e revisão no desktop, com o motor de análise compartilhado entre navegador e servidor.

Alternativas descartadas: Flutter + web separada (duas linguagens ⇒ motor duplicado ou Rust/WASM, custo alto); nativo Swift/Kotlin + web + core Rust (fidelidade máxima, mas desproporcional para triagem clínica).

## Pacotes

```
clinicasphera-grafo/
├── packages/
│   ├── core/        # Motor de análise — TS puro, zero dependência de DOM
│   ├── capture/     # Pointer Events → SessionRecording
│   ├── app/         # PWA única (tablet + desktop)
│   └── server/      # Sync, contas, pacientes, PDF em lote
└── docs/
```

### `core` — motor de análise

Porta fiel dos algoritmos do MarkWrite: estados de amostra, Series/Runs, Savitzky-Golay, Butterworth 5/10 Hz, parser de strokes por velocidade+curvatura, árvore de segmentos, métricas. Funções puras sobre arrays tipados (`Float64Array`); sem I/O, sem UI. Roda idêntico no navegador (tablet e desktop) e no Node do servidor. Inclui importador `.txyp` usado apenas para validação de regressão contra o original.

### `capture` — única camada dependente de plataforma

Escuta Pointer Events, drena `getCoalescedEvents()` (recupera a taxa nativa do digitalizador, ex.: 240 Hz do Apple Pencil), detecta capacidades do dispositivo (pressão, tilt, hover, taxa real medida) e produz uma [SessionRecording](./data-model.md) — bruto imutável + metadados + estrutura de tarefas.

### `app` — PWA responsiva

- **Modo aplicação** (tablet): profissional conduz o protocolo; paciente escreve em tela cheia.
- **Modo revisão** (desktop ou tablet): replay temporal do traço, gráficos de velocidade/pausas, editor de segmentação (atalhos de teclado no desktop — navegação por stroke/run/series herdada do MarkWrite; gestos no tablet), geração de relatórios.
- **Offline-first**: IndexedDB + service worker; fila de sincronização em background.

### `server` — backend fino

Node/TS sobre um BaaS (Firebase ou Supabase — decisão adiada para a Fase 5). Autenticação, pacientes, armazenamento de sessões, relatórios em lote. LGPD: criptografia em repouso, consentimento registrado, residência de dados no Brasil.

## Fluxo de dados

```
Captura (tablet) → SessionRecording (bruto, imutável)
                 → core: filtros → velocidades → series/runs/strokes
                 → AnalysisResult + segmentação manual (camadas derivadas, separadas)
                 → Relatório (tablet ou desktop) + sync com servidor
```

Princípio herdado do formato `.mwp` do original: o bruto é a fonte de verdade; todo derivado é recomputável com outros parâmetros sem perda. A segmentação manual referencia intervalos de tempo e sobrevive a reprocessamentos.

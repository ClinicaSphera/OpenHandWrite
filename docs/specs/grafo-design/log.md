# Log

## 2026-07-31

- **Update** — Plano de implementação da Fase 1 (`plans/2026-07-31-fase1-core.md`): 13 tarefas TDD para o pacote `core` (estados, linalg, Savitzky-Golay, Butterworth, filtfilt, detectPeaks, computeStates, txyp, series/runs, parser de strokes, árvore de segmentos, métricas, pipeline `analyze` com regressão em dados reais). Goldens gerados com scipy 1.18.0 (`plans/goldens.py`). Nota de licença: implementação a partir das descrições de algoritmo (MarkWrite é GPLv3); `detect_peaks` portado do original MIT com atribuição.

- **Creation** — Bundle de design criado após sessão de brainstorming: análise profunda do OpenHandWrite (GetWrite + MarkWrite), decisões de produto (clínico, hardware misto adaptativo, dois públicos, segmentação manual, offline-first, greenfield) e escolha da Abordagem A (monorepo TypeScript web-first). Documentos: overview, architecture, data-model, protocols-reports, implementation-phases.

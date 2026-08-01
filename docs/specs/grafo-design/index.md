# ClinicaSphera Grafo — Design

Bundle OKF com o design aprovado da ferramenta moderna de avaliação grafomotora (derivada do OpenHandWrite).

## Documentos

- [Visão geral e decisões](./overview.md) — contexto, decisões de produto, herança do OpenHandWrite, requisitos não funcionais.
- [Arquitetura](./architecture.md) — monorepo TypeScript web-first: core, capture, app (PWA), server.
- [Modelo de dados](./data-model.md) — SampleData, SessionRecording, AnalysisResult, segmentação por intervalos, entidades clínicas.
- [Protocolos clínicos e relatórios](./protocols-reports.md) — protocolos JSON versionados, v1 infantil e neurológico, três saídas de relatório.
- [Fases, erros e testes](./implementation-phases.md) — 6 fases, tratamento de erros, estratégia de testes.

## Planos de implementação

- [Fase 1 — pacote core](./plans/2026-07-31-fase1-core.md) — plano TDD tarefa a tarefa do motor de análise ([goldens.py](./plans/goldens.py) gera os valores de referência scipy).

## Histórico

- [log.md](./log.md)

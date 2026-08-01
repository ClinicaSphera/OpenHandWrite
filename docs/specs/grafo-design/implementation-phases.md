---
type: "implementation-plan"
title: "ClinicaSphera Grafo — Fases, Erros e Testes"
description: "Decomposição em 6 fases (um spec/plano por fase), estratégia de tratamento de erros e de testes."
tags: [okf, grafo, fases, testes]
timestamp: 2026-07-31T00:00:00Z
---

# Fases de implementação

Cada fase gera seu próprio spec → plano → implementação. A ordem enfrenta o maior risco técnico primeiro (fidelidade do algoritmo e da captura) e entrega valor clínico ponta-a-ponta na Fase 4; a UI mais cara (Fase 6) vem por último, com o modelo de dados já provado.

1. **`core` (motor de análise)** — porta dos algoritmos do MarkWrite em TS puro: estados de amostra, Series/Runs, Savitzky-Golay, Butterworth, parser velocidade+curvatura, métricas. Importador `.txyp` para regressão numérica contra `distribution/MarkWrite/test_data/` do original.
2. **`capture` + app mínimo** — Pointer Events, coalesced, detecção de capacidades, medição da taxa real, persistência em IndexedDB, tarefa livre ("rabisco") para validar captura em aparelhos reais. **Gate de risco**: só avança quando a captura provar qualidade.
3. **Protocolos + fluxo de avaliação no tablet** — motor de protocolos JSON, protocolos v1, fluxo do aplicador (paciente-código → tarefas → finalizar). Dados locais, sem backend.
4. **Revisão e relatórios** — replay do traço, gráficos de velocidade/pausas, relatório resumo em PDF. Primeiro valor clínico completo.
5. **Backend + pacientes + sync** — escolha do BaaS (Firebase ou Supabase), autenticação, cadastro com consentimento LGPD, sincronização offline-first, evolução entre avaliações.
6. **Editor de segmentação manual** — seleção de intervalos com navegação por stroke/run/series (teclado no desktop, gestos no tablet), árvore de segmentos, relatório detalhado por segmento.

# Tratamento de erros

Princípio: **nunca perder dado de sessão**.

- Escrita incremental em IndexedDB durante a captura (lotes de ~1 s) — queda do app/bateria perde no máximo o último lote.
- Anomalias viram `events` da sessão, não falhas: timestamps não-monotônicos (corrigidos como no original), queda da taxa de amostragem, troca dedo↔stylus no meio da tarefa, perda de foco da página. Tudo registrado e sinalizado no relatório.
- Sync: fila de upload com retry; bruto imutável ⇒ sem conflito; segmentação manual last-write-wins com aviso.
- Análise falhou (dados degenerados)? Sessão bruta permanece íntegra; relatório marca a tarefa como "não analisável"; a avaliação nunca aborta inteira.

# Testes

- **`core`**: regressão numérica contra saídas do MarkWrite original geradas de `test_data/` (mesmos strokes e fronteiras, tolerância definida); testes de propriedade para a árvore de segmentos (contenção estrita).
- **`capture`**: harness de replay — sessões de aparelhos reais como fixtures; simulação de perfis de dispositivo para a detecção de capacidades.
- **`app`**: Playwright para os fluxos completos (aplicar protocolo, revisar, gerar PDF), incluindo modo offline.
- **Validação em campo**: checklist por aparelho da clínica (taxa medida, pressão, hover) antes de liberar uso clínico.

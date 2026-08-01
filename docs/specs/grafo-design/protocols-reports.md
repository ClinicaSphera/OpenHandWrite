---
type: "product-spec"
title: "ClinicaSphera Grafo — Protocolos Clínicos e Relatórios"
description: "Protocolos como documentos JSON versionados; protocolos v1 infantil e neurológico; três saídas de relatório."
tags: [okf, grafo, protocolos, relatorios, clinica]
timestamp: 2026-07-31T00:00:00Z
---

# Protocolos clínicos e relatórios

## Protocolos como dados, não código

Um protocolo é um documento JSON versionado (equivalente moderno da planilha .xlsx de condições do GetWrite): sequência de tarefas, cada uma com estímulo (texto/imagem/áudio), instrução ao profissional, critério de término (tempo, botão "concluir" ou decisão do aplicador) e configuração de tela (área de escrita, pauta/linha-guia, espessura do traço visível). Novos protocolos não exigem alterar o app.

## Protocolos iniciais (v1 — conteúdo a validar com os profissionais da clínica antes do uso real)

### Infantil — triagem grafomotora
Tarefas: desenho de formas (círculo, cruz, losango), escrita do nome, cópia de letras/palavras, cópia de frase curta, alfabeto de memória.
Métricas de interesse: pausas entre letras/palavras, fluência (velocidade suave vs. picos), pressão média/variabilidade, tempo no papel vs. no ar, latência de início após o estímulo.

### Neurológico adulto
Tarefas: espiral de Arquimedes (2×), frase repetida 3× (sensível a micrografia progressiva), assinatura, sequência de loops ("elelel").
Métricas: amplitude do traço ao longo do tempo (micrografia), tremor (energia em 4–8 Hz sobre a velocidade), nº de strokes por unidade, razão pausa/movimento.

**Posição clínica**: o app mede e reporta; **não diagnostica**. A interpretação é do profissional. Faixas normativas ficam para o futuro, se a clínica construir base própria.

## Relatórios

Três saídas, todas geradas do mesmo [AnalysisResult](./data-model.md) + segmentação manual quando houver:

1. **Resumo da avaliação** (1–2 páginas, PDF): identificação, protocolo, imagem do traço por tarefa, tabela de métricas-chave, comparação com avaliações anteriores do paciente (evolução).
2. **Detalhado por segmento** (herdeiro do `DetailedSegmentReport` do original): por palavra/letra marcada — duração, pausa anterior, comprimento no papel/no ar, histograma de pausas por faixa. Disponível apenas com segmentação manual.
3. **Export de dados** (CSV/JSON): amostras brutas + derivadas, para pesquisa ou análise externa.

**Honestidade de capacidade**: métricas dependentes de hardware aparecem condicionalmente. Sem stylus, o relatório omite pressão/tilt/hover e declara "capturado com toque — métricas de pressão indisponíveis"; nunca exibe zero como se fosse dado.

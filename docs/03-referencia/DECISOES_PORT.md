---
id: ohw-reference-decisoes-port
title: "Referência — Decisões e Divergências do Port"
type: reference
status: active
owner: "Emerson Rocco"
last_reviewed: 2026-07-31
confidence: high
tags: [decisoes, py2-py3, bugs, paridade, relatorios]
relations:
  depends_on: ["[[01-arquitetura/ARQUITETURA_WEB]]"]
  related_to: ["[[02-procedimentos/SETUP_NUCLEO_PY3]]"]
  supersedes: []
---

# Decisões e divergências do port

Toda divergência deliberada em relação ao MarkWrite desktop, com justificativa. Referências de linha
apontam para o legado em `src/markwrite/markwrite/`.

## Decisões do responsável pelo projeto

| Tema | Decisão | Consequência |
|---|---|---|
| Ordem de colunas do Relatório de Amostras | Implementar **as duas** ordens, como opção na exportação | O app entregue tem duas versões que se sobrescrevem: `reports/sample.py:37-38` põe as condition variables por último; `distribution/MarkWrite/customreports.py:514` põe por primeiro — e é essa que vence em `mainwin.py:759`. Sem saber qual foi usada nos dados já publicados, oferecer as duas é mais barato agora do que como retrofit |
| Bugs de segmentação do original | **Corrigir** e documentar o delta | Ver seção abaixo |
| Projetos `.mwp` | **Não suportar** | Só formatos brutos (`.txyp`, `.eptxyp`, `.xml`, `.hdf5`) → formato novo `.mwz`. Elimina o Unpickler restrito e o risco de execução arbitrária de código por upload de pickle Python 2 |
| Atalhos de teclado | **Essenciais** — vira Fase 8 | São 25 no desktop (`gui/projectsettings.py:83-117`) e formam o fluxo real de navegação por stroke/run/series. A lógica de servidor já existe sem Qt em `project.py:413-605`. Ctrl+O, Ctrl+S, PgUp e PgDown colidem com o navegador e serão remapeados |

## Bugs do original: corrigir, não congelar

Três bugs confirmados afetam a saída dos relatórios. A decisão foi corrigi-los.

| Local | Bug |
|---|---|
| `segment.py:383` | `is` em vez de `==` na comparação de tag |
| `segment.py:376` | Precedência errada entre `==` e `&` |
| `segment.py:420-451` | `getLeveledSegments` coleta os filhos dos **irmãos** |

**Escopo do delta:** os três estão em `segment.py` e afetam apenas o **Relatório de Segmentos**. O
oráculo de fidelidade numérica da Fase 3 (`distribution/MarkWrite/parsing_sandbox/input/5101_New.txt`,
66.362 linhas) é um dump **por amostra** — `x_filtered`, `xy_velocity`, `xy_acceleration`, `status`,
`series_id`. A prova de equivalência numérica não é atingida por essas correções; o delta fica
isolado no relatório de segmentos e será medido contra dados reais na Fase 2.

## Fase 2 — os 3 bugs corrigidos, e o delta medido

Os três foram confirmados lendo o código e corrigidos. O delta na saída dos relatórios sobre o corpus
foi medido gerando o relatório antes e depois: **zero**. `diff -r` entre os 43 relatórios de antes e
os 43 de depois saiu vazio, e o mesmo para os HDF5 (com os bugs repostos por monkeypatch para gerar o
"antes").

Zero é o resultado correto, não erro de medição:

- 42 dos 43 relatórios de segmento do corpus têm **só o cabeçalho**. Segmento nasce automaticamente de
  `trial_boundaries` (`project.py:777-782`), e TXYP/EPTXYP/XML praticamente não têm trial
- As árvores do corpus têm no máximo **1 nível** (raiz + `TrialN`). O bug do `getLeveledSegments` só
  aparece a partir do nível 2
- `contains()` é chamado pelo relatório de amostras apenas com o kwarg `time`. Os ramos `tag` e
  `position` são inalcançáveis pelo CLI hoje

Onde os fixes **são** alcançáveis (API direta e árvore sintética), os números:

| Bug | Antes | Depois |
|---|---|---|
| `contains(tag=)` — `is` em vez de `==` sobre str montada em runtime | 0/4 segmentos `Trial1..4` reconheciam a própria tag | 4/4 |
| `contains(position=)` — `&` liga mais forte que `==`, virava comparação encadeada | `ValueError: truth value of an array...` | `True`/`False` corretos |
| `getLeveledSegments` | Numa sub-árvore, vazava um segmento de outro ramo; O(n²) por nível | Correto; 45,6× mais rápido em árvore de 1000 nós (0,0793s → 0,0017s) |

**Correção parcial da acusação original:** o `getLeveledSegments` chamado na **raiz** — o único jeito
como os dois chamadores reais o usam (`reports/segment.py:82` e `reports/sample.py:83`) — já produzia
o conjunto correto, porque a recursão visitava todos os irmãos e a lista deduplicava. O defeito real
era em sub-árvore e no custo. A correção é uma deleção: 12 linhas viram 3.

## Fase 2 — estado compartilhado eliminado

Revisão adversarial em três lentes encontrou cinco defeitos de severidade alta, todos da mesma
família: estado que sobrevive entre dois projetos no mesmo processo. Irrelevante num desktop que abre
um arquivo por vez, **fatal num servidor**.

| Onde | Era | Virou |
|---|---|---|
| `segment.py` — `id2obj`, `_nextid`, `_project`, `totalsegmentcount` | Atributos de classe, compartilhados por todos os projetos | `_EstadoDaArvore`, um objeto por árvore. `clear_lookup` e `_clearSegmentCache` deixaram de existir — não há mais nada global para limpar |
| `file_io.py` — `hdfFile`, `exp_condvars`, `condvars_names` | Atributos de classe; dois HDF5 no mesmo processo brigavam pelo handle | Por instância |
| `sigproc/parse_strokes.py` — `_dat`, resoluções | Dict de módulo, reatribuído por `parse_velocity_and_curvature` | Parâmetro |
| `reports/` — `cls.project` | Atributo de classe | Parâmetro |

Travado por `tests/test_estado_compartilhado.py`, com dois casos de 6 threads concorrentes.

**Verificação independente:** abrir `02_Kind.txyp` (1.027 amostras), depois
`testwintab_drawing.hdf5` (30.997), e reler o primeiro — raiz com id 0 nos dois, contagem de amostras
intacta.

### Formatação de float — mudança silenciosa de Py2 para Py3

`u'{}'.format(x)` sobre float valia `str(x)` no Python 2.7 (12 dígitos, `%g`), e passou a valer
`repr(x)` no Python 3.2+. O formatador padrão de coluna é exatamente `u"{}"`, então **toda coluna
float do relatório** mudaria de representação sem ninguém notar. Corrigido na raiz.

Ressalva registrada: a semântica do Python 2.7 foi deduzida da documentação, não verificada rodando
Python 2 — não há interpretador 2.7 nesta máquina. A Fase 3 confirma contra o oráculo.

### O que sobrou, deliberadamente

- `project.py:36` `_warning_count` continua global de módulo e nunca é reiniciado (severidade baixa)
- `SETTINGS` continua dict global mutável. Dois projetos com configurações diferentes no mesmo
  processo ainda se atrapalham — não estava nos achados, e é o próximo alvo quando a API multiusuário
  chegar
- O double-count de `totalsegmentcount` em `fromDict` (round-trip de 3 segmentos devolve 6) é
  idêntico ao legado e ficou como está

## Bugs de estado corrigidos na Fase 1

Vazavam entre arquivos abertos no mesmo processo — irrelevantes num app desktop que abre um arquivo
por vez, fatais num servidor.

- **`segment.py:91`**: `cls._id = 0` deveria ser `cls._nextid = 0`. `_id` não existe; o contador é
  `_nextid` (linha 35). Sem a correção os ids nunca reiniciam, e a regra "não segmentado ==
  `segment_id` 0" de `project.py:344` quebra a partir do segundo arquivo, porque ela depende de a raiz
  receber id 0 em `project.py:771`. Travado pelo teste `test_dois_arquivos_mesmo_processo`.
- **`segment.py:404`**: `getLevelCount(visitedlvls=[])` — argumento default mutável. Define quantas
  colunas `cat1.L*` o relatório emite.

## Correções fora do escopo py2→py3

Não são incompatibilidades de versão de linguagem, mas travam o código em qualquer runtime moderno:

- `tables.openFile` → `open_file` e `getNode` → `get_node` (API PyTables 2.x, removida na 3.x)
- `np.int` removido no numpy 1.24 — `sigproc/parse_strokes.py:140,144`
- `np.float`/`np.int` em `segment.py:_args2kwargs` → `np.floating`/`np.integer`
- **Terceiro dict mutado durante iteração**, não previsto no plano: `sigproc/parse_strokes.py:163`
  (`for dk in _dat.keys(): del _dat[dk]`). Mesma classe do `util.py:101`, e roda em **toda** detecção
  de stroke por velocidade e curvatura, que é o algoritmo default

## Comportamentos preservados por paridade

Deliberadamente **não** corrigidos, porque mudariam os números que a Fase 3 vai comparar:

- `file_io.py`: `.where(cond).next()` virou `next(...)` preservando a semântica exata do legado — o
  `Row` do PyTables é o próprio iterador, então ele consome a primeira linha e devolve a si mesmo. O
  consumo da primeira amostra e o `StopIteration` em arquivo vazio ficaram como estavam
- `sigproc/parse_strokes.py:188`: o `except:` nu de `butter_it` continua devolvendo o sinal **cru**
  quando o filtro Butterworth falha. É hoje o único canal que informa o pesquisador de que os dados
  não foram filtrados; passou a emitir o código `FILTRO_BUTTER_FALHOU` sem mudar o comportamento

## Remoções

- **`customreports.py` não é mais carregado.** `reports/__init__.py:362` fazia
  `importlib.import_module('customreports')` a partir do CWD — execução de código arbitrário. Os
  relatórios que ele define e que forem realmente usados viram relatórios registrados explicitamente
- **`SelectedTimePeriodItem`** (`project.py:41-153`, um `pg.LinearRegionItem`) e 9 das ~13
  propriedades marcadas "GUI App only". `createSegmentForTimePeriod` e `modified` estavam no mesmo
  bloco mas foram **mantidas**: `_createNewProject` chama a primeira para criar os segmentos de
  trial, que é caminho headless

## Default inválido corrigido

`stroke_detect_algorithm` vale `'S/N Velocity Peak Diff'` em `gui/projectsettings.py:74` — valor que
não está na lista `values` da própria entrada. O pyqtgraph descartava o default inválido e coagia
para o primeiro item; `project.py:1185` só compara com `'xy_velocity&curvature'`, o que corrobora.
Sem GUI não há quem faça a coerção, então o valor efetivo ficou explícito em
`web/markwrite_core/settings.py`.

Também: `device_spatial_resolution = 100.0` (valor da GUI), e **não** `100.0/3.0` de
`distribution/MarkWrite/parsing_sandbox/settings.py`. A divergência entre os dois arquivos está
registrada em comentário inline.

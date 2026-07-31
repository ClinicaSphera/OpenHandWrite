# -*- coding: utf-8 -*-
"""Checagem dos relatorios: ordem das colunas, padding, sanitizacao e erros.

O projeto usado na maior parte dos testes e um dublê minimo: os relatorios so
enxergam pendata, segmenttree, trial_cond_vars e getTrialConditionsForSample.
No fim ha uma passada com um arquivo real do corpus.

    pytest web/tests/test_reports.py
"""
import os
import sys

import numpy as np
import pytest

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WEB not in sys.path:
    sys.path.insert(0, WEB)

from markwrite_core.reports.sample import PenSampleReportExporter
from markwrite_core.reports.segment import SegmentLevelReportExporter

CORPUS = os.path.join(os.path.dirname(WEB), 'distribution', 'MarkWrite',
                      'test_data', 'TXYP')
TXYP = os.path.join(CORPUS, '05_Mutter.txyp')

PENDATA_DTYPE = [('time', 'f8'), ('x', 'i4'), ('y', 'i4'),
                 ('pressure', 'i4'), ('state', 'u1')]
CONDVARS = np.array([(u'cv', 7)], dtype=[('cond1', 'U8'), ('cond2', 'i4')])


class _SegmentoFake(object):
    def __init__(self, nome, t0, t1):
        self.name = nome
        self._t0, self._t1 = t0, t1

    def contains(self, time=None):
        return self._t0 <= time <= self._t1


class _ArvoreFake(object):
    def __init__(self, niveis):
        self.name = u'arquivo.txyp'
        self._niveis = niveis

    def getLevelCount(self):
        return len(self._niveis)

    def getLeveledSegments(self):
        return self._niveis


class _ProjetoFake(object):
    name = u'proj'

    def __init__(self, niveis, com_condicoes=False):
        self.pendata = np.array([(0.0, 1, 2, 10, 0), (1.0, 3, 4, 20, 0)],
                                dtype=PENDATA_DTYPE)
        self.segmenttree = _ArvoreFake(niveis)
        self.trial_cond_vars = CONDVARS if com_condicoes else []

    def getTrialConditionsForSample(self, sample):
        return [u'cv', 7]


def _linhas(projeto, config=None):
    """Roda o gerador e devolve as linhas ja quebradas em colunas."""
    brutas = list(PenSampleReportExporter.linhas(projeto, config))
    assert all(l.endswith(u'\n') for l in brutas)
    return [l[:-1].split(u'\t') for l in brutas]


def test_ordem_das_colunas():
    """As duas ordens tem as mesmas colunas; muda so onde entra a condicao."""
    projeto = _ProjetoFake({1: [_SegmentoFake(u'seg', 0.0, 9.0)]},
                           com_condicoes=True)

    embutida = _linhas(projeto)
    custom = _linhas(projeto, {'ordem_colunas': 'customreports'})

    assert embutida[0][-2:] == [u'cond1', u'cond2']
    assert custom[0][:2] == [u'cond1', u'cond2']
    assert sorted(embutida[0]) == sorted(custom[0])

    # Valores acompanham o cabecalho.
    assert embutida[1][-2:] == [u'cv', u'7']
    assert custom[1][:2] == [u'cv', u'7']
    # Uma linha por amostra, alem do cabecalho.
    assert len(embutida) == len(custom) == 3


def test_linha_curta_e_completada():
    """Amostra sem segmento no nivel 2 corta a linha; o padding recompoe.

    Trava tambem o desalinhamento do issue #225, mantido de proposito na ordem
    'embutida' por paridade com o desktop: la os valores de condicao caem na
    coluna cat1.L2. Na ordem 'customreports' isso nao acontece.
    """
    niveis = {1: [_SegmentoFake(u'seg', 0.0, 9.0)],
              2: [_SegmentoFake(u'sub', 100.0, 200.0)]}
    projeto = _ProjetoFake(niveis, com_condicoes=True)

    colunas = PenSampleReportExporter.columnnames(projeto, {})
    assert colunas[-3:] == [u'cat1.L2', u'cond1', u'cond2']

    embutida = _linhas(projeto)
    assert all(len(l) == len(colunas) for l in embutida)
    # cat1.L2 recebeu o valor de cond1: e o bug de alinhamento preservado.
    assert embutida[1][-3:] == [u'cv', u'7', u'']

    custom = _linhas(projeto, {'ordem_colunas': 'customreports'})
    assert all(len(l) == len(colunas) for l in custom)
    assert custom[1][:2] == [u'cv', u'7']
    assert custom[1][-1] == u''


def test_ordem_invalida():
    projeto = _ProjetoFake({1: []}, com_condicoes=True)
    with pytest.raises(ValueError):
        list(PenSampleReportExporter.linhas(projeto,
                                            {'ordem_colunas': 'inexistente'}))


def test_sanitiza_tab_e_quebra_de_linha():
    """Nome de segmento com TAB/LF nao pode criar coluna nem linha extra."""
    niveis = {1: [_SegmentoFake(u'a\tb\nc\rd', 0.0, 9.0)]}
    projeto = _ProjetoFake(niveis)

    brutas = list(PenSampleReportExporter.linhas(projeto))
    assert len(brutas) == 3
    assert all(l.count(u'\n') == 1 for l in brutas)
    assert brutas[1].split(u'\t')[-1] == u'a#b#c#d\n'


def test_erro_no_relatorio_propaga(tmp_path):
    """O `except:` nu do desktop gravava arquivo truncado e devolvia 0."""
    class RelatorioQuebrado(PenSampleReportExporter):
        @classmethod
        def datarows(cls, projeto, config):
            for row in PenSampleReportExporter.datarows(projeto, config):
                yield row
                raise RuntimeError(u'falha no meio do relatorio')

    destino = str(tmp_path / 'saida.txt')
    with pytest.raises(RuntimeError):
        RelatorioQuebrado.export(destino, _ProjetoFake({1: []}))


def test_nome_de_arquivo_padrao():
    projeto = _ProjetoFake({1: []})
    assert (PenSampleReportExporter.defaultfilename(projeto) ==
            u'Pen_Sample_Report_proj.txt')
    assert (SegmentLevelReportExporter.defaultfilename(projeto) ==
            u'Segment_Level_Report_proj.txt')


def test_arquivo_real_do_corpus(tmp_path):
    from markwrite_core.project import MarkWriteProject

    projeto = MarkWriteProject(file_path=TXYP)
    try:
        destino = str(tmp_path / 'amostras.txt')
        escritas = PenSampleReportExporter.export(destino, projeto)
        # cabecalho + uma linha por amostra
        assert escritas == len(projeto.pendata) + 1

        with open(destino, encoding='utf-8') as f:
            conteudo = f.read().splitlines()
        assert len(conteudo) == escritas
        ncols = len(conteudo[0].split(u'\t'))
        assert all(len(l.split(u'\t')) == ncols for l in conteudo)

        # O relatorio de segmentos roda mesmo sem segmentos criados.
        SegmentLevelReportExporter.export(str(tmp_path / 'segs.txt'), projeto)
    finally:
        projeto.close()

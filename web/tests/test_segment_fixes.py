# -*- coding: utf-8 -*-
"""Checagem dos 3 defeitos corrigidos em markwrite_core/segment.py.

Nenhum deles e alcancavel pelo Relatorio de Segmentos rodando sobre o corpus
(TXYP/EPTXYP/XML nao geram segmento nenhum e os HDF5 geram uma arvore de um
unico nivel), entao o teste bate direto na API.

    pytest web/tests/test_segment_fixes.py
"""
import os
import sys

import numpy as np

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WEB not in sys.path:
    sys.path.insert(0, WEB)

from markwrite_core.segment import PenDataSegment, PenDataSegmentCategory
from markwrite_core.settings import X_FIELD, Y_FIELD


def _no(nome, pai=None):
    """Cria um no de arvore ligado ao pai, sem depender de pen data real."""
    n = PenDataSegmentCategory(name=nome)
    if pai is not None:
        n._parent = pai
        pai._childsegments.append(n)
        pai._childsegment_ids.append(n.id)
    return n


def _segmento(nome, pontos):
    """Monta um PenDataSegment a partir de uma lista de (time, x, y, pressure).

    PenDataSegment exige um pai (chama parent.addChild no fim do __init__),
    entao a raiz descartavel vem junto.
    """
    dtype = np.dtype([('time', np.float64), (X_FIELD, np.int32),
                      (Y_FIELD, np.int32), ('pressure', np.int32)])
    dados = np.array(pontos, dtype=dtype)
    raiz = PenDataSegmentCategory(name=u'root')
    return PenDataSegment(name=nome, pendata=dados, parent=raiz,
                          fulltimerange=(dados['time'][0], dados['time'][-1]))


def test_tag_compara_por_valor():
    """Antes: `self.name is v`, identidade. Nomes montados em runtime nunca batiam."""
    seg = _segmento(u'Trial1', [(0.0, 10, 20, 5), (1.0, 11, 21, 6)])
    tag = u''.join(list(u'Trial1'))   # mesmo texto, outro objeto str
    assert seg.name is not tag        # premissa do teste
    assert seg.contains(tag=tag) is True
    assert seg.contains(tag=u'Trial2') is False


def test_position_respeita_precedencia():
    """Antes: `pendata[X]==x & pendata[Y]==y` virava comparacao encadeada e estourava."""
    seg = _segmento(u'S', [(0.0, 10, 20, 5), (1.0, 11, 21, 6)])
    assert seg.contains(position=(10, 20))
    # (10, 21) existe em X e existe em Y, mas nao no mesmo ponto.
    assert not seg.contains(position=(10, 21))
    assert not seg.contains(position=(-1, -1))


def test_leveled_segments_de_subarvore_nao_vaza_irmaos():
    """Antes: coletava self.parent.children, trazendo ramos vizinhos."""
    raiz = _no(u'root')
    a = _no(u'A', raiz)
    b = _no(u'B', raiz)
    _no(u'A1', a)
    _no(u'A2', a)
    _no(u'B1', b)

    # Chamada na raiz: comportamento historico, preservado.
    por_nivel = raiz.getLeveledSegments()
    assert [s.name for s in por_nivel[1]] == [u'A', u'B']
    assert [s.name for s in por_nivel[2]] == [u'A1', u'A2', u'B1']

    # Chamada na sub-arvore: B1 nao e descendente de A e nao pode aparecer.
    sub = a.getLeveledSegments()
    assert [s.name for s in sub[2]] == [u'A1', u'A2']

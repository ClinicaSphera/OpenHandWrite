# -*- coding: utf-8 -*-
"""Trava os 5 defeitos de estado compartilhado corrigidos na Fase 2.

Todos eram silenciosos: dois projetos vivos no mesmo processo (ou duas threads)
se sobrescreviam e o relatorio saia com numeros do arquivo errado.

    pytest web/tests/test_estado_compartilhado.py
"""
import os
import sys
import threading

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WEB not in sys.path:
    sys.path.insert(0, WEB)

from markwrite_core.file_io import HubDatastoreImporter
from markwrite_core.project import MarkWriteProject
from markwrite_core.reports import ReportExporter
from markwrite_core.reports.segment import SegmentLevelReportExporter

CORPUS = os.path.join(os.path.dirname(WEB), 'distribution', 'MarkWrite',
                      'test_data')
TXYP_A = os.path.join(CORPUS, 'TXYP', 'session.txyp')
TXYP_B = os.path.join(CORPUS, 'TXYP', '02_Kind.txyp')
TXYP_C = os.path.join(CORPUS, 'TXYP', '05_Mutter.txyp')
HDF5_A = os.path.join(CORPUS, 'HDF5', 'testwintab_drawing.hdf5')
HDF5_B = os.path.join(CORPUS, 'HDF5', 'builder_exp_example.hdf5')


def test_float_sai_como_no_python2():
    """`u"{}".format(float)` virou repr() no Python 3 e alongou toda coluna.

    O desktop escrevia 12 digitos significativos (o str() do Python 2); o port
    escrevia ate 17. Cada relatorio antigo passava a divergir em toda linha.
    """
    class R(ReportExporter):
        @classmethod
        def columnnames(cls, projeto, config):
            return [u'a', u'b']

        @classmethod
        def datarows(cls, projeto, config):
            yield [11.419999999999998, 6.825700000000001]
            yield [0.0, 1.0 / 3.0]

    linhas = list(R.linhas(None))
    assert linhas[1] == u'11.42\t6.8257\n'
    # '.0' preservado (Py_DTSF_ADD_DOT_0) e 12 digitos significativos.
    assert linhas[2] == u'0.0\t0.333333333333\n'


def test_formato_declarado_pela_coluna_continua_valendo():
    """A conversao de float nao pode atropelar `formating`."""
    class R(ReportExporter):
        formating = dict(t=u'{:.3f}')

        @classmethod
        def columnnames(cls, projeto, config):
            return [u't']

        @classmethod
        def datarows(cls, projeto, config):
            yield [1.0 / 3.0]

    assert list(R.linhas(None))[1] == u'0.333\n'


def test_segundo_projeto_nao_sequestra_o_relatorio_do_primeiro():
    """PenDataSegmentCategory._project era atributo de CLASSE.

    Ele alimenta as colunas de indice do Relatorio de Segmentos, entao abrir um
    segundo arquivo fazia o relatorio do primeiro sair com indices do segundo -
    ou quebrar com ValueError, dependendo do arquivo.
    """
    a = MarkWriteProject(file_path=TXYP_A)
    try:
        antes = list(SegmentLevelReportExporter.linhas(a))
        for outro in (TXYP_B, TXYP_C):
            b = MarkWriteProject(file_path=outro)
            try:
                assert list(SegmentLevelReportExporter.linhas(a)) == antes, (
                    u'o relatorio de session.txyp mudou depois de abrir %s'
                    % os.path.basename(outro))
            finally:
                b.close()
    finally:
        a.close()


def test_segmento_novo_nasce_na_arvore_certa():
    """id2obj era um dicionario de CLASSE e os ids reiniciam em 0 por projeto.

    A raiz do projeto novo assumia a chave 0, e createSegmentForTimePeriod
    pendurava o segmento do usuario na arvore do outro participante.
    """
    a = MarkWriteProject(file_path=TXYP_A)
    b = MarkWriteProject(file_path=TXYP_B)
    try:
        assert a.segmenttree.id2obj[a.segmenttree.id] is a.segmenttree
        assert b.segmenttree.id2obj[b.segmenttree.id] is b.segmenttree

        filhos_de_b = [s.name for s in b.segmenttree.children]
        novo = a.createSegmentForTimePeriod(u'X', a.segmenttree.id, 0.5, 2.0)
        # getRoot() devolve um weakproxy, entao a comparacao e pelo indice da
        # arvore, que e por arvore e nao mais global.
        assert a.segmenttree.id2obj[novo.id] is novo
        assert u'X' in [s.name for s in a.segmenttree.children]
        assert [s.name for s in b.segmenttree.children] == filhos_de_b
    finally:
        a.close()
        b.close()


def _em_paralelo(alvo, argumentos):
    """Roda alvo(arg) numa thread por argumento; devolve (ok, erros)."""
    ok, erros = [], []

    def executa(arg):
        try:
            ok.append(alvo(arg))
        except Exception as e:                       # noqa: BLE001
            erros.append(u'%s: %s' % (os.path.basename(str(arg)), e))

    threads = [threading.Thread(target=executa, args=(a,))
               for a in argumentos]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return ok, erros


def _conta_strokes(caminho):
    projeto = MarkWriteProject(file_path=caminho)
    try:
        return caminho, len(projeto.stroke_boundaries)
    finally:
        projeto.close()


def test_deteccao_de_strokes_e_reentrante():
    """parse_strokes guardava tudo num dict de MODULO.

    Duas cargas simultaneas se sobrescreviam: KeyError, ValueError de broadcast
    ou - pior - stroke_boundaries calculado sobre as amostras do outro arquivo.
    """
    esperado = dict(_conta_strokes(c) for c in (TXYP_A, TXYP_C))

    ok, erros = _em_paralelo(_conta_strokes, [TXYP_A, TXYP_C] * 3)
    assert not erros, erros
    assert len(ok) == 6
    for caminho, n in ok:
        assert n == esperado[caminho], (
            u'%s: %d strokes em paralelo, %d sequencial'
            % (os.path.basename(caminho), n, esperado[caminho]))


def _conta_amostras_hdf5(caminho):
    return caminho, len(HubDatastoreImporter().asarray(caminho))


def test_importacao_hdf5_e_reentrante():
    """O handle do PyTables era atributo de CLASSE: o segundo _load fechava o
    arquivo que o primeiro ainda estava lendo."""
    esperado = dict(_conta_amostras_hdf5(c) for c in (HDF5_A, HDF5_B))

    ok, erros = _em_paralelo(_conta_amostras_hdf5, [HDF5_A, HDF5_B] * 3)
    assert not erros, erros
    assert len(ok) == 6
    for caminho, n in ok:
        assert n == esperado[caminho]

# -*- coding: utf-8 -*-
"""Smoke da Fase 1: o nucleo abre um arquivo real sem Qt e sem estado vazado.

Roda contra o corpus intocado em distribution/MarkWrite/test_data.

    pytest web/tests/test_fase1_smoke.py
"""
import os
import sys

# O pacote markwrite_core vive em web/, um nivel acima deste arquivo. Com o
# import mode padrao do pytest so web/tests/ entra no sys.path, entao inserimos
# web/ na mao para o teste rodar sem depender de `pip install -e web`.
WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WEB not in sys.path:
    sys.path.insert(0, WEB)

CORPUS = os.path.join(os.path.dirname(WEB), 'distribution', 'MarkWrite',
                      'test_data', 'TXYP')
TXYP_A = os.path.join(CORPUS, 'session.txyp')
TXYP_B = os.path.join(CORPUS, '05_Mutter.txyp')

# Os 13 campos do dtype sao contrato com o formato de arquivo: nomes em ingles,
# ordem e presenca fixas.
CAMPOS = ('time', 'x', 'y', 'pressure', 'state',
          'x_filtered', 'y_filtered', 'pressure_filtered',
          'x_velocity', 'y_velocity', 'xy_velocity', 'xy_acceleration',
          'segment_id')


def test_importa_sem_qt():
    from markwrite_core.project import MarkWriteProject
    from markwrite_core.file_io import markwrite_pendata_format

    # Nenhuma dependencia de GUI pode ter entrado junto no import do nucleo.
    gui = [m for m in sys.modules
           if m.split('.')[0].lower() in ('pyqt4', 'pyqt5', 'pyqt6', 'pyside',
                                          'pyside2', 'pyside6', 'pyqtgraph',
                                          'qtpy')]
    assert gui == [], "o nucleo headless puxou modulos de GUI: %r" % gui

    assert [n for n, _ in markwrite_pendata_format] == list(CAMPOS)

    projeto = MarkWriteProject(file_path=TXYP_A)
    try:
        pendata = projeto.pendata
        assert len(pendata) > 0

        # Os 13 campos precisam existir no array carregado, nao so na constante.
        for campo in CAMPOS:
            assert campo in pendata.dtype.names, "campo ausente: %s" % campo
        assert len(pendata.dtype.names) == 13

        assert len(projeto.series_boundaries) > 0
        assert len(projeto.run_boundaries) > 0
        assert len(projeto.stroke_boundaries) > 0

        # Normalizacao do timebase (project.py:1114 do legado): o primeiro
        # sample do arquivo vira o tempo zero do projeto.
        assert pendata['time'][0] == 0.0
    finally:
        projeto.close()


def test_dois_arquivos_mesmo_processo():
    """O contador de ids de segmento tem que reiniciar a cada arquivo.

    O legado dependia de _clearSegmentCache() para zerar um contador global (e
    zerava o atributo errado, `_id` em vez de `_nextid`, entao nunca reiniciava
    de fato). Hoje o contador e por arvore (segment.py, _EstadoDaArvore) e a
    raiz de todo projeto nasce com id 0 sem depender de limpeza nenhuma - o que
    tambem mantem valida a regra "amostra nao segmentada == segment_id 0".
    """
    from markwrite_core.project import MarkWriteProject

    primeiro = MarkWriteProject(file_path=TXYP_A)
    try:
        assert primeiro.segmenttree.id == 0
    finally:
        primeiro.close()

    segundo = MarkWriteProject(file_path=TXYP_B)
    try:
        assert segundo.segmenttree.id == 0, (
            "raiz do 2o projeto com id %r: o cache de segmentos nao reiniciou"
            % segundo.segmenttree.id)
    finally:
        segundo.close()


if __name__ == '__main__':
    test_importa_sem_qt()
    test_dois_arquivos_mesmo_processo()
    print('ok')

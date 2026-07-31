# -*- coding: utf-8 -*-
"""Rede de regressao: os 43 arquivos do corpus contra as saidas congeladas.

Para cada arquivo txyp/eptxyp/xml de distribution/MarkWrite/test_data, gera os
dois relatorios (amostras e segmentos) e compara BYTE A BYTE com a referencia
gravada em tests/ref/. Qualquer mudanca de valor, de coluna, de linha ou de
fim-de-linha faz o teste gritar.

A comparacao e em modo binario de proposito: em modo texto o Python traduz
'\\r\\n' para '\\n' na leitura e mascararia justamente uma mudanca de
fim-de-linha.

ATENCAO: as referencias sao do PORT PYTHON 3, nao do desktop Python 2.7. Isto e
regressao, nao equivalencia. Ver tests/ref/README.md.

    pytest web/tests/test_regressao.py
"""
import os
import sys

import pytest

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WEB not in sys.path:
    sys.path.insert(0, WEB)

from markwrite_core.cli import arquivos_de_entrada
from markwrite_core.project import MarkWriteProject
from markwrite_core.reports.sample import PenSampleReportExporter
from markwrite_core.reports.segment import SegmentLevelReportExporter

TEST_DATA = os.path.join(os.path.dirname(WEB), 'distribution', 'MarkWrite',
                         'test_data')
REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ref')

# HDF5 fica de fora: e a Fase 4 (dois dos tres arquivos exigem --cond-inicio/
# --cond-fim, que o lote sem argumentos nao sabe adivinhar).
FORMATOS = ('TXYP', 'EPTXYP', 'XML')

# subpasta de tests/ref/ -> exportador
EXPORTADORES = {
    'amostras': PenSampleReportExporter,
    'segmentos': SegmentLevelReportExporter,
}

ENTRADAS = sorted(caminho
                  for formato in FORMATOS
                  for caminho in arquivos_de_entrada(
                      os.path.join(TEST_DATA, formato)))


def test_corpus_e_referencias_tem_o_mesmo_tamanho():
    """Trava a contagem: referencia orfa ou arquivo de entrada novo sem ela."""
    assert len(ENTRADAS) == 43
    for pasta in EXPORTADORES:
        arquivos = os.listdir(os.path.join(REF, pasta))
        assert len(arquivos) == len(ENTRADAS), (
            u'tests/ref/%s tem %d arquivos para %d entradas do corpus'
            % (pasta, len(arquivos), len(ENTRADAS)))


def _primeira_divergencia(gerado, esperado):
    """Descreve a primeira linha divergente entre dois blobs de bytes.

    Devolve so a linha e o numero dela; despejar o diff de um relatorio de
    amostras seriam dezenas de milhares de linhas no log.
    """
    g, e = gerado.split(b'\n'), esperado.split(b'\n')
    for i, (linha_e, linha_g) in enumerate(zip(e, g), start=1):
        if linha_e != linha_g:
            return (u'linha %d diverge:\n  ref: %s\n  ger: %s'
                    % (i, linha_e.decode('utf-8', 'replace'),
                       linha_g.decode('utf-8', 'replace')))
    return (u'prefixo identico, tamanho diferente: %d linhas na referencia, '
            u'%d geradas' % (len(e), len(g)))


@pytest.mark.parametrize('caminho', ENTRADAS,
                         ids=[os.path.basename(c) for c in ENTRADAS])
def test_relatorios_batem_com_a_referencia(caminho, tmp_path):
    projeto = MarkWriteProject(file_path=caminho)
    try:
        for pasta, exportador in EXPORTADORES.items():
            nome = exportador.defaultfilename(projeto)
            destino = str(tmp_path / nome)
            exportador.export(destino, projeto)

            referencia = os.path.join(REF, pasta, nome)
            if not os.path.isfile(referencia):
                # Falha explicita: sem referencia nao ha o que comparar, e
                # pular em silencio daria a impressao de corpus coberto.
                pytest.fail(
                    u'referencia ausente para %s: %s nao existe. Gere-a com '
                    u'"python -m markwrite_core.cli lote ... --tipo %s" (ver '
                    u'tests/ref/README.md) antes de confiar neste teste.'
                    % (os.path.basename(caminho), referencia, pasta))

            with open(destino, 'rb') as f:
                gerado = f.read()
            with open(referencia, 'rb') as f:
                esperado = f.read()

            if gerado != esperado:
                pytest.fail(u'%s/%s: %s'
                            % (pasta, nome, _primeira_divergencia(gerado,
                                                                  esperado)))
    finally:
        projeto.close()

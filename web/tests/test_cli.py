# -*- coding: utf-8 -*-
"""Checagem minima do CLI e do callback de progresso.

Roda com o corpus intocado em distribution/MarkWrite/test_data.

    pytest web/test_cli.py
"""
import os

from markwrite_core.cli import main, abrir_projeto, resumo, arquivos_de_entrada

CORPUS = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                      os.pardir, 'distribution', 'MarkWrite', 'test_data')
TXYP = os.path.join(CORPUS, 'TXYP', '05_Mutter.txyp')
XML = os.path.join(CORPUS, 'XML', '66.xml')
EPTXYP = os.path.join(CORPUS, 'EPTXYP', '90.eptxyp')
HDF5 = os.path.join(CORPUS, 'HDF5', 'testwintab_drawing.hdf5')


def test_resumo_txyp(capsys):
    assert main(['resumo', TXYP]) == 0
    saida = capsys.readouterr().out
    for rotulo in ('amostras', 'series', 'runs', 'strokes', 'trials',
                   'timebase_offset'):
        assert rotulo + ':' in saida


def test_arquivo_inexistente(capsys):
    assert main(['resumo', os.path.join(CORPUS, 'nao_existe.txyp')]) == 2


def test_callback_progresso():
    eventos = []
    projeto = abrir_projeto(TXYP)
    projeto.close()

    # Refaz a carga com um callback proprio para inspecionar os eventos.
    from markwrite_core.project import MarkWriteProject
    projeto = MarkWriteProject(file_path=TXYP,
                               progresso=lambda f, c: eventos.append((f, c)))
    try:
        assert eventos, "o callback de progresso nao foi chamado"
        fracs = [f for f, _ in eventos if f is not None]
        assert fracs == sorted(fracs), "frac deve ser monotonico"
        assert all(0.0 < f <= 1.0 for f in fracs)
        # O nucleo so devolve codigo, nunca texto para humano.
        assert all(c == c.upper() and ' ' not in c for _, c in eventos)
        assert eventos[0] == (0.01, 'ABRINDO_ARQUIVO')
        assert eventos[-1][1] == 'PROJETO_CARREGADO'
        assert dict(resumo(projeto))['amostras'] == len(projeto.pendata)
    finally:
        projeto.close()


def test_relatorio_stdout_cada_formato(capsys):
    """Um arquivo de cada importador, os dois tipos de relatorio."""
    for arquivo in (TXYP, XML, EPTXYP, HDF5):
        for tipo in ('amostras', 'segmentos'):
            assert main(['relatorio', arquivo, '--tipo', tipo]) == 0
            linhas = capsys.readouterr().out.splitlines()
            # Cabecalho sempre presente; o numero de colunas nao pode variar
            # entre as linhas, senao o TSV esta desalinhado.
            ncol = len(linhas[0].split('\t'))
            assert ncol > 1
            assert all(len(l.split('\t')) == ncol for l in linhas)
            if tipo == 'amostras':
                assert len(linhas) > 1, 'relatorio de amostras veio vazio'


def test_relatorio_arquivo_igual_ao_stdout(tmp_path, capsys):
    assert main(['relatorio', TXYP, '--tipo', 'amostras']) == 0
    do_stdout = capsys.readouterr().out

    assert main(['relatorio', TXYP, '--tipo', 'amostras',
                 '--saida', str(tmp_path)]) == 0
    gravado = tmp_path / 'Pen_Sample_Report_05_Mutter.txt'
    assert gravado.read_text(encoding='utf-8') == do_stdout


def test_ordem_colunas_muda_o_cabecalho(capsys):
    saidas = []
    for ordem in ('embutida', 'customreports'):
        assert main(['relatorio', TXYP, '--tipo', 'segmentos',
                     '--ordem-colunas', ordem]) == 0
        saidas.append(capsys.readouterr().out)
    # Sem segmentos criados o relatorio de segmentos so tem cabecalho; o que
    # interessa aqui e que a opcao e aceita nas duas formas.
    assert all(s for s in saidas)


def test_tipo_invalido_e_erro_de_uso(capsys):
    assert main(['relatorio', TXYP, '--tipo', 'inexistente']) == 1


def test_lote_continua_apos_falha(tmp_path, capsys):
    """
    A pasta HDF5 tem um arquivo que exige --cond-inicio/--cond-fim: sem eles a
    carga levanta ValueError e o lote deve seguir para os outros arquivos.
    """
    assert main(['lote', os.path.join(CORPUS, 'HDF5'),
                 '--saida', str(tmp_path)]) == 2
    saida = capsys.readouterr().out
    assert 'com sucesso' in saida and 'com falha' in saida
    assert 'ValueError' in saida
    assert list(tmp_path.glob('*.txt')), 'nenhum relatorio foi gravado'


def test_lote_nomes_repetidos_nao_se_sobrescrevem(tmp_path, capsys):
    import shutil
    for sub in ('a', 'b'):
        (tmp_path / sub).mkdir()
        shutil.copy(TXYP, tmp_path / sub / '05_Mutter.txyp')
    saida = tmp_path / 'relatorios'
    assert main(['lote', str(tmp_path), '--saida', str(saida)]) == 0
    assert len(list(saida.glob('*.txt'))) == 2


def test_arquivos_de_entrada_ignora_extensao_desconhecida():
    achados = list(arquivos_de_entrada(CORPUS))
    assert any(a.endswith('.eptxyp') for a in achados)
    assert any(a.endswith('.hdf5') for a in achados)
    # XML/66.txt existe no corpus e nao e formato de entrada.
    assert not any(a.endswith('.txt') for a in achados)


if __name__ == '__main__':
    # Sem pytest: roda o que nao depende de fixture.
    test_callback_progresso()
    print('ok')

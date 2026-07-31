# -*- coding: utf-8 -*-
"""Checagem minima do CLI e do callback de progresso.

Roda com o corpus intocado em distribution/MarkWrite/test_data.

    pytest web/test_cli.py
"""
import os

from markwrite_core.cli import main, abrir_projeto, resumo

CORPUS = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                      os.pardir, 'distribution', 'MarkWrite', 'test_data')
TXYP = os.path.join(CORPUS, 'TXYP', '05_Mutter.txyp')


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


if __name__ == '__main__':
    # Sem pytest: roda o que nao depende de fixture.
    test_callback_progresso()
    print('ok')

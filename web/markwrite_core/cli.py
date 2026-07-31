# -*- coding: utf-8 -*-
#
# This file is part of the open-source MarkWrite application.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""Interface de linha de comando do nucleo headless do MarkWrite.

Porte de distribution/examples/batchreportgen.py, que ja era o caminho oficial
sem GUI. O contrato de abertura vem de la (linhas 45-47): o projeto e criado
com file_path e, para arquivos hdf5 com segmentacao por trial, com os nomes
das variaveis de condicao de inicio e fim.

Uso:

    python -m markwrite_core.cli resumo <arquivo>

A geracao de relatorio (batchreportgen.py:66) fica para a Fase 2.
"""
import argparse
import os
import sys

from .project import MarkWriteProject

# Traducao provisoria dos avisos emitidos pelo nucleo. O nucleo so devolve
# codigos; a camada de apresentacao definitiva vem nas fases seguintes. Isto
# existe aqui porque o CLI e, hoje, o unico lugar onde o pesquisador ve que os
# dados podem NAO ter sido filtrados.
AVISOS = {
    'TAXA_AMOSTRAGEM_INFERIDA':
        'nao foi possivel inferir a taxa de amostragem da serie; '
        'usando 100 Hz como padrao',
    'FILTRO_BUTTER_FALHOU':
        'falha ao aplicar o filtro Butterworth; a serie NAO foi filtrada',
    'SEM_MINIMOS_DETECTADOS':
        'nenhum minimo de velocidade detectado na serie',
}


def criar_callback_progresso(verboso=False):
    """
    Monta o callback progresso(frac, codigo) que o projeto recebe.

    Avisos (frac None) sempre aparecem no stderr, uma vez por codigo, para nao
    poluir a saida quando o arquivo tem muitas series. As etapas de progresso
    so aparecem com -v.
    """
    vistos = set()

    def progresso(frac, codigo):
        if frac is None:
            if codigo not in vistos:
                vistos.add(codigo)
                print('Aviso: %s' % AVISOS.get(codigo, codigo),
                      file=sys.stderr)
        elif verboso:
            print('[%3d%%] %s' % (round(frac * 100), codigo), file=sys.stderr)

    return progresso


def abrir_projeto(caminho, cond_inicio=None, cond_fim=None, verboso=False):
    """
    Abre um arquivo de dados de caneta (txyp, xml, eptxyp, hdf5) ou um projeto
    .mwp e devolve o MarkWriteProject correspondente.
    """
    return MarkWriteProject(file_path=caminho,
                            tstart_cond_name=cond_inicio,
                            tend_cond_name=cond_fim,
                            progresso=criar_callback_progresso(verboso))


def resumo(projeto):
    """Devolve as contagens do projeto como uma lista de pares (rotulo, valor)."""
    return [
        ('amostras', len(projeto.pendata)),
        ('series', len(projeto.series_boundaries)),
        ('runs', len(projeto.run_boundaries)),
        ('strokes', len(projeto.stroke_boundaries)),
        ('trials', len(projeto.trial_boundaries)),
        ('timebase_offset', projeto.timebase_offset),
    ]


def _cmd_resumo(args):
    projeto = abrir_projeto(args.arquivo, args.cond_inicio, args.cond_fim,
                            args.verboso)
    try:
        print('Arquivo: %s' % os.path.abspath(args.arquivo))
        for rotulo, valor in resumo(projeto):
            print('%-16s %s' % (rotulo + ':', valor))
    finally:
        projeto.close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog='markwrite_core.cli',
        description='Ferramentas de linha de comando do MarkWrite (sem GUI).')
    subcomandos = parser.add_subparsers(dest='comando', required=True)
    p_resumo = subcomandos.add_parser(
        'resumo', help='abre o arquivo e imprime as contagens do projeto')
    p_resumo.add_argument('arquivo', help='arquivo txyp, xml, eptxyp, hdf5 ou mwp')
    p_resumo.add_argument('-v', '--verboso', action='store_true',
                          help='mostra o andamento da carga no stderr')
    p_resumo.add_argument('--cond-inicio', dest='cond_inicio', metavar='NOME',
                          help='nome da variavel de condicao com o tempo de '
                               'inicio do trial (somente hdf5)')
    p_resumo.add_argument('--cond-fim', dest='cond_fim', metavar='NOME',
                          help='nome da variavel de condicao com o tempo de '
                               'fim do trial (somente hdf5)')
    p_resumo.set_defaults(funcao=_cmd_resumo)

    args = parser.parse_args(argv)
    try:
        return args.funcao(args)
    except IOError as e:
        print('Erro: nao foi possivel ler o arquivo: %s' % e, file=sys.stderr)
        return 2
    except ValueError as e:
        # Caso tipico: hdf5 com mais de uma (ou nenhuma) variavel de condicao
        # candidata, que o legado resolvia abrindo um dialogo.
        print('Erro: %s' % e, file=sys.stderr)
        print('Dica: informe --cond-inicio e --cond-fim.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

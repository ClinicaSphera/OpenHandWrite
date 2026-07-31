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
    python -m markwrite_core.cli relatorio <arquivo> --tipo amostras
    python -m markwrite_core.cli lote <diretorio> --saida <diretorio>

Codigos de saida: 0 sucesso, 1 erro de uso, 2 falha ao processar.
"""
import argparse
import os
import sys
import traceback

from .project import MarkWriteProject
from .reports import PenSampleReportExporter, SegmentLevelReportExporter

# Nomes de tipo de relatorio expostos ao usuario -> classe exportadora.
TIPOS_RELATORIO = {
    'amostras': PenSampleReportExporter,
    'segmentos': SegmentLevelReportExporter,
}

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


def gerar_relatorio(caminho, exportador, config=None, dir_saida=None,
                    cond_inicio=None, cond_fim=None, verboso=False,
                    usados=None):
    """
    Abre um arquivo de dados e gera o relatorio do exportador informado.

    Sem dir_saida o relatorio sai no stdout e a funcao devolve None; com
    dir_saida o arquivo e gravado com o nome padrao do relatorio e a funcao
    devolve o caminho gravado.

    :param usados: set opcional de caminhos ja gravados nesta execucao. Como o
        nome de saida vem do nome do projeto (sem a pasta de origem), dois
        arquivos homonimos em subpastas diferentes cairiam no mesmo destino e o
        segundo apagaria o primeiro. Com o set, o segundo ganha sufixo _2, _3...
    """
    projeto = abrir_projeto(caminho, cond_inicio, cond_fim, verboso)
    try:
        if dir_saida is None:
            for linha in exportador.linhas(projeto, config):
                sys.stdout.write(linha)
            return None

        destino = os.path.join(dir_saida, exportador.defaultfilename(projeto))
        if usados is not None:
            raiz, ext = os.path.splitext(destino)
            n = 1
            while destino in usados:
                n += 1
                destino = u'%s_%d%s' % (raiz, n, ext)
            usados.add(destino)

        os.makedirs(dir_saida, exist_ok=True)
        exportador.export(destino, projeto, config)
        return destino
    finally:
        projeto.close()


def arquivos_de_entrada(raiz):
    """
    Varre a raiz recursivamente devolvendo, em ordem estavel, os arquivos cuja
    extensao o MarkWriteProject sabe abrir.

    O batchreportgen.py:26-34 casava a extensao com str.endswith, o que fazia
    '.eptxyp' bater tambem na lista de '.txyp'. Aqui a extensao e o ultimo
    componente do nome, o mesmo criterio usado por MarkWriteProject.__init__.
    """
    extensoes = set(MarkWriteProject.input_file_loaders)
    for pasta, subpastas, arquivos in os.walk(raiz):
        subpastas.sort()
        for nome in sorted(arquivos):
            if nome.rsplit(u'.', 1)[-1] in extensoes:
                yield os.path.join(pasta, nome)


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


def _cmd_relatorio(args):
    destino = gerar_relatorio(args.arquivo, TIPOS_RELATORIO[args.tipo],
                              {'ordem_colunas': args.ordem_colunas},
                              args.saida, args.cond_inicio, args.cond_fim,
                              args.verboso)
    if destino:
        print('%s -> %s' % (args.arquivo, destino))
    return 0


def _cmd_lote(args):
    """
    Equivalente ao distribution/examples/batchreportgen.py: gera um relatorio
    por arquivo encontrado, sem parar no primeiro erro.
    """
    exportador = TIPOS_RELATORIO[args.tipo]
    config = {'ordem_colunas': args.ordem_colunas}
    usados = set()
    ok = 0
    falhas = []
    for caminho in arquivos_de_entrada(args.diretorio):
        try:
            destino = gerar_relatorio(caminho, exportador, config, args.saida,
                                      args.cond_inicio, args.cond_fim,
                                      args.verboso, usados)
        except Exception as e:
            falhas.append((caminho, '%s: %s' % (type(e).__name__, e)))
            print('FALHOU: %s' % caminho, file=sys.stderr)
            if args.verboso:
                traceback.print_exc()
        else:
            ok += 1
            print('%s -> %s' % (caminho, destino))

    print('')
    print('Concluido: %d com sucesso, %d com falha.' % (ok, len(falhas)))
    for caminho, motivo in falhas:
        print('  %s: %s' % (caminho, motivo))
    return 2 if falhas else 0


class _Parser(argparse.ArgumentParser):
    """
    argparse sai com codigo 2 em erro de uso; aqui o 2 esta reservado para
    falha ao processar os dados, entao erro de uso vira 1.
    """

    def error(self, message):
        self.print_usage(sys.stderr)
        print('Erro de uso: %s' % message, file=sys.stderr)
        sys.exit(1)


def _opcoes_comuns(p):
    """Opcoes repetidas em todos os subcomandos."""
    p.add_argument('-v', '--verboso', action='store_true',
                   help='mostra o andamento da carga no stderr')
    p.add_argument('--cond-inicio', dest='cond_inicio', metavar='NOME',
                   help='nome da variavel de condicao com o tempo de '
                        'inicio do trial (somente hdf5)')
    p.add_argument('--cond-fim', dest='cond_fim', metavar='NOME',
                   help='nome da variavel de condicao com o tempo de '
                        'fim do trial (somente hdf5)')


def _opcoes_relatorio(p, tipo_padrao=None):
    """Opcoes de escolha e formatacao do relatorio."""
    p.add_argument('--tipo', choices=sorted(TIPOS_RELATORIO),
                   default=tipo_padrao, required=tipo_padrao is None,
                   help='tipo de relatorio a gerar')
    p.add_argument('--ordem-colunas', dest='ordem_colunas',
                   choices=('embutida', 'customreports'), default='embutida',
                   help='ordem das colunas do relatorio de amostras; '
                        '"embutida" reproduz o desalinhamento historico do '
                        'issue #225, "customreports" e a versao corrigida')


def main(argv=None):
    parser = _Parser(
        prog='markwrite_core.cli',
        description='Ferramentas de linha de comando do MarkWrite (sem GUI).')
    subcomandos = parser.add_subparsers(dest='comando', required=True)
    p_resumo = subcomandos.add_parser(
        'resumo', help='abre o arquivo e imprime as contagens do projeto')
    p_resumo.add_argument('arquivo', help='arquivo txyp, xml, eptxyp, hdf5 ou mwp')
    _opcoes_comuns(p_resumo)
    p_resumo.set_defaults(funcao=_cmd_resumo)

    p_rel = subcomandos.add_parser(
        'relatorio', help='gera o relatorio de um arquivo')
    p_rel.add_argument('arquivo', help='arquivo txyp, xml, eptxyp, hdf5 ou mwp')
    p_rel.add_argument('--saida', metavar='DIR',
                       help='diretorio de saida; sem ele o relatorio vai para '
                            'o stdout')
    _opcoes_relatorio(p_rel)
    _opcoes_comuns(p_rel)
    p_rel.set_defaults(funcao=_cmd_relatorio)

    p_lote = subcomandos.add_parser(
        'lote', help='gera o relatorio de todos os arquivos de um diretorio')
    p_lote.add_argument('diretorio', help='diretorio varrido recursivamente')
    p_lote.add_argument('--saida', metavar='DIR', required=True,
                        help='diretorio de saida dos relatorios')
    _opcoes_relatorio(p_lote, tipo_padrao='amostras')
    _opcoes_comuns(p_lote)
    p_lote.set_defaults(funcao=_cmd_lote)

    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        # argparse sai por conta propria em erro de uso e no --help; main()
        # sempre devolve o codigo em vez de matar o processo de quem chamou.
        return e.code or 0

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
    except Exception as e:
        # Sem GUI nao ha dialogo de erro: qualquer falha ao processar vira
        # codigo 2. O traceback fica atras do -v para nao assustar o usuario.
        print('Erro: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        if getattr(args, 'verboso', False):
            traceback.print_exc()
        return 2


if __name__ == '__main__':
    sys.exit(main())

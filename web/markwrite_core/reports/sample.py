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

import numpy as np

from . import ReportExporter
from ..util import convertSampleStateValue

# Ordens possiveis das colunas de variaveis de condicao do trial:
#
#   'embutida'      - variaveis de condicao por ULTIMO, como no relatorio que
#                     vinha dentro do MarkWrite (reports/sample.py:37-38).
#   'customreports' - variaveis de condicao por PRIMEIRO, como na versao que os
#                     pesquisadores usavam via customreports.py:499-520.
#
# As duas geram exatamente as mesmas colunas, so muda a posicao do bloco de
# condicao. O arquivo customreports.py em si nao e carregado; a ordenacao foi
# reimplementada aqui.
#
# ATENCAO: 'embutida' tem o desalinhamento do issue #225 (corrigido no commit
# dfa63f3 apenas dentro do customreports.py): quando a amostra nao esta em
# nenhum segmento, a linha e cortada no meio e os valores de condicao caem nas
# colunas cat1.L*. E mantida assim de proposito, para reproduzir byte a byte os
# relatorios ja gerados pelo desktop. Para dados novos, use 'customreports'.
ORDENS_COLUNAS = ('embutida', 'customreports')
ORDEM_COLUNAS_PADRAO = 'embutida'


class PenSampleReportExporter(ReportExporter):
    formating=dict(time=u'{:.3f}')
    def __init__(self):
        ReportExporter.__init__(self)

    @classmethod
    def _ordem_colunas(cls, config):
        """Le config['ordem_colunas'], validando o valor."""
        ordem = (config or {}).get('ordem_colunas', ORDEM_COLUNAS_PADRAO)
        if ordem not in ORDENS_COLUNAS:
            raise ValueError(
                "ordem_colunas invalida: %r (use uma de %r)"
                % (ordem, ORDENS_COLUNAS))
        return ordem

    @classmethod
    def columnnames(cls, projeto, config):
        column_names=['file','index','time','x','y','pressure', 'status', 'cat1']
        ss = projeto.segmenttree
        lvls = range(1,ss.getLevelCount()+1)
        column_names.extend([u'cat1.L%d'%l for l in lvls])

        if len(projeto.trial_cond_vars):
            nomes_cond = list(projeto.trial_cond_vars.dtype.names)
            if cls._ordem_colunas(config) == 'customreports':
                column_names = nomes_cond + column_names
            else:
                column_names.extend(nomes_cond)

        return column_names

    @classmethod
    def datarows(cls, projeto, config):
        pendata = projeto.pendata

        ss = projeto.segmenttree
        sfile=ss.name

        lvls = range(1,ss.getLevelCount()+1)

        segs_by_lvl=ss.getLeveledSegments()
        catname = ss.name

        cond_primeiro = cls._ordem_colunas(config) == 'customreports'

        cvcolcount=0
        if len(projeto.trial_cond_vars):
            cvcolcount=len(projeto.trial_cond_vars.dtype.names)

        for i in range(pendata.shape[0]):
            dp=pendata[i]


            rowdata = [sfile,i,dp['time'],dp['x'],dp['y'],dp['pressure'],
                       convertSampleStateValue(dp['state']), catname]

            # Go through segment levels finding matching seg at each level for
            # current data point. Use '' for levels where no seg matched
            # data point time, otherwise use segment name.
            for l in lvls:
                dpsegname=cls.missingval
                for seg in segs_by_lvl[l]:
                    if seg.contains(time=dp['time']):
                        dpsegname=seg.name
                        break
                # If no seg was found at this level, none will exist at lower
                # levels for this point, so break the loop. Remaining col vals
                # will automatically be filled in by ReportExporter
                if dpsegname == cls.missingval:
                    break
                rowdata.append(dpsegname)

            if cvcolcount:
                tcv=projeto.getTrialConditionsForSample(i)
                if tcv is None:
                    tcv = [cls.missingval for _ in range(cvcolcount)]
                else:
                    tcv = list(tcv)
                if cond_primeiro:
                    # Com o bloco de condicao na frente, a linha continua curta
                    # no FIM quando o `break` acima corta os niveis de segmento,
                    # entao o padding do ReportExporter segue valendo.
                    rowdata = tcv + rowdata
                else:
                    rowdata.extend(tcv)
            yield rowdata


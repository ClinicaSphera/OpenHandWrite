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
import re

first_cap_re = re.compile('(.)([A-Z][a-z]+)')
all_cap_re = re.compile('([a-z0-9])([A-Z])')

# Caracteres que quebrariam o TSV se aparecessem dentro de um valor. O desktop
# so tratava o TAB, e so na criacao do segmento (mainwin.py:1045); um nome com
# quebra de linha corrompia o arquivo do mesmo jeito. Aqui a troca acontece na
# hora de escrever, entao vale para qualquer valor de qualquer coluna.
# ponytail: TSV sem escaping por paridade com o desktop; migrar para csv quando a compatibilidade for quebrada de proposito.
_TROCA_SEPARADORES = {ord(u'\t'): u'#', ord(u'\n'): u'#', ord(u'\r'): u'#'}


def _sanitizar(valor):
    """Troca TAB/CR/LF por '#' em valores de texto; devolve o resto intacto."""
    if isinstance(valor, str):
        return valor.translate(_TROCA_SEPARADORES)
    return valor


def _float_como_no_py2(v):
    """Reproduz o que `u"{}".format(float)` fazia no Python 2.7.

    O formato vazio de float MUDOU de significado entre as duas versoes: no
    Python 2.7 valia `str(x)` (12 digitos significativos, estilo %g, com '.0'
    garantido quando o resultado sai sem parte fracionaria); a partir do
    Python 3.2 virou `repr(x)`, a menor string que faz round-trip - ate 17
    digitos. np.float64 e subclasse de float e herda a mudanca.

    Sem esta funcao NENHUM relatorio do desktop bate com o do port: as colunas
    de tempo do Relatorio de Segmentos passariam de `11.42` para
    `11.419999999999998` e todas as variaveis de condicao float do Relatorio de
    Amostras ganhariam digitos (`181.484915817` -> `181.4849158169818`).

    np.float32/np.float16 ficam de fora de proposito: nao sao subclasses de
    float, sempre passaram pelo `__str__` do numpy e nao mudaram de
    comportamento entre as duas versoes.
    """
    s = u'%.12g' % v
    if u'.' in s or u'e' in s or u'inf' in s or u'nan' in s:
        return s
    # Py_DTSF_ADD_DOT_0: o str() de float do Python 2 nunca devolvia algo com
    # cara de inteiro ('0' saia como '0.0').
    return s + u'.0'


def _preparar(valor, formatador):
    """Prepara um valor de celula para entrar no .format() da linha.

    `formatador` e o formato declarado pela subclasse em `formating` para
    aquela coluna, ou None quando a coluna usa o padrao u"{}". So no caso
    padrao o float e convertido aqui: uma coluna com formato proprio
    (`{:.3f}`, por exemplo) precisa continuar recebendo o numero.
    """
    if formatador is None and isinstance(valor, float):
        return _float_como_no_py2(valor)
    return _sanitizar(valor)

class ReportExporter(object):
    '''
    ReportExporter is the base class used for any MarkWrite Report.
    New report types (built-in or user defined), must be a subclass 
    of ReportExporter.
    
    ReportExporter is like a report class template for creating tabular 
    style reports. A report can have 1 - C named columns, and 0 - R rows.  
    Each column represents a variable, each row provides the values 
    for the C variables.

    Reports are saved as utf-8 encoded text files. The utf-8 encoding is done
    by the ReportExporter class when the report file is saved, so all string
    type values returned by a ReportExporter subclass should be 
    unicode strings,

    i.e.

        # Good
        ustring = u'This is a unicode string'

        # Bad (maybe)
        astring = 'This is not a unicode string'

    If your strings only contain latin-1 characters, then the above will not
    really matter.

    A report can have the following parts:

    1. Report Preamble: Any text that should be added to the start
         of a report file. This is optional.

    2. Header Row: A list containing the report column names.
         ReportExporter converts the column name list into a utf-8 string,
         with each column name separated by the ReportExporter.sep string.
         The default sep is a tab. The header row line is terminated by the
         ReportExporter.nl string, which is a '\n' by default. The header row
         is optional.

    3. Data Rows: Each data row is a list containing the report column values
         for a single entry in the report. The elements of a data row can be of
         any data type. ReportExporter converts each data row list it receives
         into a ReportExporter.sep separated line, ending with the
         ReportExporter.nl. A report must provide this section, otherwise what
         would be the point of the report? ;) When calculating report values,
         an instance of the MarkWriteProject class is used to access all pen
         data, user defined segments, trial condition variables, etc....

    To create a new report type, create a subclass of the ReportExporter
    class. At minimum, a ReportExporter subclass must implement the following
    parts of the ReportExporter interface. For the example, we will create a
    report type that simply saves out the pen point samples that were loaded
    into project.pendata as a numpy ndarray.

        class RawSampleDataReportExporter(ReportExporter):
            def __init__(self):
                ReportExporter.__init__(self)

            @classmethod
            def columnnames(cls, projeto, config):
                # Return the name of each 'column' of the project.pendata
                # numpy array.
                # O projeto chega como parametro: nao existe mais o atributo
                # de classe 'project', que vazava entre exportacoes.
                return projeto.pendata.dtype.names

            @classmethod
            def datarows(cls, projeto, config):
                # Iterate through the pen data array, yielding each pen sample
                # as a list.
                for pensample in projeto.pendata:
                    yield pensample.tolist()

    This example code has been saved to a file called 'customreports.py',
    which is in the same directory as the MarkWrite.exe. To add other
    custom reports, add the new report class to the same 'customreports.py'
    file. This file is read when MarkWrite.exe is started, and any custom
    report classes are loaded and added to the File->Export menu of the
    application.

    The name of the class is used to generate the name of the report that will
    appear in the MarkWrite application. The report class name to app report
    gui label conversion logic is:
        * Remove 'Exporter' from the end of the class name, if it is present.
        * For each upper case letter in the class name, insert a space char
          prior to it.
        * Add 'Report' to the end of the report label if it does not already
          exist.
    So for the RawSampleDataReportExporter example, the report label displayed
    in the File->Export menu of the MarkWrite application would be
    "Raw Sample Data Report".

    Users of the MarkWrite application will then be able to use the new
    report type.

    Review the doc strings for the full ReportExporter class to learn all the
    different options that can be changed for use in a ReportExporter subclass.
    '''

    # Nao existem mais progress_dialog_title / progress_update_rate: so serviam
    # ao ProgressDialog do PyQtGraph, que saiu junto com a GUI.

    # The separator to use between each column of the report file.
    sep=u'\t'

    # The new line character(s) that should be used to terminate each line of
    # the report.
    nl=u'\n'

    # Specifies the value to use for missing data in a report. This attribute
    # can be used within your own datarows() code for elements of a data row
    # array that should have a missing value.
    # The attribute is also used automatically during report creation to
    # pad the end of any data row list returned from .datarows() that has a
    # length < len(columnnames).
    missingval=u''

    # Optional. When a report is created, each element of a data row list is
    # converted to a string using the Python string .format() method. By
    # default, each value is converted using the default .format() conversion
    # logic. If you want the row data for one or more of the report columns
    # to use a formatter other than the default, add them to this dict.
    # Each key must be equal to one of the reports column names. The value
    # for a given key is the formatting string to use for values of the given
    # column.
    # Using the RawDataReportExporter example created above, to specify that
    # the time column data values should always be saved with six decimal
    # places:
    #
    #     class RawDataReportExporter(ReportExporter):
    #         formating=dict(time=u'{:.6f}')
    #
    # If using custom formatter, you must be sure that the value for the
    # column returned for each data row can be converted without raising an
    # error.
    # For details on all the possible field formatting string options,
    # see https://docs.python.org/2/library/string.html#formatspec
    formating={}


    #
    ## The remaining class attributes should not be reimplemented in a
    ## ReportExporter subclass.
    #

    # O atributo de classe 'project' saiu: era estado global, escrito no inicio
    # de export() e zerado no fim, entao duas exportacoes simultaneas (ou uma
    # que falhasse no meio) enxergavam o projeto errado. Hoje o projeto e
    # parametro de todos os metodos do relatorio.

    def __init__(self):
        pass

    @classmethod
    def columnnames(cls, projeto, config):
        """
        This class method must be implemented by the subclass being created.
        It must return a list of unicode strings, each being the name of a column
        to be used in the generated report.

        :param projeto: instancia de MarkWriteProject.
        :param config: dict de opcoes do relatorio (pode estar vazio).
        :return: list
        """
        return []

    @classmethod
    def datarows(cls, projeto, config):
        """
        This class method must be implemented by the subclass being created.

        For each data row to be included in the report, yield a list
        containing a value for each report column. The list must have the
        same length as .columnnames(), i.e. one value for each column,
        in the order that the column names are specified.

        The method should be a generator, yielding one data row list at a time.
        See the .datarows() method of the sample and segment level report
        classes for examples  of how this is done if needed.
        :return: a yielded list for each data row
        """
        yield []

    @classmethod
    def preamble(cls, projeto, config):
        """
        Optional.
        This class method must be implemented by the subclass being created
        if the report format is to start with a preamble section at the start
        of the report.
        :return: unicode utf-8 encoded text.
        """
        return ''

    #
    ## The remaining class methods should not be reimplemented in a
    ## ReportExporter subclass.
    #

    @classmethod
    def columncount(cls, projeto, config=None):
        """
        ReportExporter subclasses should not override this method.

        Return the number of columns in the report for the given MarkWrite
        project. Note that reports can have different column counts depending
        on the project data. When a report is generated, every row of the
        report will contain columncount() values.

        Every row of a generated report must return a list with
        columncount() elements in it.
        """
        return len(cls.columnnames(projeto, config or {}))

    @classmethod
    def reportlabel(cls):
        """
        ReportExporter subclasses should not override this method.        
        """
        label = cls.__name__
        if label.endswith('Exporter'):
            label = label[:-8]
        if not label.endswith('Report'):
            label = label+'Report'

        s1 = first_cap_re.sub(r'\1 \2', label)
        return all_cap_re.sub(r'\1 \2', s1)

    @classmethod
    def outputfileprefix(cls):
        """
        ReportExporter subclasses should not override this method.        
        """
        return cls.reportlabel().replace(' ','_')

    @classmethod
    def rowformat(cls, colunas):
        """
        ReportExporter subclasses should not override this method.

        :param colunas: lista de nomes de coluna ja calculada.
        :return: a string de formatacao de uma linha inteira, com o terminador.
        """
        rowformater=[]
        for cname in colunas:
            rowformater.append(cls.formating.get(cname,u"{}"))
        return cls.sep.join(rowformater)+cls.nl

    @classmethod
    def defaultfilename(cls, projeto):
        """
        Nome de arquivo padrao do relatorio, igual ao do desktop
        (mainwin.py:1012): '{prefixo}_{nome do projeto}.txt'.
        """
        return u"{}_{}.txt".format(cls.outputfileprefix(), projeto.name)

    @classmethod
    def linhas(cls, projeto, config=None):
        """
        Gerador: devolve uma a uma as linhas do relatorio, ja formatadas e
        terminadas por cls.nl. E o unico lugar que sabe montar o relatorio;
        gravar em arquivo, mandar por HTTP ou contar linhas sao usos deste
        gerador.

        Excecoes levantadas por preamble/columnnames/datarows sobem para quem
        chamou. O desktop as engolia num `except:` nu que gravava um arquivo
        truncado, imprimia o traceback no stdout e devolvia 0 - o pesquisador
        recebia um relatorio incompleto sem nenhum sinal.

        :param projeto: instancia de MarkWriteProject.
        :param config: dict de opcoes especifico do relatorio (ver a subclasse).
        :return: gerador de strings
        """
        config = {} if config is None else config

        preambulo = cls.preamble(projeto, config)
        if len(preambulo) > 0:
            # TODO: Should split into lines and prefix each line
            # with a 'comment' character(s), like '#' is used in python
            yield preambulo + cls.nl

        colunas = cls.columnnames(projeto, config)
        if len(colunas) > 0:
            yield cls.sep.join(colunas) + cls.nl

        formato = cls.rowformat(colunas)
        ncolunas = len(colunas)
        # None onde a coluna usa o formatador padrao u"{}" (ver _preparar).
        formatadores = [cls.formating.get(c) for c in colunas]
        for row in cls.datarows(projeto, config):
            # Preenche o fim das linhas curtas com missingval. E o que permite
            # a uma subclasse parar de montar a linha no meio (o `break` de
            # sample.py) e ainda assim gerar todas as colunas.
            row.extend([cls.missingval,]*(ncolunas-len(row)))
            yield formato.format(*[_preparar(v, f)
                                   for v, f in zip(row, formatadores)])

    @classmethod
    def export(cls, file_path, projeto, config=None):
        """
        ReportExporter subclasses should not override this method.

        Camada fina sobre linhas(): grava o relatorio em file_path.

        Example usage:

            MyReportExporter.export(path_to_output_file, markwrite_app.project)

        :param file_path: Absolute file path to save the report to.
        :param projeto: The MarkWriteProject instance that will be used
                        for data and further calculations by the datarows
                        method.
        :param config: dict de opcoes especifico do relatorio.
        :return: numero de linhas escritas (preambulo e cabecalho inclusos).
        """
        n = 0
        with open(file_path, 'w', encoding='utf-8', newline='') as f:
            for linha in cls.linhas(projeto, config):
                f.write(linha)
                n += 1
        return n

from .sample import PenSampleReportExporter
from .segment import SegmentLevelReportExporter

# Removido o carregamento automatico de 'customreports' via
# importlib.import_module: alem de ser um SyntaxError no Python 3
# (except ImportError, imperr), executava codigo arbitrario encontrado no
# diretorio de trabalho na hora de importar o pacote.


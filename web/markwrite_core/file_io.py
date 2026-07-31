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
import logging
import numpy as np
from .util import getSegmentTagsFilePath, SAMPLE_STATES, contiguous_regions
import codecs
import os
import traceback
from .settings import SETTINGS

logger = logging.getLogger(__name__)


markwrite_pendata_format = [('time', np.float64),
                    ('x', np.int32),
                    ('y', np.int32),
                    ('pressure', np.int16),
                    ('state', np.uint8),
                    # Following are set by MarkWrite
                    ('x_filtered', np.float64),
                    ('y_filtered', np.float64),
                    ('pressure_filtered', np.float64),
                    ('x_velocity', np.float64),
                    ('y_velocity', np.float64),
                    ('xy_velocity', np.float64),
                    ('xy_acceleration', np.float64),
                    ('segment_id', np.uint16)]


class DataImporter(object):
    '''
    Parent class for all data import formatters. Each subclass must implement
    the .validate(file_path), .parse(file_path), and optionally 
    .setstatusdata(pendata)

    Use .asarray(file_path) to return the formatted input data as a numpy array
    with dtype markwrite_pendata_format
    
    The array returned by .asarray() will already have already had status data
    processed by the setstatusdata() implementaton. Default setstatusdata
    is a direct pass through of the pendata array, with no changes made.

    CORRECAO: os importadores eram usados como CLASSE (todos os metodos eram
    classmethod) e guardavam o estado da carga em atributos de classe -
    `hdfFile`, `exp_condvars`, `condvars_names`. Duas cargas no mesmo processo
    dividiam esse estado: o segundo `_load` fechava o HDF5 que o primeiro ainda
    estava lendo, e as variaveis de condicao de um arquivo apareciam no
    relatorio do outro. Agora sao metodos de instancia e cada carga cria o seu
    importador (project.py, MarkWriteProject.__init__).
    '''
    _ADD_SAMPLE_COL_COUNT = 8
    def __init__(self):
        pass

    def validate(self, file_path):
        '''
        Checks that the file pointed to by file_path is formatted as expected
        by the DataImporter subclass being used.
        :param file_path: string providing path to file to open
        :return: bool
        '''
        return True

    def parse(self, file_path):
        '''
        Return a list of tuples, with each tuple representing a single data
        point parsed from the file. Each tuple must have 5 elements, with the
        following format:
            0,  'time', double
            1,  'x', int
            2,  'y', int
            3,  'pressure', int
            4,  'status', uint8

        For example, a list with three data points would look like:

            [(1111, 500, 250, 128, 0),
             (1115, 600, 190, 212, 0),
             (1119, 550, 210, 255, 0)]

        This method is only called if .validate(file_path) returns True.

        :param file_path:
        :return: list
        '''
        return []

    def asarray(self, file_path):
        '''
        Read the file pointed to by file_path, extract the pen digitizer data,
        and return the data as a numpy ndarray.

        :param file_path:
        :return:
        '''
        if self.validate(file_path) is False:
            raise IOError("File could not be imported. Invalid format for DataImporter.")

        txyps_array = [s+(0,)*self._ADD_SAMPLE_COL_COUNT for s in self.parse(file_path)]        
        
        return self.postprocess(np.asarray(txyps_array, markwrite_pendata_format))

    def postprocess(self, pendata):
        """
        Process the pendata array, updating sample data as needed. 
        
        Intended to be used to set the status column of the sample array 
        for data file types that do not provide status information, or can not
        set it within the .parse() method
        
        Default implementation is to return the pendata array unmodified.
        """
        return pendata
#
# E&P Syle Text File Importer (*.eptxyp)
#

class EyePenDataImporter(DataImporter):
    TIME_COLUMN_IX = 0
    X_COLUMN_IX = 1
    Y_COLUMN_IX = 2
    PRESS_COLUMN_IX = 3

    DATA_START_LINE_INDEX = 2

    def __init__(self):
        DataImporter.__init__(self)

    def validate(self, file_path):
        line1 = u'T	X	Y	P'
        with codecs.open(file_path, "r", "utf-8") as f:
            return f.readline().startswith(line1)
        return False

    def parse(self, file_path):
        list_result = []
        with codecs.open(file_path, "r", "utf-8") as f:
            last_sample=None
            for line_index, tab_line in enumerate(f):
                if line_index < self.DATA_START_LINE_INDEX:
                    # skip hearer row and first row of 0's
                    continue
                try:
                    line_tokens = tab_line.split(u'\t')
                    xp = int(line_tokens[self.X_COLUMN_IX].strip())
                    yp = int(line_tokens[self.Y_COLUMN_IX].strip())
                    spress = int(line_tokens[self.PRESS_COLUMN_IX].strip(u' \r\n'))

                    # All samples in txyp file are pressed samples
                    status = SAMPLE_STATES['PRESSED']

                    #skip any 0 pressure samples and set last_sample to None
                    if spress == 0:# and last_sample and last_sample[self.X_COLUMN_IX] == xp and last_sample[self.Y_COLUMN_IX] == yp:
                            # skip sample and set last_sample to None
                            last_sample = None
                            continue

                    if last_sample is None:
                        status += SAMPLE_STATES['FIRST_PRESS']

                    dsample = (float(line_tokens[self.TIME_COLUMN_IX].strip())/1000.0,
                         xp,
                         yp,
                         spress,
                         status
                         ) 
                    last_sample=dsample
                    list_result.append(dsample)

                except IndexError:
                    logger.warning("Note: Skipping Line %d. Contains %d Tokens.", len(list_result), len(line_tokens))

        return list_result
#
# Generic Tab Delimited File Importer  (*.txyp)
#
class TabDelimitedDataImporter(DataImporter):
    TIME_COLUMN_IX = 0
    X_COLUMN_IX = 1
    Y_COLUMN_IX = 2
    PRESS_COLUMN_IX = 3

    DATA_START_LINE_INDEX = 1

    def __init__(self):
        DataImporter.__init__(self)
        # Estado da carga, por INSTANCIA. Ver o comentario em DataImporter.
        self.exp_condvars = None
        self.condvars_names = None

    def validate(self, file_path):
        line1 = u'T	X	Y	P'
        with codecs.open(file_path, "r", "utf-8") as f:
            ffl1=f.readline().strip(u' \r\n')
            return ffl1.startswith(line1)
        return False

    def parse(self, file_path):
        list_result = []
        condvars_array=[]
        with codecs.open(file_path, "r", "utf-8") as f:
            self.exp_condvars = None
            self.condvars_names = None  
            for line_index, tab_line in enumerate(f):
                tab_line = tab_line.strip(u' \r\n')
                if line_index < self.DATA_START_LINE_INDEX:
                    # skip hearer row
                    continue
                try:
                    tab_line = tab_line.replace(u'\t', u' ')
                    if tab_line.startswith(u'!TRIAL_CV_LABELS'):
                        if self.condvars_names is None:
                            line_tokens = tab_line.split(u' ')
                            self.condvars_names = [str(n) for n in line_tokens[1:]]
                        continue

                    if tab_line.startswith(u'!TRIAL_CV_VALUES'):
                        line_tokens = tab_line.split(u' ')
                        condvars_array.append(tuple(line_tokens[1:]))
                        continue
                    
                    line_tokens = tab_line.split(u' ')
                    list_result.append(
                    (float(line_tokens[self.TIME_COLUMN_IX].strip())/1000.0,
                         int(line_tokens[self.X_COLUMN_IX].strip()),
                         int(line_tokens[self.Y_COLUMN_IX].strip()),
                         int(line_tokens[self.PRESS_COLUMN_IX]),
                         0
                         ))

                except IndexError:
                    logger.warning("Note: Skipping Line %d. Contains %d Tokens.", len(list_result), len(line_tokens))

            if self.condvars_names and condvars_array:
                cvdtype=[]
                for i, lt in enumerate(condvars_array[0]):
                    etype = 'U16'
                    try:
                        lt = int(lt)
                        etype = np.int64
                    except:
                        try:
                            lt = float(lt)
                            etype = np.float64
                        except: 
                            pass
                    cvdtype.append((self.condvars_names[i], etype))
                cvdtype = np.dtype(cvdtype)
                    
                temparray_ = []
                for cv_list in condvars_array:
                    temp_elem_=[]
                    for i, cv in enumerate(cv_list):
                        try:
                            cv = int(cv)
                        except:
                            try:
                                cv = float(cv)
                            except: 
                                pass
                        if self.condvars_names[i].find("TRIAL_START")>=0:
                            cv = cv / 1000.0    
                        elif self.condvars_names[i].find("TRIAL_END")>=0:
                            cv = cv / 1000.0    
                        temp_elem_.append(cv)                        
                    temparray_.append(tuple(temp_elem_))
                condvars_array = temparray_

                self.exp_condvars = np.asarray(condvars_array, dtype=cvdtype)
        return list_result

    def postprocess(self,pendata):
        # Set initial sample state to HOVERING or PRESSED based on pressure
        pendata['state'][pendata['pressure']==0]=SAMPLE_STATES["HOVERING"]
        pendata['state'][pendata['pressure']>0]=SAMPLE_STATES["PRESSED"]

        # Calculate ISI value for samples 1-N
        sample_dts = pendata['time'][1:]-pendata['time'][:-1]
                
        # Handle non monotonic time stamped samples
        non_mono_ix = (sample_dts < 0.0).nonzero()[0]    
        if len(non_mono_ix)>0:
            non_mono_ix = non_mono_ix + 1
            logger.warning("Non-monotonic Timestamps Detected. Removing %d "
                           "sample(s) with negative ISIs. Sample Indices: %s",
                           len(non_mono_ix), non_mono_ix)
            # TODO: This code needs updating, it is a quick and dirty fix.
            #       Simply removes samples with negative ISI. In Guidos files,
            #       this seems to only occur within the first few samples
            #       of the file, if at all.
            pendata = np.delete(pendata,non_mono_ix)
            sample_dts = pendata['time'][1:]-pendata['time'][:-1]

        #
        # Detect Series Boundaries Using an ISI Threshold alg.
        #
        # Determine ISI threshold value to use
        if SETTINGS['series_detect_max_isi_msec'] > 0:
            series_isi_thresh = SETTINGS['series_detect_max_isi_msec']/1000.0
        else:
            try:
                series_isi_thresh = np.percentile(sample_dts,99.0,interpolation='nearest')*2.5
            except TypeError: 
                series_isi_thresh = np.percentile(sample_dts,99.0)*2.5
        logger.info("series_isi_thresh: %s", series_isi_thresh)


        # Find sample array ix where ISI threshold is exceeded.
        # These are the series start ix
        series_start_ixs = (sample_dts > series_isi_thresh).nonzero()[0]
        if len(series_start_ixs)>0:
            series_start_ixs=series_start_ixs+1
        # First sample in data file is always a series start.
        series_start_ixs = np.insert(series_start_ixs, 0, 0)
        # Create list of series_start, series_end indexs for slicing
        series_bounds = []  # holds (series_start_ix, series_end_ix, 
                            # series_len, stime, etime, series_dur, series_dur/series_len)
        for i, start_ix in enumerate(series_start_ixs[:-1]):
            end_ix = series_start_ixs[i+1]
            stime, etime = pendata['time'][[start_ix,end_ix-1]]
            sdur = etime - stime 
            slen = end_ix-start_ix
            series_bounds.append((start_ix,end_ix,
                                  slen,stime, etime,sdur,sdur/slen))
        start_ix, end_ix = series_start_ixs[-1], len(pendata)
        stime, etime = pendata['time'][[start_ix,end_ix-1]]
        sdur = etime - stime 
        slen = end_ix-start_ix                         
        series_bounds.append((start_ix,end_ix,
                              slen,stime, etime,sdur,sdur/(slen-1)))

        # For each Sample Series in the data file,
        # 1) handle duplicate sample timestamps
        # 2) set FIRST_PRESS and FIRST_HOVER sample status as needed. 
        for i, sb in enumerate(series_bounds):
            # Cleanup duplicate timestamps after series bounds have been found
            # TODO: This code needs updating, it is a quick and dirty fix.
            #       A constant ISI across all series should really be used.
            dup_ix = (sample_dts[sb[0]:sb[1]] == 0.0).nonzero()[0]# + sb[0]    
            if len(dup_ix)>0:
                start_ix, end_ix, slen, stime, etime, sdur, sampling_interval = sb
                calc_sample_times, calc_isi = np.linspace(etime-slen*sampling_interval,etime,slen,retstep=True)
                logger.warning("Duplicate timestamps found in series %d %s. "
                               "Sample / Duplicate Count: %d / %d. "
                               "Calc. Series ISI: %s. "
                               "Updating Series sample times.",
                               i+1, (stime, etime), slen, len(dup_ix), calc_isi)
                pendata['time'][start_ix:end_ix] = calc_sample_times[:]

            # Update sample state field to include FIRST_PRESS as needed
            run_start_ixs, _, _ = contiguous_regions(pendata['state'][sb[0]:sb[1]] == SAMPLE_STATES["PRESSED"])
            if len(run_start_ixs):
                run_start_ixs = np.array(run_start_ixs, dtype=np.uint32) + sb[0]
                pendata['state'][run_start_ixs]+= SAMPLE_STATES['FIRST_PRESS']        
            # Update sample state field to include FIRST_HOVER as needed
            hover_start_ixs, _, _ = contiguous_regions(pendata['state'][sb[0]:sb[1]] == SAMPLE_STATES["HOVERING"])
            if len(hover_start_ixs):
                hover_start_ixs = np.array(hover_start_ixs, dtype=np.uint32) + sb[0]
                pendata['state'][hover_start_ixs]+= SAMPLE_STATES['FIRST_HOVER']

        # For whole sample array, update series start sample's status
        # with FIRST_ENTER value.
        if len(series_start_ixs):
            pendata['state'][series_start_ixs] += SAMPLE_STATES['FIRST_ENTER']        
        
        # Return pendata array with sample state field populated.
        return pendata

#
# ioHub HDF5 File Importer  (*.hdf5)
#
# PyTables 3 renomeou a API camelCase: openFile -> open_file, getNode -> get_node.
from tables import open_file
from collections import namedtuple

class HubDatastoreImporter(DataImporter):
    WINTAB_TABLET_SAMPLE=91

    def __init__(self):
        DataImporter.__init__(self)
        # Handle do PyTables, por INSTANCIA. Ver o comentario em DataImporter:
        # como atributo de classe, a segunda importacao de HDF5 do processo
        # fechava o arquivo que a primeira ainda estava lendo (ClosedFileError,
        # ou dados truncados sem erro nenhum).
        self.hdfFile = None
        self.exp_condvars = None
        self.condvars_names = None


    def _getEventMappingInformation(self):
        """
        Returns details on how ioHub Event Types are mapped to tables within
        the given DataStore file.
        """
        if self.hdfFile:
            eventMappings=dict()
            class_2_table=self.hdfFile.root.class_table_mapping
            EventTableMapping=namedtuple('EventTableMapping',self.hdfFile.root.class_table_mapping.colnames)
            for row in class_2_table[:]:
                eventMappings[row['class_id']]=EventTableMapping(*row)
            return eventMappings
        return None
        
    def _getPenSampleEvents(self, condition_str = None):
        """
        Get the Pen Sample Events from the iohub hdf5 file.
        Return value is a row iterator for events of that type.
        """
        event_mapping_info=self._getEventMappingInformation().get(self.WINTAB_TABLET_SAMPLE)
        if event_mapping_info:
            cond="(type == %d)"%(self.WINTAB_TABLET_SAMPLE)
            if condition_str:
                cond+=" & "+condition_str
            # A coluna table_path da tabela class_table_mapping e um campo 'S*'
            # do hdf5, que no Python 3 chega como bytes (np.bytes_) e faz
            # get_node levantar TypeError. No Python 2 era str e funcionava.
            table_path = event_mapping_info.table_path
            if isinstance(table_path, bytes):
                table_path = table_path.decode('utf-8')
            # next(...) substitui o .next() do Python 2. O comportamento e
            # mantido igual ao legado: avanca o iterador uma vez e devolve o
            # proprio objeto Row, que continua iteravel a partir dai.
            return next(self.hdfFile.get_node(table_path).where(cond))
        return []

    def _close(self):
        if self.hdfFile:
            self.hdfFile.close()
            self.hdfFile = None
    
    def _load(self, file_path):
        try:
            self._close()
            self.hdfFile=open_file(file_path, 'r')
            return self.hdfFile
        except:
            logger.error("Error openning ioHub HDF5 file.")
            traceback.print_exc()
        return None

    def validate(self, file_path):
        file_valid = False
        if self._load(file_path):
            if self._getPenSampleEvents():
                file_valid = True    
        self._close()
        return file_valid

    def parse(self, file_path):
        list_result = []
        if self._load(file_path) is None:
            return list_result

        for r in self._getPenSampleEvents():
            list_result.append((
                             r['time'],
                             r['x'],
                             r['y'],
                             r['pressure'],
                             r['status'] # state field
                             ))

        try:
            self.exp_condvars = None
            self.condvars_names = None            
            cv_group = self.hdfFile.root.data_collection.condition_variables
            if "EXP_CV_1" in cv_group._v_leaves:
                self.exp_condvars = cv_group._v_leaves["EXP_CV_1"].read()
                self.condvars_names = self.exp_condvars.dtype.names
        except:
            self.exp_condvars = None
            self.condvars_names = None

        self._close()
        return list_result

    def __del__(self):
        self._close()

#
# XML Format Importer (*.xml)
#
import xml.etree.ElementTree as ET

class XmlDataImporter(DataImporter):
    def __init__(self):
        DataImporter.__init__(self)

    def validate(self, file_path):
        try:
            xml_root = ET.parse(file_path)
            # TODO: Use element near start of file to verify that XML
            # file contains expected format. For example "xmlns:tns"
            return xml_root is not None
        except:
            pass
        return False

    def parse(self, file_path):
        list_result = []
        xml_root = ET.parse(file_path).getroot()
        for stroke_set in xml_root.iter(u'strokes'):
            si=0
            for stroke in stroke_set.iter(u'stroke'):
                status = SAMPLE_STATES['PRESSED']
                if si == 0:
                    status += SAMPLE_STATES['FIRST_PRESS']

                list_result.append((int(stroke.get("Time"))/1000.0,
                                int(stroke.get("X")),
                                int(stroke.get("Y")),
                                1, # pressure, always 1
                                status))
                si+=1

        return list_result

################################################################################

def loadPredefinedSegmentTagList(file_name=u'default.tag'):
    tag_file_path = getSegmentTagsFilePath(file_name)
    with codecs.open(tag_file_path, "r", "utf-8") as f:
        return [tag.strip() for tag in f if len(tag.strip())>0]

################################################################################

import pickle

# A conversao QColor <-> tupla RGB que existia neste par de funcoes servia
# apenas para persistir as cores da GUI (SETTINGS do PyQtGraph). Sem GUI, o
# unico consumidor e o arquivo de projeto .mwp, que nao guarda cores.

def readPickle(file_path, file_name):
    abs_file_path = os.path.join(file_path,file_name)
    dobj=None
    if os.path.isfile(abs_file_path):
        # encoding='latin1' e o que permite ler pickles gravados pelo MarkWrite
        # Python 2 (arrays numpy e str de 8 bits) sem UnicodeDecodeError.
        with open(abs_file_path, 'rb') as f:
            dobj = pickle.load(f, encoding='latin1')
    return dobj

def writePickle(file_path, file_name, dictobj):
    abs_file_path = os.path.join(file_path,file_name)
    if not os.path.exists(file_path):
        os.makedirs(file_path)
    with open(abs_file_path, 'wb') as f:
        pickle.dump(dict(dictobj), f, pickle.HIGHEST_PROTOCOL)

################################################################################


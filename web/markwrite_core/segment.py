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
from collections import OrderedDict
from operator import attrgetter
from weakref import proxy, ProxyType,WeakValueDictionary
import numpy as np
from .settings import SETTINGS, X_FIELD, Y_FIELD

logger = logging.getLogger(__name__)


class _EstadoDaArvore(object):
    """
    Estado compartilhado por UMA arvore de segmentos: contador de ids, indice
    id -> segmento, projeto dono e contagem total de segmentos.

    CORRECAO: os quatro eram atributos de CLASSE de PenDataSegmentCategory,
    ou seja, um unico jogo de valores para o processo inteiro. Com dois
    projetos vivos ao mesmo tempo (upload concorrente, cache de sessao) o
    segundo sequestrava o primeiro em silencio: `id2obj[0]` passava a apontar
    para a raiz do projeto novo (um segmento criado no projeto A nascia na
    arvore de B) e `_project` passava a apontar para o pendata novo (as
    colunas start_index/end_index/prev_penpress_time/next_penpress_time do
    Relatorio de Segmentos saiam do arquivo errado, ou o relatorio quebrava
    com ValueError). Agora cada raiz cria o seu estado e os filhos o recebem
    do pai.
    """
    def __init__(self):
        self.nextid = 0
        self.id2obj = WeakValueDictionary()
        self.project = None
        self.totalsegmentcount = 0


class PenDataSegmentCategory(object):
    """
    PenDataSegmentCategory is the root of a MarkWriteProject segment tree.
    Currently MarkWrite only supports a single root segment node, which covers
    the all pendata samples.

    When a user creates a Segment in the MarkWrite GUI App, a PenDataSegment
    is created, which is a subclass of this class.
    """
    _serialize_attributes=(
                            '_name',
                            'id',
                            '_childsegment_ids',
                            'timerange',
                            #'children', # children is filled directly by toDict()
                            '_locked',
                            'totalsegmentcount'
                          )
    def __init__(self, name=None, parent=None, project=None, id=None):
        self._name=name
        if name is None:
            self._name = u"Default Segment Category"

        # weakref.proxy to this segment's parent segment.
        # If segment is child of project node in gui tree, then parent
        # should be None.
        # Get using parent property.
        # O parent e resolvido ANTES do id porque o contador de ids agora vem
        # do estado da arvore, e o estado da arvore vem do pai.
        self._parent = None
        if parent:
            if isinstance(parent,ProxyType):
                self._parent = parent
            else:
                self._parent = proxy(parent)

        if self._parent is None:
            # Raiz: comeca uma arvore nova, com contador e indice proprios.
            # (O antigo parametro clear_lookup saiu: com o indice por arvore
            # nao ha mais nada global para limpar.)
            self._estado = _EstadoDaArvore()
        else:
            self._estado = self._parent._estado

        if id is not None:
            self.id = id
        else:
            self._id = self.nextid

        self._estado.id2obj[self._id]=self

        # List of 0 - N child (sub) segments associated with this segment.
        # If segment has no children, then _childsegments should be [].
        # Get childsegments property.
        self._childsegments = []
        self._childsegment_ids=[]

        # If a segment is locked, it can not be deleted or modified.
        self._locked=False

        self._cond_vars=None

        if project:
            if isinstance(project,ProxyType):
                self._estado.project = project
            else:
                self._estado.project = proxy(project)

    @property
    def id2obj(self):
        """
        Indice id -> segmento da arvore a que este segmento pertence.

        :return: WeakValueDictionary
        """
        return self._estado.id2obj

    @property
    def totalsegmentcount(self):
        """
        Numero de segmentos criados nesta arvore.

        :return: int
        """
        return self._estado.totalsegmentcount

    @totalsegmentcount.setter
    def totalsegmentcount(self, n):
        self._estado.totalsegmentcount = n

    @property
    def nextid(self):
        nid = self._estado.nextid
        self._estado.nextid += 1
        return nid

    @property
    def id(self):
        """
        A unique positive int value identifying the segment.

        :return: int
        """
        return self._id

    @id.setter
    def id(self, n):
        """
        TODO: Ensure id being set is not already in use by another segment in
              the project.
        :param n:
        :return: None
        """
        self._id = n
        if self._estado.nextid <= n:
            self._estado.nextid = n+1

    @property
    def name(self):
        """
        Return the segment's name / label.

        :return: basestring
        """
        return self._name

    @name.setter
    def name(self, n):
        """
        Set the segment's name / label.


        :param n:
        :return:
        """
        self._name = n

    @property
    def locked(self):
        """
        Return whether the segment is in a locked state or not.
        If a segment is locked, it can not be deleted from the project and it's
        name can not be set.

        :return: bool
        """
        return self._locked

    @locked.setter
    def locked(self, l):
        """
        Set whether the segment is locked or not. When a
        segment is locked (l = True), it can not be deleted from the project
        and it's name can not be changed.

        :param l: bool
        :return: None
        """
        self._locked = l

    @property
    def cond_vars(self):
        """
        The property is of of use when the current project was created from
        loading an ioHub HDF5 file.

        Returns the experiment condition variables associated with the
        Trial Segment (l1seg) of the current segment's (which maybe self).

        :return: ndarray
        """
        if self._cond_vars:
            return self._cond_vars
        if self.l1seg:
            return self.l1seg._cond_vars

    @cond_vars.setter
    def cond_vars(self, cv):
        """
        cond_vars property setter. To be used by MarkWrite GUI app only.

        :param cv:
        :return: None
        """
        self._cond_vars = cv
        
    @property
    def children(self):
        """
        If the current segment has children, return them as a list of
        PenDataSegment objects. Child segments are returned sorted
        by segment start time.

        :return: list of 0 to N PenDataSegment objects
        """
        return self._childsegments

    def getChildIndex(self, segment):
        """
        Return the index of `segment` within the current segments children.

        :param segment: PenDataSegment
        :return: int
        """
        return self._childsegment_ids.index(segment.id)

    def addChild(self, s):
        """
        This method can only be used by the MarkWrite GUI app.

        :param s:
        :return:
        """
        self._childsegments.append(s)
        self._childsegments = sorted(self._childsegments, key=attrgetter('starttime'))
        self._childsegment_ids.insert(self._childsegments.index(s),s.id)
        self._estado.totalsegmentcount+=1

    def removeChild(self, s):
        """
        This method can only be used by the MarkWrite GUI app.

        Remove the PenDataSegment `s` from the current segments children.
        :param s: PenDataSegment
        :return: None
        """
        seg_index = self._childsegment_ids.index(s.id)
        self._childsegment_ids.remove(s.id)
        self._childsegments.pop(seg_index)
        self._estado.totalsegmentcount-=1

    @property
    def parent(self):
        """
        Return the parent of the current segment, or None if the current segment
        is the root segment of the project.

        :return: PenDataSegment or None
        """
        return self._parent

    @parent.setter
    def parent(self, s):
        self._parent = s

    def hasChildren(self):
        """
        Return True if the current segment has >= 1 child segment.

        :return: bool
        """
        return len(self.children)>0

    def isRoot(self):
        """
        Return True if the current segment is the top level, root, segment
        of the project.

        If True, then the current segment will equal the project.segmenttree
        object.

        :return: bool

        """
        return self.parent is None

    def getRoot(self):
        """
        Return the root segment for the project.

        :return: PenDataSegmentCategory
        """
        p = self
        while p.parent is not None:
            p=p.parent
        return p

    @property
    def project(self):
        """
        Return a proxy to the MarkWriteProject that the segment is part of.

        :return: MarkWriteProject
        """
        return self._estado.project

    @property
    def path(self):
        """
        Return a list of segment names, representing the current segments
        position within the project's segment hierarchy. The first element of
        the path list is always the project's root segment name. The last
        element of the path list is the current parent segment's name.

        :return: list of basestrings
        """
        spath=[]
        p = self.parent
        while p is not None:
            spath.append(str(p.name))
            p=p.parent
        return spath[::-1]

    @property
    def tree(self):
        """
        Return a list of PenDataSegments. The first element of
        the list is the parent of the current segment. The last
        element of the list is always the root segment.

        :return: list of PenDataSegments
        """
        spath=[]
        p = self.parent
        while p is not None:
            spath.append(p)
            p=p.parent
        return spath

    def _args2kwargs(self, args, kwargs={}):
        # np.float / np.int (aliases do numpy para os tipos embutidos) foram
        # removidos do numpy 1.24; np.floating / np.integer sao as classes-base
        # que ja cobriam np.float32/64 e np.int16/32/64 da lista original.
        for a in args:
            arghandled = True
            if isinstance(a, (float, np.floating)):
                kwargs.setdefault('time',a)
            elif isinstance(a, (int, np.integer)):
                kwargs.setdefault('pressure',a)
            elif isinstance(a, PenDataSegment):
                kwargs.setdefault('child',a)
            elif isinstance(a, str):
                kwargs.setdefault('tag',a)
            elif isinstance(a, (list, tuple)):
                if len(a)==2:
                    i,j=a
                    if isinstance(i, (float, np.floating)):
                        kwargs.setdefault('timeperiod',(i,j))
                    elif isinstance(i, (int, np.integer)):
                        kwargs.setdefault('position',(i,j))
                    else:
                        arghandled=False
                else:
                    arghandled=False
            else:
                arghandled=False

            if not arghandled:
                logger.error("Error: Segment.contains ambigious arg: %s", a)
        return kwargs

    def contains(self, *args, **kwargs):
        """
        Returns True if all arguments passed to the method evaluate to be
        'within' the current segment. The definition of 'within' depends on the
        argument data type or kwarg name.

        | arg data types | kwarg name | evaluation |
        | float, np.floating | time       | self.starttime <= time <= self.endtime |
        | list or tuple of two floats | position   | np.any((self.pendata[X_FIELD]==x) & (self.pendata[Y_FIELD]==y)) |
        | int, np.integer | pressure   | np.any(self.pendata['pressure']==v) |
        | list or tuple of two ints | timeperiod | timeperiod[0] > self.starttime and timeperiod[1] < self.endtime |
        | str | tag        | self.name == tag |
        | PenDataSegment | child      | child.id in self._childsegment_ids|

        :return: bool
        """
        kwargs = self._args2kwargs(args,kwargs)
        for k,v in kwargs.items():
            if k == 'time':
                return self.starttime <= v <= self.endtime
            elif k == 'position':
                x, y = v
                # CORRECAO: sem os parenteses, `&` tem precedencia maior que
                # `==` e a expressao virava a comparacao encadeada
                # `pendata[X] == (x & pendata[Y]) == y`, que em ndarray levanta
                # ValueError ("truth value of an array is ambiguous"). O teste
                # de posicao nunca respondia; sempre estourava.
                return np.any((self.pendata[X_FIELD]==x) & (self.pendata[Y_FIELD]==y))
            elif k == 'pressure':
                return np.any(self.pendata['pressure']==v)
            elif k == 'timeperiod':
                stime, etime = v
                return stime > self.starttime and etime < self.endtime
            elif k == 'tag':
                # CORRECAO: era `self.name is v`, identidade de objeto. Nomes de
                # segmento sao montados em tempo de execucao (u"Trial%d" % n),
                # entao a comparacao so dava True por acaso, quando o CPython
                # reaproveitava a mesma str. Comparacao de tag e por valor.
                return self.name == v
            elif k == 'child':
                return v.id in self._childsegment_ids
            else:
                logger.error("Error: Segment.contains ambigious kwarg: %s : %s", k, v)
                return False
    @property
    def level(self):
        """
        The number of parent segments to reach the root segment.
        The root segment has level == 0.

        :return: int
        """
        lvl = 0
        p = self.parent
        while p is not None:
            lvl+=1
            p = p.parent
        return lvl

    def getLevelCount(self, curlvl=None, visitedlvls=None):
        """
        Return the maximum level depth in the project segment tree.

        :return: int
        """
        # CORRECAO: visitedlvls tinha [] como default mutavel, compartilhado
        # entre todas as chamadas. Os niveis de um arquivo vazavam para o
        # proximo e o resultado so crescia, inflando o numero de colunas
        # cat1.L* do relatorio de amostras.
        if visitedlvls is None:
            visitedlvls=[]

        if curlvl is None:
            curlvl=self.level

        if curlvl not in visitedlvls:
            visitedlvls.append(curlvl)

        for c in self.children:
            c.getLevelCount(curlvl+1,visitedlvls)
        return max(visitedlvls)

    def getLeveledSegments(self, curlvl=None, segsbylvl=None):
        """
        Return a dict with all segment levels as the keys,
        and a list of all the PenDataSegments at a given level,
        regardless of parent, as the dict values.

        :return: dict
        """
        if segsbylvl is None:
            segsbylvl = OrderedDict()
        if curlvl is None:
            curlvl=self.level+1

        if curlvl not in segsbylvl:
            segsbylvl[curlvl]=[]

        # CORRECAO: o ramo `if self.parent:` percorria self.parent.children, ou
        # seja, coletava os filhos dos IRMAOS em vez dos proprios filhos. Como a
        # recursao visita todos os irmaos e a lista deduplica, chamando na raiz
        # o conjunto final saia igual - so que montado N vezes (O(N^2) por
        # nivel). Ja para uma chamada em sub-arvore (seg.getLeveledSegments())
        # o resultado vinha errado: trazia segmentos de outros ramos. Os dois
        # ramos viram um so, que e o que a docstring sempre prometeu.
        for s in list(self.children):
            if s not in segsbylvl[curlvl]:
                segsbylvl[curlvl].append(s)

        for c in self.children:
            c.getLeveledSegments(curlvl+1,segsbylvl)

        return segsbylvl

    @property
    def l1seg(self):
        """
        Return the current segment's level 1 parent.

        :return: PenDataSegment
        """
        segtree=self.tree
        if len(segtree) == 1:
            return self
        elif len(segtree) > 1:
            return segtree[-2]
            
    @property
    def pendata(self):
        """
        Return the pen samples contained within the segment time period.

        :return: ndarray
        """
        return self._estado.project.pendata

    @property
    def starttime(self):
        """
        Return the current segment's sec.msec start time.
        This will be equal to `self.pendata['time'][0]`.

        :return: float
        """
        return self.pendata['time'][0]

    @property
    def endtime(self):
        """
        Return the current segment's sec.msec end time.
        This will be equal to `self.pendata['time'][-1]`.

        :return: float
        """
        return self.pendata['time'][-1]

    @property
    def duration(self):
        """
        Return the sec.msec duration of the segment, which is equal to
        self.endtime - self.starttime.

        :return: float
        """
        return self.pendata['time'][-1] - self.pendata['time'][0]

    @property
    def timerange(self):
        """
        Return the segment's starttime, endtime as an array of two sec.msec
        times.

        :return:
        """
        return self.pendata['time'][[0,-1]]

    @timerange.setter
    def timerange(self, v):
        pass

    @property
    def pointcount(self):
        """
        Return the number of pen samples that are contained in the segment.

        :return: int
        """
        return self.pendata.shape[0]

    @property
    def nonzeropressurependata(self):
        """
        Return the pen samples contained within the segment time period where
        the samples pressure value is greater than 0.

        :return: ndarray
        """
        return self.pendata[self.pendata['pressure']>0]

    @property
    def zeropressurependata(self):
        """
        Return the pen samples contained within the segment time period where
        the samples pressure value is equal to 0.

        :return: ndarray
        """
        return self.pendata[self.pendata['pressure']==0]

    def calculateTrimmedSegmentIndexBoundsFromTimeRange(self, starttime, endtime):
        """
        Calculates the first and last array indices in self.project.pendata
        that would be used for creating a segment with the uncorrected
        time range provided by starttime, endtime.

        CORRECAO: era classmethod e lia `cls._project`, o projeto carregado por
        ULTIMO no processo. E este metodo que alimenta as colunas de indice do
        Relatorio de Segmentos, entao carregar um segundo arquivo fazia o
        relatorio do primeiro sair com indices do segundo (ou quebrar). Agora e
        metodo de instancia e usa o projeto da propria arvore.

        :param starttime:
        :param endtime:
        :return:
        """
        pendata = self._estado.project.pendata
        mask = None
        if SETTINGS['new_segment_trim_0_pressure_points']:
            mask = (pendata['time'] >= starttime) & (pendata['time'] <=endtime) & (pendata['pressure'] > 0)
        else:
            mask = (pendata['time'] >= starttime) & (pendata['time'] <= endtime)
        nonzero_ixs=np.nonzero(mask)[0]
        if nonzero_ixs.shape[0]>0:
            return nonzero_ixs[[0,-1]]
        return []

    def toDict(self):
        """
        Returns a dict representation of the segment, suitable for serialization
        as part of a serializable markwrite project representation.

        :return: dict
        """
        segdict = dict()
        for a in self._serialize_attributes:
            if hasattr(self, a):
                pa = getattr(self,a)
                if callable(pa):
                    pa = pa()
                if hasattr(pa, 'toDict'):
                    pa = pa.toDict()
                segdict[a] = pa
            else:
                logger.error("### Segment.toDict Error: %s is not a member of "
                             "the segment class", a)

        segdict['child_segments']=[]
        for cs in self.children:
            segdict['child_segments'].append(cs.toDict())
        return segdict

    @classmethod
    def fromDict(cls, d, project=None, parent = None):
        """
        This method should only be used by the MarkWrite GUI app.

        Return a PenDataSegmentCategory or PenDataSegment instance given the
        data provided in `d`.

        :return: PenDataSegment
        """
        if parent is None:
            seg = PenDataSegmentCategory(name=d['_name'], project=project, id=d['id'])
            seg.totalsegmentcount=d['totalsegmentcount']
        else:
            pd = parent.project.getPenDataForTimePeriod(*d['timerange'])
            seg = PenDataSegment(name=d['_name'], pendata=pd, parent=parent, fulltimerange=d['timerange'], id=d['id'])

        seg._childsegment_ids=d['_childsegment_ids']
        seg._locked=d['_locked']

        for cs in d['child_segments']:
           seg._childsegments.append(PenDataSegment.fromDict(cs, project, seg))

        return seg

    def propertiesTableData(self):
        """
        This method should only be used by the MarkWrite GUI app.

        Return a dict of segment properties to display in the Selected Project
        Tree Node Object Properties Table.

        :return: dict of segmentcategory properties to display
        """
        project_properties = OrderedDict()
        project_properties['Name'] = [self.name,]
        project_properties['ID'] = [self.id,]
        project_properties['Start Time'] = ["%.3f"%self.starttime,]
        project_properties['End Time'] = ["%.3f"%self.endtime,]
        project_properties['Duration'] = ["%.3f"%self.duration,]
        project_properties['# Total Samples'] = [self.pointcount,]
        project_properties['# No Pressure Samples'] = [self.zeropressurependata.shape[0],]
        project_properties['# Runs'] = ['TODO',]
        project_properties['Preceding Pen-Lift Duration'] = ['TODO',]
        project_properties['Hierarchy Path'] = [self.path,]
        project_properties['Hierarchy Level'] = [self.level,]
        project_properties['Child Count'] = [len(self.children),]
        return project_properties

class PenDataSegment(PenDataSegmentCategory):
    """
    PenDataSegment class is used to store a single segments information.
    Other than the project`s root segment, which is an instance of the parent
    PenDataSegmentCategory class, all segments within a project are instances of
    PenDataSegment.
    """
    def __init__(self, name=None, pendata=None, parent=None, fulltimerange=None, id=None):
        """
        PenDataSegment class is used when a segment is created within the
        MarkWrite App.

        `pendata` is a slice from the `project.pendata` ndarray, containing
        only the samples that fall within the segments time period.

        If `fulltimerange` arg is provided, the segments `starttime` , `endtime`
        properties equal fulltimerange[0] , fulltimerange[1], otherwise the
        segments `starttime` equals `pendata['time'][0]` and `endtime` equals
        `pendata['time'[-1]`.

        :param name: basestring : Name / Label given for the segment.
        :param pendata: ndarray : pendata array of samples contained within the segment
        :param parent: PenDataSegment: proxy to the parent segment
        :param fulltimerange: [float, float] or None: Exact start and end times to use for the segment.
        :param id: int: Segment id. Only used when recreating segments from a saved .mpw file.
        :return: PenDataSegment
        """
        PenDataSegmentCategory.__init__(self, name, parent, id=id)

        if fulltimerange is None:
            fulltimerange = pendata['time'][[0,-1]]
        self._timerange = fulltimerange

        if self._name is None:
            self._name="Segment %d"%(self._id)

        self._pendata=pendata

        self.tableprops = None

        parent.addChild(self)

    @property
    def pendata(self):
        return self._pendata

    @property
    def starttime(self):
        """
        The start time of the segment.

        Depending on app settings and other
        conditions when the segment was created, a segments starttime may not
        equal the segment's first sample time.

        `starttime` will always be `<= self.pendata['time'][0]`

        :return: float: sec.msec time format
        """
        return self._timerange[0]

    @property
    def endtime(self):
        """
        The end time of the segment.

        Depending on app settings and other conditions when the segment
        was created, a segments `endtime` may not equal the
        segment's last sample time.

        `endtime` will always be `>= self.pendata['time'][-1]`

        :return: float: sec.msec time format
        """
        return self._timerange[1]

    @property
    def duration(self):
        return self._timerange[1]-self._timerange[0]

    @property
    def timerange(self):
        return self._timerange

    @timerange.setter
    def timerange(self, tr):
        self._timerange = tr

    @pendata.setter
    def pendata(self, n):
        self._pendata = n

    def propertiesTableData(self):
        """
        This method should only be used by the MarkWrite GUI app.

        Return a dict of segment properties to display in the Selected Project
        Tree Node Object Properties Table.

        :return: dict of segmentcategory properties to display
        """
        ix_bounds = self.calculateTrimmedSegmentIndexBoundsFromTimeRange(self.starttime, self.endtime)
        min_ix, max_ix = 'N/A','N/A'
        period_count = 0
        if len(ix_bounds)>0:
            min_ix, max_ix = ix_bounds
            start_ixs,stop_ixs,lengths=self._estado.project.nonzero_region_ix
            period_count = np.nonzero(np.logical_and(start_ixs<max_ix,start_ixs>=min_ix))[0].shape[0]
        project_properties = OrderedDict()
        project_properties['Name'] = [self.name,]
        project_properties['ID'] = [self.id,]
        project_properties['Start Time'] = ["%.3f"%self.starttime,]
        project_properties['End Time'] = ["%.3f"%self.endtime,]
        project_properties['Duration'] = ["%.3f"%self.duration,]
        project_properties['Start / End Index'] = [(min_ix,max_ix)]
        project_properties['# Total Samples'] = [self.pointcount,]
        project_properties['# No Pressure Samples'] = [self.zeropressurependata.shape[0],]
        project_properties['# Runs'] = [period_count,]
        #project_properties['Last Pen-Lift Duration'] = ['TODO',]
        if self.l1seg and self.l1seg.locked:
            project_properties['Current Trial'] = [self.l1seg.name,]
        project_properties['Hierarchy Path'] = [u"->".join(self.path[1:]),]
        project_properties['Hierarchy Level'] = [self.level,]
        project_properties['Child Count'] = [len(self.children),]
        return project_properties
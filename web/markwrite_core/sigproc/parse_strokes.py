# -*- coding: utf-8 -*-
"""
Created on Fri May 10 11:44:42 2019

@author: sol
"""
import logging

import numpy as np
from numpy import (sqrt, square, diff, cumsum, append, sign, vectorize,
                   arctan2, pi, where, abs, hypot)
from scipy import signal
from ..settings import SETTINGS
from . import detect_peaks

logger = logging.getLogger(__name__)

def parse_using_sample_field(pen_samples):
    """
    Find stroke boundary positions within pen_samples array. 
    
    pen_samples only contains the sample data for a single sample run
    (as defined by associated settings), not all the pen data.
    """
    ppp_minima = None
    
    edge_type = SETTINGS['stroke_detect_edge_type']
    if edge_type == 'none':
        edge_type = None
    vtype = SETTINGS['stroke_detect_peak_or_valley']
    # vtype 'Minima' == True        
    valley_types = [True,]
    if vtype == 'Maxima':
        valley_types = [False,]
    elif vtype == 'Minima & Maxima':
        valley_types = [True, False]
        
    for vt in valley_types:
        if ppp_minima is None:
            ppp_minima = detect_peaks(pen_samples[SETTINGS['stroke_detect_algorithm']],
                              mph=None,
                              mpd=SETTINGS[
                                  'stroke_detect_min_p2p_sample_count'],
                              edge=edge_type,
                              valley=vt)
        else:
            ppp_minima2 = detect_peaks(pen_samples[SETTINGS['stroke_detect_algorithm']],
                              mph=None,
                              mpd=SETTINGS[
                                  'stroke_detect_min_p2p_sample_count'],
                              edge=edge_type,
                              valley=vt)
                              
            ppp_minima = np.append(ppp_minima, ppp_minima2)
            ppp_minima.sort()

    return ppp_minima
    

# CORRECAO: `_dat`, `temporal_resolution` e `spatial_resolution` eram globais
# de MODULO. Toda a deteccao de strokes escrevia neles, entao duas cargas
# simultaneas no mesmo processo (dois uploads, duas threads) se sobrescreviam:
# ou saia KeyError (as chaves sao apagadas no fim de cada chamada) ou, pior,
# stroke_boundaries calculado sobre as amostras do OUTRO arquivo, sem erro
# nenhum. Agora o dicionario nasce local em parse_velocity_and_curvature e
# viaja como parametro; as duas resolucoes tambem.

def parse_velocity_and_curvature(series, all_series_dat=None, series_id=None,
                                 progresso=None):
    """
    Find stroke boundary positions within series pen samples array.

    series only contains the sample data for a single sample series / run
    (as defined by associated settings), not all the pen data.

    progresso e o callback opcional progresso(frac, codigo) do projeto. Aqui
    ele so recebe avisos (frac=None), nunca progresso: sao o unico canal que
    conta ao pesquisador que os dados NAO foram filtrados como esperado.
    """
    dat = dict()
    if all_series_dat is not None and series_id is not None:
        all_series_dat[series_id]=dat
    spatial_resolution = SETTINGS['device_spatial_resolution']
    temporal_resolution = SETTINGS['device_temporal_resolution']

    if temporal_resolution == 0.0:
        misi = diff(series['time']).mean()
        temporal_resolution = 1.0 / misi
        if np.isnan(temporal_resolution) or np.isnan(misi):
            logger.warning("Setting resolution to default: %s %d",
                           1.0 / 0.01, len(series))
            if progresso:
                progresso(None, 'TAXA_AMOSTRAGEM_INFERIDA')
            misi = 0.01
            temporal_resolution = 1.0 / misi
    dat['x.fc5'] = butter_it(series['x'], 5, temporal_resolution, progresso)
    dat['x.fc10'] = butter_it(series['x'], 10, temporal_resolution, progresso)
    dat['y.fc5'] = butter_it(series['y'], 5, temporal_resolution, progresso)
    dat['y.fc10'] = butter_it(series['y'], 10, temporal_resolution, progresso)
    
    dat['series_sample_index'] = np.arange(len(series['time'])) 
    # Calculate velocity data
    # NOTE: velocity array index -1 is a copy of index -2 so velocity array 
    # == input array size.
    (dat['vx.fc5'], 
     dat['vy.fc5'], 
     dat['vxy.fc5']) = get_velocity(series['time'], dat['x.fc5'], dat['y.fc5'],
                                    temporal_resolution, spatial_resolution)

    (dat['vx.fc10'],
     dat['vy.fc10'],
     dat['vxy.fc10']) = get_velocity(series['time'], dat['x.fc10'],
                                     dat['y.fc10'], temporal_resolution,
                                     spatial_resolution)

    # Calculate local minima / maxima for xy velocity fc5 and fc10
    # Extrema are stored as index lists that can be used to access xy_fc*
    extrema = diff(sign(diff(dat['vxy.fc10'])))
    dat['vxy.fc10.minima'] = (extrema > 0).nonzero()[0] + 1
    dat['vxy.fc10.maxima'] = (extrema < 0).nonzero()[0] + 1 
    extrema = diff(sign(diff(dat['vxy.fc5'])))
    dat['vxy.fc5.minima'] = (extrema > 0).nonzero()[0] + 1
    dat['vxy.fc5.maxima'] = (extrema < 0).nonzero()[0] + 1 
    del extrema
    
    # Assign the first and the last element of a series as an extreme.
    fixup_extrema(dat, 10)
    fixup_extrema(dat, 5)
    
    # Build dat[vxy.fc*.extrema] arrays,
    # where -1 = minima, +1 = maxima, all other elements = 0.
    dat['vxy.fc10.extrema'] = np.zeros(len(dat['vxy.fc10']))
    dat['vxy.fc10.extrema'][dat['vxy.fc10.minima']] = -1
    dat['vxy.fc10.extrema'][dat['vxy.fc10.maxima']] = 1

    dat['vxy.fc5.extrema'] = np.zeros(len(dat['vxy.fc5']))
    dat['vxy.fc5.extrema'][dat['vxy.fc5.minima']] = -1
    dat['vxy.fc5.extrema'][dat['vxy.fc5.maxima']] = 1

    # Get nearest fc10_max to each fc5_max
    def find_nearest_maxfc10(value):
        return find_nearest(dat['vxy.fc10.maxima'], value)

    # Any indices MISSING from NN are supernumerous maxima vxy.fc10 point.
    #NN = vectorize(find_nearest_maxfc10)(dat['vxy.fc5.maxima'])

    ## Calculate DAlpha Extrema

    # Approximate dalpha for fc10
    dalpha = get_dalpha(dat, 10, spatial_resolution)

    dat['vxy.fc10.minima.dalpha'] = np.zeros(len(series['time']), dtype=np.float64)
    dat['vxy.fc10.minima.dalpha'][dat['vxy.fc10.minima']] = dalpha
    
    # np.int era so um alias para o int embutido e foi removido do numpy 1.24.
    pre_ix = dat['vxy.fc10.minima.pre']
    dat['vxy.fc10.minima.pre'] = np.zeros(len(series['time']), dtype=int)
    dat['vxy.fc10.minima.pre'][dat['vxy.fc10.minima']] = pre_ix

    post_ix = dat['vxy.fc10.minima.post']
    dat['vxy.fc10.minima.post'] = np.zeros(len(series['time']), dtype=int)
    dat['vxy.fc10.minima.post'][dat['vxy.fc10.minima']] = post_ix
    
    # Get candidate stroke_minima boundaries that pass abs_dalpha_thresh.        
    filtered_series_minima = dat['vxy.fc10.minima'][abs(dalpha) > SETTINGS['stroke_detect_abs_dalpha_thresh']]
    #filtered_series_maxima = dat['vxy.fc10.maxima'][NN]

    dat['stroke_id'] = np.zeros(len(series['time']), dtype=np.uint32)
    dat['stroke_state'] = np.zeros(len(series['time']), dtype=np.int8)
    dat['stroke_state'][:] = -1
   
    stroke_bounds = assign_stroke_boundaries(dat, series,
                                             filtered_series_minima, progresso)


    keep_dat_cols = ['x.fc10', 'y.fc10', 'x.fc5', 'y.fc5', 'vxy.fc10', 'vxy.fc5',
                     'vxy.fc10.extrema', 'vxy.fc5.extrema', 'vxy.fc10.minima.dalpha',
                     'series_sample_index', 'vxy.fc10.minima.pre',
                     'vxy.fc10.minima.post']

    # list() obrigatorio: apagar chaves iterando a view .keys() levanta
    # RuntimeError no Python 3.
    for dk in list(dat.keys()):
        if dk not in keep_dat_cols:
            dat[dk] = None
            del dat[dk]
            
    return stroke_bounds

# Butterworth filter
def butter_it(samples, frequency, sampling_rate, progresso=None):
    """
    """
    # Pad input array with reflection of first and last [sampling_rate]
    # elements. e.g. 133, for 133 hz. This way we pad using about 1 second
    # worth of data at each end of the series.
    # O legado lia aqui o global `temporal_resolution` em vez do parametro,
    # mas os dois sempre valeram a mesma coisa: o unico chamador passa
    # temporal_resolution como sampling_rate.
    pad_len = min(len(samples), int(sampling_rate))
    padding = samples[:pad_len][::-1] #reverse  order
    padded_data = append(padding, samples)
    padding = samples[-pad_len:][::-1] #reverse  order
    padded_data = append(padded_data, padding)
    
    w = 2.0 * (frequency/sampling_rate)#frequency / (sampling_rate / 2.0) # Normalize the frequency
    #print 'w:',w    
    try:
        b, a  = signal.butter(4, w, 'low') 
        return signal.filtfilt(b, a, padded_data, padtype=None)[pad_len:-pad_len]
    except:
        # except nu de proposito, igual ao legado: qualquer falha aqui devolve
        # os dados CRUS, e este aviso e o unico sinal de que nao houve filtro.
        logger.warning("Exception filtering samples. Sample length: %s",
                       samples.shape)
        if progresso:
            progresso(None, 'FILTRO_BUTTER_FALHOU')
        return samples

# Calculate velocity of given series
def get_velocity(t, x, y, temporal_resolution, spatial_resolution):
    dx = (x[1:] - x[:-1]) / spatial_resolution
    dx = append(dx, dx[-1])
    dy = (y[1:] - y[:-1]) / spatial_resolution
    dy = append(dy, dy[-1])
    dxy = hypot(dx, dy)

    # NOTE: Using a fixed dt based on the specified temporal_resolution
    # instead of t[1:] - t[:-1], as example data file has a very 
    # variable ISI that cause occolations in velocity calc.
    dt = 1000.0 / temporal_resolution / 1000.0#t[1:] - t[:-1]    
    return dx/dt, dy/dt, dxy/dt


def fixup_extrema(dat, freq):
    max_ix_key = "vxy.fc%d.maxima"%(freq)
    min_ix_key = "vxy.fc%d.minima"%(freq)
    klabel = "vxy.fc%d"%(freq)
    
    if len(dat[min_ix_key]) == len(dat[max_ix_key]) == 0:
        # no extrema in series
        if dat[klabel][0] > dat[klabel][-1]:
            dat[max_ix_key] = append([0],dat[max_ix_key])
            dat[min_ix_key] = append(dat[min_ix_key],[len(dat[klabel])-1])
        else:
            dat[min_ix_key] = append([0],dat[min_ix_key])
            dat[max_ix_key] = append(dat[max_ix_key],[len(dat[klabel])-1])
    elif len(dat[min_ix_key]) == 0:
        dat[min_ix_key] = append([0],dat[min_ix_key])
        dat[min_ix_key] = append(dat[min_ix_key],[len(dat[klabel])-1])
    elif len(dat[max_ix_key]) == 0:
        dat[max_ix_key] = append([0],dat[max_ix_key])
        dat[max_ix_key] = append(dat[max_ix_key],[len(dat[klabel])-1])
    else:
        # Extrema exist in series
        if dat[max_ix_key][0] < dat[min_ix_key][0] and dat[max_ix_key][0] > 0:
            dat[min_ix_key] = append([0],dat[min_ix_key])
        elif dat[max_ix_key][0] > dat[min_ix_key][0] and dat[min_ix_key][0] > 0:
            dat[max_ix_key] = append([0],dat[max_ix_key])

        if dat[max_ix_key][-1] > dat[min_ix_key][-1] and dat[max_ix_key][-1] < len(dat[klabel])-1:
            dat[min_ix_key] = append(dat[min_ix_key],[len(dat[klabel])-1])
        elif dat[max_ix_key][-1] < dat[min_ix_key][-1] and dat[min_ix_key][0] < len(dat[klabel])-1:
            dat[max_ix_key] = append(dat[max_ix_key],[len(dat[klabel])-1])


def find_nearest(a, v):
    return (abs(a - v)).argmin()


def get_dalpha(dat, freq, spatial_resolution):
    """
    """
    x_label = 'x.fc%d'%(freq)
    y_label = 'y.fc%d'%(freq)
    sxy_label = 'sxy.fc%d'%(freq)

    # Calculate Arc Length between two data points. ####

    sres = spatial_resolution
    dx = diff(dat[x_label]) / sres
    dy = diff(dat[y_label]) / sres
    dxy = sqrt(square(dx) + square(dy))
    dat[sxy_label] = append([0,], cumsum(dxy))  
    
    del dx
    del dy
    del dxy
        
    # get indexes of vxy.fc10 minima for the actual series
    vminsxy = dat[sxy_label][dat['vxy.fc%d.minima'%(freq)]]
    
    isd = SETTINGS['stroke_detect_inter_sample_distance'] 
    # find data point of at least inter_sample_distance 
    # spatially distance previous and succeeding        
    def find_pre(x):
        try:
            return where(dat[sxy_label] >= (x - isd))[0][0] - 1
        except:
            return -1

    def find_it(x):
        try:
            return where(dat[sxy_label] == x)[0][0]
        except:
            return -1

    def find_post(x):
        try:
            return where(dat[sxy_label] >= (x + isd))[0][0]
        except:
            return -1

    pre = vectorize(find_pre)(vminsxy)
    # check if pre is always present, if not choose first value in series
    pre[pre==-1] = 0
    
    dat['vxy.fc10.minima.pre'] = pre
    vmin = vectorize(find_it)(vminsxy)
    
    post = vectorize(find_post)(vminsxy)
    # check if post is always present, if not choose last value in series
    post[post==-1] = len(dat[sxy_label])-1
    dat['vxy.fc10.minima.post'] = post

    # angle between x axis and each line between start and 
    # individual point (i.e., index) which is between start and end
    alpha1 = arctan2( dat[y_label][vmin] - dat[y_label][pre],
                      dat[x_label][vmin] - dat[x_label][pre] ) * ( 180.0 / pi )
    # angle between x axis and each line between individual point
    # (i.e., index) which is between start and end and end
    alpha2 = arctan2(dat[y_label][post] - dat[y_label][vmin],
                     dat[x_label][post] - dat[x_label][vmin] ) * ( 180.0 / pi )
      
    # change in angle
    dalpha = alpha2 - alpha1
    dalpha[dalpha > 180.0] = dalpha[dalpha > 180.0] - 360.0
    dalpha[dalpha < -180.0] = dalpha[dalpha < -180.0] + 360.0
    
    return dalpha


def assign_stroke_boundaries(dat, series_data, stroke_minima, progresso=None):
    MOTION = 0
    STROKE_PAUSE = 4
        
    # Each element of stroke_boundaries will be a list of:
    # stroke_id    start_ix    end_ix    type
    # where type indicates pause or motion.    
    stroke_boundaries = []
    
    if len(stroke_minima) == 0:
        logger.warning("No minima detected for series.")
        if progresso:
            progresso(None, 'SEM_MINIMOS_DETECTADOS')
    if len(stroke_minima) > 0:
        # Add start and end boundaries at series start / end
        if stroke_minima[0] != 0:
            stroke_minima = append([0,],stroke_minima)
            #print "Adding start Minima"
        if stroke_minima[-1] != len(series_data)-1:
            #print "Adding end Minima"
            stroke_minima = append(stroke_minima,len(series_data)-1) 

        i = 0
        current_stroke = None
        for minima in stroke_minima[:-1]:
            start_ix = minima
            end_ix = stroke_minima[i+1]
            next_sxy = dat['sxy.fc10'][end_ix]
            cur_sxy = dat['sxy.fc10'][start_ix]
            dxy = next_sxy - cur_sxy
            if dxy < SETTINGS['stroke_detect_min_stroke_length']:
                # If stroke distance is less than min_stroke_length thresh,
                # mark it as a PAUSE
                if current_stroke:
                    # Expand current pause.
                    current_stroke[-1] = end_ix
                else:
                    # Start a pause stroke.
                    current_stroke=[len(stroke_boundaries)+1, STROKE_PAUSE, start_ix, end_ix]
            else:
                # Use mean velocity test
                avg_vel = dat['vxy.fc10'][start_ix:end_ix].mean()
                if avg_vel < SETTINGS['stroke_detect_min_stroke_velocity']:
                    if current_stroke:
                        # Expand current pause.
                        current_stroke[-1] = end_ix
                    else:
                        # Start a pause stroke.
                        current_stroke=[len(stroke_boundaries)+1, STROKE_PAUSE, start_ix, end_ix]
                else:
                    if current_stroke:
                        stroke_boundaries.append(tuple(current_stroke))    
                    current_stroke=[len(stroke_boundaries)+1, MOTION, start_ix, end_ix]
                    stroke_boundaries.append(tuple(current_stroke))    
                    current_stroke = None
            i+=1            
                    
        if current_stroke:
            stroke_boundaries.append(tuple(current_stroke))    

        stroke_dtype = np.dtype({'names': ['id', 'type', 'start_ix', 'end_ix'],
                                 'formats': [np.uint32, np.uint8, np.uint32, np.uint32]})
                                 
        # Convert stroke_boundaries list of lists into an ndarray
        stroke_boundaries = np.asarray(stroke_boundaries,
                                            dtype=stroke_dtype)
                    
        return stroke_boundaries

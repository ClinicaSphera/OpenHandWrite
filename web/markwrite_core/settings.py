# -*- coding: utf-8 -*-
"""Configuracoes de processamento do nucleo headless.

Extraido de src/markwrite/markwrite/gui/projectsettings.py (linhas 32-121), que
guardava os defaults dentro de descritores de parametro do PyQtGraph
(``{'name': ..., 'type': ..., 'value': ...}``). Aqui sobra apenas o par
chave/valor: nada de widget, nada de Qt.

Ficaram de fora, por serem exclusivas da GUI: as 25 chaves ``kbshortcut_*``,
as cores (``*_color``), os tamanhos de ponto/traco de plot (``*_size``), os
flags ``display_timeplot_*`` / ``timeplot_enable_ymouse`` /
``spatialplot_invert_y_axis``, as acoes ``save_settings_to_file`` /
``load_settings_from_file`` e os tamanhos de janela.

As chaves permanecem em ingles de proposito: sao contrato de dados com os
arquivos de projeto ja existentes e com o codigo legado.
"""

SETTINGS = {
    # --- Resolucao do dispositivo ---
    # Atencao: distribution/MarkWrite/parsing_sandbox/settings.py usa
    # 100.0/3.0 aqui; o valor valido e o da GUI, 100.0.
    'device_spatial_resolution': 100.0,  # linhas (unidades) / cm
    'device_temporal_resolution': 0.0,  # taxa de amostragem em Hz

    # --- Carga dos dados de origem ---
    'series_detect_max_isi_msec': 0,
    'filter_imported_pen_data': False,
    'auto_generate_l1segments': True,

    # --- Segmentacao de trials em HDF5 do ioHub ---
    'hdf5_trial_start_var_select_filter': "DV_*_START",
    'hdf5_trial_end_var_select_filter': "DV_*_END",
    'hdf5_apply_time_offset_var_select_filter': "DV_*_START,DV_*_END",

    # --- Deteccao de strokes ---
    'stroke_detect_pressed_runs_only': True,
    # CORRECAO: projectsettings.py:74 traz value='S/N Velocity Peak Diff', que
    # NAO consta na lista 'values' da propria entrada
    # (['xy_velocity&curvature', 'xy_velocity', 'y_filtered']). O PyQtGraph
    # descartava o default invalido e coagia para o primeiro item da lista, de
    # modo que na pratica o algoritmo usado sempre foi 'xy_velocity&curvature'
    # (e project.py:1185 so compara com essa string). Sem GUI nao ha quem faca
    # a coercao, entao o valor efetivo fica gravado aqui.
    'stroke_detect_algorithm': 'xy_velocity&curvature',
    'stroke_detect_inter_sample_distance': 0.1,  # cm
    'stroke_detect_abs_dalpha_thresh': 40.0,  # graus
    'stroke_detect_min_stroke_length': 0.05,  # cm
    'stroke_detect_min_stroke_velocity': 0.5,  # cm / seg
    'stroke_detect_min_p2p_sample_count': 7,
    'stroke_detect_peak_or_valley': 'Minima',
    'stroke_detect_edge_type': 'rising',

    # --- Criacao de segmentos ---
    'new_segment_trim_0_pressure_points': True,
}

# Campos do dtype usados como posicao do traco; vinham de
# src/markwrite/markwrite/gui/__init__.py:20-21.
X_FIELD = 'x_filtered'
Y_FIELD = 'y_filtered'

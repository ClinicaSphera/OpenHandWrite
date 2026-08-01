"""Golden values para os testes do plano da Fase 1 (core TS)."""
import numpy as np
from scipy.signal import savgol_filter, butter, filtfilt

np.set_printoptions(precision=15, suppress=False, linewidth=200)

# --- Golden 1: savgol_filter janela 5, ordem 3, sinal curto conhecido ---
sig = np.array([1.0, 2.0, 4.0, 7.0, 11.0, 16.0, 22.0, 29.0, 37.0, 46.0])
g1 = savgol_filter(sig, 5, 3)
print("G1 savgol(5,3):", list(g1))

# --- Golden 2: savgol_filter janela 13, ordem 5, senoide ruidosa determinística ---
t = np.arange(30)
sig2 = np.sin(t * 0.3) * 10 + np.cos(t * 1.7) * 2
g2 = savgol_filter(sig2, 13, 5)
print("G2 input:", list(sig2))
print("G2 savgol(13,5):", list(g2))

# --- Golden 3: savgol deriv=1 (velocidade), janela 13 ordem 3, delta=1 ---
g3 = savgol_filter(sig2, 13, 3, deriv=1, delta=1.0)
print("G3 savgol(13,3,deriv1):", list(g3))

# --- Golden 4: coeficientes butter ordem 4, wn=0.15 ---
b, a = butter(4, 0.15)
print("G4 butter4 b:", list(b))
print("G4 butter4 a:", list(a))

# --- Golden 5: butter ordem 4 wn = 5Hz a fs=133Hz -> wn = 5/(133/2) ---
b5, a5 = butter(4, 5.0 / (133.0 / 2.0))
print("G5 butter4 fc5@133 b:", list(b5))
print("G5 butter4 fc5@133 a:", list(a5))

# --- Golden 6: filtfilt sobre sinal determinístico (como scipy default: padtype odd, padlen=3*max(len(a),len(b))=12... len=15? 3*(5)=15? scipy: padlen = 3 * max(len(a), len(b)) = 15) ---
t6 = np.arange(60)
sig6 = np.sin(t6 * 0.2) + 0.3 * np.sin(t6 * 1.3)
g6 = filtfilt(b, a, sig6)
print("G6 input:", list(sig6))
print("G6 filtfilt:", list(g6))

"""Video del TP (unos 3 minutos): EEG en vivo, paciente animado y la CNN decidiendo en tiempo real.

Escenas: portada, EEG sano contra crisis lado a lado (Bonn), cómo decide la red, tres casos reales del conjunto
de prueba de CHB-MIT (una crisis detectada, un artefacto descartado y una crisis que se le escapa) y resultados.
Los EEG y los puntajes son reales (modelo final AdamW_lr0.0003_s0, umbral de Neyman-Pearson con alfa = 1e-3
fijado en validación). El paciente es una animación ilustrativa, no un video real.

Uso, desde la carpeta del proyecto:
    .venv\\Scripts\\python video\\generar_video_comparativo.py            genera video/Video_TP_Epilepsia.mp4
    .venv\\Scripts\\python video\\generar_video_comparativo.py --muestras  guarda cuadros sueltos para revisar
Requiere ffmpeg en el PATH y los datos en datos/ (Bonn, CHB-MIT y chbmit_proc).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mne
import numpy as np
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Rectangle
from matplotlib.ticker import MultipleLocator
from scipy import signal
from scipy.io import wavfile

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import metricas as M  # noqa: E402
from preprocesar_chbmit import CANALES, FS, SOS  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "Video_TP_Epilepsia.mp4"
ANCHO, ALTO, DPI, FPS = 1920, 1080, 100, 25
FS_BONN = 173.61
FUNDIDO_S = 0.45

FONDO = "#060A13"
PANEL = "#0D1424"
GRILLA = "#16203A"
TEXTO = "#E8ECF3"
TENUE = "#8B97AD"
TRAZO = "#4CC9F0"
ROJO = "#FF4D5E"
VERDE = "#2EC4B6"
AMARILLO = "#EDAE49"
AZUL = "#5B8DEF"
PIEL = "#E3B48F"
PELO = "#3B2A20"
BATA = "#7FA7C9"
BATA_OSC = "#6A93B6"

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Segoe UI Symbol", "DejaVu Sans"],
                     "text.color": TEXTO, "axes.edgecolor": GRILLA, "savefig.facecolor": FONDO})
mne.set_log_level("ERROR")


# ------------------------------------------------------------------------------------------------ datos
def cargar_bonn(nombre):
    x = np.loadtxt(RAIZ / "datos" / "bonn" / nombre[0] / f"{nombre}.txt")
    x = signal.sosfiltfilt(signal.butter(4, 40, fs=FS_BONN, output="sos"), x)
    return x - np.median(x)


def cargar_chbmit(archivo, t0, t1, margen=20):
    """EEG de 18 canales en µV, filtrado igual que en el preprocesamiento, entre t0 y t1 segundos."""
    raw = mne.io.read_raw_edf(RAIZ / "datos" / "chbmit" / archivo[:5] / archivo, preload=False)
    a = max(0, t0 - margen)
    raw.crop(a, t1 + margen).load_data().pick(CANALES)
    x = signal.sosfiltfilt(SOS, raw.get_data() * 1e6, axis=-1)
    i0 = int(round((t0 - a) * FS))
    return x[:, i0:i0 + int(round((t1 - t0) * FS))]


def cargar_puntajes():
    """Puntaje suavizado de la CNN final en prueba (0-100, sigmoide de la salida) y umbral en la misma escala."""
    c = np.load(RAIZ / "resultados/etapa4/corridas/AdamW_lr0.0003_s0_scores.npz")
    va = np.load(RAIZ / "resultados/etapa4/ventanas_validacion.npz", allow_pickle=True)
    te = np.load(RAIZ / "resultados/etapa4/ventanas_prueba.npz", allow_pickle=True)
    sv = M.suavizar(c["val"], va["archivo"])
    st = M.suavizar(c["prueba"], te["archivo"])
    tau = M.umbral_neyman_pearson(sv[(va["ictal"] == 0) & (va["borde"] == 0)], 1e-3)
    a_100 = lambda s: 100 / (1 + np.exp(-s))  # noqa: E731
    return te["archivo"], te["t0"], a_100(st), float(a_100(tau))


def envolvente(x, fs, seg=0.5):
    """RMS móvil (promedio entre canales) para animar al paciente con la señal real."""
    x = np.atleast_2d(x)
    n = max(1, int(seg * fs))
    p = np.convolve((x ** 2).mean(axis=0), np.ones(n) / n, mode="same")
    return np.sqrt(p)


def rampa(v):
    return float(np.clip(v, 0, 1))


# ---------------------------------------------------------------------------------------------- paciente
def dibujar_paciente(ax, t, modo="calma", i=0.0):
    """Paciente con gorro de EEG. modo: calma, crisis (sacudidas clónicas) o movimiento (artefacto)."""
    ax.cla()
    ax.set_facecolor(PANEL)
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1.05, 1.1)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    k = ax.get_window_extent().height / 420

    hx = hy = rot = sacudida = 0.0
    signo = 1
    if modo == "crisis":
        fase = (t * 3.1) % 1
        signo = 1 if int(t * 3.1) % 2 == 0 else -1
        sacudida = np.exp(-fase * 6) * i
        ruido = np.sin(t * 37.1) * np.sin(t * 23.7)
        hx = signo * 0.075 * sacudida + 0.02 * i * ruido
        hy = 0.035 * sacudida
        rot = signo * 15 * sacudida + 10 * i
    elif modo == "movimiento":
        hx = 0.09 * i * np.sin(2 * np.pi * 0.55 * t)
        rot = 20 * i * np.sin(2 * np.pi * 0.55 * t + 0.6)
        hy = 0.025 * i * np.sin(2 * np.pi * 1.1 * t)
    resp = 1 + 0.025 * np.sin(2 * np.pi * t / 4.2) * (1 - i)

    if modo == "crisis" and i > 0.05:
        pulso = 0.5 + 0.5 * np.sin(2 * np.pi * 2.2 * t)
        ax.add_patch(Circle((0, 0.05), 1.0, fc=ROJO, alpha=0.08 + 0.16 * i * pulso, ec="none"))
    ax.add_patch(Ellipse((0, 0.42), 1.3, 0.6, fc="#253150", ec="none"))

    tx = hx * 0.35
    ax.add_patch(FancyBboxPatch((-0.52 + tx, -1.1), 1.04, 0.92 * resp, boxstyle="round,pad=0,rounding_size=0.26",
                                fc=BATA, ec="none"))
    ax.add_patch(Rectangle((-0.085 + tx * 1.5, -0.25), 0.17, 0.32, fc="#CF9F7B", ec="none"))

    cx, cy = hx, 0.38 + hy
    r = np.deg2rad(rot)
    rotar = lambda px, py: (cx + px * np.cos(r) - py * np.sin(r), cy + px * np.sin(r) + py * np.cos(r))  # noqa: E731
    ax.add_patch(Ellipse(rotar(0, 0.06), 0.6, 0.56, angle=rot, fc=PELO, ec="none"))
    ax.add_patch(Ellipse((cx, cy), 0.52, 0.64, angle=rot, fc=PIEL, ec="none"))
    ax.add_patch(Ellipse(rotar(0, 0.2), 0.54, 0.3, angle=rot, fc="#F1F5F9", ec="none", alpha=0.92))

    electrodos = [rotar(0.255 * np.cos(a) * 0.92, 0.32 * np.sin(a) * 0.92)
                  for a in np.deg2rad(np.linspace(20, 160, 7))]
    electrodos += [rotar(px, py) for px, py in [(-0.12, 0.17), (0.0, 0.21), (0.12, 0.17), (-0.06, 0.08), (0.06, 0.08)]]
    for ex, ey in electrodos:
        ax.plot([ex, (ex + 0.85) / 2, 0.98], [ey, 0.96 + 0.04 * ex, 1.1], color="#8B97AD", lw=0.7 * k, alpha=0.6)
    for ex, ey in electrodos:
        ax.add_patch(Circle((ex, ey), 0.028, fc="#CBD5E1", ec="#475569", lw=0.8 * k))

    ojos_crisis = modo == "crisis" and i > 0.3
    for lado in (-1, 1):
        ox, oy = rotar(lado * 0.1, -0.02)
        if ojos_crisis:
            ax.add_patch(Ellipse((ox, oy), 0.085, 0.06, angle=rot, fc="white", ec="#1F2937", lw=0.8 * k))
            px, py = rotar(lado * 0.1, 0.0)
            ax.add_patch(Circle((px, py), 0.016, fc="#111827", ec="none"))
        elif (t % 4.7) < 0.15:
            ax.plot([ox - 0.035, ox + 0.035], [oy, oy], color="#1F2937", lw=2 * k)
        else:
            ax.add_patch(Ellipse((ox, oy), 0.06, 0.04, angle=rot, fc="#1F2937", ec="none"))
    if ojos_crisis:
        mx, my = rotar(0, -0.16)
        ax.add_patch(Ellipse((mx, my), 0.1, 0.045 + 0.05 * sacudida, angle=rot, fc="#5B1F2A", ec="none"))
    else:
        u = np.linspace(-0.06, 0.06, 12)
        pts = [rotar(v, -0.16 - 0.9 * (0.06 ** 2 - v ** 2)) for v in u]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color="#8A4B3C", lw=1.8 * k)

    ax.add_patch(FancyBboxPatch((-0.97, -1.12), 1.94, 0.36, boxstyle="round,pad=0,rounding_size=0.08",
                                fc="#C9D3E1", ec="none"))
    for lado in (-1, 1):
        hombro = np.array([lado * 0.42 + tx, -0.33])
        codo_c, mano_c = np.array([lado * 0.6, -0.66]), np.array([lado * 0.26, -0.76])
        if modo == "crisis":
            b = rampa(i * 1.5)
            codo_p = np.array([lado * 0.7 + lado * 0.05 * sacudida, -0.42])
            mano_p = np.array([lado * 0.52, -0.08 + 0.12 * sacudida * signo * lado])
        elif modo == "movimiento" and lado == 1:
            b = rampa(i) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.55 * t))
            codo_p, mano_p = np.array([0.66, -0.45]), np.array([0.28, 0.12])
        else:
            b, codo_p, mano_p = 0.0, codo_c, mano_c
        codo = codo_c * (1 - b) + codo_p * b
        mano = mano_c * (1 - b) + mano_p * b
        ax.plot([hombro[0], codo[0], mano[0]], [hombro[1], codo[1], mano[1]], color=BATA_OSC, lw=15 * k,
                solid_capstyle="round", solid_joinstyle="round")
        ax.add_patch(Circle(mano, 0.065, fc=PIEL, ec="none"))
        if modo == "crisis" and sacudida > 0.25:
            for d in (0.11, 0.16):
                arco = np.linspace(-0.8, 0.8, 10) + (0 if lado > 0 else np.pi)
                ax.plot(mano[0] + d * np.cos(arco), mano[1] + d * np.sin(arco), color=TEXTO,
                        lw=1.6 * k, alpha=sacudida * 0.8)
    if modo == "crisis" and sacudida > 0.25:
        for d in (0.36, 0.42):
            arco = np.linspace(0.4, 2.7, 14)
            ax.plot(cx + d * np.cos(arco), cy + d * 0.9 * np.sin(arco), color=TEXTO, lw=1.6 * k, alpha=sacudida * 0.6)


# --------------------------------------------------------------------------------------------- paneles
def ejes_oscuros(ax):
    ax.set_facecolor(PANEL)
    for s in ax.spines.values():
        s.set_color(GRILLA)
    ax.tick_params(colors=TENUE, length=0, labelsize=10)
    ax.xaxis.set_major_locator(MultipleLocator(1))
    ax.grid(True, axis="x", color=GRILLA, lw=0.8)
    ax.set_xticklabels([])


class PanelEEG:
    """EEG que avanza en tiempo real: el dato nuevo entra por la derecha."""

    def __init__(self, fig, rect, x, fs, t_ini, ventana, escala, color, etiquetas=None, recorte=2.3,
                 ylim=None, alpha=1.0, fondo=True, lw=1.0):
        self.x, self.ventana, self.escala, self.recorte = np.atleast_2d(x), ventana, escala, recorte
        self.t = t_ini + np.arange(self.x.shape[1]) / fs
        self.ax = ax = fig.add_axes(rect)
        ejes_oscuros(ax)
        if not fondo:
            ax.set_facecolor("none")
            ax.grid(False)
            for s in ax.spines.values():
                s.set_visible(False)
        n = self.x.shape[0]
        self.brillo = [ax.plot([], [], color=color, lw=lw * 4, alpha=0.13 * alpha)[0] for _ in range(n)]
        self.lineas = [ax.plot([], [], color=color, lw=lw, alpha=alpha)[0] for _ in range(n)]
        if ylim is None:
            ax.set_ylim(-(n - 1) - 1.4, 1.4)
        else:
            ax.set_ylim(*ylim)
        if etiquetas:
            ax.set_yticks(-np.arange(n))
            ax.set_yticklabels(etiquetas, fontsize=10.5, color=TENUE)
        else:
            ax.set_yticks([])
        self.cursor = ax.axvline(0, color=color, lw=2, alpha=0.5 * alpha)

    def actualizar(self, t):
        i0, i1 = np.searchsorted(self.t, [t - self.ventana, t])
        for k, (lb, ln) in enumerate(zip(self.brillo, self.lineas)):
            y = np.clip(self.x[k, i0:i1] / self.escala, -self.recorte, self.recorte) - (k if len(self.lineas) > 1 else 0)
            lb.set_data(self.t[i0:i1], y)
            ln.set_data(self.t[i0:i1], y)
        self.ax.set_xlim(t - self.ventana, t)
        self.cursor.set_xdata([t, t])


class PanelPuntaje:
    """Historia del puntaje de la red (una decisión cada 4 s) con el umbral."""

    def __init__(self, fig, rect, t_dec, p, tau, ventana):
        self.t_dec, self.p, self.tau, self.ventana = t_dec, p, tau, ventana
        self.ax = ax = fig.add_axes(rect)
        ejes_oscuros(ax)
        ax.set_ylim(0, 100)
        ax.set_yticks([0, 50, 100])
        ax.set_yticklabels(["0", "50", "100"], color=TENUE)
        ax.axhline(tau, color=AMARILLO, lw=1.6, ls=(0, (6, 4)))
        self.etq = ax.text(0, tau + 4, f"umbral {tau:.0f}", color=AMARILLO, fontsize=12, ha="right", va="bottom")
        self.linea, = ax.plot([], [], color=VERDE, lw=2.6, drawstyle="steps-post")
        self.relleno = None
        ax.text(-0.012, 0.5, "puntaje\nde la red", transform=ax.transAxes, ha="right", va="center", fontsize=12,
                color=TENUE)

    def actual(self, t):
        sel = self.t_dec <= t
        return self.p[sel][-1] if sel.any() else 0.0

    def actualizar(self, t):
        sel = (self.t_dec <= t) & (self.t_dec >= t - self.ventana - 8)
        xs = np.concatenate([self.t_dec[sel], [t]])
        ys = np.concatenate([self.p[sel], [self.actual(t)]])
        self.linea.set_data(xs, ys)
        self.linea.set_color(ROJO if ys[-1] > self.tau else VERDE)
        if self.relleno is not None:
            self.relleno.remove()
        self.relleno = self.ax.fill_between(xs, self.tau, ys, where=ys > self.tau, step="post", color=ROJO,
                                            alpha=0.35, lw=0)
        self.ax.set_xlim(t - self.ventana, t)
        self.etq.set_x(t - 0.15)


def nueva_figura():
    fig = plt.figure(figsize=(ANCHO / DPI, ALTO / DPI), dpi=DPI, facecolor=FONDO)
    return fig


def caja(fig, x, y, texto, color, **kw):
    kw.setdefault("fontsize", 20)
    return fig.text(x, y, texto, ha=kw.pop("ha", "center"), va=kw.pop("va", "center"), color=TEXTO, zorder=20,
                    bbox=dict(boxstyle="round,pad=0.7", fc="#0B1220", ec=color, lw=2.2, alpha=0.94), **kw)


def aparecer(t, inicio, dur=0.6):
    return rampa((t - inicio) / dur)


# ---------------------------------------------------------------------------------------------- escenas
class Escena:
    dur = 1.0

    def __init__(self):
        self.sonidos = []

    def cuadro(self, t):
        raise NotImplementedError


class Portada(Escena):
    dur = 7.0

    def __init__(self, x_fondo, t_fondo):
        super().__init__()
        self.fig = fig = nueva_figura()
        self.eeg = PanelEEG(fig, [0, 0.0, 1, 1], x_fondo, FS, t_fondo, 12, 160, TRAZO, ylim=(-8.5, 1.5), alpha=0.32,
                            fondo=False, lw=1.2)
        self.t_ini = t_fondo
        fig.patches.append(Rectangle((0, 0), 1, 1, transform=fig.transFigure, fc=FONDO, alpha=0.45, zorder=5))
        self.titulo = fig.text(0.5, 0.58, "¿Puede una red neuronal ver\nuna crisis epiléptica?", ha="center",
                               va="center", fontsize=56, fontweight="bold", zorder=10, linespacing=1.15)
        self.sub = fig.text(0.5, 0.39, "Detección automática de crisis en EEG, en tiempo real", ha="center",
                            fontsize=26, color=TRAZO, zorder=10)
        self.pie = fig.text(0.5, 0.1, "Trabajo final · Machine Learning · Maestría en IA · Universidad de Palermo",
                            ha="center", fontsize=17, color=TENUE, zorder=10)

    def cuadro(self, t):
        self.eeg.actualizar(self.t_ini + 12 + t)
        self.titulo.set_alpha(aparecer(t, 0.4, 1.0))
        self.sub.set_alpha(aparecer(t, 1.6, 0.8))
        self.pie.set_alpha(aparecer(t, 2.4, 0.8))


class SanoVsCrisis(Escena):
    dur = 21.0

    def __init__(self):
        super().__init__()
        self.sano, self.crisis = cargar_bonn("Z098"), cargar_bonn("S057")
        self.env = [envolvente(x, FS_BONN) for x in (self.sano, self.crisis)]
        self.env_ref = np.percentile(self.env[1], 90)
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.935, "Así se ve una crisis en el EEG", ha="center", fontsize=36, fontweight="bold")
        fig.text(0.5, 0.89, "Registros reales, misma escala vertical en los dos lados, en tiempo real", ha="center",
                 fontsize=17, color=TENUE)
        self.cols = []
        for x0, color, titulo, sub, x, modo in [
                (0.03, AZUL, "SIN EPILEPSIA", "Voluntario sano, despierto y tranquilo", self.sano, "calma"),
                (0.515, ROJO, "CRISIS EPILÉPTICA", "Paciente durante una crisis", self.crisis, "crisis")]:
            fig.patches.append(FancyBboxPatch((x0, 0.08), 0.455, 0.77, boxstyle="round,pad=0,rounding_size=0.012",
                                              transform=fig.transFigure, fc=PANEL, ec=color, lw=2.5, zorder=-1))
            fig.patches.append(Rectangle((x0, 0.785), 0.455, 0.065, transform=fig.transFigure, fc=color, ec="none"))
            fig.text(x0 + 0.015, 0.817, titulo, fontsize=24, fontweight="bold", va="center", color="white")
            fig.text(x0 + 0.44, 0.817, sub, fontsize=15, va="center", ha="right", color="white")
            ax_p = fig.add_axes([x0 + 0.1, 0.44, 0.255, 0.33])
            eeg = PanelEEG(fig, [x0 + 0.06, 0.12, 0.38, 0.3], x, FS_BONN, 0, 5, 1.0, color, ylim=(-900, 900),
                           recorte=900, lw=1.4)
            eeg.ax.set_yticks([-800, 0, 800])
            eeg.ax.set_yticklabels(["-800 µV", "0", "800 µV"], color=TENUE)
            rms = fig.text(x0 + 0.44, 0.735, "", ha="right", fontsize=17, color=TEXTO,
                           bbox=dict(boxstyle="round,pad=0.4", fc="#0B1220", ec=color, lw=1.5))
            self.cols.append(dict(ax_p=ax_p, eeg=eeg, rms=rms, x=x, modo=modo))
        fig.text(0.03, 0.035, "Base de Bonn (Andrzejak et al., 2001): set A, EEG de superficie de un voluntario sano; "
                 "set E, EEG intracraneal durante una crisis. Pacientes ilustrados.", fontsize=12, color=TENUE)
        ratio = np.sqrt(np.mean(self.crisis ** 2) / np.mean(self.sano ** 2))
        self.nota = caja(fig, 0.5, 0.5, f"Durante la crisis la amplitud es unas {ratio:.0f} veces mayor\n"
                         "y aparece un ritmo regular de 4 a 8 Hz", ROJO, fontsize=26)

    def cuadro(self, t):
        ts = 0.5 + t
        for c, env in zip(self.cols, self.env):
            c["eeg"].actualizar(ts)
            n = int(ts * FS_BONN)
            seg = c["x"][max(0, n - int(FS_BONN)):n]
            c["rms"].set_text(f"amplitud: {np.sqrt(np.mean(seg ** 2)):.0f} µV")
            i = rampa(0.45 + 0.55 * env[min(n, len(env) - 1)] / self.env_ref) if c["modo"] == "crisis" else 0
            dibujar_paciente(c["ax_p"], t, c["modo"], i)
        self.nota.set_alpha(aparecer(t, self.dur - 7, 0.6))
        self.nota.get_bbox_patch().set_alpha(0.94 * aparecer(t, self.dur - 7, 0.6))


class ComoDecide(Escena):
    dur = 12.0

    def __init__(self, x_demo, tau):
        super().__init__()
        self.tau = tau
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.88, "Cómo decide la red, cada 4 segundos", ha="center", fontsize=36, fontweight="bold")
        etapas = [("1", "Mira 4 s de EEG", "18 canales"), ("2", "Calcula el espectrograma", "potencia por frecuencia"),
                  ("3", "Red convolucional", "64.481 parámetros"), ("4", "Da un puntaje", "de 0 a 100"),
                  ("5", "¿Supera el umbral?", "→ ALARMA")]
        self.cajas = []
        ancho, sep = 0.165, 0.025
        x0 = (1 - 5 * ancho - 4 * sep) / 2
        for k, (num, tit, sub) in enumerate(etapas):
            x = x0 + k * (ancho + sep)
            p = FancyBboxPatch((x, 0.4), ancho, 0.36, boxstyle="round,pad=0,rounding_size=0.012",
                               transform=fig.transFigure, fc=PANEL, ec=TRAZO if k < 4 else ROJO, lw=2.2, zorder=-1)
            fig.patches.append(p)
            textos = [fig.text(x + 0.012, 0.725, num, fontsize=22, fontweight="bold", color=TRAZO if k < 4 else ROJO,
                               va="center"),
                      fig.text(x + ancho / 2, 0.455, tit, fontsize=17, fontweight="bold", ha="center"),
                      fig.text(x + ancho / 2, 0.42, sub, fontsize=14, ha="center", color=TENUE)]
            ax = fig.add_axes([x + 0.012, 0.5, ancho - 0.024, 0.2])
            ax.set_facecolor(PANEL)
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            self.cajas.append(dict(p=p, textos=textos, ax=ax))
            if k < 4:
                fl = fig.text(x + ancho + sep / 2, 0.58, "→", fontsize=32, ha="center", va="center", color=TENUE)
                textos.append(fl)

        self.mini = PanelEEG(fig, self.cajas[0]["ax"].get_position().bounds, x_demo[:6], FS, 0, 4, 140, TRAZO,
                             ylim=(-6, 1), lw=0.9)
        self.mini.ax.set_facecolor(PANEL)
        self.mini.ax.grid(False)
        self.cajas[0]["ax"].remove()
        self.cajas[0]["ax"] = self.mini.ax
        f, tt, s = signal.spectrogram(x_demo[2], FS, nperseg=256, noverlap=224)
        sel = (f >= 1) & (f <= 40)
        self.esp = np.log10(s[sel] + 1e-6)
        self.t_esp = tt
        self.img = self.cajas[1]["ax"].imshow(self.esp[:, :30], origin="lower", aspect="auto", cmap="magma",
                                              vmin=np.percentile(self.esp, 5), vmax=np.percentile(self.esp, 99.5))
        ax = self.cajas[2]["ax"]
        ax.set_xlim(-0.5, 4.5)
        ax.set_ylim(-0.5, 5.5)
        capas = [6, 5, 4, 3, 1]
        self.nodos = []
        for c, n in enumerate(capas):
            ys = np.linspace(0.5, 4.5, n) if n > 1 else [2.5]
            for y in ys:
                for c2 in ([c + 1] if c + 1 < len(capas) else []):
                    for y2 in (np.linspace(0.5, 4.5, capas[c2]) if capas[c2] > 1 else [2.5]):
                        ax.plot([c, c2], [y, y2], color=GRILLA, lw=0.7)
                self.nodos.append((c, ax.add_patch(Circle((c, y), 0.22, fc=TRAZO, ec="none"))))
        ax3 = self.cajas[3]["ax"]
        ax3.set_xlim(0, 1)
        ax3.set_ylim(0, 1)
        self.num = ax3.text(0.5, 0.5, "", ha="center", va="center", fontsize=54, fontweight="bold")
        ax4 = self.cajas[4]["ax"]
        ax4.set_xlim(0, 1)
        ax4.set_ylim(0, 1)
        self.alarma = ax4.text(0.5, 0.5, "⚠", ha="center", va="center", fontsize=70, color=ROJO,
                               fontfamily="Segoe UI Symbol")
        self.pie = [fig.text(0.5, 0.29, "Entrenada con 3 pacientes (chb02, chb05, chb08). El umbral se fijó en otro "
                             "paciente (chb01) para que solo 1 de cada 1000 ventanas sin crisis lo supere.",
                             ha="center", fontsize=17, color=TEXTO),
                    fig.text(0.5, 0.235, "Los casos que siguen son de chb03 y chb10: pacientes que la red nunca vio.",
                             ha="center", fontsize=19, color=AMARILLO, fontweight="bold")]

    def cuadro(self, t):
        for k, c in enumerate(self.cajas):
            a = aparecer(t, 0.5 + 1.3 * k, 0.6)
            c["p"].set_alpha(a)
            for tx in c["textos"]:
                tx.set_alpha(a)
            c["ax"].set_visible(a > 0)
        self.mini.actualizar(4 + (t % 4))
        j = int(t * 8) % max(1, self.esp.shape[1] - 30)
        self.img.set_data(self.esp[:, j:j + 30])
        for c, nodo in self.nodos:
            nodo.set_alpha(0.25 + 0.75 * (0.5 + 0.5 * np.sin(2 * np.pi * (1.5 * t - c * 0.2))))
        v = 100 / (1 + np.exp(-3 * np.sin(2 * np.pi * t / 4.0)))
        self.num.set_text(f"{v:.0f}")
        self.num.set_color(ROJO if v > self.tau else VERDE)
        self.alarma.set_alpha(1.0 if v > self.tau and int(t * 4) % 2 == 0 else 0.15)
        for i, p in enumerate(self.pie):
            p.set_alpha(aparecer(t, 7.0 + 1.0 * i, 0.6))


class Caso(Escena):
    """Un registro de prueba de CHB-MIT reproducido en tiempo real con el puntaje que dio la red."""

    VENTANA = 12

    def __init__(self, num, titulo, subtitulo, archivo, t_ini, t_fin, crisis, modo, color, mensaje, puntajes,
                 escala=200, movimiento=None):
        super().__init__()
        self.movimiento = movimiento
        self.archivo, self.t_ini, self.t_fin, self.crisis, self.modo = archivo, t_ini, t_fin, crisis, modo
        self.dur = t_fin - t_ini
        arch, t0, p, self.tau = puntajes
        m = arch == archivo
        self.t_dec, self.p = t0[m] + 4.0, p[m]
        x = cargar_chbmit(archivo, t_ini - self.VENTANA, t_fin)
        self.env = envolvente(x, FS)
        self.t_env = t_ini - self.VENTANA + np.arange(len(self.env)) / FS
        if crisis:
            dentro = (self.t_env >= crisis[0]) & (self.t_env <= crisis[1])
            self.env_ref = np.percentile(self.env[dentro], 85)
        en_escena = (self.t_dec > t_ini) & (self.t_dec <= t_fin)
        alarmas = self.t_dec[en_escena & (self.p > self.tau)]
        self.alarma = float(alarmas[0]) if len(alarmas) else None
        self.p_max = float(self.p[en_escena].max())
        self.sonidos = [("click", float(td - t_ini)) for td in self.t_dec[en_escena]]
        if self.alarma is not None:
            self.sonidos.append(("alarma", self.alarma - t_ini))

        self.fig = fig = nueva_figura()
        fig.text(0.025, 0.945, f"CASO {num} DE 3", fontsize=17, color=color, fontweight="bold", va="center")
        fig.text(0.025, 0.895, titulo, fontsize=36, fontweight="bold", va="center")
        fig.text(0.025, 0.85, subtitulo, fontsize=16, color=TENUE, va="center")
        self.vivo = fig.text(0.975, 0.93, "", ha="right", va="center", fontsize=18, color=TEXTO)
        fig.text(0.975, 0.885, f"Registro {archivo}  ·  18 canales  ·  256 Hz", ha="right", va="center",
                 fontsize=14, color=TENUE)

        fig.patches.append(FancyBboxPatch((0.02, 0.06), 0.245, 0.755, boxstyle="round,pad=0,rounding_size=0.012",
                                          transform=fig.transFigure, fc=PANEL, ec=GRILLA, lw=1.5, zorder=-1))
        self.ax_p = fig.add_axes([0.03, 0.43, 0.225, 0.37])
        fig.text(0.1425, 0.395, "PUNTAJE DE LA RED", ha="center", fontsize=14, color=TENUE, fontweight="bold")
        self.num = fig.text(0.1425, 0.315, "", ha="center", va="center", fontsize=64, fontweight="bold")
        self.ax_bar = ax = fig.add_axes([0.04, 0.235, 0.205, 0.028])
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 1)
        ax.set_facecolor("#1B2438")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
        self.barra = ax.barh(0.5, 0, height=1, color=VERDE)[0]
        ax.axvline(self.tau, color=AMARILLO, lw=3)
        fig.text(0.04 + 0.205 * self.tau / 100, 0.272, f"umbral {self.tau:.0f}", ha="center", fontsize=11,
                 color=AMARILLO)
        self.estado = fig.text(0.1425, 0.165, "", ha="center", va="center", fontsize=17, fontweight="bold",
                               bbox=dict(boxstyle="round,pad=0.6", fc="#0B1220", ec=VERDE, lw=2))
        self.detalle = fig.text(0.1425, 0.095, "", ha="center", va="center", fontsize=14, color=TEXTO)

        self.eeg = PanelEEG(fig, [0.335, 0.3, 0.64, 0.515], x, FS, t_ini - self.VENTANA, self.VENTANA, escala,
                            TRAZO, etiquetas=CANALES, lw=0.9, recorte=1.6)
        fig.text(0.975, 0.822, f"escala: {escala} µV entre canales", ha="right", fontsize=12, color=TENUE)
        self.pp = PanelPuntaje(fig, [0.335, 0.06, 0.64, 0.2], self.t_dec, self.p, self.tau, self.VENTANA)
        self.banda = self.banda_p = None
        self.etq_crisis = self.eeg.ax.text(0, 1.0, "", color=ROJO, fontsize=14, fontweight="bold",
                                           transform=self.eeg.ax.get_xaxis_transform(), va="bottom")
        self.marcas = []

        fig.text(0.025, 0.018, "EEG y puntajes reales del conjunto de prueba (CHB-MIT). La franja roja es la crisis "
                 "anotada por el neurólogo; la red no la ve. Paciente ilustrado.", fontsize=12, color=TENUE)
        mensaje = mensaje.format(p_max=self.p_max, tau=self.tau)
        self.mensaje = caja(fig, 0.655, 0.58, mensaje, color, fontsize=21, linespacing=1.4)
        self.velo = Rectangle((0, 0), 1, 1, transform=fig.transFigure, fc=FONDO, zorder=30)
        fig.patches.append(self.velo)
        self.portada = [fig.text(0.5, 0.56, f"CASO {num}", ha="center", fontsize=30, color=color, fontweight="bold",
                                 zorder=31),
                        fig.text(0.5, 0.46, titulo, ha="center", fontsize=50, fontweight="bold", zorder=31)]

    def intensidad(self, tr):
        if self.crisis:
            e = self.env[min(np.searchsorted(self.t_env, tr), len(self.env) - 1)] / self.env_ref
            c0, c1 = self.crisis
            return rampa((tr - c0) / 4) * rampa((c1 + 3 - tr) / 3) * rampa(0.5 + 0.5 * e)
        m0, m1 = self.movimiento
        return rampa((tr - m0) / 1.5) * rampa((m1 - tr) / 1.5)

    def cuadro(self, t):
        tr = self.t_ini + t
        self.eeg.actualizar(tr)
        self.pp.actualizar(tr)
        mm, ss = divmod(int(tr), 60)
        punto = "●" if int(t * 2) % 2 == 0 else "○"
        self.vivo.set_text(f"{punto} EN VIVO   {mm // 60:02d}:{mm % 60:02d}:{ss:02d}")
        self.vivo.set_color(ROJO)

        modo = self.modo if self.intensidad(tr) > 0.02 else "calma"
        dibujar_paciente(self.ax_p, t, modo, self.intensidad(tr))

        p = self.pp.actual(tr)
        alarma = p > self.tau
        self.num.set_text(f"{p:.0f}")
        self.num.set_color(ROJO if alarma else VERDE)
        self.barra.set_width(max(p, 0.8))
        self.barra.set_color(ROJO if alarma else VERDE)
        caja_estado = self.estado.get_bbox_patch()
        if alarma:
            self.estado.set_text("ALARMA: CRISIS DETECTADA")
            parpadeo = int(t * 3) % 2 == 0
            caja_estado.set_facecolor(ROJO if parpadeo else "#0B1220")
            caja_estado.set_edgecolor(ROJO)
        else:
            self.estado.set_text("●  Monitoreando · sin alarma")
            caja_estado.set_facecolor("#0B1220")
            caja_estado.set_edgecolor(VERDE)
        if self.alarma is not None and tr >= self.alarma and self.crisis:
            self.detalle.set_text(f"Avisó {self.alarma - self.crisis[0]:.0f} s después del inicio de la crisis")
        elif self.crisis and tr >= self.crisis[0] and self.alarma is None:
            self.detalle.set_text(f"Crisis en curso: {tr - self.crisis[0]:.0f} s sin alarma")
            self.detalle.set_color(AMARILLO)

        if self.crisis and tr > self.crisis[0]:
            c0, c1 = self.crisis[0], min(self.crisis[1], tr)
            for b in (self.banda, self.banda_p):
                if b is not None:
                    b.remove()
            self.banda = self.eeg.ax.axvspan(c0, c1, color=ROJO, alpha=0.17, lw=0)
            self.banda_p = self.pp.ax.axvspan(c0, c1, color=ROJO, alpha=0.12, lw=0)
            self.etq_crisis.set_text("  CRISIS (anotación del neurólogo)")
            self.etq_crisis.set_x(max(c0, tr - self.VENTANA))
        if self.alarma is not None and tr >= self.alarma and not self.marcas:
            for ax in (self.eeg.ax, self.pp.ax):
                self.marcas.append(ax.axvline(self.alarma, color=ROJO, lw=3))
            self.marcas.append(self.eeg.ax.text(self.alarma, 0.015, " ALARMA", color=ROJO, fontsize=15,
                                                fontweight="bold", va="bottom",
                                                transform=self.eeg.ax.get_xaxis_transform()))

        a = aparecer(t, self.dur - 7.5, 0.6)
        self.mensaje.set_alpha(a)
        self.mensaje.get_bbox_patch().set_alpha(0.95 * a)
        v = 1 - aparecer(t, 2.2, 0.8)
        self.velo.set_alpha(0.9 * v)
        for tx in self.portada:
            tx.set_alpha(v)


class Resultados(Escena):
    dur = 14.0

    def __init__(self, x_fondo, t_fondo):
        super().__init__()
        self.fig = fig = nueva_figura()
        self.eeg = PanelEEG(fig, [0, 0, 1, 1], x_fondo, FS, t_fondo, 12, 160, TRAZO, ylim=(-8.5, 1.5), alpha=0.18,
                            fondo=False, lw=1.2)
        fig.text(0.5, 0.86, "Resultado en los pacientes de prueba", ha="center", fontsize=40, fontweight="bold")
        self.cifras = []
        for k, (valor, fmt, etq, color) in enumerate([
                (11, "{:.0f} de 14", "crisis detectadas", VERDE),
                (11, "{:.0f} s", "latencia mediana", TRAZO),
                (1.36, "{:.2f}", "falsas alarmas por hora", AMARILLO)]):
            x = 0.2 + 0.3 * k
            n = fig.text(x, 0.64, "", ha="center", va="center", fontsize=64, fontweight="bold", color=color)
            e = fig.text(x, 0.54, etq, ha="center", fontsize=21, color=TEXTO)
            self.cifras.append((valor, fmt, n, e))
        ax = self.ax = fig.add_axes([0.25, 0.2, 0.55, 0.2])
        ax.set_facecolor("none")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_xlim(0, 14)
        ax.set_xticks([])
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["Regresión logística\ncalibrada", "Red convolucional"], fontsize=17, color=TEXTO)
        ax.tick_params(length=0)
        self.barras = ax.barh([1, 0], [0, 0], color=[VERDE, TENUE], height=0.6)
        self.etq_b = [ax.text(0, y, "", va="center", fontsize=18, fontweight="bold") for y in (1, 0)]
        self.pie = fig.text(0.5, 0.07, "Los tres casos del video son registros reales de prueba, reproducidos en "
                            "tiempo real. Con un umbral más exigente (α = 3·10⁻⁴): 10 de 14 crisis y 0,19 falsas "
                            "alarmas por hora.", ha="center", fontsize=14.5, color=TENUE)

    def cuadro(self, t):
        self.eeg.actualizar(380 + t)
        for k, (valor, fmt, n, e) in enumerate(self.cifras):
            a = aparecer(t, 0.6 + 0.8 * k, 0.5)
            prog = rampa((t - 0.6 - 0.8 * k) / 2.0)
            n.set_text(fmt.format(valor * (1 - (1 - prog) ** 3)).replace(".", ","))
            n.set_alpha(a)
            e.set_alpha(a)
        prog = rampa((t - 4.5) / 2.0)
        prog = 1 - (1 - prog) ** 3
        for b, eb, v in zip(self.barras, self.etq_b, (11, 7)):
            b.set_width(v * prog)
            eb.set_x(v * prog + 0.2)
            eb.set_text(f"{v * prog:.0f} de 14" if prog > 0 else "")
        self.ax.set_visible(t > 4.3)
        self.pie.set_alpha(aparecer(t, 8, 0.8))


# ------------------------------------------------------------------------------------------------ armado
def armar_escenas():
    puntajes = cargar_puntajes()
    x_fondo = cargar_chbmit("chb03_01.edf", 340, 420)[[0, 2, 5, 9, 12, 14, 16, 17]]
    x_demo = cargar_chbmit("chb03_01.edf", 368, 400)
    return [
        Portada(x_fondo, 340),
        SanoVsCrisis(),
        ComoDecide(x_demo, puntajes[3]),
        Caso(1, "La red detecta la crisis",
             "Paciente chb03 · prueba · la red nunca vio a este paciente", "chb03_01.edf", 342, 384, (362, 414),
             "crisis", VERDE,
             "La red da la alarma 10 s después de que empieza la crisis.\n"
             "En prueba detectó 11 de las 14 crisis, con una latencia mediana de 11 s.", puntajes),
        Caso(2, "La red descarta un artefacto",
             "Paciente chb10 · prueba · según el neurólogo no hay crisis en este tramo", "chb10_20.edf", 3672, 3716,
             None, "movimiento", AMARILLO,
             "Picos de más de 2.000 µV, más grandes que en muchas crisis, pero sin\n"
             "la forma de una crisis. El puntaje no pasa de {p_max:.0f} (umbral {tau:.0f}): no hay falsa alarma.",
             puntajes, escala=350, movimiento=(3687, 3740)),
        Caso(3, "Una crisis que se le escapa",
             "Paciente chb03 · prueba · crisis anotada por el neurólogo", "chb03_34.edf", 1972, 2012, (1982, 2029),
             "crisis", ROJO,
             "La red no avisa: su puntaje no pasa de {p_max:.0f}. Es una de las 3 crisis que no detectó.\n"
             "Tienen más potencia que las detectadas, pero otra forma, que la red no aprendió\n"
             "de los 3 pacientes de entrenamiento.", puntajes),
        Resultados(x_fondo, 340),
    ]


def generar_audio(eventos, duracion, ruta, sr=44100):
    audio = np.zeros(int(duracion * sr) + sr)
    for tipo, t in eventos:
        i = int(t * sr)
        if tipo == "click":
            n = int(0.035 * sr)
            u = np.arange(n) / sr
            s = 0.06 * np.sin(2 * np.pi * 1400 * u) * np.exp(-u * 120)
        else:
            u = np.arange(int(0.13 * sr)) / sr
            pitido = 0.32 * np.sin(2 * np.pi * 1046 * u) * np.minimum(1, (0.13 - u) * 60) * np.minimum(1, u * 300)
            s = np.zeros(int(1.6 * sr))
            for j in range(6):
                k = int((j * 0.24 + (0.25 if j >= 3 else 0)) * sr)
                s[k:k + len(pitido)] += pitido
        audio[i:i + len(s)] += s[: len(audio) - i]
    wavfile.write(ruta, sr, (np.clip(audio[: int(duracion * sr)], -1, 1) * 32767).astype(np.int16))


def main():
    escenas = armar_escenas()
    if "--muestras" in sys.argv:
        carpeta = Path(tempfile.gettempdir()) / "opencode" / "video_muestras"
        carpeta.mkdir(parents=True, exist_ok=True)
        for k, esc in enumerate(escenas):
            for f in (0.1, 0.45, 0.6, 0.95):
                esc.cuadro(f * esc.dur)
                esc.fig.savefig(carpeta / f"esc{k}_{int(f * 100):02d}.png", dpi=50)
        print(f"Muestras en {carpeta}")
        return

    sin_audio = SALIDA.with_name("_sin_audio.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-tune", "animation",
           "-pix_fmt", "yuv420p",
           str(sin_audio)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    eventos, inicio = [], 0.0
    for k, esc in enumerate(escenas):
        n = int(round(esc.dur * FPS))
        for j in range(n):
            t = j / FPS
            esc.cuadro(t)
            esc.fig.canvas.draw()
            img = np.asarray(esc.fig.canvas.buffer_rgba())[..., :3]
            f = min(1.0, (t + 1 / FPS) / FUNDIDO_S, (esc.dur - t) / FUNDIDO_S)
            if f < 1:
                img = (img * max(f, 0)).astype(np.uint8)
            ff.stdin.write(np.ascontiguousarray(img).tobytes())
        eventos += [(tipo, inicio + t) for tipo, t in esc.sonidos]
        inicio += n / FPS
        plt.close(esc.fig)
        print(f"escena {k + 1}/{len(escenas)} lista ({inicio:.0f} s)", flush=True)
    ff.stdin.close()
    ff.wait()

    wav = SALIDA.with_name("_audio.wav")
    generar_audio(eventos, inicio, wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(sin_audio), "-i", str(wav), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(SALIDA)], check=True)
    sin_audio.unlink()
    wav.unlink()
    print(f"Guardado: {SALIDA} ({inicio:.0f} s)")


if __name__ == "__main__":
    main()

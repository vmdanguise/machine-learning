"""Video del TP (unos 4 minutos): EEG en vivo, paciente animado y la CNN decidiendo en tiempo real.

Escenas: portada, los datos, el anexo con las figuras de docs/, EEG sano contra crisis lado a lado (Bonn), cómo
decide la red, tres casos reales del conjunto de prueba de CHB-MIT (una crisis detectada, un artefacto descartado
y una crisis que se le escapa) y resultados.
Los EEG y los puntajes son reales (modelo final AdamW_lr0.0003_s0, umbral de Neyman-Pearson con alfa = 1e-3
fijado en validación). El paciente es una animación ilustrativa, no un video real.

Uso, desde la carpeta del proyecto:
    .venv\\Scripts\\python video\\generar_video_comparativo.py              genera video/Video_TP_Epilepsia.mp4
    .venv\\Scripts\\python video\\generar_video_comparativo.py --muestras   guarda cuadros sueltos para revisar
    .venv\\Scripts\\python video\\generar_video_comparativo.py --solo-audio rehace la voz y la música sobre el
                                                                           video ya generado (no redibuja)
Requiere ffmpeg en el PATH, los datos en datos/ (Bonn, CHB-MIT y chbmit_proc) y las figuras de docs/figuras/
(se generan con scripts/generar_docs_datos.py).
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import metricas as M  # noqa: E402
import narracion as N  # noqa: E402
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
    clave = None
    dur_fija = False
    tension = 0.0  # 0 = música tranquila, 1 = música tensa (crisis en pantalla)

    def __init__(self):
        self.sonidos = []
        self.voz = []

    def cuadro(self, t):
        raise NotImplementedError


class Portada(Escena):
    dur = 7.0
    clave = "portada"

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
    dur = 12.0
    clave = "sano"
    tension = 0.6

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
            fig.patches.append(FancyBboxPatch((x0, 0.1), 0.455, 0.75, boxstyle="round,pad=0,rounding_size=0.012",
                                              transform=fig.transFigure, fc=PANEL, ec=color, lw=2.5, zorder=-1))
            fig.patches.append(Rectangle((x0, 0.785), 0.455, 0.065, transform=fig.transFigure, fc=color, ec="none"))
            fig.text(x0 + 0.015, 0.817, titulo, fontsize=24, fontweight="bold", va="center", color="white")
            fig.text(x0 + 0.44, 0.817, sub, fontsize=15, va="center", ha="right", color="white")
            ax_p = fig.add_axes([x0 + 0.1, 0.44, 0.255, 0.33])
            eeg = PanelEEG(fig, [x0 + 0.06, 0.135, 0.38, 0.285], x, FS_BONN, 0, 5, 1.0, color, ylim=(-900, 900),
                           recorte=900, lw=1.4)
            eeg.ax.set_yticks([-800, 0, 800])
            eeg.ax.set_yticklabels(["-800 µV", "0", "800 µV"], color=TENUE)
            rms = fig.text(x0 + 0.44, 0.735, "", ha="right", fontsize=17, color=TEXTO,
                           bbox=dict(boxstyle="round,pad=0.4", fc="#0B1220", ec=color, lw=1.5))
            self.cols.append(dict(ax_p=ax_p, eeg=eeg, rms=rms, x=x, modo=modo))
        fig.text(0.03, 0.072, "Base de Bonn (Andrzejak et al., 2001): set A, EEG de superficie de un voluntario sano; "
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
        self.nota.set_alpha(aparecer(t, self.dur - 5, 0.6))
        self.nota.get_bbox_patch().set_alpha(0.94 * aparecer(t, self.dur - 5, 0.6))


class ComoDecide(Escena):
    dur = 12.0
    clave = "modelo"

    def __init__(self, x_demo, tau):
        super().__init__()
        self.tau = tau
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.88, "El modelo: una CNN sobre el espectrograma, cada 4 segundos", ha="center", fontsize=36,
                 fontweight="bold")
        etapas = [("1", "Ventana de 4 s", "18 canales · 256 Hz · 0,5–40 Hz"),
                  ("2", "STFT + calibración", "tensor 18 × 40 × 7"),
                  ("3", "CNN de 3 bloques", "64.481 parámetros"), ("4", "Sigmoide", "puntaje de 0 a 100"),
                  ("5", "Neyman-Pearson", "α = 10⁻³ → ALARMA")]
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
        self.pie = [fig.text(0.5, 0.3, "Conv 5×3 (32) → Conv 3×3 (64) → Conv 3×3 (64)  [BatchNorm + ReLU + MaxPool]  "
                             "→ promedio global → dropout 0,3 → lineal",
                             ha="center", fontsize=16, color=TEXTO, fontfamily="Consolas"),
                    fig.text(0.5, 0.245, "Calibración no supervisada: se resta la mediana de cada paciente por canal y "
                             "frecuencia. El umbral se fija en validación (chb01) para que solo 1 de cada 1000 "
                             "ventanas sin crisis lo supere.", ha="center", fontsize=15, color=TENUE),
                    fig.text(0.5, 0.19, "La convolución reconoce el mismo patrón aunque la frecuencia de la descarga "
                             "cambie entre pacientes.", ha="center", fontsize=18, color=AMARILLO, fontweight="bold")]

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
            p.set_alpha(aparecer(t, 6.5 + 2.5 * i, 0.6))


class Caso(Escena):
    """Un registro de prueba de CHB-MIT reproducido en tiempo real con el puntaje que dio la red."""

    VENTANA = 12
    dur_fija = True

    def __init__(self, num, titulo, subtitulo, archivo, t_ini, t_fin, crisis, modo, color, mensaje, puntajes,
                 escala=200, movimiento=None):
        super().__init__()
        self.clave = f"caso{num}"
        self.tension = 1.0 if crisis else 0.5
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

        fig.patches.append(FancyBboxPatch((0.02, 0.1), 0.245, 0.715, boxstyle="round,pad=0,rounding_size=0.012",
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
        self.estado = fig.text(0.1425, 0.18, "", ha="center", va="center", fontsize=17, fontweight="bold",
                               bbox=dict(boxstyle="round,pad=0.6", fc="#0B1220", ec=VERDE, lw=2))
        self.detalle = fig.text(0.1425, 0.13, "", ha="center", va="center", fontsize=14, color=TEXTO)

        self.eeg = PanelEEG(fig, [0.335, 0.31, 0.64, 0.505], x, FS, t_ini - self.VENTANA, self.VENTANA, escala,
                            TRAZO, etiquetas=CANALES, lw=0.9, recorte=1.6)
        fig.text(0.975, 0.822, f"escala: {escala} µV entre canales", ha="right", fontsize=12, color=TENUE)
        self.pp = PanelPuntaje(fig, [0.335, 0.1, 0.64, 0.17], self.t_dec, self.p, self.tau, self.VENTANA)
        self.banda = self.banda_p = None
        self.etq_crisis = self.eeg.ax.text(0, 1.0, "", color=ROJO, fontsize=14, fontweight="bold",
                                           transform=self.eeg.ax.get_xaxis_transform(), va="bottom")
        self.marcas = []

        fig.text(0.025, 0.072, "EEG y puntajes reales del conjunto de prueba (CHB-MIT). La franja roja es la crisis "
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

        a = aparecer(t, self.dur - 6.5, 0.6)
        self.mensaje.set_alpha(a)
        self.mensaje.get_bbox_patch().set_alpha(0.95 * a)
        v = 1 - aparecer(t, 2.0, 0.7)
        self.velo.set_alpha(0.9 * v)
        for tx in self.portada:
            tx.set_alpha(v)


class Comparativa(Escena):
    """Comparativa de propuestas: tabla final y curva crisis detectadas contra falsas alarmas por hora."""
    dur = 13.0
    clave = "comparativa"

    def __init__(self, x_fondo, t_fondo):
        super().__init__()
        import pandas as pd
        r4 = RAIZ / "resultados" / "etapa4"
        self.t_fondo = t_fondo
        self.fig = fig = nueva_figura()
        self.eeg = PanelEEG(fig, [0, 0, 1, 1], x_fondo, FS, t_fondo, 12, 160, TRAZO, ylim=(-8.5, 1.5), alpha=0.1,
                            fondo=False, lw=1.2)
        fig.text(0.5, 0.925, "Comparativa de propuestas · mismos pacientes de prueba", ha="center", fontsize=36,
                 fontweight="bold")
        filas = [("Logística sin calibrar", "0,799", "5/14", "3,26", "14 s", TENUE),
                 ("SVM lineal sin calibrar", "0,798", "7/14", "2,94", "18 s", TENUE),
                 ("Logística calibrada", "0,934", "7/14", "1,22", "26 s", AZUL),
                 ("SVM lineal calibrado", "0,930", "6/14", "1,00", "24,5 s", VERDE),
                 ("CNN (AdamW)", "0,872", "11/14", "1,36", "11 s", ROJO)]
        cols = [0.04, 0.245, 0.315, 0.39, 0.46]
        for x, h in zip(cols, ["Modelo", "AUC", "Crisis", "FA/h", "Latencia"]):
            fig.text(x, 0.8, h, fontsize=16, color=TENUE, fontweight="bold")
        self.filas = []
        for k, fila in enumerate(filas):
            y = 0.73 - 0.075 * k
            color = fila[-1]
            peso = "bold" if k == 4 else "normal"
            txt = [fig.text(x, y, v, fontsize=18, color=color if j == 0 else TEXTO, fontweight=peso, va="center")
                   for j, (x, v) in enumerate(zip(cols, fila[:-1]))]
            self.filas.append(txt)
        fig.text(0.04, 0.33, "Convexos: 90 atributos de log-potencia por banda (91 parámetros), óptimo único.\n"
                 "CNN: espectrograma completo (64.481 parámetros), aprende la forma de la crisis.",
                 fontsize=15, color=TENUE, linespacing=1.5)

        self.ax = ax = fig.add_axes([0.6, 0.2, 0.36, 0.6])
        ejes_grafico(ax, "Crisis detectadas vs. falsas alarmas")
        ax.set_xscale("symlog", linthresh=0.1)
        ax.set_xlim(0, 25)
        ax.set_ylim(0, 14.5)
        ax.set_xlabel("falsas alarmas por hora (variando α)", color=TENUE, fontsize=14)
        ax.set_ylabel("crisis detectadas de 14", color=TENUE, fontsize=14)
        self.curvas = []
        for archivo, nombre, color in [("barrido_alfa_cnn.csv", "CNN", ROJO),
                                       ("barrido_alfa_logistica.csv", "Logística calibrada", AZUL)]:
            d = pd.read_csv(r4 / archivo).sort_values("FA_por_hora")
            ln, = ax.plot([], [], "o-", color=color, lw=3, ms=8, label=nombre)
            self.curvas.append((d.FA_por_hora.values, d.sens_eventos.values * 14, ln))
        ax.legend(loc="lower right", fontsize=13, facecolor=PANEL, edgecolor=GRILLA, labelcolor=TEXTO)
        self.marca = ax.annotate("α = 3·10⁻⁴: 10/14 con\n1 falsa alarma cada 5 h", xy=(0.19, 10), xytext=(0.6, 5.5),
                                 color=AMARILLO, fontsize=14, fontweight="bold",
                                 arrowprops=dict(arrowstyle="->", color=AMARILLO, lw=2))
        self.cierre = caja(fig, 0.5, 0.105, "Una red chica, entrenada con 3 pacientes, detecta 11 de 14 crisis "
                           "en pacientes nuevos, en 11 s.", ROJO, fontsize=20)

    def cuadro(self, t):
        self.eeg.actualizar(self.t_fondo + 12 + t)
        for k, txt in enumerate(self.filas):
            a = aparecer(t, 0.4 + 0.5 * k, 0.5)
            for tx in txt:
                tx.set_alpha(a)
        prog = rampa((t - 3.0) / 3.0)
        for fa, cr, ln in self.curvas:
            n = int(np.ceil(prog * len(fa)))
            ln.set_data(fa[:n], cr[:n])
        self.ax.set_visible(t > 2.8)
        self.marca.set_alpha(aparecer(t, 6.5, 0.5))
        a = aparecer(t, 8.0, 0.6)
        self.cierre.set_alpha(a)
        self.cierre.get_bbox_patch().set_alpha(0.95 * a)


def tarjeta(fig, x, y, w, h, color, titulo):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.012", transform=fig.transFigure,
                       fc=PANEL, ec=color, lw=2.2, zorder=-1)
    fig.patches.append(p)
    return p, fig.text(x + 0.018, y + h - 0.045, titulo, fontsize=24, fontweight="bold", color=color, va="center")


def suave(v):
    v = rampa(v)
    return 1 - (1 - v) ** 3


class Datos(Escena):
    """Fuentes de datos, desbalance de clases y partición por paciente."""
    dur = 18.0
    clave = "datos"

    def __init__(self):
        super().__init__()
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.92, "Los datos: dos bases públicas", ha="center", fontsize=38, fontweight="bold")
        self.grupos = []
        for x, color, tit, lineas in [
                (0.04, AZUL, "Bonn · Universidad de Bonn",
                 ["Andrzejak et al. (2001), Physical Review E 64, 061907",
                  "5 sets × 100 segmentos de 23,6 s · 1 canal · 173,61 Hz",
                  "A, B: sanos · C, D: interictal · E: crisis",
                  "Limpia y balanceada: sirve para entender el espectro"]),
                (0.515, VERDE, "CHB-MIT · PhysioNet (MIT y Boston Children's)",
                 ["Shoeb (2009) · licencia ODC-By 1.0 · sumas SHA-256 verificadas",
                  "6 pacientes pediátricos · 200 archivos EDF · 222,8 h",
                  "18 canales bipolares 10-20 · 256 Hz · 34 crisis anotadas",
                  "Ventanas de 4 s: 200.000 ventanas, el problema real"])]:
            p, t = tarjeta(fig, x, 0.52, 0.445, 0.33, color, tit)
            textos = [t] + [fig.text(x + 0.018, 0.73 - 0.05 * k, l, fontsize=17, color=TEXTO if k else TENUE)
                            for k, l in enumerate(lineas)]
            self.grupos.append((p, textos))

        fig.text(0.04, 0.455, "Desbalance: 0,366 % del tiempo es crisis", fontsize=20, fontweight="bold",
                 color=AMARILLO)
        self.ax_d = ax = fig.add_axes([0.04, 0.3, 0.445, 0.13])
        ax.set_xlim(-0.5, 40 - 0.5)
        ax.set_ylim(-0.5, 7 - 0.5)
        ax.axis("off")
        xx, yy = np.meshgrid(np.arange(40), np.arange(7))
        self.cuad = ax.scatter(xx.ravel(), yy.ravel(), s=46, marker="s", c=[GRILLA] * 280)
        self.n_cuad = 280
        self.txt_d = fig.text(0.04, 0.255, "", fontsize=16, color=TENUE)

        fig.text(0.515, 0.455, "Partición por paciente (sin fuga de información)", fontsize=20, fontweight="bold",
                 color=TEXTO)
        self.part = []
        for k, (etq, pac, color, detalle) in enumerate([
                ("Entrenamiento", "chb02 · chb05 · chb08", AZUL, "13 crisis · pesos de la red"),
                ("Validación", "chb01", AMARILLO, "mejor época · umbral α"),
                ("Prueba", "chb03 · chb10", VERDE, "14 crisis · 87,8 h · vista una sola vez")]):
            y = 0.36 - 0.075 * k
            b = fig.text(0.515, y, f" {etq} ", fontsize=17, fontweight="bold", color=FONDO, va="center",
                         bbox=dict(boxstyle="round,pad=0.4", fc=color, ec="none"))
            t1 = fig.text(0.65, y, pac, fontsize=18, color=TEXTO, va="center", fontweight="bold")
            t2 = fig.text(0.81, y, detalle, fontsize=15, color=TENUE, va="center")
            self.part.append((b, t1, t2))
        self.pie = fig.text(0.5, 0.1, "Bonn, CHB-MIT y PhysioNet son bases abiertas para investigación.",
                            ha="center", fontsize=14, color=TENUE)

    def cuadro(self, t):
        for k, (p, textos) in enumerate(self.grupos):
            a = aparecer(t, 0.4 + 3.0 * k, 0.6)
            p.set_alpha(a)
            for tx in textos:
                tx.set_alpha(a)
        prog = suave((t - 8.0) / 3.0)
        n = int(prog * self.n_cuad)
        colores = [TENUE] * n + [GRILLA] * (self.n_cuad - n)
        if n == self.n_cuad:
            colores[137] = ROJO
        self.cuad.set_color(colores)
        self.cuad.set_sizes([46 * (1 + 2.5 * (0.5 + 0.5 * np.sin(t * 6)) * (j == 137 and n == self.n_cuad))
                             for j in range(self.n_cuad)])
        self.ax_d.set_visible(t > 7.8)
        self.txt_d.set_text("280 ventanas normales por cada ventana con crisis (en rojo)" if n == self.n_cuad else "")
        for k, grupo in enumerate(self.part):
            for g in grupo:
                g.set_alpha(aparecer(t, 12.0 + 0.9 * k, 0.5))
                if g.get_bbox_patch() is not None:
                    g.get_bbox_patch().set_alpha(aparecer(t, 12.0 + 0.9 * k, 0.5))
        self.pie.set_alpha(aparecer(t, 15, 0.8))


def ejes_grafico(ax, titulo=None):
    ax.set_facecolor(PANEL)
    for s in ax.spines.values():
        s.set_color(GRILLA)
    ax.tick_params(colors=TENUE, labelsize=13)
    ax.grid(True, color=GRILLA, lw=0.8)
    if titulo:
        ax.set_title(titulo, color=TEXTO, fontsize=19, fontweight="bold", loc="left", pad=12)


class Entrenamiento(Escena):
    """Curvas de entrenamiento del modelo final y comparativa de seis optimizadores con 5 semillas."""
    dur = 17.0
    clave = "entrenamiento"

    def __init__(self):
        super().__init__()
        import json
        import pandas as pd
        r4 = RAIZ / "resultados" / "etapa4"
        h = json.loads((r4 / "corridas" / "AdamW_lr0.0003_s0.json").read_text(encoding="utf-8"))["historia"]
        self.perd = np.array([e["perdida_entrenamiento"] for e in h])
        self.auc = np.array([e["auc_val"] for e in h])
        self.mejor = int(np.argmax(self.auc))
        el = pd.read_csv(r4 / "comparativa_optimizadores.csv")
        alta = pd.read_csv(r4 / "comparativa_tasa_alta.csv")

        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.925, "Entrenamiento: optimización no convexa", ha="center", fontsize=38, fontweight="bold")
        fig.text(0.5, 0.875, "Entropía cruzada binaria · 30 épocas · lotes de 64 con 1 crisis cada 10 ventanas normales "
                 "· weight decay · mejor época según AUC de validación", ha="center", fontsize=16, color=TENUE)
        self.ax1 = ax = fig.add_axes([0.06, 0.2, 0.36, 0.56])
        ejes_grafico(ax, "Modelo final: AdamW, η = 3·10⁻⁴, semilla 0")
        ax.set_xlim(0.5, 30.5)
        ax.set_ylim(0, 0.5)
        ax.set_xlabel("época", color=TENUE, fontsize=14)
        ax.set_ylabel("pérdida de entrenamiento", color=TRAZO, fontsize=14)
        self.l_perd, = ax.plot([], [], color=TRAZO, lw=3)
        self.ax1b = ax2 = ax.twinx()
        ax2.set_ylim(0.96, 1.0)
        ax2.tick_params(colors=TENUE, labelsize=13)
        ax2.set_ylabel("AUC de validación (chb01)", color=VERDE, fontsize=14)
        self.l_auc, = ax2.plot([], [], color=VERDE, lw=3)
        self.p_mejor, = ax2.plot([], [], "o", ms=14, mfc="none", mec=AMARILLO, mew=3)
        self.t_mejor = ax2.text(self.mejor + 1, self.auc[self.mejor] - 0.006, f"mejor época: {self.mejor + 1}",
                                color=AMARILLO, fontsize=14, ha="center", fontweight="bold")

        self.ax2 = ax = fig.add_axes([0.53, 0.2, 0.42, 0.56])
        ejes_grafico(ax, "AUC de prueba de 6 optimizadores · 5 semillas cada uno")
        self.nombres = list(el.optimizador)
        self.m_el, self.d_el = el.auc_prueba_media.values, el.auc_prueba_desvio.values
        self.m_al, self.d_al = alta.auc_prueba_media.values, alta.auc_prueba_desvio.values
        y = np.arange(len(self.nombres))[::-1]
        self.y = y
        ax.set_yticks(y)
        ax.set_yticklabels(self.nombres, color=TEXTO, fontsize=15)
        ax.set_xlim(0.85, 1.0)
        ax.set_ylim(-0.7, len(y) - 0.3)
        ax.set_xlabel("AUC de prueba (media ± desvío)", color=TENUE, fontsize=14)
        self.b_el = ax.barh(y + 0.19, [0] * len(y), height=0.36, left=0.85, color=TENUE, label="tasa elegida por validación")
        self.b_al = ax.barh(y - 0.19, [0] * len(y), height=0.36, left=0.85, color=TRAZO, label="tasa más alta (exploratorio)")
        self.err = []
        ax.legend(loc="lower right", fontsize=12, facecolor=PANEL, edgecolor=GRILLA, labelcolor=TEXTO)
        self.nota = caja(fig, 0.74, 0.105, "Con la tasa alta, SGD, RMSprop, Adam y AdamW no difieren "
                         "(Mann-Whitney, p > 0,2)", AMARILLO, fontsize=16)
        self.nota2 = fig.text(0.24, 0.1, "62 corridas de ~92 s en CPU · PyTorch", ha="center", fontsize=16,
                              color=TENUE)

    def cuadro(self, t):
        prog = rampa((t - 0.8) / 6.0)
        n = int(prog * 30)
        ep = np.arange(1, n + 1)
        self.l_perd.set_data(ep, self.perd[:n])
        self.l_auc.set_data(ep, self.auc[:n])
        listo = n > self.mejor
        self.p_mejor.set_data([self.mejor + 1] if listo else [], [self.auc[self.mejor]] if listo else [])
        self.t_mejor.set_alpha(1.0 if listo else 0.0)
        a = suave((t - 7.0) / 2.0)
        b = suave((t - 10.0) / 2.0)
        for bar, m in zip(self.b_el, self.m_el):
            bar.set_width((m - 0.85) * a)
        for bar, m in zip(self.b_al, self.m_al):
            bar.set_width((m - 0.85) * b)
        self.b_al[0].set_color(TRAZO)
        self.b_el[5].set_color(ROJO)
        if b >= 1 and not self.err:
            for yy, m, d in [(self.y + 0.19, self.m_el, self.d_el), (self.y - 0.19, self.m_al, self.d_al)]:
                self.err.append(self.ax2.errorbar(m, yy, xerr=d, fmt="none", ecolor=TEXTO, elinewidth=1.5, capsize=4))
        self.ax2.set_visible(t > 6.8)
        self.nota.set_alpha(aparecer(t, 12.5, 0.6))
        self.nota.get_bbox_patch().set_alpha(0.94 * aparecer(t, 12.5, 0.6))
        self.nota2.set_alpha(aparecer(t, 4.0, 0.6))


def datos_prueba():
    """Etiquetas y puntajes por ventana en prueba (sin ventanas de borde), como en el notebook de la etapa 4."""
    r = RAIZ / "resultados"
    te = np.load(r / "etapa4/ventanas_prueba.npz", allow_pickle=True)
    c = np.load(r / "etapa4/corridas/AdamW_lr0.0003_s0_scores.npz")
    s3 = np.load(r / "etapa3/chbmit_scores_prueba_fija.npz")
    ok = te["borde"] == 0
    st = M.suavizar(c["prueba"], te["archivo"])
    return te["ictal"][ok] == 1, {"CNN (AdamW)": st[ok], "Logística calibrada": s3["calibrado__logistica"][ok],
                                  "SVM lineal calibrado": s3["calibrado__svm_lineal"][ok],
                                  "Logística sin calibrar": s3["global__logistica"][ok]}


class CurvaROC(Escena):
    dur = 13.0
    clave = "roc"

    def __init__(self, prueba):
        super().__init__()
        from sklearn.metrics import roc_auc_score, roc_curve
        y, scores = prueba
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.925, "Curva ROC por ventana · pacientes de prueba (chb03 y chb10)", ha="center", fontsize=36,
                 fontweight="bold")
        self.ejes = [fig.add_axes([0.06, 0.17, 0.4, 0.64]), fig.add_axes([0.55, 0.17, 0.4, 0.64])]
        ejes_grafico(self.ejes[0], "Ejes lineales")
        ejes_grafico(self.ejes[1], "Eje logarítmico: la zona clínica")
        self.curvas = []
        estilos = {"CNN (AdamW)": (ROJO, 4, "-"), "Logística calibrada": (AZUL, 2.4, "-"),
                   "SVM lineal calibrado": (VERDE, 2.0, "-"), "Logística sin calibrar": (TENUE, 2.0, "--")}
        for nombre, s in scores.items():
            fpr, tpr, _ = roc_curve(y, s)
            fpr = np.maximum(fpr, 1e-5)
            color, lw, ls = estilos[nombre]
            auc = roc_auc_score(y, s)
            lineas = [ax.plot([], [], color=color, lw=lw, ls=ls, label=f"{nombre}  AUC {auc:.3f}".replace(".", ","))[0]
                      for ax in self.ejes]
            self.curvas.append((fpr, tpr, lineas))
        for ax in self.ejes:
            ax.set_ylim(0, 1.01)
            ax.set_xlabel("tasa de falsos positivos (1 − especificidad)", color=TENUE, fontsize=14)
            ax.set_ylabel("sensibilidad", color=TENUE, fontsize=14)
        self.ejes[0].set_xlim(0, 1)
        self.ejes[0].plot([0, 1], [0, 1], color=GRILLA, ls=":", lw=1.5)
        self.ejes[0].legend(loc="lower right", fontsize=13, facecolor=PANEL, edgecolor=GRILLA, labelcolor=TEXTO)
        ax = self.ejes[1]
        ax.set_xscale("log")
        ax.set_xlim(1e-4, 1)
        ax.axvspan(1e-4, 1e-2, color=AMARILLO, alpha=0.07, lw=0)
        ax.axvline(1e-3, color=AMARILLO, ls=(0, (5, 4)), lw=1.8)
        ax.text(1.15e-3, 0.94, "α = 10⁻³", color=AMARILLO, fontsize=15)
        ax.text(1.2e-4, 0.03, "zona útil clínicamente", color=AMARILLO, fontsize=13)
        self.puntos = [ax.plot([1e-3], [v], "o", ms=13, color=c, mec="white", mew=2)[0] for v, c in
                       [(0.537, ROJO), (0.02, AZUL)]]
        self.etq = [ax.text(1.3e-3, 0.56, "CNN: 54 %", color=ROJO, fontsize=19, fontweight="bold"),
                    ax.text(1.3e-3, 0.06, "Logística: 2 %", color=AZUL, fontsize=19, fontweight="bold")]
        self.pie = fig.text(0.5, 0.085, "Con 1 falso positivo cada 1000 ventanas (≈ 0,9 por hora), la CNN detecta el 54 % "
                            "de las ventanas con crisis; la logística, el 2 %. El AUC de la CNN pierde en una zona sin "
                            "uso clínico.", ha="center", fontsize=15, color=TEXTO)

    def cuadro(self, t):
        prog = suave((t - 0.5) / 3.5)
        for fpr, tpr, lineas in self.curvas:
            n = max(2, int(prog * len(fpr)))
            for ln in lineas:
                ln.set_data(fpr[:n], tpr[:n])
        self.ejes[1].set_visible(t > 3.5)
        a = aparecer(t, 6.5, 0.6)
        for p in self.puntos + self.etq:
            p.set_alpha(a)
        self.pie.set_alpha(aparecer(t, 8.0, 0.8))


class MatrizConfusion(Escena):
    dur = 11.0
    clave = "matriz"

    def __init__(self, prueba, tau_logit):
        super().__init__()
        y, scores = prueba
        pred = scores["CNN (AdamW)"] > tau_logit
        self.vp, self.fn = int((pred & y).sum()), int((~pred & y).sum())
        self.fp, self.vn = int((pred & ~y).sum()), int((~pred & ~y).sum())
        self.fig = fig = nueva_figura()
        fig.text(0.5, 0.925, "Matriz de confusión · CNN en prueba", ha="center", fontsize=38, fontweight="bold")
        fig.text(0.5, 0.875, "Por ventana de 4 s, umbral de Neyman-Pearson fijado en validación (α = 10⁻³)",
                 ha="center", fontsize=17, color=TENUE)
        self.celdas = []
        x0, y0, w, h = 0.13, 0.2, 0.19, 0.27
        fig.text(x0 + w, 0.79, "predicción de la red", ha="center", fontsize=17, color=TENUE)
        for j, etq in enumerate(["crisis", "normal"]):
            fig.text(x0 + w * (j + 0.5), 0.755, etq, ha="center", fontsize=18, color=TEXTO, fontweight="bold")
            fig.text(x0 - 0.015, y0 + h * (1.5 - j), etq, ha="right", va="center", fontsize=18, color=TEXTO,
                     fontweight="bold")
        fig.text(x0 - 0.085, y0 + h, "neurólogo", ha="center", va="center", rotation=90, fontsize=17, color=TENUE)
        for i, fila in enumerate([[("VP", self.vp, VERDE), ("FN", self.fn, ROJO)],
                                  [("FP", self.fp, AMARILLO), ("VN", self.vn, AZUL)]]):
            for j, (sig, v, color) in enumerate(fila):
                x, yy = x0 + w * j, y0 + h * (1 - i)
                p = FancyBboxPatch((x + 0.005, yy + 0.008), w - 0.01, h - 0.016, boxstyle="round,pad=0,rounding_size=0.01",
                                   transform=fig.transFigure, fc=color, ec="none", alpha=0.0, zorder=-1)
                fig.patches.append(p)
                num = fig.text(x + w / 2, yy + h * 0.55, "", ha="center", va="center", fontsize=50, fontweight="bold")
                s = fig.text(x + w / 2, yy + h * 0.22, sig, ha="center", va="center", fontsize=18, color=TEXTO)
                self.celdas.append((p, num, s, v))
        sens = self.vp / (self.vp + self.fn)
        esp = self.vn / (self.vn + self.fp)
        self.metricas = []
        for k, (etq, val, color) in enumerate([
                ("Sensibilidad por ventana", f"{100 * sens:.1f} %", VERDE),
                ("Especificidad", f"{100 * esp:.2f} %", AZUL),
                ("Crisis detectadas (por evento)", "11 de 14", VERDE),
                ("Falsas alarmas por hora", "1,36", AMARILLO),
                ("Latencia mediana", "11 s", TRAZO)]):
            yy = 0.71 - 0.105 * k
            a = fig.text(0.6, yy, etq, fontsize=20, color=TENUE, va="center")
            b = fig.text(0.95, yy, val.replace(".", ","), fontsize=32, color=color, va="center", ha="right",
                         fontweight="bold")
            self.metricas.append((a, b))
        self.pie = fig.text(0.5, 0.09, "Un evento cuenta como detectado si hay alarma entre el inicio y el fin de la "
                            "crisis. Las alarmas se agrupan en eventos: 282 ventanas falsas → 1,36 alarmas por hora.",
                            ha="center", fontsize=15, color=TEXTO)

    def cuadro(self, t):
        for k, (p, num, s, v) in enumerate(self.celdas):
            a = aparecer(t, 0.5 + 0.6 * k, 0.5)
            p.set_alpha(0.32 * a)
            num.set_alpha(a)
            s.set_alpha(a)
            num.set_text(f"{v * suave((t - 0.5 - 0.6 * k) / 1.5):,.0f}".replace(",", "."))
        for k, (a, b) in enumerate(self.metricas):
            al = aparecer(t, 3.5 + 0.7 * k, 0.5)
            a.set_alpha(al)
            b.set_alpha(al)
        self.pie.set_alpha(aparecer(t, 7.5, 0.8))


# ------------------------------------------------------------------------------------------------ armado
def armar_escenas():
    puntajes = cargar_puntajes()
    x_fondo = cargar_chbmit("chb03_01.edf", 340, 420)[[0, 2, 5, 9, 12, 14, 16, 17]]
    x_demo = cargar_chbmit("chb03_01.edf", 368, 400)
    tau = puntajes[3]
    prueba = datos_prueba()
    return [
        Portada(x_fondo, 340),
        Datos(),
        AnexoDatos(),
        SanoVsCrisis(),
        ComoDecide(x_demo, tau),
        Entrenamiento(),
        Caso(1, "La red detecta la crisis",
             "Paciente chb03 · prueba · la red nunca vio a este paciente", "chb03_01.edf", 350, 384, (362, 414),
             "crisis", VERDE,
             "La red da la alarma 10 s después de que empieza la crisis.\n"
             "En prueba detectó 11 de las 14 crisis, con una latencia mediana de 11 s.", puntajes),
        Caso(2, "La red descarta un artefacto",
             "Paciente chb10 · prueba · según el neurólogo no hay crisis en este tramo", "chb10_20.edf", 3678, 3708,
             None, "movimiento", AMARILLO,
             "Picos de más de 2.000 µV, más grandes que en muchas crisis, pero sin\n"
             "la forma de una crisis. El puntaje no pasa de {p_max:.0f} (umbral {tau:.0f}): no hay falsa alarma.",
             puntajes, escala=350, movimiento=(3687, 3740)),
        Caso(3, "Una crisis que se le escapa",
             "Paciente chb03 · prueba · crisis anotada por el neurólogo", "chb03_34.edf", 1974, 2004, (1982, 2029),
             "crisis", ROJO,
             "La red no avisa: su puntaje no pasa de {p_max:.0f}. Es una de las 3 crisis que no detectó.\n"
             "Tienen más potencia que las detectadas, pero otra forma, que la red no aprendió\n"
             "de los 3 pacientes de entrenamiento.", puntajes),
        CurvaROC(prueba),
        MatrizConfusion(prueba, float(np.log(tau / (100 - tau)))),
        Comparativa(x_fondo, 340),
    ]


class AnexoDatos(Escena):
    """Anexo: las figuras de docs/ sobre los conjuntos de datos, una por vez."""
    clave = "anexo"
    dur_fija = True

    FIGURAS = [
        ("01_particion_por_paciente.png", "Partición por paciente",
         "3 conjuntos disjuntos: ningún paciente se repite", AZUL),
        ("02_desbalance_de_clases.png", "Desbalance de clases",
         "1 ventana ictal cada 211 a 394 · 0,355 % del total", AMARILLO),
        ("03_senal_y_bandas.png", "La crisis en el EEG crudo",
         "18 canales · 40 s de crisis dentro de 1 h de registro", ROJO),
        ("04_entrada_de_la_cnn.png", "Lo que entra a la red",
         "Tensor 18 × 40 × 7 · el salto ictal es máximo en 10 Hz", VERDE),
        ("05_duracion_de_crisis.png", "Duración de las crisis",
         "34 crisis · mediana 73 s · unas 21 ventanas por evento", AZUL),
        ("06_amplitud_y_artefactos.png", "Amplitud y artefactos",
         "Un umbral de amplitud solo detecta el 34 % de las ventanas", AMARILLO),
        ("07_bonn_sets.png", "Los cinco sets de Bonn",
         "La crisis llega a ±1.765 µV: diez veces el EEG sano", VERDE),
    ]
    # Cada figura entra cuando arranca su frase (ver GUION["anexo"] en narracion.py).
    ENTRADAS = [0.7, 4.5, 8.0, 12.4, 16.4, 20.5, 25.0]

    def __init__(self):
        super().__init__()
        self.dur = self.ENTRADAS[-1] + 4.8
        self.fig = fig = nueva_figura()
        self.titulo = fig.text(0.5, 0.955, "", ha="center", fontsize=34, fontweight="bold")
        # El subtítulo de la voz vive en y=0.028, así que el pie va arriba del marco.
        self.pie = fig.text(0.5, 0.886, "", ha="center", fontsize=19, color=TENUE)
        self.marco = FancyBboxPatch((0.035, 0.1), 0.93, 0.765, transform=fig.transFigure,
                                    boxstyle="round,pad=0,rounding_size=0.012", fc=PANEL, ec=GRILLA, lw=2, zorder=-1)
        fig.patches.append(self.marco)
        self.ax = ax = fig.add_axes([0.045, 0.11, 0.91, 0.745])
        ax.axis("off")
        docs = RAIZ / "docs" / "figuras"
        faltan = [n for n, _, _, _ in self.FIGURAS if not (docs / n).exists()]
        if faltan:
            raise SystemExit(f"Faltan figuras en {docs}: {', '.join(faltan)}\n"
                             "Generalas con: python scripts/generar_docs_datos.py .")
        self.imgs = [plt.imread(docs / n) for n, _, _, _ in self.FIGURAS]
        self.im = ax.imshow(self.imgs[0])
        ax.set_anchor("C")
        self.actual = -1
        self.contador = fig.text(0.955, 0.945, "", ha="right", fontsize=17, color=TENUE, va="center")

    def cuadro(self, t):
        k = max(0, sum(1 for e in self.ENTRADAS if t >= e) - 1)
        if k != self.actual:
            nombre, titulo, pie, color = self.FIGURAS[k]
            self.im.set_data(self.imgs[k])
            self.im.set_extent((0, self.imgs[k].shape[1], self.imgs[k].shape[0], 0))
            self.ax.set_xlim(0, self.imgs[k].shape[1])
            self.ax.set_ylim(self.imgs[k].shape[0], 0)
            self.ax.set_aspect("equal")
            self.titulo.set_text(titulo)
            self.titulo.set_color(color)
            self.pie.set_text(pie)
            self.marco.set_edgecolor(color)
            self.contador.set_text(f"{k + 1} / {len(self.FIGURAS)}")
            self.actual = k
        # Fundido corto en cada cambio de figura, para que no salte.
        a = aparecer(t, self.ENTRADAS[k], 0.35)
        self.im.set_alpha(a)
        self.titulo.set_alpha(a)
        self.pie.set_alpha(a)
        self.contador.set_alpha(a)


def nota(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def musica(tension, sr):
    """Ambiental tecnológica sintetizada: pad de acordes, arpegio suave y un latido que crece con la tensión."""
    n = len(tension)
    t = np.arange(n) / sr
    rng = np.random.default_rng(7)
    acordes = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]  # Am F C G
    dur_ac = 8.0
    pad = np.zeros(n)
    for k in range(int(np.ceil(n / sr / dur_ac)) + 1):
        a0 = k * dur_ac - 1.5
        i0, i1 = max(0, int(a0 * sr)), min(n, int((a0 + dur_ac + 3.0) * sr))
        if i0 >= i1:
            continue
        u = t[i0:i1] - a0
        env = np.clip(u / 2.0, 0, 1) * np.clip((dur_ac + 3.0 - u) / 2.5, 0, 1)
        for m in acordes[k % 4]:
            for d in (-0.12, 0.0, 0.12):
                f = nota(m + d)
                fase = rng.uniform(0, 2 * np.pi)
                pad[i0:i1] += env * (np.sin(2 * np.pi * f * u + fase) + 0.3 * np.sin(4 * np.pi * f * u + fase))
        bajo = nota(acordes[k % 4][0] - 12)
        pad[i0:i1] += 1.2 * env * np.sin(2 * np.pi * bajo * u)
    pad = signal.sosfilt(signal.butter(2, 1400, fs=sr, output="sos"), pad)
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 11.0) ** 2

    arp = np.zeros(n)
    paso = 60 / 96 / 2
    patron = [0, 2, 1, 3, 2, 1, 3, 2]
    for j in range(int(n / sr / paso)):
        i0 = int(j * paso * sr)
        acorde = acordes[int(j * paso / dur_ac) % 4]
        f = nota(acorde[patron[j % 8]] + 12)
        u = np.arange(min(int(0.9 * sr), n - i0)) / sr
        arp[i0:i0 + len(u)] += np.sin(2 * np.pi * f * u) * np.exp(-u * 5.5) * (0.7 + 0.3 * (j % 2 == 0))

    latido = np.zeros(n)
    tt = 0.0
    while tt < n / sr - 1:
        i = int(tt * sr)
        ten = tension[i]
        for desfase, amp in ((0.0, 1.0), (0.22, 0.6)):
            j0 = int((tt + desfase) * sr)
            u = np.arange(min(int(0.25 * sr), n - j0)) / sr
            latido[j0:j0 + len(u)] += amp * ten * np.sin(2 * np.pi * (55 - 60 * u) * u) * np.exp(-u * 18)
        tt += 60 / (68 + 45 * ten)

    tono = signal.sosfilt(signal.butter(2, [60, 600], btype="band", fs=sr, output="sos"),
                          rng.standard_normal(n)) * 0.25 * tension

    mezcla = 0.05 * pad / (np.abs(pad).max() + 1e-9) * 3 + 0.035 * arp * (1 - 0.6 * tension) \
        + 0.22 * latido + 0.02 * tono
    ir_t = np.arange(int(1.2 * sr)) / sr
    eco = signal.fftconvolve(mezcla, rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 4.5), mode="full")[:n]
    rms = lambda v: np.sqrt(np.mean(v ** 2)) + 1e-12  # noqa: E731
    mezcla = mezcla + 0.35 * eco * rms(mezcla) / rms(eco)
    # Nivel fijo: la música sola queda unos 12 dB por debajo de la voz.
    return mezcla * 0.032 / rms(mezcla)


def generar_audio(eventos, voces, tension, duracion, ruta, sr=44100):
    n = int(duracion * sr)
    voz = np.zeros(n)
    activa = np.zeros(n)
    for t0, audio in voces:
        i = int(t0 * sr)
        m = min(len(audio), n - i)
        voz[i:i + m] += audio[:m]
        activa[i:i + m] = 1
    k = int(0.35 * sr)
    activa = np.convolve(activa, np.ones(k) / k, mode="same")
    mus = musica(tension, sr) * (1 - 0.55 * activa)

    efectos = np.zeros(n + sr * 2)
    for tipo, t in eventos:
        i = int(t * sr)
        if tipo == "click":
            u = np.arange(int(0.035 * sr)) / sr
            s = 0.06 * np.sin(2 * np.pi * 1400 * u) * np.exp(-u * 120)
        else:
            u = np.arange(int(0.13 * sr)) / sr
            pitido = 0.32 * np.sin(2 * np.pi * 1046 * u) * np.minimum(1, (0.13 - u) * 60) * np.minimum(1, u * 300)
            s = np.zeros(int(1.6 * sr))
            for j in range(6):
                k = int((j * 0.24 + (0.25 if j >= 3 else 0)) * sr)
                s[k:k + len(pitido)] += pitido
        efectos[i:i + len(s)] += s
    audio = 0.95 * voz + mus + efectos[:n]
    fade = int(2.0 * sr)
    audio[-fade:] *= np.linspace(1, 0, fade)
    audio /= max(1.0, np.abs(audio).max() / 0.95)
    wavfile.write(ruta, sr, (audio * 32767).astype(np.int16))


def agregar_subtitulo(esc):
    esc.sub = esc.fig.text(0.5, 0.028, "", ha="center", va="center", fontsize=23, color="white", zorder=40,
                           bbox=dict(boxstyle="round,pad=0.45", fc="#000000", ec="none", alpha=0.72))
    esc.sub.set_visible(False)


def actualizar_subtitulo(esc, t):
    for a, b, texto, _ in esc.voz:
        if a - 0.1 <= t <= b + 0.3:
            esc.sub.set_text(texto)
            esc.sub.set_visible(True)
            return
    esc.sub.set_visible(False)


def main():
    escenas = armar_escenas()
    for esc in escenas:
        N.preparar(esc)
        agregar_subtitulo(esc)
    total = sum(round(e.dur * FPS) / FPS for e in escenas)
    print("duraciones:", " ".join(f"{e.clave}={e.dur:.1f}" for e in escenas), f"| total {total:.1f} s", flush=True)
    if "--muestras" in sys.argv:
        carpeta = Path(tempfile.gettempdir()) / "opencode" / "video_muestras"
        carpeta.mkdir(parents=True, exist_ok=True)
        for k, esc in enumerate(escenas):
            for f in (0.1, 0.45, 0.6, 0.95):
                esc.cuadro(f * esc.dur)
                actualizar_subtitulo(esc, f * esc.dur)
                esc.fig.savefig(carpeta / f"esc{k:02d}_{int(f * 100):02d}.png", dpi=50)
        print(f"Muestras en {carpeta}")
        return

    if "--solo-audio" in sys.argv:
        # Rehace la pista de sonido sobre el video ya generado, sin volver a dibujar los cuadros.
        sin_audio = SALIDA.with_name("_sin_audio.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SALIDA), "-an", "-c:v", "copy",
                        str(sin_audio)], check=True)
        eventos, voces, tension, inicio = [], [], [], 0.0
        for esc in escenas:
            n = int(round(esc.dur * FPS))
            eventos += [(tipo, inicio + t) for tipo, t in esc.sonidos]
            voces += [(inicio + a, audio) for a, _, _, audio in esc.voz]
            tension.append((inicio, n / FPS, esc.tension))
            inicio += n / FPS
            plt.close(esc.fig)
        mezclar(sin_audio, eventos, voces, tension, inicio)
        return

    sin_audio = SALIDA.with_name("_sin_audio.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-tune", "animation",
           "-pix_fmt", "yuv420p", str(sin_audio)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    eventos, voces, tension, inicio = [], [], [], 0.0
    for k, esc in enumerate(escenas):
        n = int(round(esc.dur * FPS))
        for j in range(n):
            t = j / FPS
            esc.cuadro(t)
            actualizar_subtitulo(esc, t)
            esc.fig.canvas.draw()
            img = np.asarray(esc.fig.canvas.buffer_rgba())[..., :3]
            f = min(1.0, (t + 1 / FPS) / FUNDIDO_S, (esc.dur - t) / FUNDIDO_S)
            if f < 1:
                img = (img * max(f, 0)).astype(np.uint8)
            ff.stdin.write(np.ascontiguousarray(img).tobytes())
        eventos += [(tipo, inicio + t) for tipo, t in esc.sonidos]
        voces += [(inicio + a, audio) for a, _, _, audio in esc.voz]
        tension.append((inicio, n / FPS, esc.tension))
        inicio += n / FPS
        plt.close(esc.fig)
        print(f"escena {k + 1}/{len(escenas)} lista ({inicio:.0f} s)", flush=True)
    ff.stdin.close()
    ff.wait()
    mezclar(sin_audio, eventos, voces, tension, inicio)


def mezclar(sin_audio, eventos, voces, tension, inicio):
    sr = N.SR
    curva = np.zeros(int(inicio * sr))
    for a, d, v in tension:
        curva[int(a * sr):int((a + d) * sr)] = v
    k = int(2.0 * sr)
    curva = np.convolve(curva, np.ones(k) / k, mode="same")
    wav = SALIDA.with_name("_audio.wav")
    generar_audio(eventos, voces, curva, inicio, wav, sr)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(sin_audio), "-i", str(wav), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(SALIDA)], check=True)
    sin_audio.unlink()
    wav.unlink()
    print(f"Guardado: {SALIDA} ({inicio:.0f} s)")


if __name__ == "__main__":
    main()

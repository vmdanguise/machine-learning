"""Genera docs/: figuras de los conjuntos de datos usados para entrenar y evaluar.

Uso:
    python generar_docs_datos.py [RAIZ]

Lee datos/chbmit_proc y datos/bonn y escribe docs/figuras/*.png mas docs/tablas/*.csv.
Las figuras documentan de donde sale cada ventana que ve la red: la particion por
paciente, el desbalance ictal/interictal, la senal cruda, el espectrograma que entra
a la CNN y el control de artefactos.
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import estilo_graficos as E

FS = 256
VENTANA_S = 4
CANALES = ["FP1-F7", "F7-T7", "T7-P7", "P7-O1", "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
           "FP2-F4", "F4-C4", "C4-P4", "P4-O2", "FP2-F8", "F8-T8", "T8-P8-0", "P8-O2",
           "FZ-CZ", "CZ-PZ"]
PARTICION = {"entrenamiento": E.AZUL, "validacion": E.AMARILLO, "prueba": E.ROJO}


def cargar(raiz):
    proc = raiz / "datos" / "chbmit_proc"
    part = json.loads((proc / "particion.json").read_text(encoding="utf-8"))["fija"]
    indice = pd.read_csv(proc / "indice.csv")
    crisis = pd.read_csv(proc / "crisis.csv")
    conjunto = {p: c for c, ps in part.items() for p in ps}
    indice["conjunto"] = indice.paciente.map(conjunto)
    crisis["conjunto"] = crisis.paciente.map(conjunto)
    return proc, part, indice, crisis


def fig_particion(indice, crisis, destino):
    """Cuantas horas y cuantas crisis aporta cada paciente, y a que conjunto va."""
    por_pac = indice.groupby("paciente").agg(
        horas=("horas", "sum"), ventanas=("ventanas", "sum"),
        ictales=("ictales", "sum"), conjunto=("conjunto", "first")).reset_index()
    n_crisis = crisis.groupby("paciente").size()
    por_pac["crisis"] = por_pac.paciente.map(n_crisis).fillna(0).astype(int)
    por_pac = por_pac.sort_values(["conjunto", "paciente"])

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.2))
    colores = [PARTICION[c] for c in por_pac.conjunto]

    a1.bar(por_pac.paciente, por_pac.horas, color=colores)
    for x, (h, v) in enumerate(zip(por_pac.horas, por_pac.ventanas)):
        a1.text(x, h + 0.9, f"{v:,}".replace(",", "."), ha="center", fontsize=9, color=E.GRIS)
    a1.set_ylabel("horas de registro")
    a1.set_title("Registro por paciente")
    a1.set_ylim(0, por_pac.horas.max() * 1.18)
    a1.margins(x=0.06)

    a2.bar(por_pac.paciente, por_pac.crisis, color=colores)
    for x, (c, i) in enumerate(zip(por_pac.crisis, por_pac.ictales)):
        a2.text(x, c + 0.14, f"{i} vent.", ha="center", fontsize=9, color=E.GRIS)
    a2.set_ylabel("crisis anotadas")
    a2.set_title("Crisis por paciente")
    a2.set_ylim(0, por_pac.crisis.max() * 1.22)
    a2.margins(x=0.06)

    manijas = [plt.Rectangle((0, 0), 1, 1, color=c) for c in PARTICION.values()]
    fig.legend(manijas, list(PARTICION), ncol=3, loc="lower center",
               bbox_to_anchor=(0.5, -0.06), title="conjunto")
    fig.suptitle("Partición por paciente: ningún paciente aparece en dos conjuntos",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0.02, 1, 0.94))
    fig.savefig(destino / "01_particion_por_paciente.png")
    plt.close(fig)
    return por_pac


def fig_desbalance(indice, destino):
    """El problema real del conjunto: una de cada 400 ventanas es una crisis."""
    por_conj = indice.groupby("conjunto").agg(
        ventanas=("ventanas", "sum"), ictales=("ictales", "sum"),
        borde=("borde", "sum"), horas=("horas", "sum")).reindex(list(PARTICION))
    por_conj["interictales"] = por_conj.ventanas - por_conj.ictales - por_conj.borde
    por_conj["una_cada"] = (por_conj.ventanas / por_conj.ictales).round(0).astype(int)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.0),
                                 gridspec_kw={"width_ratios": [1.25, 1]})
    y = np.arange(len(por_conj))
    a1.barh(y, por_conj.interictales, color=E.GRIS_CLARO, label="interictal")
    a1.barh(y, por_conj.borde, left=por_conj.interictales, color=E.AMARILLO, label="borde")
    a1.barh(y, por_conj.ictales, left=por_conj.interictales + por_conj.borde,
            color=E.ROJO, label="ictal")
    for i, f in enumerate(por_conj.itertuples()):
        a1.text(f.ventanas * 1.01, i, f"{f.ventanas:,}".replace(",", "."),
                va="center", fontsize=10, color=E.TINTA)
    a1.set_yticks(y, por_conj.index)
    a1.set_xlabel("ventanas de 4 s")
    a1.set_title("Composición de cada conjunto")
    a1.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.19), frameon=False)
    a1.margins(x=0.13)
    a1.invert_yaxis()

    barras = a2.bar(por_conj.index, por_conj.una_cada,
                    color=[PARTICION[c] for c in por_conj.index])
    for b, (v, n) in zip(barras, zip(por_conj.una_cada, por_conj.ictales)):
        a2.text(b.get_x() + b.get_width() / 2, v + 12, f"1 : {v}",
                ha="center", fontsize=11, fontweight="semibold")
        a2.text(b.get_x() + b.get_width() / 2, v * 0.5, f"{n}\nictales",
                ha="center", va="center", fontsize=9.5, color="white")
    a2.set_ylabel("ventanas por cada ventana ictal")
    a2.set_title("Desbalance de clases")
    a2.set_ylim(0, por_conj.una_cada.max() * 1.2)

    fig.suptitle("Desbalance: la clase de interés es menos del 0,5 % de los datos",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    fig.savefig(destino / "02_desbalance_de_clases.png")
    plt.close(fig)
    return por_conj


def fig_senal_cruda(raiz, proc, crisis, destino):
    """Una crisis real en el EEG, con las bandas de potencia que la acompañan."""
    ev = crisis[crisis.archivo == "chb01_03.edf"].iloc[0]
    z = np.load(proc / "chb01_03.npz")
    bp, t0 = z["bp"], z["t0"]
    bandas = ["delta", "theta", "alfa", "beta", "gamma"]
    media = bp.mean(axis=1)

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12.5, 8.4),
                                 gridspec_kw={"height_ratios": [1.45, 1]})

    # Panel 1: el EEG crudo alrededor de la crisis, un trazo por canal.
    edf = raiz / "datos" / "chbmit" / ev.paciente / ev.archivo
    desde, hasta = ev.inicio_s - 20, ev.fin_s + 20
    import mne
    raw = mne.io.read_raw_edf(edf, preload=True, verbose="ERROR").pick(CANALES)
    x = raw.get_data(tmin=desde, tmax=hasta) * 1e6
    t = desde + np.arange(x.shape[1]) / FS
    paso = 1.15 * np.percentile(np.abs(x), 99.5)
    for i, (canal, traza) in enumerate(zip(CANALES, x)):
        dentro = (t >= ev.inicio_s) & (t <= ev.fin_s)
        a1.plot(t, traza - i * paso, color=E.GRIS, lw=0.35)
        a1.plot(np.where(dentro, t, np.nan), np.where(dentro, traza - i * paso, np.nan),
                color=E.ROJO, lw=0.35)
    a1.axvspan(ev.inicio_s, ev.fin_s, color=E.ROJO, alpha=0.1)
    a1.set_yticks(-np.arange(len(CANALES)) * paso, CANALES, fontsize=7.5)
    a1.set_xlabel("tiempo dentro del registro (s)")
    a1.set_title(f"EEG bipolar de 18 canales — {ev.archivo}, "
                 f"crisis en {ev.inicio_s}–{ev.fin_s} s (en rojo)")
    a1.set_xlim(desde, hasta)
    a1.grid(False)

    # Panel 2: la hora completa resumida en potencia por banda.
    for nombre, color in zip(bandas, E.BANDAS):
        a2.plot(t0 / 60, media[:, bandas.index(nombre)], color=color, lw=1.1,
                alpha=0.9, label=nombre)
    a2.axvspan(ev.inicio_s / 60, ev.fin_s / 60, color=E.ROJO, alpha=0.22,
               label="crisis anotada")
    a2.set_xlabel("tiempo (min)")
    a2.set_ylabel("log₁₀ potencia\n(media de 18 canales)")
    a2.set_title("La hora completa: durante la crisis la potencia sube en todas las bandas")
    a2.legend(ncol=6, loc="upper left", fontsize=9)
    a2.margins(x=0.01)

    fig.suptitle("De la señal cruda a la etiqueta: 40 s de crisis dentro de 1 h de registro",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    fig.savefig(destino / "03_senal_y_bandas.png")
    plt.close(fig)
    return ev


def fig_espectrogramas(proc, crisis, destino):
    """Lo que realmente entra a la red: el tensor (18, 40, 7) de cada ventana."""
    ev = crisis[crisis.archivo == "chb01_03.edf"].iloc[0]
    z = np.load(proc / "chb01_03.npz")
    stft, t0, ictal = z["stft"].astype(np.float32), z["t0"], z["ictal"]

    i_ictal = int(np.argmax(ictal == 1))
    i_inter = int(np.argmin(np.abs(t0 - (ev.inicio_s - 600))))
    canal = CANALES.index("FP1-F7")

    fig, ejes = plt.subplots(2, 3, figsize=(13, 6.4))
    casos = [("interictal", i_inter, 0), ("ictal", i_ictal, 1)]
    vmin, vmax = np.percentile(stft[[i_inter, i_ictal]], [2, 98])

    for (etiqueta, idx, fila) in casos:
        # Un canal: 40 frecuencias x 7 cuadros.
        ejes[fila, 0].imshow(stft[idx, canal], aspect="auto", origin="lower",
                             cmap=E.CMAP_ESPECTRO, vmin=vmin, vmax=vmax,
                             extent=(0, VENTANA_S, 1, 40))
        ejes[fila, 0].set_ylabel("frecuencia (Hz)")
        ejes[fila, 0].set_title(f"{etiqueta} — canal {CANALES[canal]}")
        ejes[fila, 0].grid(False)

        # Los 18 canales promediados en el tiempo: el perfil espectral de la ventana.
        perfil = stft[idx].mean(axis=2)
        im = ejes[fila, 1].imshow(perfil, aspect="auto", cmap=E.CMAP_ESPECTRO,
                                  vmin=vmin, vmax=vmax, extent=(1, 40, 18, 0))
        ejes[fila, 1].set_yticks(np.arange(len(CANALES)) + 0.5, CANALES, fontsize=6.5)
        ejes[fila, 1].set_xlabel("frecuencia (Hz)")
        ejes[fila, 1].set_title(f"{etiqueta} — los 18 canales")
        ejes[fila, 1].grid(False)
        fig.colorbar(im, ax=ejes[fila, 1], pad=0.02, label="log₁₀ DEP")

    # Columna derecha: una sola comparación de perfiles y una de diferencia.
    ejes[0, 2].plot(np.arange(1, 41), stft[i_inter].mean(axis=(0, 2)),
                    color=E.AZUL, label="interictal")
    ejes[0, 2].plot(np.arange(1, 41), stft[i_ictal].mean(axis=(0, 2)),
                    color=E.ROJO, label="ictal")
    ejes[0, 2].set_xlabel("frecuencia (Hz)")
    ejes[0, 2].set_ylabel("log₁₀ DEP")
    ejes[0, 2].set_title("Perfil espectral medio")
    ejes[0, 2].legend()

    dif = stft[i_ictal].mean(axis=(0, 2)) - stft[i_inter].mean(axis=(0, 2))
    f = np.arange(1, 41)
    ejes[1, 2].axhline(0, color=E.GRIS, lw=1)
    ejes[1, 2].fill_between(f, 0, dif, where=dif >= 0, color=E.ROJO, alpha=0.65)
    ejes[1, 2].fill_between(f, 0, dif, where=dif < 0, color=E.AZUL, alpha=0.65)
    ejes[1, 2].set_xlabel("frecuencia (Hz)")
    ejes[1, 2].set_ylabel("Δ log₁₀ DEP")
    ejes[1, 2].set_title("Diferencia ictal − interictal")

    ejes[0, 0].set_xlabel("")
    ejes[1, 0].set_xlabel("tiempo dentro de la ventana (s)")

    fig.suptitle("Entrada de la CNN: cada ventana es un tensor (18 canales × 40 Hz × 7 cuadros)",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0, 1, 0.945))
    fig.savefig(destino / "04_entrada_de_la_cnn.png")
    plt.close(fig)
    return i_inter, i_ictal


def fig_duraciones(crisis, destino):
    """Cuanto duran las crisis: define cuantas ventanas ictales hay para aprender."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.0))

    a1.hist(crisis.duracion_s, bins=np.arange(0, crisis.duracion_s.max() + 20, 10),
            color=E.AZUL, edgecolor="white")
    a1.axvline(crisis.duracion_s.median(), color=E.ROJO, ls="--",
               label=f"mediana {crisis.duracion_s.median():.0f} s")
    a1.set_xlabel("duración de la crisis (s)")
    a1.set_ylabel("cantidad de crisis")
    a1.set_title(f"Duración de las {len(crisis)} crisis anotadas")
    a1.legend()

    orden = list(PARTICION)
    datos = [crisis[crisis.conjunto == c].duracion_s.values for c in orden]
    partes = a2.boxplot(datos, tick_labels=orden, patch_artist=True, widths=0.55)
    for caja, c in zip(partes["boxes"], orden):
        caja.set_facecolor(PARTICION[c])
        caja.set_alpha(0.75)
    for mediana in partes["medians"]:
        mediana.set_color(E.TINTA)
        mediana.set_linewidth(1.8)
    for i, d in enumerate(datos, start=1):
        a2.text(i, crisis.duracion_s.max() * 1.06, f"n={len(d)}",
                ha="center", fontsize=9.5, color=E.GRIS)
    a2.set_ylabel("duración (s)")
    a2.set_title("Por conjunto")
    a2.set_ylim(0, crisis.duracion_s.max() * 1.16)

    fig.suptitle("Las crisis son cortas: cada una aporta unas pocas decenas de ventanas",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(destino / "05_duracion_de_crisis.png")
    plt.close(fig)


def fig_artefactos(proc, indice, destino):
    """Control de calidad: amplitud maxima por ventana, para ver saturacion y artefactos."""
    muestras = []
    for conj in PARTICION:
        archivos = indice[indice.conjunto == conj].archivo.tolist()[:6]
        for a in archivos:
            z = np.load(proc / (Path(a).stem + ".npz"))
            muestras.append(pd.DataFrame({"maxabs": z["maxabs"], "ictal": z["ictal"],
                                          "conjunto": conj}))
    m = pd.concat(muestras, ignore_index=True)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.0))
    topes = np.percentile(m.maxabs, 99.5)
    bins = np.linspace(0, topes, 60)
    for conj, color in PARTICION.items():
        s = m[m.conjunto == conj].maxabs
        a1.hist(s, bins=bins, color=color, alpha=0.55, label=conj, density=True)
    a1.set_xlabel("amplitud máxima absoluta de la ventana (µV)")
    a1.set_ylabel("densidad")
    a1.set_title("Distribución de amplitud (muestra de 18 registros)")
    a1.legend()

    for et, color, nombre in [(0, E.GRIS, "interictal"), (1, E.ROJO, "ictal")]:
        s = m[m.ictal == et].maxabs
        if len(s):
            a2.hist(s, bins=bins, color=color, alpha=0.6, label=f"{nombre} (n={len(s):,})".replace(",", "."),
                    density=True)
    a2.set_xlabel("amplitud máxima absoluta (µV)")
    a2.set_ylabel("densidad")
    a2.set_title("Ictal contra interictal")
    a2.legend()

    fig.suptitle("Control de artefactos: la amplitud sola no separa las clases",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(destino / "06_amplitud_y_artefactos.png")
    plt.close(fig)
    return m


def fig_bonn(raiz, destino):
    """El conjunto Bonn de la etapa 1: cinco sets de 100 segmentos."""
    bonn = raiz / "datos" / "bonn"
    sets = {"Z": "sano, ojos abiertos", "O": "sano, ojos cerrados",
            "N": "interictal, hemisferio opuesto", "F": "interictal, zona epileptógena",
            "S": "crisis"}
    presentes = {s: d for s, d in sets.items() if (bonn / s).is_dir()}
    if not presentes:
        return None

    fig, ejes = plt.subplots(len(presentes), 1, figsize=(12.5, 1.75 * len(presentes)),
                             sharex=True)
    colores = [E.CELESTE, E.AZUL, E.VERDE, E.NARANJA, E.ROJO]
    resumen = []
    for ax, (s, desc), color in zip(np.atleast_1d(ejes), presentes.items(), colores):
        archivos = sorted((bonn / s).glob("*.txt")) or sorted((bonn / s).glob("*.TXT"))
        x = np.loadtxt(archivos[0])
        t = np.arange(len(x)) / 173.61
        ax.plot(t, x, color=color, lw=0.7)
        ax.set_ylabel(s, rotation=0, labelpad=16, fontweight="semibold", va="center")
        ax.text(0.998, 1.04, desc, transform=ax.transAxes, ha="right", va="bottom",
                fontsize=9.5, color=E.GRIS)
        ax.margins(x=0.003)
        resumen.append({"set": s, "descripcion": desc, "segmentos": len(archivos),
                        "muestras": len(x), "amplitud_max_uV": float(np.abs(x).max())})
    np.atleast_1d(ejes)[-1].set_xlabel("tiempo (s)")

    fig.suptitle("Bonn (etapa 1): un segmento de 23,6 s por cada uno de los cinco sets",
                 x=0.012, ha="left", fontsize=13, fontweight="semibold")
    fig.tight_layout(rect=(0, 0, 1, 0.962))
    fig.savefig(destino / "07_bonn_sets.png")
    plt.close(fig)
    return pd.DataFrame(resumen)


def main():
    raiz = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    E.aplicar()
    figuras = raiz / "docs" / "figuras"
    tablas = raiz / "docs" / "tablas"
    figuras.mkdir(parents=True, exist_ok=True)
    tablas.mkdir(parents=True, exist_ok=True)

    proc, part, indice, crisis = cargar(raiz)

    por_pac = fig_particion(indice, crisis, figuras)
    por_conj = fig_desbalance(indice, figuras)
    fig_senal_cruda(raiz, proc, crisis, figuras)
    fig_espectrogramas(proc, crisis, figuras)
    fig_duraciones(crisis, figuras)
    fig_artefactos(proc, indice, figuras)
    bonn = fig_bonn(raiz, figuras)

    por_pac.to_csv(tablas / "resumen_por_paciente.csv", index=False, encoding="utf-8-sig")
    por_conj.to_csv(tablas / "resumen_por_conjunto.csv", encoding="utf-8-sig")
    crisis.to_csv(tablas / "crisis_anotadas.csv", index=False, encoding="utf-8-sig")
    if bonn is not None:
        bonn.to_csv(tablas / "resumen_bonn.csv", index=False, encoding="utf-8-sig")

    png = sorted(figuras.glob("*.png"))
    csv = sorted(tablas.glob("*.csv"))
    print(f"{len(png)} figuras en {figuras}")
    for p in png:
        print(f"   {p.name:34s} {p.stat().st_size // 1024:>4} KB")
    print(f"{len(csv)} tablas en {tablas}")
    for c in csv:
        print(f"   {c.name}")


if __name__ == "__main__":
    main()

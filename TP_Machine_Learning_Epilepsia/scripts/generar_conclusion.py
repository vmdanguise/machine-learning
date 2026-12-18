"""Genera docs/figuras/08_conclusion_modelos.png: cuadro comparativo conceptual de los modelos probados.

Uso:
    python generar_conclusion.py [RAIZ]

Compara logistica, SVM lineal, SVM RBF y CNN a nivel de modelo (frontera, perdida, optimizacion, parametros
e interpretabilidad), sin referirse al problema de la epilepsia. Abajo, el unico punto especifico del TP: la
familia convexa tiene optimo unico y la CNN no, por eso ahi hubo que elegir optimizador.

La banda de cierre responde "cual es el mejor modelo": ninguno gana en todo, y las cifras salen de
resultados/etapa4/comparacion_final.csv y resultados/etapa4/comparativa_optimizadores.csv.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import estilo_graficos as E

CONVEXO, KERNEL, PROFUNDO = E.AZUL, E.VERDE, E.ROJO

# El MLP no se probó en el TP: está para mostrar que la no convexidad la trae la capa oculta,
# no la convolución. Va marcado aparte (ver NO_PROBADO y la nota al pie).
MODELOS = [
    ("Regresión\nlogística", CONVEXO, True),
    ("SVM lineal", CONVEXO, True),
    ("SVM RBF", KERNEL, True),
    ("Perceptrón multicapa\n(MLP)", PROFUNDO, False),
    ("Red convolucional\n(CNN)", PROFUNDO, True),
]

FILAS = [
    ("Idea clave, en una frase",
     ["Una suma pesada pasada\npor una sigmoide:\ndevuelve probabilidad",
      "La recta que deja el\npasillo más ancho\nentre las dos clases",
      "El mismo pasillo, pero\nmedido en parecidos a\nlos ejemplos vistos",
      "Capas de sumas pesadas\ncon no linealidad: arma\nsus propios atributos",
      "Filtros que se deslizan:\nbuscan el mismo patrón\nen cualquier posición"]),
    ("Qué aprende",
     ["Pesos sobre los\natributos dados",
      "Pesos sobre los\natributos dados",
      "Combinación de\nsimilitudes",
      "Combinaciones de\nlos atributos dados",
      "Los atributos\nmismos"]),
    ("Qué ejemplos pesan",
     ["Todos los del\nentrenamiento",
      "Solo los del borde\n(vectores de soporte)",
      "Solo los del borde\n(vectores de soporte)",
      "Todos los del\nentrenamiento",
      "Todos los del\nentrenamiento"]),
    ("Frontera de decisión",
     ["Hiperplano", "Hiperplano", "Curva (no lineal)", "Curva (no lineal)", "Curva (no lineal)"]),
    ("¿Capa oculta?",
     ["No", "No", "No", "Sí", "Sí"]),
    ("¿Convolucional?",
     ["No", "No", "No", "No", "Sí"]),
    ("Qué optimiza",
     ["Verosimilitud\n(log-loss)",
      "Margen máximo\n(hinge)",
      "Margen en el\nespacio del kernel",
      "Entropía cruzada",
      "Entropía cruzada"]),
    ("Forma de la pérdida",
     ["Convexa", "Convexa", "Convexa", "No convexa", "No convexa"]),
    ("Óptimo",
     ["Único y global\ngarantizado",
      "Único y global\ngarantizado",
      "Único y global\ngarantizado",
      "Muchos mínimos\nlocales",
      "Muchos mínimos\nlocales"]),
    ("Cómo se resuelve",
     ["Newton / L-BFGS", "Programa cuadrático\n(KKT, dual)",
      "Programa cuadrático\n(truco del kernel)", "Descenso por\ngradiente estocástico",
      "Descenso por\ngradiente estocástico"]),
    ("¿Importa la semilla?",
     ["No", "No", "No", "Sí", "Sí"]),
    ("Parámetros",
     ["91", "91", "≈ vectores de\nsoporte", "según el diseño", "64.481"]),
    ("Interpretabilidad",
     ["Alta: un peso\npor atributo",
      "Alta: pesos y\nvectores de soporte",
      "Media: pesa\nejemplos, no ejes",
      "Baja", "Baja: hay que\ninspeccionar filtros"]),
    ("¿Se probó en el TP?",
     ["Sí", "Sí", "Sí", "No", "Sí"]),
]

# Filas que separan a los no convexos del resto: la frontera curva la marca la capa oculta, no la convolución.
RESALTADO = {4, 7, 8, 10}
NO_PROBADO = [j for j, (_, _, probado) in enumerate(MODELOS) if not probado]

ETIQUETA_IDEA = "Idea clave, en una frase"  # esta fila lleva varias líneas por celda


def dibujar_tabla(fig, x0, y0, ancho, alto):
    col_etq = 0.185
    w = (ancho - col_etq) / len(MODELOS)
    # Cada fila ocupa según sus líneas, así la de la idea clave respira y las de "sí/no" quedan compactas.
    pesos = [1.3] + [max(v.count("\n") for v in valores) + 1 for _, valores in FILAS]
    h = [alto * p / sum(pesos) for p in pesos]
    # Borde superior de cada banda, de arriba hacia abajo: índice 0 = encabezado.
    tope = [y0 + alto - sum(h[:k]) for k in range(len(h) + 1)]

    # La columna del MLP va atenuada y con marca, para que no se lea como un modelo que entrenamos.
    for j in NO_PROBADO:
        fig.patches.append(plt.Rectangle((x0 + col_etq + w * j, y0), w, alto, transform=fig.transFigure,
                                         fc="white", ec=E.GRIS_CLARO, lw=1.1, ls=(0, (4, 3)),
                                         alpha=0.6, zorder=-2))

    for j, (nombre, color, probado) in enumerate(MODELOS):
        cx = x0 + col_etq + w * (j + 0.5)
        fig.patches.append(plt.Rectangle((x0 + col_etq + w * j + 0.004, tope[1] + 0.004),
                                         w - 0.008, h[0] - 0.008, transform=fig.transFigure,
                                         fc=color, ec="none", alpha=0.14 if probado else 0.07, zorder=0))
        fig.text(cx, tope[1] + h[0] / 2, nombre, ha="center", va="center",
                 fontsize=12, fontweight="semibold", color=color, alpha=1.0 if probado else 0.55,
                 linespacing=1.35)

    for i, (etiqueta, valores) in enumerate(FILAS):
        y, alt = tope[i + 2], h[i + 1]
        if i in RESALTADO:
            fig.patches.append(plt.Rectangle((x0, y), ancho, alt, transform=fig.transFigure,
                                             fc=E.GRIS_CLARO, ec="none", alpha=0.55, zorder=-1))
        fig.text(x0 + 0.008, y + alt / 2, etiqueta, ha="left", va="center", fontsize=10.5,
                 color=E.TINTA, fontweight="semibold" if etiqueta != ETIQUETA_IDEA else "bold")
        for j, (valor, (_, color, probado)) in enumerate(zip(valores, MODELOS)):
            cx = x0 + col_etq + w * (j + 0.5)
            idea = etiqueta == ETIQUETA_IDEA
            destaca = idea or (i in RESALTADO and j in (3, 4))
            fig.text(cx, y + alt / 2, valor, ha="center", va="center", fontsize=9.5 if idea else 10,
                     color=color if destaca else E.TINTA, alpha=1.0 if probado else 0.6,
                     fontweight="semibold" if destaca else "normal", linespacing=1.45 if idea else 1.3)
        fig.lines.append(plt.Line2D([x0, x0 + ancho], [y, y], transform=fig.transFigure,
                                    color=E.GRIS_CLARO, lw=0.9, zorder=1))
    fig.lines.append(plt.Line2D([x0, x0 + ancho], [tope[1], tope[1]],
                                transform=fig.transFigure, color=E.GRIS, lw=1.3, zorder=1))
    # Raya más marcada debajo de la idea clave: arriba el qué es, abajo el cómo se entrena.
    fig.lines.append(plt.Line2D([x0, x0 + ancho], [tope[2], tope[2]],
                                transform=fig.transFigure, color=E.GRIS, lw=1.3, zorder=1))


def panel_convexo(ax):
    x = np.linspace(-2.6, 2.6, 400)
    ax.plot(x, 0.62 * x ** 2 + 0.55, color=CONVEXO, lw=2.4)
    for x0 in (-2.2, 1.9):
        p = [x0]
        for _ in range(6):
            p.append(p[-1] - 0.42 * 1.24 * p[-1])
        p = np.array(p)
        ax.plot(p, 0.62 * p ** 2 + 0.55, "o", color=E.GRIS, ms=4.5, alpha=0.85)
    ax.plot([0], [0.55], "o", color=CONVEXO, ms=11, zorder=5)
    ax.set_title("Convexa: se llegue por donde se llegue, el fondo es el mismo", fontsize=11)
    ax.set_ylim(0, 4.6)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel("parámetros", fontsize=10)


def panel_no_convexo(ax):
    x = np.linspace(-2.6, 2.6, 600)
    def f(v):
        return 0.26 * v ** 2 + 0.85 * np.sin(2.6 * v) ** 2 + 0.75 * np.cos(1.5 * v + 0.6) ** 2 + 0.35
    y = f(x)
    ax.plot(x, y, color=PROFUNDO, lw=2.4)
    i = int(np.argmin(y))
    ax.plot([x[i]], [y[i]], "o", color=PROFUNDO, ms=11, zorder=5)
    for v in (-1.72, 1.35):
        ax.plot([v], [f(v)], "o", color=E.GRIS, ms=7.5, zorder=5)
    ax.set_title("No convexa: dónde caés depende del arranque y del camino", fontsize=11)
    ax.set_ylim(0, 4.6)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel("parámetros", fontsize=10)


def cifras(raiz):
    """Lee de los CSV lo que se grafica en el cierre, para no escribir números a mano."""
    import csv

    def tabla(ruta):
        with open(raiz / "resultados" / "etapa4" / ruta, encoding="utf-8") as f:
            return list(csv.DictReader(f))

    fin = {f["modelo"]: f for f in tabla("comparacion_final.csv")}
    opt = tabla("comparativa_optimizadores.csv")
    return {
        "log": fin["logistica (calibrado)"],
        "svm": fin["svm_lineal (calibrado)"],
        "cnn": fin["CNN AdamW"],
        "optimizadores": [(o["optimizador"], float(o["auc_prueba_media"]),
                           float(o["auc_prueba_min"]), float(o["auc_prueba_max"])) for o in opt],
    }


def coma(x, dec=3):
    return f"{x:.{dec}f}".replace(".", ",")


def panel_criterio(ax, titulo, sentido, barras, fmt):
    """Un criterio, tres modelos: el ganador a todo color y el resto atenuado."""
    valores = [v for _, v, _ in barras]
    gana = valores.index(max(valores) if sentido == "mayor" else min(valores))
    for k, (nombre, valor, color) in enumerate(barras):
        ax.bar(k, valor, width=0.66, color=color, alpha=1.0 if k == gana else 0.28,
               zorder=3, edgecolor="none")
        ax.text(k, valor, fmt(valor), ha="center", va="bottom", fontsize=9.5,
                color=color if k == gana else E.GRIS, fontweight="bold" if k == gana else "normal")
    ax.set_xticks(range(len(barras)), [n for n, _, _ in barras], fontsize=9)
    ax.tick_params(length=0)
    ax.set_yticks([])
    ax.set_ylim(0, max(valores) * 1.32)
    ax.set_title(titulo, fontsize=10.5, pad=14)
    ax.text(0.5, 1.012, f"{sentido} es mejor", transform=ax.transAxes, ha="center", va="bottom",
            fontsize=8.5, color=E.GRIS, style="italic")
    ax.grid(False)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)


def panel_dispersion(ax, c):
    """Lo que la tabla no puede mostrar: cuánto se mueve la CNN si solo cambia la semilla."""
    filas = list(reversed(c["optimizadores"]))
    auc_log, auc_svm = float(c["log"]["AUC_prueba"]), float(c["svm"]["AUC_prueba"])
    auc_cnn = float(c["cnn"]["AUC_prueba"])

    for i, (nombre, media, lo, hi) in enumerate(filas):
        y = i + 2.0
        elegido = nombre == "AdamW"
        ax.plot([lo, hi], [y, y], color=PROFUNDO, lw=7, alpha=0.9 if elegido else 0.3,
                solid_capstyle="round", zorder=2)
        ax.plot([media], [y], "o", color="white", ms=8, mec=PROFUNDO, mew=2, zorder=4)
        ax.text(hi + 0.004, y, f"{coma(lo)} – {coma(hi)}", va="center", fontsize=9,
                color=PROFUNDO if elegido else E.GRIS)
        ax.text(-0.004, y, nombre, va="center", ha="right", fontsize=9.5,
                transform=ax.get_yaxis_transform(),
                color=PROFUNDO if elegido else E.TINTA,
                fontweight="semibold" if elegido else "normal")

    for i, (nombre, valor, color) in enumerate([("SVM lineal cal.", auc_svm, KERNEL),
                                                ("Logística cal.", auc_log, CONVEXO)]):
        y = i * 0.9
        ax.plot([valor], [y], "o", color=color, ms=10, zorder=4)
        ax.text(valor + 0.006, y, f"{coma(valor)}  ·  sin dispersión", va="center", fontsize=9, color=color)
        ax.text(-0.004, y, nombre, va="center", ha="right", fontsize=9.5, color=color,
                transform=ax.get_yaxis_transform())

    ax.axvline(auc_cnn, color=PROFUNDO, lw=1.2, ls=(0, (5, 4)), alpha=0.8, zorder=1)
    ax.text(auc_cnn, 8.5, f"  modelo final: {coma(auc_cnn)}", fontsize=9, color=PROFUNDO, va="top")

    ax.set_ylim(-0.8, 8.9)
    ax.set_yticks([])
    ax.set_xlim(0.83, 1.012)
    ax.set_xlabel("AUC en el conjunto de prueba (chb03, chb10)", fontsize=10)
    ax.set_title("Cada barra es el rango de 5 semillas con los mismos hiperparámetros: la CNN se mueve, "
                 "los convexos no",
                 fontsize=11.5, loc="left", pad=10)
    ax.grid(axis="x", alpha=0.35)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)


def main():
    raiz = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    E.aplicar()
    c = cifras(raiz)

    fig = plt.figure(figsize=(14.5, 22.4))
    fig.text(0.035, 0.9873, "Los modelos, a nivel conceptual", fontsize=18, fontweight="bold", va="top")
    fig.text(0.035, 0.9725, "Qué es cada uno, y qué cambia en la optimización según la forma de la pérdida",
             fontsize=12.5, color=E.GRIS, va="top")

    dibujar_tabla(fig, 0.035, 0.605, 0.93, 0.358)

    a1 = fig.add_axes([0.065, 0.509, 0.37, 0.07])
    a2 = fig.add_axes([0.565, 0.509, 0.37, 0.07])
    panel_convexo(a1)
    panel_no_convexo(a2)

    fig.text(0.035, 0.4815, "La diferencia de fondo es la forma de la pérdida, no el tipo de frontera.",
             fontsize=12.5, color=E.TINTA, fontweight="semibold", va="top")
    fig.text(0.035, 0.4665,
             "En los tres modelos convexos el entrenamiento es un problema resuelto: hay un solo mínimo, "
             "cualquier método serio llega al mismo lugar y dos corridas\n"
             "dan lo mismo. La SVM RBF lo muestra bien: traza una frontera curva y aun así su optimización sigue "
             "siendo convexa, porque el truco del kernel la deja\n"
             "como un programa cuadrático. Lo que rompe la convexidad es la capa oculta, no la curva ni la "
             "convolución: por eso el MLP ya es no convexo sin tener\n"
             "una sola convolución. En la CNN el resultado depende de la inicialización y del optimizador, así "
             "que elegirlo es parte de ajustar el modelo: de ahí la\n"
             "comparación de 6 optimizadores (SGD, Momentum, Nesterov, RMSprop, Adam y AdamW) con 5 semillas "
             "cada uno.",
             fontsize=11, color=E.TINTA, linespacing=1.7, va="top")
    fig.text(0.035, 0.4075,
             "El MLP no se entrenó en este TP: está en el cuadro solo como punto de comparación, para separar "
             "«no convexo» de «convolucional».",
             fontsize=9.5, color=E.GRIS, style="italic", va="top")

    # Cierre: la pregunta que queda después del cuadro, respondida con los resultados medidos.
    fig.patches.append(plt.Rectangle((0.0, 0.0), 1.0, 0.388, transform=fig.transFigure,
                                     fc=E.GRIS_CLARO, ec="none", alpha=0.45, zorder=-3))
    fig.text(0.035, 0.369, "¿Cuál es el mejor? Ninguno gana en todo",
             fontsize=16, fontweight="bold", color=E.TINTA, va="top")
    fig.text(0.035, 0.3525, "Resultados sobre el conjunto de prueba de CHB-MIT: chb03 y chb10, "
                            "14 crisis, pacientes nunca vistos",
             fontsize=11, color=E.GRIS, va="top")

    log, svm, cnn = c["log"], c["svm"], c["cnn"]
    criterios = [
        ("Capacidad de ordenar", "mayor", [("Logística", float(log["AUC_prueba"]), CONVEXO),
                                           ("SVM lineal", float(svm["AUC_prueba"]), KERNEL),
                                           ("CNN", float(cnn["AUC_prueba"]), PROFUNDO)],
         lambda v: coma(v)),
        ("Crisis detectadas (de 14)", "mayor", [("Logística", int(log["detectadas"]), CONVEXO),
                                                ("SVM lineal", int(svm["detectadas"]), KERNEL),
                                                ("CNN", int(cnn["detectadas"]), PROFUNDO)],
         lambda v: f"{int(v)}"),
        ("Latencia de aviso", "menor", [("Logística", float(log["latencia_mediana_s"]), CONVEXO),
                                        ("SVM lineal", float(svm["latencia_mediana_s"]), KERNEL),
                                        ("CNN", float(cnn["latencia_mediana_s"]), PROFUNDO)],
         lambda v: f"{coma(v, 1)} s"),
        ("Falsas alarmas por hora", "menor", [("Logística", float(log["FA_por_hora"]), CONVEXO),
                                              ("SVM lineal", float(svm["FA_por_hora"]), KERNEL),
                                              ("CNN", float(cnn["FA_por_hora"]), PROFUNDO)],
         lambda v: coma(v, 2)),
    ]
    for j, (titulo, sentido, barras, fmt) in enumerate(criterios):
        ax = fig.add_axes([0.055 + 0.235 * j, 0.249, 0.165, 0.068])
        panel_criterio(ax, titulo, sentido, barras, fmt)

    fig.text(0.035, 0.2275,
             "El AUC mide ventanas sueltas; al paciente le importan los eventos. Por eso la logística gana en "
             "AUC y aun así la CNN detecta 4 crisis más, y avisa en menos de la\n"
             "mitad de tiempo. Para monitoreo clínico la CNN es la mejor; para ordenar ventanas, no.",
             fontsize=11, color=E.TINTA, linespacing=1.6, va="top")

    ax = fig.add_axes([0.135, 0.058, 0.70, 0.123])
    panel_dispersion(ax, c)

    fig.text(0.035, 0.016,
             "Y esa ventaja se paga en reproducibilidad: AdamW se eligió por validación, donde los 6 "
             "optimizadores empataban. En prueba, SGD promedió 0,976 contra 0,923 de AdamW.",
             fontsize=10, color=E.GRIS, style="italic", va="bottom")

    destino = raiz / "docs" / "figuras" / "08_conclusion_modelos.png"
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino)
    plt.close(fig)
    print(f"{destino.name}  {destino.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

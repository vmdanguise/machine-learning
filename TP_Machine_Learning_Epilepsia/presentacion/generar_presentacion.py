"""Genera la presentación del TP (15 diapositivas) con python-pptx.

Uso, desde la carpeta del proyecto:  python presentacion\\generar_presentacion.py
Acompaña al artículo (paper/paper.pdf), que es el entregable; los números son los mismos.
Las figuras se toman de informe/figuras/; la paleta es la de scripts/estilo_graficos.py.
"""
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parent.parent
FIG = RAIZ / "informe" / "figuras"
SALIDA = Path(__file__).resolve().parent / "Presentacion_TP_Epilepsia.pptx"

TINTA = "2B2D42"
GRIS = "8D99AE"
GRIS_OSCURO = "5C6178"
GRIS_CLARO = "E3E6EC"
FONDO_SUAVE = "F4F6FA"
AZUL = "2E5EAA"
AZUL_SUAVE = "E6EEF8"
VERDE = "00798C"
VERDE_SUAVE = "E0F1F3"
ROJO = "D1495B"
ROJO_SUAVE = "FBE9EB"
AMARILLO = "EDAE49"
BLANCO = "FFFFFF"
FUENTE = "Segoe UI"
TOTAL = 15

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
VACIA = prs.slide_layouts[6]


def rgb(hexa):
    return RGBColor.from_string(hexa)


# ---------------------------------------------------------------- texto
def _runs(p, texto, size, color, bold=False):
    """Agrega runs a un párrafo; lo encerrado entre ** va en negrita."""
    for i, trozo in enumerate(texto.split("**")):
        if not trozo:
            continue
        r = p.add_run()
        r.text = trozo
        f = r.font
        f.name = FUENTE
        f.size = Pt(size)
        f.color.rgb = rgb(color)
        f.bold = bold or (i % 2 == 1)


def _vineta(p, color, sangria):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(sangria)))
    pPr.set("indent", str(-int(sangria)))
    clr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(clr, qn("a:srgbClr")).set("val", color)
    etree.SubElement(pPr, qn("a:buSzPct")).set("val", "110000")
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
    etree.SubElement(pPr, qn("a:buChar")).set("char", "•")


def texto(slide, x, y, w, h, parrafos, size=16, color=TINTA, bold=False, align=PP_ALIGN.LEFT,
          anchor=MSO_ANCHOR.TOP, vinetas=False, color_vineta=AZUL, espacio=6, interlineado=None):
    caja = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = caja.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    if isinstance(parrafos, str):
        parrafos = [parrafos]
    for i, par in enumerate(parrafos):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if i > 0:
            p.space_before = Pt(espacio)
        if interlineado:
            p.line_spacing = interlineado
        if vinetas:
            _vineta(p, color_vineta, Inches(0.25))
        _runs(p, par, size, color, bold)
    return caja


def rect(slide, x, y, w, h, relleno, borde=None, redondeado=True, forma=None):
    tipo = forma or (MSO_SHAPE.ROUNDED_RECTANGLE if redondeado else MSO_SHAPE.RECTANGLE)
    s = slide.shapes.add_shape(tipo, Inches(x), Inches(y), Inches(w), Inches(h))
    if redondeado and forma is None:
        s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(relleno)
    if borde:
        s.line.color.rgb = rgb(borde)
        s.line.width = Pt(1.25)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def tarjeta(slide, x, y, w, h, titulo, cuerpo, acento=AZUL, fondo=AZUL_SUAVE, size=14, size_titulo=17,
            vinetas=True):
    rect(slide, x, y, w, h, fondo)
    rect(slide, x, y, 0.09, h, acento, redondeado=False)
    texto(slide, x + 0.25, y + 0.15, w - 0.4, 0.5, titulo, size=size_titulo, color=acento, bold=True)
    texto(slide, x + 0.25, y + 0.68, w - 0.4, h - 0.8, cuerpo, size=size, vinetas=vinetas,
          color_vineta=acento, espacio=5)


def cifra(slide, x, y, w, valor, etiqueta, color=AZUL, size=34, h=1.55, fondo=FONDO_SUAVE):
    rect(slide, x, y, w, h, fondo)
    texto(slide, x + 0.1, y + 0.12, w - 0.2, 0.7, valor, size=size, color=color, bold=True,
          align=PP_ALIGN.CENTER)
    texto(slide, x + 0.15, y + 0.82, w - 0.3, h - 0.88, etiqueta, size=12.5, color=GRIS_OSCURO,
          align=PP_ALIGN.CENTER)


def imagen(slide, ruta, x, y, w_max, h_max, centrar=True):
    """Inserta la figura sin deformarla, lo más grande posible dentro de la caja."""
    ancho, alto = Image.open(ruta).size
    escala = min(w_max / ancho, h_max / alto)
    w, h = ancho * escala, alto * escala
    if centrar:
        x += (w_max - w) / 2
        y += (h_max - h) / 2
    slide.shapes.add_picture(str(ruta), Inches(x), Inches(y), Inches(w), Inches(h))
    return x, y, w, h


def mensaje(slide, y, contenido, color=VERDE, fondo=VERDE_SUAVE, h=0.62, size=16):
    rect(slide, 0.6, y, 12.13, h, fondo)
    rect(slide, 0.6, y, 0.09, h, color, redondeado=False)
    texto(slide, 0.85, y, 11.8, h, contenido, size=size, color=TINTA, anchor=MSO_ANCHOR.MIDDLE)


def flecha(slide, x, y, w=0.38, h=0.42, color=GRIS):
    s = rect(slide, x, y, w, h, color, forma=MSO_SHAPE.RIGHT_ARROW)
    return s


def nueva(seccion, titulo, notas, color=AZUL):
    slide = prs.slides.add_slide(VACIA)
    n = len(prs.slides)
    rect(slide, 0, 0, 13.333, 0.12, color, redondeado=False)
    texto(slide, 0.6, 0.32, 9, 0.35, seccion.upper(), size=12, color=color, bold=True)
    texto(slide, 0.6, 0.62, 12.1, 0.8, titulo, size=28, color=TINTA, bold=True)
    slide.shapes.add_connector(1, Inches(0.6), Inches(7.0), Inches(12.73), Inches(7.0)).line.color.rgb = \
        rgb(GRIS_CLARO)
    texto(slide, 0.6, 7.05, 9, 0.3, "Detección de crisis epilépticas en EEG con Machine Learning",
          size=10, color=GRIS)
    texto(slide, 11.2, 7.05, 1.53, 0.3, f"{n} / {TOTAL}", size=10, color=GRIS, align=PP_ALIGN.RIGHT)
    slide.notes_slide.notes_text_frame.text = notas
    return slide


# ================================================================ 1. Portada
s = prs.slides.add_slide(VACIA)
rect(s, 0, 0, 13.333, 7.5, TINTA, redondeado=False)
rect(s, 0, 0, 0.35, 7.5, ROJO, redondeado=False)
texto(s, 1.0, 1.0, 11, 0.4, "TRABAJO FINAL · MACHINE LEARNING · PRESENTACIÓN DEL ARTÍCULO", size=14, color=AMARILLO,
      bold=True)
texto(s, 1.0, 1.6, 11.3, 2.0, "Detección automática de crisis epilépticas en el EEG", size=44, color=BLANCO,
      bold=True, interlineado=0.95)
texto(s, 1.0, 3.55, 11, 1.0, "Por qué usar Machine Learning, qué modelos elegimos y cuánto puede ayudar al médico",
      size=20, color="C9D3E6")
rect(s, 1.0, 4.75, 2.2, 0.05, ROJO, redondeado=False)
texto(s, 1.0, 5.0, 11, 1.4, ["**Vicente Matias Danguise**",
                            "Maestría en Inteligencia Artificial · Universidad de Palermo",
                            "Diciembre de 2026 · Prof. Ing. Marcelo Bozunovsky"], size=16, color="E3E6EC", espacio=4)
s.notes_slide.notes_text_frame.text = (
    "Presentación del trabajo final, que acompaña al artículo entregado. La idea es contar el problema clínico, por "
    "qué Machine Learning es la herramienta adecuada, qué modelos usé y por qué, qué resultados obtuve y qué falta "
    "para llevarlo a la práctica.")

# ================================================================ 2. Problema
s = nueva("El problema", "Encontrar crisis de segundos en días de registro",
          "Un chico internado en una unidad de monitoreo tiene el EEG conectado las 24 horas. Se buscan dos cosas: "
          "registrar sus crisis y asistirlo cuando ocurren. Pero muchas crisis pasan de noche o duran segundos, y "
          "nadie puede mirar la pantalla todo el tiempo. Revisar a mano 24 horas lleva horas de un especialista. "
          "El requisito clave es doble: detectar muchas crisis y dar muy pocas falsas alarmas; si no, el personal "
          "deja de prestarle atención a las alarmas.")
cifra(s, 0.6, 1.65, 2.9, "50 M", "personas con epilepsia en el mundo (OMS)", color=AZUL)
cifra(s, 3.7, 1.65, 2.9, "24 h", "de EEG por día de internación, con 18 canales", color=AZUL)
cifra(s, 0.6, 3.4, 2.9, "0,37 %", "del tiempo registrado son crisis (CHB-MIT)", color=ROJO)
cifra(s, 3.7, 3.4, 2.9, "900", "ventanas de 4 s por hora para clasificar", color=ROJO)
tarjeta(s, 7.0, 1.65, 5.73, 3.3, "Un caso real de uso",
        ["Un chico con epilepsia internado varios días, monitoreado las 24 h",
         "Muchas crisis ocurren **de noche** o duran **segundos**",
         "Nadie puede mirar la pantalla todo el tiempo",
         "A la mañana, el médico revisa **horas de registro** a mano"],
        acento=AZUL, fondo=AZUL_SUAVE, size=15)
mensaje(s, 5.4, "**Objetivo:** un detector automático que encuentre la mayor cantidad de crisis con **muy pocas falsas "
                "alarmas**, en pacientes que **nunca vio**.", h=0.95, size=18)

# ================================================================ 3. La crisis se ve
s = nueva("El fenómeno", "La crisis deja una firma visible en las frecuencias",
          "Este es el espectrograma de una crisis real del paciente chb01. Entre las líneas punteadas, la potencia "
          "sube en casi todas las frecuencias, sobre todo por debajo de 10 Hz. La crisis es la descarga sincronizada "
          "de millones de neuronas, que produce una oscilación rítmica de gran amplitud. La transformada de Fourier "
          "convierte la señal en este mapa de frecuencias y tiempo, y eso es lo que miran los modelos.")
imagen(s, FIG / "etapa2" / "chb01_03_espectrograma.png", 0.6, 1.5, 12.13, 4.1)
mensaje(s, 5.85, "Durante la crisis la potencia sube **10 a 100 veces** en una banda. Con la **transformada de Fourier** "
                 "(Welch, espectrograma) ese cambio se convierte en atributos que un modelo puede aprender.",
        h=0.95, size=16)

# ================================================================ 4. Por qué ML
s = nueva("Por qué Machine Learning", "Una regla fija no alcanza: cada paciente es distinto",
          "Si la crisis siempre subiera la misma banda, bastaría una regla del tipo 'si la potencia theta supera tal "
          "valor, alarma'. Pero el gráfico muestra seis pacientes: en algunos sube delta, en otros alfa y beta, y el "
          "nivel basal de cada uno es distinto. Machine Learning permite aprender la combinación de atributos a partir "
          "de crisis marcadas por médicos, y medir de forma honesta cómo funciona en pacientes nuevos.",
          color=ROJO)
texto(s, 0.6, 1.55, 6.0, 2.6,
      ["**No hay una frecuencia universal:** sube delta en chb01 y chb08, alfa y beta en chb05 y chb10",
       "**Cada paciente tiene su escala:** amplitud y espectro basal propios",
       "**Volumen enorme:** 18 canales × 40 frecuencias × 900 ventanas por hora"],
      size=16, vinetas=True, color_vineta=ROJO, espacio=10)
tarjeta(s, 6.9, 1.55, 5.83, 2.55, "Qué aporta Machine Learning",
        ["Aprende la regla a partir de **crisis marcadas por médicos**",
         "Combina cientos de atributos que a mano no se pueden ponderar",
         "Se evalúa en **pacientes que no vio**: mide si generaliza"],
        acento=VERDE, fondo=VERDE_SUAVE, size=14.5)
imagen(s, FIG / "etapa2" / "potencia_bandas_por_paciente.png", 0.6, 4.25, 12.13, 2.65)

# ================================================================ 5. Pipeline
s = nueva("El enfoque", "El problema como aprendizaje automático",
          "Recorro el flujo de izquierda a derecha. La señal se corta en ventanas de 4 segundos; cada ventana se "
          "pasa a frecuencias con Fourier; se calibra por paciente restando la mediana; el modelo da un puntaje; y "
          "el umbral de Neyman-Pearson decide cuándo avisar, controlando la tasa de falsas alarmas. Cada paso tiene "
          "un fundamento matemático, que está en la sección Materiales y métodos del artículo.")
pasos = [("EEG continuo", "18 canales\n256 muestras/s", AZUL),
         ("Ventanas", "4 segundos\n900 por hora", AZUL),
         ("Fourier", "Welch y\nespectrograma", AZUL),
         ("Calibración", "restar la mediana\ndel paciente", VERDE),
         ("Modelo", "puntaje de\ncrisis s(X)", ROJO),
         ("Umbral", "Neyman-Pearson\n→ alarma", ROJO)]
ancho, sep, x0 = 1.72, 0.37, 0.6
for i, (tit, sub, col) in enumerate(pasos):
    x = x0 + i * (ancho + sep)
    rect(s, x, 1.7, ancho, 1.75, col)
    texto(s, x + 0.05, 1.82, ancho - 0.1, 0.45, tit, size=16.5, color=BLANCO, bold=True, align=PP_ALIGN.CENTER)
    texto(s, x + 0.05, 2.35, ancho - 0.1, 1.0, sub.split("\n"), size=13, color=BLANCO, align=PP_ALIGN.CENTER,
          espacio=0)
    if i < len(pasos) - 1:
        flecha(s, x + ancho + 0.03, 2.37, w=sep - 0.06, h=0.4)
porques = ["Señal real de la unidad de monitoreo",
           "Decisión cada pocos segundos: permite avisar en tiempo real",
           "La crisis es un cambio de frecuencias",
           "Quita la escala propia de cada paciente",
           "Aprende qué combinación de frecuencias indica crisis",
           "Fija cuántas falsas alarmas por hora se aceptan"]
for i, t in enumerate(porques):
    x = x0 + i * (ancho + sep)
    texto(s, x, 3.6, ancho, 1.3, t, size=12.5, color=GRIS_OSCURO, align=PP_ALIGN.CENTER)
mensaje(s, 5.15, "Se aprende una función **s(X)** que puntúa cada ventana; se avisa si **s(X) > τ**. El umbral τ no se "
                 "elige para minimizar el error, sino para **maximizar las crisis detectadas con una tasa de falsas "
                 "alarmas fija**.", h=1.1, size=16)

# ================================================================ 6. Datos y evaluación
s = nueva("Datos y evaluación", "Dos bases públicas y una evaluación sin trampas",
          "Bonn es una base chica y limpia, ideal para estudiar el espectro y validar la teoría. CHB-MIT es la "
          "prueba de fuego: registros continuos reales, con el desbalance verdadero. La regla de oro fue separar por "
          "paciente: ningún paciente de prueba aparece en el entrenamiento. Por eso los resultados miden lo que "
          "importa en la práctica: cómo funciona el detector con un paciente nuevo.")
tarjeta(s, 0.6, 1.55, 5.95, 2.15, "Bonn (Universidad de Bonn)",
        ["500 segmentos de 23,6 s, un canal", "3 clases: sano, fuera de crisis, en crisis",
         "Limpia y balanceada: sirve para **estudiar el espectro**"], acento=AZUL, fondo=AZUL_SUAVE, size=14)
tarjeta(s, 6.78, 1.55, 5.95, 2.15, "CHB-MIT (PhysioNet, Boston Children's)",
        ["6 pacientes pediátricos, **223 horas**, 18 canales", "34 crisis: apenas el **0,37 %** del tiempo",
         "El desbalance real de una unidad de monitoreo"], acento=ROJO, fondo=ROJO_SUAVE, size=14)
texto(s, 0.6, 3.92, 12, 0.4, "Partición por paciente para la red y la comparación final", size=15, color=TINTA,
      bold=True)
bloques = [("Entrenamiento", "chb02 · chb05 · chb08", "94 h · 13 crisis", AZUL, 4.6),
           ("Validación", "chb01", "41 h · 7 crisis", AMARILLO, 2.9),
           ("Prueba", "chb03 · chb10", "88 h · 14 crisis", ROJO, 4.33)]
x = 0.6
for tit, pac, det, col, w in bloques:
    rect(s, x, 4.38, w, 1.15, col)
    texto(s, x + 0.15, 4.43, w - 0.3, 0.4, tit, size=15, color=BLANCO, bold=True)
    texto(s, x + 0.15, 4.83, w - 0.3, 0.65, [pac, det], size=13, color=BLANCO, espacio=0)
    x += w + 0.15
mensaje(s, 5.8, "**Ningún paciente de prueba se usa para entrenar.** Y la exactitud no sirve: un detector que nunca "
                "avisa acierta el **99,6 %** de las ventanas.", color=ROJO, fondo=ROJO_SUAVE, h=0.9, size=16)

# ================================================================ 7. Modelos elegidos
s = nueva("Modelos elegidos", "De lo simple a lo expresivo, con un motivo para cada uno",
          "Elegí los modelos en escalera. La regresión logística es la línea base: convexa, interpretable y con muy "
          "pocos parámetros. El SVM agrega margen máximo y, con núcleo RBF, fronteras no lineales; además permite "
          "verificar la teoría de Lagrange y KKT. La red convolucional mira el espectrograma completo y puede "
          "reconocer el mismo patrón aunque aparezca en otra frecuencia, que es justamente la variabilidad entre "
          "pacientes. La hice chica a propósito porque hay solo 13 crisis para entrenar.")
modelos = [
    ("Regresión logística", AZUL, AZUL_SUAVE,
     ["**Ve:** potencia en 5 bandas por canal (90 números)",
      "**Convexa:** un único óptimo, resultado reproducible",
      "**Interpretable:** cada peso dice qué banda pesa",
      "**Por qué:** línea base sólida, 91 parámetros"]),
    ("SVM (lineal y RBF)", VERDE, VERDE_SUAVE,
     ["**Ve:** los mismos atributos espectrales",
      "**Margen máximo:** separa con la mayor holgura",
      "**Núcleo RBF:** fronteras no lineales",
      "**Por qué:** comparar con otro convexo y verificar KKT"]),
    ("Red convolucional (CNN)", ROJO, ROJO_SUAVE,
     ["**Ve:** el espectrograma completo, 18 × 40 × 7",
      "**Aprende** patrones de frecuencia y tiempo",
      "Reconoce el patrón aunque **cambie de frecuencia**",
      "**Por qué:** más expresiva; chica (64 mil parámetros)"]),
]
for i, (tit, col, fondo, cuerpo) in enumerate(modelos):
    tarjeta(s, 0.6 + i * 4.12, 1.55, 3.89, 3.55, tit, cuerpo, acento=col, fondo=fondo, size=14)
mensaje(s, 5.35, "**El umbral, con el lema de Neyman-Pearson:** se fija la tasa de falsas alarmas (α) y se maximiza la "
                 "detección. Así el punto de operación responde a una pregunta clínica: **¿cuántas falsas alarmas "
                 "por hora tolera el equipo?**", color=AMARILLO, fondo="FDF3E1", h=1.15, size=16)

# ================================================================ 8. Convexo vs no convexo
s = nueva("Modelos elegidos", "Por qué empezar por modelos convexos",
          "A la izquierda, la regresión logística: desde 20 puntos de partida distintos, todas las corridas llegan "
          "exactamente al mismo mínimo. Una sola corrida alcanza y el resultado es reproducible. A la derecha, una red "
          "neuronal mínima: según la semilla termina en 8 pérdidas distintas, con un factor 20 entre la mejor y la "
          "peor. Eso tiene una consecuencia práctica: con la CNN tuve que repetir cada configuración con 5 semillas y "
          "comparar con pruebas estadísticas.")
texto(s, 0.6, 1.55, 6.0, 1.3,
      ["**Convexo:** 20 inicios llegan al mismo óptimo (diferencia máxima de 3·10⁻⁷). Una sola corrida alcanza."],
      size=15.5, vinetas=True, color_vineta=AZUL)
texto(s, 6.78, 1.55, 5.95, 1.3,
      ["**No convexo:** una red mínima termina en 8 mínimos distintos según la semilla."],
      size=15.5, vinetas=True, color_vineta=ROJO)
imagen(s, FIG / "etapa3" / "optimalidad_convexo_vs_no_convexo.png", 0.6, 2.55, 12.13, 3.25)
mensaje(s, 5.95, "En la CNN, la misma configuración da un AUC de **0,87 a 0,96** según la semilla. Por eso: **5 semillas "
                 "por configuración** y comparación con **pruebas estadísticas**.", h=0.85, size=15.5)

# ================================================================ 9. Logros modelos convexos
s = nueva("Qué se logra", "Modelos simples, bien calibrados, ya funcionan",
          "En Bonn los modelos convexos llegan a 97 y 98 por ciento de exactitud con solo 20 atributos, aunque es "
          "un resultado optimista porque Bonn no identifica a los pacientes. Lo más importante del trabajo es la "
          "calibración por paciente: restar la mediana de cada atributo. Sale directo del modelo matemático del EEG, "
          "es una línea de código, y en pacientes nuevos sube el AUC de 0,80 a 0,93 y reduce las falsas alarmas a "
          "un tercio.", color=VERDE)
cifra(s, 0.6, 1.6, 2.85, "97,4 %", "exactitud de la regresión logística en Bonn (3 clases)", color=AZUL)
cifra(s, 3.6, 1.6, 2.85, "98,4 %", "exactitud del SVM con núcleo RBF en Bonn", color=AZUL)
cifra(s, 6.6, 1.6, 2.95, "0,80 → 0,93", "AUC de la logística en pacientes nuevos, con calibración", color=VERDE,
      size=30)
cifra(s, 9.7, 1.6, 3.03, "3,3 → 1,2", "falsas alarmas por hora, con calibración", color=VERDE, size=30)
tarjeta(s, 0.6, 3.4, 6.0, 2.35, "La calibración por paciente",
        ["Del modelo del EEG: cada paciente multiplica su señal por una **ganancia propia**",
         "En escala logarítmica es una suma: **restar la mediana** la elimina",
         "Es la **mejora más grande** del trabajo, con una línea de código"],
        acento=VERDE, fondo=VERDE_SUAVE, size=14)
tarjeta(s, 6.78, 3.4, 5.95, 2.35, "Validación dejando un paciente afuera",
        ["Logística calibrada en los 6 pacientes: **24 de 34 crisis**",
         "con **1,1 falsas alarmas por hora**",
         "Bonn es optimista: no separa por paciente"],
        acento=AZUL, fondo=AZUL_SUAVE, size=14)
mensaje(s, 6.0, "Entender la señal antes de modelar dio más que cambiar de modelo.", h=0.7, size=16.5)

# ================================================================ 10. Optimizadores
s = nueva("La comparativa", "Seis optimizadores: pesa más la tasa que el algoritmo",
          "Entrené la misma red con seis optimizadores, tres tasas de aprendizaje y cinco semillas. Con la tasa "
          "elegida por validación (los círculos), SGD parecía claramente mejor. Pero al darles a todos la tasa alta "
          "de su grilla (los cuadrados), SGD, RMSprop, Adam y AdamW quedan empatados. La ventaja era de la tasa, no "
          "del algoritmo. Aclaro que este segundo experimento lo diseñé después de ver los resultados de prueba, así "
          "que es exploratorio. También aprendí que un solo paciente de validación no alcanza para elegir: todas las "
          "redes lo resolvían casi perfecto.", color=AMARILLO)
imagen(s, FIG / "etapa4" / "tasa_elegida_vs_alta.png", 0.6, 1.55, 7.9, 3.6)
texto(s, 8.8, 1.55, 3.93, 3.7,
      ["**SGD, Momentum, Nesterov, RMSprop, Adam y AdamW**; 3 tasas, 5 semillas",
       "**Tasa elegida (●):** SGD gana, 0,976 contra ~0,92 (p = 0,008)",
       "**Tasa alta (□):** SGD, RMSprop, Adam y AdamW empatan, de **0,970 a 0,976**"],
      size=14.5, vinetas=True, color_vineta=AMARILLO, espacio=10)
mensaje(s, 5.4, "**Lección:** en este problema la **tasa de aprendizaje** decide más que el optimizador. Y validar con "
                "un solo paciente no discrimina: todas las redes daban un AUC de 0,996 a 0,999.",
        color=AMARILLO, fondo="FDF3E1", h=1.15, size=16)

# ================================================================ 11. Comparación final
s = nueva("La comparativa", "Red convolucional contra modelos convexos",
          "Esta es la comparación en los dos pacientes de prueba, con el mismo umbral para todos. Si miramos el AUC, "
          "gana la logística calibrada. Pero si miramos lo que le importa al médico, la red detecta 11 crisis de 14 "
          "contra 7, con falsas alarmas parecidas, y avisa en 11 segundos en lugar de 26. Además, la red evaluada es "
          "la que eligió el protocolo, que resultó una de sus peores corridas; la informo igual para no sesgar la "
          "estimación.", color=ROJO)
filas = [("Modelo", "AUC", "Crisis detectadas", "Falsas alarmas por hora", "Demora mediana"),
         ("Logística (global)", "0,80", "5 / 14", "3,26", "14 s"),
         ("SVM lineal (global)", "0,80", "7 / 14", "2,94", "18 s"),
         ("Logística (calibrada)", "0,93", "7 / 14", "1,22", "26 s"),
         ("SVM lineal (calibrado)", "0,93", "6 / 14", "1,00", "24,5 s"),
         ("Red convolucional", "0,87", "11 / 14", "1,36", "11 s")]
tabla = s.shapes.add_table(len(filas), 5, Inches(0.6), Inches(1.6), Inches(8.1), Inches(3.6)).table
anchos = [2.55, 0.9, 1.5, 1.85, 1.3]
for j, a in enumerate(anchos):
    tabla.columns[j].width = Inches(a)
for i, fila in enumerate(filas):
    tabla.rows[i].height = Inches(0.6)
    for j, valor in enumerate(fila):
        celda = tabla.cell(i, j)
        celda.fill.solid()
        es_cnn = i == len(filas) - 1
        celda.fill.fore_color.rgb = rgb(TINTA if i == 0 else (ROJO_SUAVE if es_cnn else
                                                              (BLANCO if i % 2 else FONDO_SUAVE)))
        celda.vertical_anchor = MSO_ANCHOR.MIDDLE
        celda.margin_left = Inches(0.12)
        tf = celda.text_frame
        tf.paragraphs[0].alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
        _runs(tf.paragraphs[0], valor, 14 if i else 13, BLANCO if i == 0 else (ROJO if es_cnn and j else TINTA),
              bold=(i == 0 or es_cnn))
texto(s, 0.6, 5.3, 8.1, 0.5, "Prueba: chb03 y chb10, 14 crisis y 87,8 h sin crisis. Umbral de Neyman-Pearson "
                             "con α = 10⁻³, calibrado en chb01.", size=11.5, color=GRIS_OSCURO)
texto(s, 9.0, 1.6, 3.73, 0.35, "Red convolucional vs. logística calibrada", size=12.5, color=GRIS_OSCURO,
      bold=True, align=PP_ALIGN.CENTER)
cifra(s, 9.0, 2.0, 3.73, "11 vs 7", "crisis detectadas (de 14)", color=ROJO, h=1.15, size=30)
cifra(s, 9.0, 3.25, 3.73, "11 s vs 26 s", "demora mediana del aviso", color=ROJO, h=1.15, size=30)
cifra(s, 9.0, 4.5, 3.73, "1,36 vs 1,22", "falsas alarmas por hora", color=GRIS_OSCURO, h=1.15, size=30)
mensaje(s, 5.95, "La red tiene **menor AUC**, pero es el **mejor detector**: más crisis y aviso más rápido con las "
                 "mismas falsas alarmas.", color=ROJO, fondo=ROJO_SUAVE, h=0.75, size=16)

# ================================================================ 12. AUC engaña
s = nueva("La comparativa", "Lo que importa: detectar con muy pocas falsas alarmas",
          "Este gráfico es el compromiso clínico: cada punto es un nivel de exigencia del umbral. Hacia la izquierda, "
          "menos falsas alarmas. En toda la zona útil, con menos de una falsa alarma por hora, la red está muy por "
          "encima de la logística. Con ninguna falsa alarma en 88 horas, la red encuentra 8 de 14 crisis. El AUC "
          "promedia toda la curva, incluida la zona de decenas de falsas alarmas por hora que nadie usaría, y por "
          "eso no ve esta diferencia.", color=ROJO)
imagen(s, FIG / "etapa4" / "sensibilidad_vs_falsas_alarmas.png", 0.6, 1.5, 7.6, 5.0)
texto(s, 8.5, 1.55, 4.23, 3.9,
      ["**Sin ninguna falsa alarma en 88 h:** la red detecta **8 de 14** crisis",
       "**Una falsa alarma cada 5 h:** la red detecta **10 de 14**; la logística, 6 de 14 con casi el triple de "
       "falsas alarmas",
       "**Detectar el 100 %** cuesta 12 a 15 falsas alarmas por hora con cualquiera de los dos: inaceptable"],
      size=14.5, vinetas=True, color_vineta=ROJO, espacio=12)
rect(s, 8.5, 5.5, 4.23, 1.0, ROJO_SUAVE)
texto(s, 8.65, 5.5, 4.0, 1.0, "El AUC no es la métrica adecuada para un detector de crisis.", size=15,
      color=ROJO, bold=True, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 13. Ayuda al médico
s = nueva("La ayuda para el médico", "De revisar 24 horas a mirar solo lo marcado",
          "Así cambiaría el trabajo en la unidad de monitoreo. Hoy, alguien tiene que estar mirando o revisar todo "
          "a la mañana. Con el detector en el punto de operación que propongo (α = 3·10⁻⁴), enfermería recibe un "
          "aviso en unos 20 segundos para 7 de cada 10 crisis, con una falsa alarma cada 5 horas. A la mañana, el "
          "médico va directo a los tramos marcados. En las 88 horas de prueba eso son unas 17 falsas alarmas para "
          "descartar, en vez de 88 horas de registro. Es una herramienta de apoyo: no reemplaza la revisión del "
          "especialista.", color=VERDE)
tarjeta(s, 0.6, 1.55, 5.65, 2.75, "Hoy",
        ["Revisión **manual** de horas de registro",
         "Crisis nocturnas o breves pueden **pasar sin asistencia**",
         "Un especialista dedica **horas** a cada día de registro"],
        acento=GRIS_OSCURO, fondo=FONDO_SUAVE, size=15)
flecha(s, 6.38, 2.65, w=0.55, h=0.55, color=VERDE)
tarjeta(s, 7.08, 1.55, 5.65, 2.75, "Con el detector",
        ["**Aviso a enfermería** mientras la crisis ocurre",
         "A la mañana, el médico revisa **solo los tramos marcados**",
         "Umbral ajustable según cuántas alarmas tolera el equipo"],
        acento=VERDE, fondo=VERDE_SUAVE, size=15)
texto(s, 0.6, 4.5, 12, 0.4, "Punto de operación propuesto (α = 3·10⁻⁴), en los pacientes de prueba", size=15,
      color=TINTA, bold=True)
cifra(s, 0.6, 4.95, 2.9, "7 de 10", "crisis detectadas (10 de 14)", color=VERDE, h=1.35, size=30)
cifra(s, 3.68, 4.95, 2.9, "~20 s", "demora mediana del aviso", color=VERDE, h=1.35, size=30)
cifra(s, 6.76, 4.95, 2.9, "1 cada 5 h", "falsas alarmas (0,19 por hora)", color=VERDE, h=1.35, size=30)
cifra(s, 9.84, 4.95, 2.89, "~17", "falsas alarmas a descartar en 88 h, en vez de revisar todo", color=VERDE,
      h=1.35, size=30)

# ================================================================ 14. Limitaciones y futuro
s = nueva("Próximos pasos", "Qué falta para llevarlo a la práctica",
          "Soy honesto con las limitaciones: la evaluación final de la red descansa en 2 pacientes y 14 crisis, así "
          "que 11 de 14 es compatible con una sensibilidad real de entre 49 y 95 por ciento. El paciente de "
          "validación no sirvió para elegir, y el umbral calibrado en un paciente dio siete veces más falsas alarmas "
          "en chb03. Los próximos pasos atacan directamente esos puntos: validación cruzada por paciente, más "
          "pacientes y otras bases, calibrar en línea con las primeras horas de cada paciente, y combinar la red con "
          "la logística, que justamente detecta las tres crisis que la red no ve.")
tarjeta(s, 0.6, 1.5, 5.65, 4.25, "Limitaciones",
        ["**Pocos pacientes:** la prueba final son 2 pacientes y 14 crisis (11/14 → IC 95 %: 49 % a 95 %)",
         "**Un solo paciente de validación**, saturado: no sirvió para elegir",
         "El experimento de la tasa alta es **exploratorio**",
         "La calibración usa **todo el registro** del paciente",
         "El umbral **no se transfiere** bien: en chb03, 7 veces más falsas alarmas"],
        acento=GRIS_OSCURO, fondo=FONDO_SUAVE, size=16)
tarjeta(s, 6.48, 1.5, 6.25, 4.25, "Próximos pasos",
        ["**Validación cruzada por paciente** para la red (~14 h de CPU, menos de 1 h con GPU)",
         "**Más pacientes** y otras bases (Siena, Temple): otros centros y equipos",
         "**Calibración y umbral en línea**, con las primeras horas de cada paciente",
         "Elegir hiperparámetros por la **métrica clínica**, no por el AUC",
         "**Combinar** red y logística: la logística ve las 3 crisis que la red pierde",
         "Modelos que miren **varias ventanas** y la posición de los electrodos"],
        acento=VERDE, fondo=VERDE_SUAVE, size=15)
mensaje(s, 5.95, "**Meta:** validar con más pacientes y calibrar en línea, para pasar de un prototipo prometedor a una "
                 "**herramienta de apoyo** confiable para la unidad de monitoreo.", h=0.85, size=15.5)

# ================================================================ 15. Conclusiones
s = nueva("Conclusiones", "Mensajes para llevarse",
          "Cierro con cuatro ideas. Machine Learning es necesario porque la crisis tiene una firma clara, pero "
          "distinta en cada paciente. Los modelos simples, bien calibrados, ya funcionan y la calibración fue la "
          "mayor mejora. La red convolucional es el mejor detector en la zona que sirve clínicamente. Y lo que hay "
          "que medir son crisis detectadas, falsas alarmas por hora y demora, siempre en pacientes nuevos. Gracias.")
ideas = [("1", "Machine Learning es necesario",
          "La crisis tiene una firma clara, pero **distinta en cada paciente**: hay que aprenderla de ejemplos.", AZUL),
         ("2", "Entender la señal rinde",
          "La **calibración por paciente**, deducida del modelo del EEG, fue la mayor mejora: AUC de 0,80 a 0,93.",
          VERDE),
         ("3", "La red es el mejor detector",
          "**10 de 14 crisis con una falsa alarma cada 5 h**, contra 6 de 14 de la logística.", ROJO),
         ("4", "Medir lo que importa",
          "Crisis detectadas, **falsas alarmas por hora** y demora, en pacientes nuevos. No el AUC.", AMARILLO)]
for i, (num, tit, cuerpo, col) in enumerate(ideas):
    fila, colm = divmod(i, 2)
    x, y = 0.6 + colm * 6.13, 1.6 + fila * 1.95
    rect(s, x, y, 6.0, 1.75, FONDO_SUAVE)
    circ = rect(s, x + 0.25, y + 0.42, 0.9, 0.9, col, forma=MSO_SHAPE.OVAL)
    tf = circ.text_frame
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    _runs(tf.paragraphs[0], num, 26, BLANCO, bold=True)
    texto(s, x + 1.4, y + 0.18, 4.45, 0.45, tit, size=17, color=col, bold=True)
    texto(s, x + 1.4, y + 0.66, 4.45, 1.05, cuerpo, size=14)
rect(s, 0.6, 5.6, 12.13, 1.0, TINTA)
texto(s, 0.6, 5.6, 12.13, 1.0, "¡Gracias!  ¿Preguntas?", size=26, color=BLANCO, bold=True, align=PP_ALIGN.CENTER,
      anchor=MSO_ANCHOR.MIDDLE)

assert len(prs.slides) == TOTAL, len(prs.slides)
prs.save(SALIDA)
print(f"Guardada: {SALIDA}")

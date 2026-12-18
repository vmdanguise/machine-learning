"""Genera notebooks/demo_colab_epilepsia.ipynb: demo autocontenida que reproduce la evaluacion final.

Uso:
    python generar_demo_colab.py [RAIZ]

El notebook lleva embebidos en base64 los puntajes guardados de la CNN, los metadatos de
ventanas, las anotaciones de crisis y metricas.py (438 KB en total). Asi corre en Colab sin
Drive, sin clonar nada y sin los 1,9 GB de espectrogramas: la red no se vuelve a ejecutar,
se parte de sus puntajes y se rehace el suavizado, el umbral y las metricas.
"""
import base64
import io
import json
import sys
import zipfile
from pathlib import Path

ARCHIVOS = [
    "resultados/etapa4/corridas/AdamW_lr0.0003_s0_scores.npz",
    "resultados/etapa4/ventanas_validacion.npz",
    "resultados/etapa4/ventanas_prueba.npz",
    "resultados/etapa4/metadatos.json",
    "resultados/etapa4/comparacion_final.csv",
    "resultados/etapa3/chbmit_particion_fija.csv",
    "datos/chbmit_proc/crisis.csv",
    "scripts/metricas.py",
]


def md(texto):
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip("\n").splitlines(keepends=True)}


def code(texto):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": texto.strip("\n").splitlines(keepends=True)}


def empaquetar(raiz):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in ARCHIVOS:
            origen = raiz / rel
            if not origen.exists():
                raise SystemExit(f"falta {rel}")
            z.write(origen, rel)
    return base64.b64encode(buf.getvalue()).decode()


def celdas(payload):
    b64 = "\n".join(payload[i:i + 96] for i in range(0, len(payload), 96))
    return [
        md("""
# Detección de crisis epilépticas — demo reproducible

Trabajo práctico de Machine Learning (Maestría en IA, Universidad de Palermo).
Reproduce la **evaluación clínica final** de la Etapa 4: una CNN sobre espectrogramas de
EEG del corpus [CHB-MIT](https://physionet.org/content/chbmit/1.0.0/), comparada con
regresión logística y SVM lineal sobre la misma partición por paciente.

**Qué hace esta demo.** Parte de los puntajes que la red ya produjo sobre las ventanas de
validación y prueba, y rehace desde cero la cadena de decisión: suavizado causal,
umbral de Neyman-Pearson y métricas por ventana y por evento. La red **no** se vuelve a
ejecutar y **no** se vuelve a entrenar.

**Por qué alcanza con eso.** Una vez fijados los puntajes, la red no interviene más: todo
lo que sigue es aritmética sobre dos vectores de 36.496 y 79.221 valores. Así la demo
corre en segundos, en CPU, sin GPU y sin mover los 1,9 GB de espectrogramas.

Los datos van embebidos en el propio notebook (438 KB). No hace falta montar Drive,
clonar un repositorio ni instalar nada: Colab ya trae numpy, pandas, scikit-learn y
matplotlib.

| Partición | Pacientes |
|---|---|
| Entrenamiento | chb02, chb05, chb08 |
| Validación | chb01 |
| Prueba | chb03, chb10 |

La partición es **por paciente**: ningún registro de un paciente de prueba se vio durante
el entrenamiento, así que las métricas miden generalización a sujetos nuevos.
"""),
        md("## 1. Datos embebidos\n\nSe decodifican a `/content/tp_epilepsia/`."),
        code(f'''
PAYLOAD = """
{b64}
"""
'''),
        code("""
import base64, io, zipfile, sys
from pathlib import Path

RAIZ = Path("/content/tp_epilepsia")
RAIZ.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(io.BytesIO(base64.b64decode("".join(PAYLOAD.split())))) as z:
    z.extractall(RAIZ)
    archivos = z.namelist()

sys.path.insert(0, str(RAIZ / "scripts"))
for a in archivos:
    print(f"{(RAIZ / a).stat().st_size:>9,} B  {a}")
"""),
        md("""
## 2. El modelo

`metadatos.json` describe la corrida elegida. El procedimiento tomó el optimizador con mejor
AUC de **validación** medio y, dentro de él, la semilla con mejor AUC de validación: la
elección nunca miró el conjunto de prueba.
"""),
        code("""
import json
meta = json.loads((RAIZ / "resultados/etapa4/metadatos.json").read_text(encoding="utf-8"))

print("modelo final :", meta["modelo_final"])
print("parámetros   :", f"{meta['parametros']:,}")
print("épocas       :", meta["epocas"], "| lote:", meta["lote"], "| negativos por positivo:", meta["neg_por_pos"])
print("semillas     :", meta["semillas"])
print("torch        :", meta["torch"])
print("\\ntasa de aprendizaje elegida por optimizador:")
for k, v in meta["tasas_elegidas"].items():
    print(f"   {k:10s} {v:g}")
"""),
        md("""
## 3. Puntajes de la red

`AdamW_lr0.0003_s0_scores.npz` tiene los logits del mejor modelo (el de mejor AUC de
validación dentro de su corrida) sobre validación y prueba. Los `ventanas_*.npz` traen,
por ventana, a qué registro y paciente pertenece, en qué segundo empieza y si cae dentro
de una crisis.

Una ventana es `ictal` si está **entera** dentro de una crisis, y `borde` si la toca solo
en parte. Las de borde se excluyen de las métricas por ventana porque su etiqueta es
ambigua, pero se mantienen en la serie temporal para no cortar el suavizado.
"""),
        code("""
import numpy as np
import pandas as pd

S = np.load(RAIZ / "resultados/etapa4/corridas/AdamW_lr0.0003_s0_scores.npz")
V = {c: dict(np.load(RAIZ / f"resultados/etapa4/ventanas_{c}.npz"))
     for c in ["validacion", "prueba"]}
crisis = pd.read_csv(RAIZ / "datos/chbmit_proc/crisis.csv")

va, te = V["validacion"], V["prueba"]
for nombre, d, s in [("validación", va, S["val"]), ("prueba", te, S["prueba"])]:
    horas = len(d["t0"]) * 4 / 3600
    print(f"{nombre:11s} {len(s):>7,} ventanas  ({horas:5.1f} h)  "
          f"ictales {int((d['ictal'] == 1).sum()):>5,}  borde {int((d['borde'] == 1).sum()):>4,}  "
          f"pacientes {', '.join(sorted(set(map(str, d['paciente']))))}")

print(f"\\ncrisis anotadas en los pacientes de prueba: "
      f"{len(crisis[crisis.paciente.isin(set(te['paciente']))])}")
"""),
        md("""
## 4. De puntaje a alarma

Tres pasos, los mismos que en la Etapa 3 para que la comparación sea justa:

1. **Suavizado causal** (`suavizar`): media móvil de las últimas 3 ventanas, sin cruzar de un
   registro a otro. Es causal porque un detector real solo dispone del pasado.
2. **Umbral de Neyman-Pearson** (`umbral_neyman_pearson`): el menor umbral que mantiene la tasa
   de falsos positivos en α = 10⁻³. Se calcula **sobre validación**, nunca sobre prueba.
3. **Métricas**: por ventana (sensibilidad, especificidad) y por evento (`evaluar_eventos`:
   crisis detectadas, falsas alarmas por hora, latencia).

La métrica que importa clínicamente es la **de evento**: no interesa marcar cada ventana de
una crisis, sino detectar la crisis a tiempo sin inundar de alarmas falsas.
""") ,
        code("""
import metricas as M
from sklearn.metrics import roc_auc_score

ALFA, K = 1e-3, 3

sv = M.suavizar(S["val"], va["archivo"], K)
st = M.suavizar(S["prueba"], te["archivo"], K)

tau = M.umbral_neyman_pearson(sv[(va["ictal"] == 0) & (va["borde"] == 0)], ALFA)
pred = st > tau
limpio = te["borde"] == 0

mv = M.metricas_ventana(te["ictal"][limpio] == 1, pred[limpio])
ev, det = M.evaluar_eventos(te["archivo"], te["t0"], pred, crisis)
auc = roc_auc_score(te["ictal"][limpio], st[limpio])

print(f"umbral τ (de validación, α={ALFA:g}) = {tau:.6f}\\n")
print(f"AUC de prueba        {auc:.4f}")
print(f"sensibilidad         {mv['sensibilidad']:.4f}   ({mv['TP']:,} de {mv['TP'] + mv['FN']:,} ventanas ictales)")
print(f"especificidad        {mv['especificidad']:.4f}   ({mv['FP']:,} falsos positivos en {mv['FP'] + mv['TN']:,})")
print(f"crisis detectadas    {ev['detectadas']} de {ev['crisis']}  ({ev['sens_eventos']:.1%})")
print(f"falsas alarmas/hora  {ev['FA_por_hora']:.4f}   ({ev['falsas_alarmas']} en {ev['horas_sin_crisis']:.1f} h sin crisis)")
print(f"latencia mediana     {ev['latencia_mediana_s']:.1f} s")
"""),
        md("""
## 5. Verificación

Los valores recién calculados tienen que coincidir con `comparacion_final.csv`, la tabla que
quedó guardada al ejecutar la Etapa 4. Es el control de que la demo reproduce el resultado
original y no una variante.
"""),
        code("""
esperado = pd.read_csv(RAIZ / "resultados/etapa4/comparacion_final.csv").set_index("modelo").loc["CNN AdamW"]
obtenido = {"AUC_prueba": auc, "sensibilidad": mv["sensibilidad"], "especificidad": mv["especificidad"],
            "crisis": ev["crisis"], "detectadas": ev["detectadas"], "sens_eventos": ev["sens_eventos"],
            "FA_por_hora": ev["FA_por_hora"], "latencia_mediana_s": ev["latencia_mediana_s"]}

chequeo = pd.DataFrame({"guardado": {k: float(esperado[k]) for k in obtenido},
                        "recalculado": {k: round(float(v), 4) for k, v in obtenido.items()}})
chequeo["coincide"] = np.isclose(chequeo.guardado, chequeo.recalculado, atol=1e-4)

print(chequeo.to_string())
assert chequeo.coincide.all(), "la demo no reproduce comparacion_final.csv"
print("\\n✓ todas las métricas coinciden con el resultado original")
"""),
        md("""
## 6. Comparación con los modelos convexos

Misma partición, mismo suavizado y mismo criterio de umbral. La regresión logística y el SVM
usan potencia por banda (5 bandas × 18 canales); la CNN usa el espectrograma completo
(18 × 40 × 7).
"""),
        code("""
cols = ["AUC_prueba", "sensibilidad", "especificidad", "crisis", "detectadas",
        "sens_eventos", "FA_por_hora", "latencia_mediana_s"]
fija = pd.read_csv(RAIZ / "resultados/etapa3/chbmit_particion_fija.csv")

filas = [{"modelo": f"{r.modelo} ({r.variante})", **{c: r[c] for c in cols}} for _, r in fija.iterrows()]
filas.append({"modelo": "CNN AdamW", **{c: obtenido[c] for c in cols}})
tabla = pd.DataFrame(filas).set_index("modelo").round(4)
tabla
"""),
        md("""
**Cómo leerla.** La logística calibrada gana en AUC (0,934 contra 0,872), pero la CNN detecta
**11 de 14 crisis contra 7**, con menos de la mitad de latencia (11 s contra 26 s) y una tasa
de falsas alarmas comparable (1,36 contra 1,22 por hora).

El AUC premia ordenar bien *todas* las ventanas; lo que importa en la práctica es detectar
*cada crisis* rápido. Son objetivos distintos, y por eso el modelo con mejor AUC no es el
mejor detector. Reportar solo AUC acá daría la conclusión opuesta a la correcta.
"""),
        md("## 7. Resultados por paciente de prueba"),
        code("""
por_pac = []
for p in sorted(set(te["paciente"])):
    m = te["paciente"] == p
    lim = m & (te["borde"] == 0)
    ev_p, _ = M.evaluar_eventos(te["archivo"][m], te["t0"][m], pred[m], crisis)
    por_pac.append({"paciente": p, "AUC": roc_auc_score(te["ictal"][lim], st[lim]),
                    **{k: M.metricas_ventana(te["ictal"][lim] == 1, pred[lim])[k]
                       for k in ["sensibilidad", "especificidad"]},
                    **{k: ev_p[k] for k in ["crisis", "detectadas", "FA_por_hora", "latencia_mediana_s"]}})

pd.DataFrame(por_pac).set_index("paciente").round(4)
"""),
        md("""
El promedio esconde dos regímenes muy distintos. **chb10** sale casi perfecto: AUC 0,995, las 7
crisis detectadas, 0,42 falsas alarmas por hora. **chb03** es el caso difícil: AUC 0,73, detecta
las 4 crisis de `chb03_01` a `chb03_04` pero **ninguna** de `chb03_34` a `chb03_36`.

Esas tres crisis no son "débiles" — tienen incluso *más* aumento de potencia por banda que el
resto de su registro (≈1,7 contra ≈1,2 en log₁₀). La red aprendió un patrón espectral que en
ellas simplemente no aparece. La logística calibrada, que solo mira potencia por banda, sí les
da puntajes altos. Es un buen recordatorio de que más capacidad no implica mejor cobertura.
"""),
        md("## 8. Las crisis, una por una"),
        code("""
d = det.copy()
d["paciente"] = d.archivo.str.slice(0, 5)
d["duración_s"] = d.fin_s - d.inicio_s
d[["paciente", "archivo", "inicio_s", "duración_s", "detectada", "latencia_s"]].round(1)
"""),
        md("""
## 9. Curva ROC y umbral de operación

A la izquierda, la ROC sobre las ventanas limpias de prueba. A la derecha, la distribución de
puntajes suavizados: la línea vertical es el umbral τ fijado en validación. El solapamiento
entre ambas distribuciones es la razón de la sensibilidad por ventana de 0,63.
"""),
        code("""
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve

fpr, tpr, _ = roc_curve(te["ictal"][limpio], st[limpio])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))

a1.plot(fpr, tpr, lw=2, label=f"CNN AdamW (AUC = {auc:.3f})")
a1.plot([0, 1], [0, 1], "k--", lw=0.8, label="azar")
a1.set(xlabel="1 − especificidad", ylabel="sensibilidad", title="ROC — ventanas de prueba")
a1.legend(loc="lower right"); a1.grid(alpha=0.3)

ict = st[limpio][te["ictal"][limpio] == 1]
nor = st[limpio][te["ictal"][limpio] == 0]
bins = np.linspace(min(st[limpio]), max(st[limpio]), 80)
a2.hist(nor, bins=bins, density=True, alpha=0.6, label=f"sin crisis (n={len(nor):,})")
a2.hist(ict, bins=bins, density=True, alpha=0.6, label=f"ictal (n={len(ict):,})")
a2.axvline(tau, color="k", ls="--", lw=1.5, label=f"τ = {tau:.2f}")
a2.set(xlabel="puntaje suavizado", ylabel="densidad", title="Distribución de puntajes")
a2.legend(); a2.grid(alpha=0.3)

plt.tight_layout(); plt.show()
"""),
        md("""
## 10. Una crisis en el tiempo

El puntaje suavizado a lo largo de un registro completo. La banda roja es la crisis anotada,
la línea punteada el umbral. Así se ve lo que vería un detector en uso: el puntaje sube al
entrar en la crisis y cruza el umbral unos segundos después del inicio.
"""),
        code("""
objetivo = det[det.detectada].iloc[0].archivo
m = te["archivo"] == objetivo
t, s = te["t0"][m] / 60, st[m]

fig, ax = plt.subplots(figsize=(13, 3.8))
ax.plot(t, s, lw=0.7, color="#2b6cb0")
ax.axhline(tau, color="k", ls="--", lw=1.2, label=f"τ = {tau:.2f}")
for n, (_, c) in enumerate(crisis[crisis.archivo == objetivo].iterrows()):
    ax.axvspan(c.inicio_s / 60, c.fin_s / 60, color="crimson", alpha=0.3,
               label="crisis anotada" if n == 0 else None)
ax.set(xlabel="tiempo (min)", ylabel="puntaje suavizado", title=f"Registro {objetivo}")
ax.legend(loc="upper left"); ax.grid(alpha=0.3)
plt.tight_layout(); plt.show()

fila = det[det.archivo == objetivo].iloc[0]
print(f"crisis en {fila.inicio_s:.0f}–{fila.fin_s:.0f} s  |  detectada: {fila.detectada}  |  latencia: {fila.latencia_s:.0f} s")
"""),
        md("""
## En resumen

Con una partición por paciente, la CNN de 64.481 parámetros detecta **11 de 14 crisis** en
sujetos nunca vistos, con **1,36 falsas alarmas por hora** y una latencia mediana de **11 s**.
Los modelos convexos sobre potencia por banda logran mejor AUC pero detectan bastantes menos
crisis y más tarde.

El resultado por paciente (chb10 casi perfecto, chb03 con tres crisis invisibles para la red)
marca el límite real del enfoque: con seis pacientes no alcanza para cubrir la variabilidad
entre sujetos, y el promedio global tapa esa diferencia.

---

Reproducción completa del trabajo (descarga de PhysioNet, preprocesamiento, entrenamiento y
las cuatro etapas) en el `README.md` del repositorio.
"""),
    ]


def main():
    raiz = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
    payload = empaquetar(raiz)
    nb = {
        "cells": celdas(payload),
        "metadata": {
            "colab": {"provenance": [], "toc_visible": True},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 0,
    }
    destino = raiz / "notebooks" / "demo_colab_epilepsia.ipynb"
    destino.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{destino}  ({destino.stat().st_size / 1024:.0f} KB, {len(nb['cells'])} celdas)")


if __name__ == "__main__":
    main()

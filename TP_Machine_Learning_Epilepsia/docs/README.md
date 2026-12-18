# Documentación anexa: los conjuntos de datos

Material complementario del TP. Documenta **de dónde sale cada dato que ve el modelo**: qué registros se usaron,
cómo se partieron, cómo se convirtió el EEG crudo en el tensor que entra a la red y qué tan desbalanceado está
el problema.

Todo lo de esta carpeta se genera desde los datos reales con un solo comando:

```powershell
.\.venv\Scripts\python scripts\generar_docs_datos.py .
```

Requiere `datos/chbmit_proc` (salida de `preprocesar_chbmit.py`), `datos/chbmit` (los EDF crudos, solo para la
figura 3) y `datos/bonn`. Las figuras usan la misma paleta que el informe (`scripts/estilo_graficos.py`).

Estas siete figuras también aparecen comentadas una por una en el anexo de
[`video/Video_TP_Epilepsia.mp4`](../video/Video_TP_Epilepsia.mp4), entre el minuto 0:28 y el 0:58.

## Las dos bases

| | Bonn | CHB-MIT |
|---|---|---|
| Uso en el TP | etapa 1 (Fourier, bandas) y etapa 3 (modelos clásicos) | etapas 2, 3 y 4 (CNN, evaluación clínica) |
| Qué es | 5 sets de 100 segmentos de 23,6 s | 200 registros continuos de 6 pacientes |
| Canales | 1 | 18 (montaje bipolar doble banana) |
| Frecuencia de muestreo | 173,61 Hz | 256 Hz |
| Etiqueta | por segmento | por ventana de 4 s, derivada de las anotaciones de crisis |
| Volumen | ~11 MB | 8,8 GB crudos → 1,85 GB procesados |

Bonn está balanceado por construcción (100 segmentos por set). CHB-MIT no: es registro hospitalario continuo,
y ahí está la dificultad real del problema.

## Las figuras

### 1. Partición por paciente
![Partición por paciente](figuras/01_particion_por_paciente.png)

Los 6 pacientes se reparten en tres conjuntos **disjuntos**: ningún paciente aparece en dos. Es la decisión
metodológica más importante del TP, porque evita que el modelo memorice la fisiología de un paciente y después
lo "reconozca" en la evaluación. El precio es que las cifras de prueba son bastante más bajas que las que
reportan los trabajos que mezclan pacientes, pero son las que corresponden al uso clínico real: una red que
ve a un paciente nuevo.

- **entrenamiento**: chb02, chb05, chb08 — 94,3 h, 84.846 ventanas, 13 crisis
- **validación**: chb01 — 40,6 h, 36.496 ventanas, 7 crisis (elige el umbral y el punto de parada)
- **prueba**: chb03, chb10 — 88,0 h, 79.221 ventanas, 14 crisis (se toca una sola vez, al final)

### 2. Desbalance de clases
![Desbalance de clases](figuras/02_desbalance_de_clases.png)

Una de cada 211 a 394 ventanas es ictal, según el conjunto: **0,355 % del total**. Por eso la exactitud no
sirve como métrica (un modelo que diga "nunca hay crisis" acierta el 99,6 %) y el TP usa AUC, y sobre todo
métricas por evento: cuántas de las 14 crisis de prueba se detectan y con cuánta latencia.

Las ventanas de **borde** (las que tocan una crisis solo en parte) se marcan aparte y se excluyen del
entrenamiento: su etiqueta es ambigua y mete ruido.

### 3. De la señal cruda a la etiqueta
![Señal y bandas](figuras/03_senal_y_bandas.png)

Arriba, el EEG de los 18 canales alrededor de la crisis de `chb01_03.edf` (segundos 2996-3036, en rojo). Se ve
el cambio: la señal pasa de actividad irregular de baja amplitud a una descarga rítmica y sincronizada en
todos los canales.

Abajo, la hora completa resumida en potencia por banda. Dos cosas que conviene mirar:

1. Durante la crisis la potencia sube en las cinco bandas a la vez, no solo en una.
2. Hay otros picos (minuto 28, minuto 43) que **no** son crisis. Son artefactos. Esto es exactamente lo que
   genera los falsos positivos y por qué el problema no se resuelve con un umbral sobre la potencia.

### 4. La entrada de la CNN
![Entrada de la CNN](figuras/04_entrada_de_la_cnn.png)

Lo que realmente recibe la red. Cada ventana de 4 s se convierte en un tensor **(18 canales × 40 frecuencias ×
7 cuadros de tiempo)**: STFT con ventanas de 1 s y 50 % de solapamiento, log₁₀ de la densidad espectral,
recortado a 1-40 Hz.

Comparando una ventana interictal con una ictal del mismo paciente, la potencia ictal es mayor en **todas** las
frecuencias, con un máximo en 10 Hz (+1,26 en log₁₀, un factor de 18 en potencia) y una ganancia media de +0,79
entre 5 y 15 Hz. El pico fijo en 32 Hz aparece por igual en las dos clases: es interferencia instrumental y no
aporta nada para discriminar.

### 5. Duración de las crisis
![Duración de las crisis](figuras/05_duracion_de_crisis.png)

34 crisis anotadas, mediana de 73 s. Con ventanas de 4 s, cada crisis aporta unas 21 ventanas ictales en
promedio: de ahí sale el desbalance de la figura 2. Las crisis de entrenamiento son bastante más largas
(mediana 117 s) que las de prueba (61 s) y las de validación (51 s), así que la evaluación es algo más
exigente que el entrenamiento: hay menos evidencia por evento para decidir.

### 6. Amplitud y artefactos
![Amplitud y artefactos](figuras/06_amplitud_y_artefactos.png)

Control de calidad sobre una muestra de 18 registros. La amplitud máxima por ventana sirve para detectar
saturación del conversor y artefactos de movimiento.

El panel derecho es el que importa. Las ventanas ictales tienen más amplitud (mediana 583 µV contra 203 µV),
pero las distribuciones **se solapan demasiado como para decidir con un umbral**: fijándolo en el percentil 95
de las interictales (627 µV), es decir aceptando un 5 % de falsos positivos, se detecta apenas el 34 % de las
ventanas ictales. Hace falta la estructura tiempo-frecuencia, que es lo que aporta la CNN.

### 7. Los cinco sets de Bonn
![Bonn](figuras/07_bonn_sets.png)

Un segmento de cada set, en la misma escala vertical dentro de cada panel. La progresión de sano (Z, O) a
interictal (N, F) a crisis (S) se ve a simple vista: el set S llega a ±1.765 µV, casi diez veces la amplitud
de los sets sanos. Por eso la etapa 1 alcanza una separación casi perfecta en Bonn, y por eso Bonn **no** es
representativo de la dificultad clínica: en CHB-MIT la crisis no se ve así de clara.

### 8. Conclusión: los modelos, a nivel conceptual
![Conclusión](figuras/08_conclusion_modelos.png)

Cuadro comparativo de los modelos, mirándolos **como modelos** y no por el problema de la epilepsia. La primera
fila da la idea clave de cada uno en una frase, y de ahí para abajo vienen las propiedades: qué aprende, qué
ejemplos pesan, qué función optimiza, si esa función es convexa, cómo se resuelve, cuántos parámetros tiene y
qué tan interpretable es.

La división no es "clásicos contra red": es **convexo contra no convexo**. La logística, la SVM lineal y la SVM
RBF tienen pérdida convexa, así que su entrenamiento tiene un único mínimo y está garantizado que se llega a
él; dos corridas dan exactamente lo mismo. La CNN no: su pérdida tiene muchos mínimos locales, el resultado
depende de la inicialización y del optimizador, y por eso elegir el optimizador **es parte de ajustar el
modelo** (de ahí la comparación de 6 optimizadores con 5 semillas de la etapa 4).

La SVM RBF es la que mejor muestra que *convexo* no significa *frontera recta*: traza una frontera curva y aun
así su optimización sigue siendo convexa, porque el truco del kernel la mantiene como un programa cuadrático.
Lo que rompe la convexidad es la capa oculta, no la curva ni la convolución. Para que eso se vea, el cuadro
incluye además el **perceptrón multicapa (MLP)**, que **no se entrenó en este TP**: está marcado como tal y
sirve de punto de comparación, porque ya es no convexo sin tener una sola convolución.

A cambio de esa inestabilidad, la CNN es la única que no necesita que le den los atributos: los aprende sola
del espectrograma. Los otros trabajan sobre atributos que hay que diseñar a mano.

La mitad de abajo responde **«¿cuál es el mejor?»** con los resultados medidos sobre el conjunto de prueba de
CHB-MIT, y la respuesta es que **ninguno gana en todo**: la logística gana en AUC (0,934 contra 0,872), la CNN
detecta 4 crisis más (11/14 contra 7/14) y avisa en menos de la mitad de tiempo (11 s contra 26 s), y la SVM
lineal es la que menos falsas alarmas produce (1,00 por hora). El AUC mide ventanas sueltas; al paciente le
importan los eventos. Para monitoreo clínico la CNN es la mejor; para ordenar ventanas, no.

El último gráfico es la prueba empírica de la no convexidad: cada barra es el rango de AUC de prueba de 5
semillas con los **mismos** hiperparámetros. La CNN se mueve varios puntos solo por la semilla (AdamW: 0,873 a
0,960); la logística y la SVM son dos puntos sin dispersión, porque su resultado no depende del arranque.
También se ve que AdamW se eligió por validación, donde los 6 optimizadores empataban, y que en prueba SGD
promedió 0,976 contra 0,923 de AdamW.

Se genera aparte de las anteriores, porque no depende de los datos crudos:

```powershell
.\.venv\Scripts\python scripts\generar_conclusion.py .
```

## Las tablas

En `tablas/` (CSV, codificados en UTF-8 con BOM para que Excel los abra bien):

| Archivo | Contenido |
|---|---|
| `resumen_por_paciente.csv` | horas, ventanas, ventanas ictales, crisis y conjunto de cada paciente |
| `resumen_por_conjunto.csv` | totales por conjunto y el ratio de desbalance |
| `crisis_anotadas.csv` | las 34 crisis: paciente, archivo, inicio, fin, duración y conjunto |
| `resumen_bonn.csv` | los 5 sets de Bonn: descripción, segmentos, muestras y amplitud máxima |

## Cómo se procesó CHB-MIT

Resumen de `scripts/preprocesar_chbmit.py`, que es donde está el detalle:

1. **Selección de canales**: 18 del montaje bipolar doble banana. El canal 23 repite T8-P8 y se descarta.
2. **Filtrado**: Butterworth de orden 4, pasabanda 0,5-40 Hz, aplicado hacia adelante y hacia atrás
   (`sosfiltfilt`) para no introducir desfasaje.
3. **Ventaneo**: ventanas de 4 s sin solapamiento (1.024 muestras a 256 Hz).
4. **Etiquetado**: `ictal = 1` si la ventana cae entera dentro de una crisis anotada; `borde = 1` si la toca
   solo en parte.
5. **STFT**: ventanas de 1 s con 50 % de solapamiento → 7 cuadros, recortados a 1-40 Hz, en log₁₀.
6. **Potencia por banda**: delta (0,5-4), theta (4-8), alfa (8-13), beta (13-30), gamma (30-40,5 Hz).

Las anotaciones de crisis salen de los archivos `*-summary.txt` que PhysioNet distribuye con cada paciente;
son las marcas de los neurólogos del Boston Children's Hospital, no una detección automática.

## Procedencia

- **Bonn**: Andrzejak et al. (2001), *Phys. Rev. E* 64, 061907. Descarga manual desde la página del grupo de
  Lehnertz (Universidad de Bonn).
- **CHB-MIT**: PhysioNet, licencia ODC-By 1.0. Shoeb (2009); Goldberger et al. (2000); Guttag (2010),
  doi:10.13026/C2K01R. Se baja con `scripts/descargar_chbmit.py`, que verifica SHA256 de cada archivo.

Los datos no se versionan en el repositorio por tamaño (8,8 GB). Las figuras y tablas de esta carpeta, sí.

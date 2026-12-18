# Feedback recibido y trabajo futuro

Registro de las devoluciones sobre el TP y de cómo se incorporan al trabajo.

---

## Agradecimiento

Quiero dejar asentado mi agradecimiento al profesor **Marcelo** por el seguimiento y por la devolución sobre
este trabajo.

Su comentario sobre el desbalance de clases apunta justo al punto más débil del TP, y lo hace de la forma más
útil posible: no señalando el problema, que yo ya había medido, sino proponiendo un camino concreto para
atacarlo. Es el tipo de observación que cambia el rumbo de un trabajo, porque mueve la discusión desde
*"las clases están desbalanceadas, por eso la exactitud no sirve"* —que es una constatación— hacia
*"qué se puede hacer para que el modelo aprenda mejor la clase minoritaria"*, que es una línea de trabajo.

Agradezco también el enfoque general de la cursada, que insistió en entender por qué funciona cada método
antes de aplicarlo. Esa exigencia es la razón de que este TP tenga una verificación numérica de la convexidad
y una comparación sistemática de optimizadores, en vez de limitarse a reportar una métrica final. El resultado
más interesante del trabajo —que el AUC premia a un modelo que detecta menos crisis— apareció precisamente
por mirar los resultados con ese criterio.

Muchas gracias por el tiempo dedicado y por la calidad de la devolución.

---

## Devolución: *data augmentation* para el desbalance de clases

**Qué se propuso.** Aplicar técnicas de aumento de datos (*data augmentation*) para generar ejemplos
sintéticos de la clase minoritaria, equilibrar los conjuntos de entrenamiento y obtener así una matriz de
confusión sustancialmente mejor.

**Por qué aplica a este trabajo.** El desbalance es la característica dominante de CHB-MIT y está documentado
en [`docs/README.md`](docs/README.md) y en la figura
[`02_desbalance_de_clases.png`](docs/figuras/02_desbalance_de_clases.png):

- Solo el **0,355 %** de las ventanas es ictal: una de cada 211 a 394 según el conjunto.
- Las 34 crisis aportan unas **21 ventanas ictales por evento**, con una mediana de 73 s de duración.
- Un clasificador que responda siempre "no hay crisis" alcanza el 99,6 % de exactitud sin ninguna utilidad.

El TP mitigó esto con `class_weight="balanced"` en los modelos convexos y con un ponderado de la clase
positiva en la CNN, pero **no generó datos sintéticos**. Es una vía que quedó sin explorar.

**Cómo se abordaría.** Hay tres familias aplicables a EEG, de menor a mayor compromiso:

1. **Transformaciones sobre la señal cruda**, que preservan la fisiología del evento: desplazamiento temporal
   de la ventana dentro de la crisis, reescalado de amplitud, inyección de ruido gaussiano, inversión de
   polaridad y permutación de canales dentro del mismo hemisferio.
2. **Aumento sobre el espectrograma**, que es la entrada real de la CNN: enmascarado de bandas de frecuencia y
   de tramos temporales (*SpecAugment*), y mezcla convexa de ejemplos (*mixup*).
3. **Generación de ejemplos sintéticos**: SMOTE y sus variantes sobre el vector de atributos para los modelos
   convexos, o modelos generativos (GAN, difusión) sobre el espectrograma para la CNN.

**Qué cuidados exige.** Para que la conclusión siga siendo válida, el aumento tiene que aplicarse
**solo al conjunto de entrenamiento**, nunca a validación ni a prueba. De lo contrario, las ventanas
sintéticas derivadas de una misma crisis se reparten entre conjuntos y las métricas quedan infladas. Es el
mismo riesgo que motivó la partición por paciente de este TP: el aumento no debe reintroducir por la ventana
la fuga de información que la partición cerró por la puerta.

**Qué métricas habría que mirar.** La matriz de confusión por ventana mejoraría casi con seguridad, pero el
hallazgo central de este trabajo es que esa métrica no es la que importa. La evaluación tendría que confirmar
que la mejora se traslada a las **métricas por evento**: crisis detectadas sobre 14, falsas alarmas por hora y
latencia de aviso. Un aumento que suba la sensibilidad por ventana pero no detecte ninguna crisis adicional no
constituye una mejora clínica.

**Estado.** Pendiente. No se ejecutó ningún experimento de aumento de datos en esta entrega; queda registrado
como la línea de trabajo futuro de mayor prioridad.

---

## Otras líneas de trabajo futuro

Ya señaladas en las limitaciones del paper, se mantienen vigentes:

- **Validación cruzada por paciente** (*leave-one-patient-out*) para la CNN, en lugar de una partición fija.
  La evaluación actual descansa en 2 pacientes y 14 crisis.
- **Más pacientes.** CHB-MIT tiene 23 sujetos disponibles; este TP usó 6 por restricciones de cómputo.
- **Un conjunto de validación más amplio.** Con un solo paciente (chb01) la validación quedó saturada y no
  permitió discriminar entre optimizadores: los seis empataron en torno a 0,998 de AUC, lo que volvió la
  elección de AdamW prácticamente arbitraria. Es la causa directa de que el modelo final cayera cerca del
  piso de su propia distribución por semilla.
- **Calibración del umbral en línea**, que se adapte al paciente a medida que avanza el registro.

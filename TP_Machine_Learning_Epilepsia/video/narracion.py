"""Guion, voz en off (edge-tts, es-AR) y subtítulos ASS del video.

Cada escena tiene una lista de (inicio, texto). inicio=None encadena la frase después de la anterior; un número fija
el segundo dentro de la escena (en los casos en vivo la voz tiene que coincidir con la crisis y la alarma).
"""
import asyncio
import hashlib
import subprocess
import tempfile
from pathlib import Path

import numpy as np

VOZ, VELOCIDAD = "es-AR-TomasNeural", "+12%"
SR = 44100
INICIO, PAUSA, COLA = 0.7, 0.35, 0.9
CACHE = Path(tempfile.gettempdir()) / "opencode" / "tts_cache"

GUION = {
    "portada": [
        (0.8, "¿Puede una red neuronal detectar una crisis epiléptica en tiempo real?")],
    "datos": [
        (None, "Usamos dos bases públicas: Bonn, con 500 segmentos de EEG, y CHB-MIT, de PhysioNet, "
               "con 222 horas de 6 chicos y 34 crisis."),
        (None, "Las crisis son apenas el 0,4 % del tiempo."),
        (None, "Entrenamos con 3 pacientes, validamos con 1 y probamos con 2 que la red nunca vio.")],
    "sano": [
        (None, "En Bonn, la crisis tiene 7 veces más amplitud y un ritmo de 4 a 8 Hz.")],
    "modelo": [
        (None, "Cada 4 segundos, la STFT convierte 18 canales en un tensor de 18 por 40 frecuencias por 7 instantes."),
        (None, "Calibramos restando la mediana de cada paciente."),
        (None, "La CNN tiene tres bloques convolucionales y 64.481 parámetros.")],
    "entrenamiento": [
        (None, "Entrenamos con entropía cruzada binaria y lotes de 1 crisis cada 10 ventanas normales."),
        (None, "Como la pérdida no es convexa, comparamos 6 optimizadores con 5 semillas: 62 corridas."),
        (None, "El protocolo eligió AdamW antes de mirar la prueba.")],
    "caso1": [
        (1.0, "Caso 1: un paciente de prueba, en tiempo real."),
        (5.0, "Cada 4 segundos la red da un puntaje. El umbral es 22."),
        (12.5, "Empieza la crisis y el espectro cambia."),
        (22.3, "Alarma, 10 segundos después.")],
    "caso2": [
        (1.0, "Caso 2: acá no hay crisis."),
        (8.5, "Un movimiento genera picos de 2.000 microvoltios."),
        (13.0, "La red mira la forma, no la amplitud: no hay falsa alarma.")],
    "caso3": [
        (1.0, "Caso 3: una crisis real."),
        (9.0, "La crisis avanza y el puntaje no se mueve."),
        (14.0, "Es uno de sus 3 errores: una forma que no vio en entrenamiento.")],
    "roc": [
        (None, "Por AUC gana la logística calibrada: 0,93 contra 0,87."),
        (None, "Pero con 1 falso positivo cada 1.000 ventanas, la red detecta el 54 % y la logística el 2 %.")],
    "matriz": [
        (None, "Con el umbral de validación, la especificidad es 99,6 %."),
        (None, "Por evento: 11 de 14 crisis y 1,36 falsas alarmas por hora.")],
    "comparativa": [
        (None, "Contra los modelos convexos: 11 crisis contra 7, con la mitad de latencia."),
        (None, "Una red chica ya puede asistir al monitoreo de la epilepsia.")],
    # Los tiempos coinciden con AnexoDatos.ENTRADAS: cada frase entra con su figura.
    "anexo": [
        (0.7, "Los 6 pacientes van a tres grupos que nunca se mezclan."),
        (4.5, "Una de cada 300 ventanas tiene crisis."),
        (8.0, "La crisis en el EEG crudo: 40 segundos dentro de una hora."),
        (12.4, "Lo que ve la red: la potencia sube cerca de los 10 Hz."),
        (16.4, "Las 34 crisis duran 73 segundos de mediana."),
        (20.5, "Con un umbral de amplitud solo se detecta el 34 %."),
        (25.0, "En Bonn la crisis es diez veces más grande que el EEG sano.")],
}


# Cómo se pronuncian las siglas (el subtítulo conserva la forma escrita).
PRONUNCIACION = [("CHB-MIT", "C H B MIT"), ("EEG", "E E G"), ("AUC", "A U C"), ("STFT", "S T F T"),
                 ("La CNN", "La red convolucional"), ("SGD", "S G D"), ("RMSprop", "RMS prop"),
                 ("AdamW", "Adam W"), ("Neyman-Pearson", "Neyman Pearson"), (" Hz", " hertz"),
                 ("ROC", "roc"), ("PhysioNet", "Physio Net")]


def hablado(texto):
    for a, b in PRONUNCIACION:
        texto = texto.replace(a, b)
    return texto


def sintetizar(texto):
    """Audio mono float32 a SR de una frase, con caché en disco."""
    import edge_tts
    CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(f"{VOZ}|{VELOCIDAD}|{texto}".encode()).hexdigest()[:16]
    mp3 = CACHE / f"{h}.mp3"
    if not mp3.exists():
        asyncio.run(edge_tts.Communicate(hablado(texto), VOZ, rate=VELOCIDAD).save(str(mp3)))
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def preparar(escena):
    """Sintetiza el guion de la escena, ubica cada frase y alarga la escena si hace falta (salvo dur_fija)."""
    escena.voz = []
    fin = 0.0
    for inicio, texto in GUION.get(escena.clave, []):
        audio = sintetizar(texto)
        t = INICIO if inicio is None and not escena.voz else (fin + PAUSA if inicio is None else inicio)
        if t < fin + 0.15:
            print(f"  aviso: '{texto[:40]}' se superpone ({t:.1f} < {fin:.1f}), se corre", flush=True)
            t = fin + 0.15
        fin = t + len(audio) / SR
        escena.voz.append((t, fin, texto, audio))
    if escena.voz:
        if getattr(escena, "dur_fija", False):
            if fin > escena.dur:
                print(f"  aviso: la voz de {escena.clave} termina en {fin:.1f} s y la escena dura {escena.dur:.1f}")
        else:
            escena.dur = max(escena.dur, fin + COLA)

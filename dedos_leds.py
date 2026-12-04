# Librerías
import sys
import time

import cv2
import numpy as np
import pygame
import serial
from cvzone.HandTrackingModule import HandDetector

# Configuración general
PUERTO = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
CAMARA = 0
FRAMES_ESTABLES = 3
LATIDO_S = 0.5

# Datos de dedos, notas y colores (BGR)
DEDOS = ["Pulgar", "Indice", "Medio", "Anular", "Menique"]
NOTAS = [("DO", 261.63), ("RE", 293.66), ("MI", 329.63), ("FA", 349.23), ("SOL", 392.00)]
COLORES = [(0, 200, 255), (0, 255, 0), (255, 200, 0), (255, 0, 255), (0, 0, 255)]


# Generación de tonos musicales
def crear_tono(freq, dur=0.45, vol=0.35, sr=44100):
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    onda = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)
    envolvente = np.minimum(1.0, t / 0.01) * np.exp(-4 * t)
    datos = (onda / 1.3 * envolvente * vol * 32767).astype(np.int16)
    estereo = np.ascontiguousarray(np.column_stack([datos, datos]))
    return pygame.sndarray.make_sound(estereo)


# Envío de estado de dedos al Arduino
def enviar(arduino, dedos):
    arduino.write(("".join(str(d) for d in dedos) + "\n").encode())


# Lectura no bloqueante de mensajes del Arduino
pendiente = b""

def leer_arduino(arduino):
    global pendiente
    if arduino.in_waiting:
        pendiente += arduino.read(arduino.in_waiting)
        *lineas, pendiente = pendiente.split(b"\n")
        for l in lineas:
            texto = l.decode(errors="ignore").strip()
            if texto:
                print(f"[Arduino] {texto}", flush=True)


# Programa principal
def main():
    # Inicialización de audio
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.mixer.init()
    pygame.mixer.set_num_channels(10)
    sonidos = [crear_tono(f) for _, f in NOTAS]

    # Conexión con Arduino
    try:
        arduino = serial.Serial(PUERTO, 9600, timeout=1)
    except serial.SerialException as e:
        print(f"No pude abrir {PUERTO}: {e}")
        print("Revisa el puerto (ls /dev/ttyACM* /dev/ttyUSB*), que el Monitor Serie del IDE esté cerrado")
        print("y que tu usuario esté en el grupo uucp.")
        return
    time.sleep(2)
    leer_arduino(arduino)

    # Inicialización de cámara y detector de manos
    cam = cv2.VideoCapture(CAMARA)
    if not cam.isOpened():
        print("No pude abrir la cámara. Prueba cambiando CAMARA a 1 o 2.")
        arduino.close()
        return
    detector = HandDetector(detectionCon=0.8, maxHands=1)

    # Variables de estado y envío inicial
    aplicado = [0] * 5
    candidato, repeticiones = [0] * 5, 0
    enviar(arduino, aplicado)
    t_envio = time.time()

    try:
        # Bucle principal de captura y control
        while True:
            # Lectura de cámara y detección de mano
            ok, frame = cam.read()
            if not ok:
                print("La cámara dejó de enviar imagen.")
                break
            frame = cv2.flip(frame, 1)

            manos, frame = detector.findHands(frame)
            lectura = detector.fingersUp(manos[0]) if manos else [0] * 5

            # Filtro de estabilidad de frames
            if lectura == candidato:
                repeticiones += 1
            else:
                candidato, repeticiones = lectura, 1

            # Reproducción de notas y envío de cambios al Arduino
            if repeticiones >= FRAMES_ESTABLES and candidato != aplicado:
                for i in range(5):
                    if candidato[i] == 1 and aplicado[i] == 0:
                        sonidos[i].play()
                enviar(arduino, candidato)
                aplicado = list(candidato)
                t_envio = time.time()

            # Latido periódico para mantener conexión activa
            if time.time() - t_envio >= LATIDO_S:
                enviar(arduino, aplicado)
                t_envio = time.time()

            # Recepción de respuestas del Arduino
            leer_arduino(arduino)

            # Interfaz visual en pantalla
            cv2.rectangle(frame, (10, 10), (330, 60), (30, 30, 30), -1)
            cv2.putText(frame, f"Dedos: {sum(aplicado)}", (20, 47),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2)
            for i, (nota, _) in enumerate(NOTAS):
                x = 20 + i * 110
                encendido = aplicado[i] == 1
                cv2.circle(frame, (x + 20, frame.shape[0] - 60), 18,
                           COLORES[i] if encendido else (80, 80, 80), -1)
                cv2.putText(frame, nota, (x, frame.shape[0] - 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                            (255, 255, 255) if encendido else (150, 150, 150), 2)
            cv2.imshow("Dedos -> LEDs (q para salir)", frame)

            # Tecla de salida
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        # Cierre seguro de recursos
        enviar(arduino, [0] * 5)
        time.sleep(0.1)
        arduino.close()
        cam.release()
        cv2.destroyAllWindows()
        pygame.mixer.quit()


# Punto de entrada
if __name__ == "__main__":
    main()
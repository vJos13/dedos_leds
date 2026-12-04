//Pines
const uint8_t NUM_LEDS = 5;
const uint8_t PIN_LED[NUM_LEDS] = {8, 9, 10, 11, 12};

//Estados
enum Estado { ESPERA, ACTIVO, SEGURO };
const char *const NOMBRE_ESTADO[] = {"ESPERA", "ACTIVO", "SEGURO"};
Estado estado = ESPERA;

//Tiempos
const unsigned long TIMEOUT_MS = 3000;
const unsigned long PARPADEO_MS = 500;
unsigned long tUltimoMensaje = 0;
unsigned long tParpadeo = 0;
bool parpadeoEncendido = false;

//Mensaje que va llegando
char linea[NUM_LEDS];
uint8_t n = 0;
bool valida = true;

//Funciones de los Leds
void aplicar() {
  for (uint8_t i = 0; i < NUM_LEDS; i++) {
    digitalWrite(PIN_LED[i], linea[i] == '1' ? HIGH : LOW);
  }
}

void todos(bool encendido) {
  for (uint8_t i = 0; i < NUM_LEDS; i++) {
    digitalWrite(PIN_LED[i], encendido ? HIGH : LOW);
  }
}

bool hayDedos() {
  for (uint8_t i = 0; i < NUM_LEDS; i++) {
    if (linea[i] == '1') return true;
  }
  return false;
}

//Cambio de estado
void cambiarEstado(Estado nuevo) {
  if (nuevo == estado) return;
  estado = nuevo;
  if (estado == SEGURO) {
    todos(false);
    parpadeoEncendido = false;
    tParpadeo = millis();
  }
  Serial.print(F("Estado: "));
  Serial.println(NOMBRE_ESTADO[estado]);
}

//Lectura del Puerto Serie
bool leerMensaje() {
  bool completo = false;
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (valida && n == NUM_LEDS) completo = true;
      n = 0;
      valida = true;
    } else if ((c == '0' || c == '1') && n < NUM_LEDS) {
      linea[n++] = c;
    } else {
      valida = false;
    }
  }
  return completo;
}

//Setup() - Al encender
void setup() {
  Serial.begin(9600);
  for (uint8_t i = 0; i < NUM_LEDS; i++) {
    pinMode(PIN_LED[i], OUTPUT);
  }
  for (uint8_t i = 0; i < NUM_LEDS; i++) {
    digitalWrite(PIN_LED[i], HIGH);
    delay(150);
    digitalWrite(PIN_LED[i], LOW);
  }
  Serial.println(F("Listo. Envia 5 digitos, por ejemplo 10110"));
  Serial.println(F("Estado: ESPERA"));
  tUltimoMensaje = millis();
}

//Loop - se repite sin parar y sin delay
void loop() {
  if (leerMensaje()) {
    tUltimoMensaje = millis();
    aplicar();
    if (hayDedos()) {
      cambiarEstado(ACTIVO);
    } else {
      cambiarEstado(ESPERA);
    }
  }

  //Lo que hace cada estado mientras no llegan mensajes
  switch (estado) {
    case ESPERA:
    case ACTIVO:
      if (millis() - tUltimoMensaje >= TIMEOUT_MS) {
        cambiarEstado(SEGURO);
      }
      break;

    case SEGURO:
      if (millis() - tParpadeo >= PARPADEO_MS) {
        tParpadeo = millis();
        parpadeoEncendido = !parpadeoEncendido;
        todos(parpadeoEncendido);
      }
      break;
  }
}
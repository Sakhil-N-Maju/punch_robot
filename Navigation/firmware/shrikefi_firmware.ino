/*
 * ShrikeFi (ESP32S3) firmware stub -- the receiving end of
 * Navigation/motion_protocol.py's serial link.
 *
 * *** UNVERIFIED. Written against the protocol spec and the ESP32S3's
 * *** documented Arduino-core API only -- there is no ShrikeFi board, no
 * *** motor driver, and no FPGA in hand to compile or flash this against.
 * *** Treat this as a structured starting point, not working firmware.
 * *** See Navigation/README.md "What could not be verified here" for the
 * *** full list of what's unconfirmed.
 *
 * What this is responsible for (see motion_protocol.py's docstring for the
 * full protocol and the reasoning behind the dead-man's-switch design):
 *
 *   1. Read newline-delimited JSON commands from AXON over USB serial.
 *   2. Track the time of the last valid `cmd_vel`. If more than
 *      COMMAND_TIMEOUT_MS passes without one, zero the motors and hold --
 *      regardless of the last commanded velocity, and regardless of
 *      whether AXON is still connected at all. THIS is the actual safety
 *      property; everything else here is bookkeeping around it.
 *   3. Honor `estop` immediately (zero motors, latch, ignore further
 *      cmd_vel until `clear_estop`) and `clear_estop`.
 *   4. Optionally emit a `status` line periodically (best-effort telemetry
 *      -- AXON's dead-man's-switch enforcement does not depend on this).
 *
 * What this deliberately does NOT attempt, because the answer isn't known
 * yet (see Architecture/ARCHITECTURE.md and README "What could not be
 * verified here"):
 *   - How velocity commands actually reach motors: no motor driver
 *     library, no PWM/UART-to-driver wiring, no wheel encoder feedback.
 *     `applyMotorCommand()` below is a stub to fill in once the drivetrain
 *     and motor driver are chosen.
 *   - What the FPGA half of ShrikeFi (per ARCHITECTURE.md) is actually
 *     for -- motor control timing, encoder quadrature decoding, something
 *     else entirely -- is undecided; nothing here talks to it.
 *   - JSON parsing uses a minimal hand-rolled reader for exactly this
 *     protocol's three message shapes, to avoid pulling in ArduinoJson (or
 *     any library) for a firmware stub nobody can build-test yet. Replace
 *     with a real JSON library once this is being actively developed
 *     against hardware -- the hand-rolled parser trades robustness for
 *     zero dependencies, which is the wrong trade for real firmware.
 */

#include <Arduino.h>

static const unsigned long COMMAND_TIMEOUT_MS = 500;   // must match/be >= Config.command_timeout_s on the AXON side
static const unsigned long STATUS_INTERVAL_MS = 1000;

static unsigned long lastCommandAtMs = 0;
static bool haveEverReceivedCommand = false;
static bool estopped = false;
static float currentLinear = 0.0f;
static float currentAngular = 0.0f;
static unsigned long lastStatusAtMs = 0;
static char lineBuf[256];
static size_t lineLen = 0;

// --- motor interface: STUB, see file header ---------------------------
void applyMotorCommand(float linearMps, float angularRps) {
  // TODO once a drivetrain + motor driver are chosen: convert
  // (linearMps, angularRps) into whatever the actual driver expects
  // (e.g. per-wheel PWM duty cycles for a differential drive). Left empty
  // rather than guessing at a wrong interface.
  (void)linearMps;
  (void)angularRps;
}

void stopMotorsNow() {
  currentLinear = 0.0f;
  currentAngular = 0.0f;
  applyMotorCommand(0.0f, 0.0f);
}

// --- minimal line-oriented JSON field extraction -----------------------
// Only handles exactly the flat, single-level objects motion_protocol.py
// emits -- not a general JSON parser. Returns true and fills `out` if
// `key` is present as a JSON string value; see extractNumber for numbers.
bool extractString(const char *json, const char *key, char *out, size_t outLen) {
  String needle = String("\"") + key + "\":\"";
  const char *p = strstr(json, needle.c_str());
  if (!p) return false;
  p += needle.length();
  size_t i = 0;
  while (*p && *p != '"' && i + 1 < outLen) {
    out[i++] = *p++;
  }
  out[i] = '\0';
  return true;
}

bool extractNumber(const char *json, const char *key, double *out) {
  String needle = String("\"") + key + "\":";
  const char *p = strstr(json, needle.c_str());
  if (!p) return false;
  p += needle.length();
  char *end = nullptr;
  double v = strtod(p, &end);
  if (end == p) return false;
  *out = v;
  return true;
}

void sendStatus() {
  Serial.print("{\"type\":\"status\",\"estopped\":");
  Serial.print(estopped ? "true" : "false");
  Serial.print(",\"uptime_ms\":");
  Serial.print(millis());
  Serial.print(",\"battery_v\":null}\n");  // TODO: real battery ADC read once hardware exists
}

void handleLine(const char *line) {
  char type[32];
  if (!extractString(line, "type", type, sizeof(type))) {
    return;  // malformed -- drop, don't crash the link over one bad line
  }

  if (strcmp(type, "cmd_vel") == 0) {
    double linear = 0.0, angular = 0.0;
    if (!extractNumber(line, "linear_mps", &linear)) return;
    if (!extractNumber(line, "angular_rps", &angular)) return;
    lastCommandAtMs = millis();
    haveEverReceivedCommand = true;
    if (!estopped) {
      currentLinear = (float)linear;
      currentAngular = (float)angular;
      applyMotorCommand(currentLinear, currentAngular);
    }
  } else if (strcmp(type, "estop") == 0) {
    estopped = true;
    stopMotorsNow();
  } else if (strcmp(type, "clear_estop") == 0) {
    estopped = false;
  }
  // "status" messages are AXON<-ShrikeFi, not the other direction --
  // nothing to do if one somehow arrives here.
}

void setup() {
  Serial.begin(115200);  // must match Config.serial_baud
  lastCommandAtMs = millis();
}

void loop() {
  // 1. Read whatever's available, line by line.
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      lineBuf[lineLen] = '\0';
      if (lineLen > 0) {
        handleLine(lineBuf);
      }
      lineLen = 0;
    } else if (c != '\r' && lineLen + 1 < sizeof(lineBuf)) {
      lineBuf[lineLen++] = c;
    }
    // a line longer than lineBuf is silently truncated -- acceptable here
    // since every real message is short; a real implementation should
    // probably reset lineLen and drop the whole line instead.
  }

  // 2. Dead-man's switch: this is the actual safety mechanism, not step 1.
  unsigned long now = millis();
  if (haveEverReceivedCommand && (now - lastCommandAtMs > COMMAND_TIMEOUT_MS)) {
    if (currentLinear != 0.0f || currentAngular != 0.0f) {
      stopMotorsNow();
    }
  }

  // 3. Best-effort telemetry.
  if (now - lastStatusAtMs >= STATUS_INTERVAL_MS) {
    sendStatus();
    lastStatusAtMs = now;
  }
}

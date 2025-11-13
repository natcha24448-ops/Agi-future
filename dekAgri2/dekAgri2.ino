#include <Wire.h>
#include <LiquidCrystal_I2C.h>

LiquidCrystal_I2C lcd(0x27, 16, 2); // change 0x27 -> 0x3F if your module uses 0x3F

const int valves[] = {7, 8, 9, 10}; // L1,L2,R1,R2
const int NVALVES = 4;

const int startBtn = 2;
const int stopBtn = 3;

const bool ACTIVE_LOW = true; // true for common relay modules (LOW = activate)
const unsigned long HEARTBEAT_TIMEOUT = 3000; // ms: safety timeout if no HB
const unsigned long MAX_SPRAY_MS = 120000; // limit spray duration (ms)

bool spraying = false;
unsigned long sprayEndAt = 0;
char currentMask[5] = "0000";

bool systemEnabled = false;
unsigned long lastHeartbeat = 0;

void write_valve_pin(int pin, bool on) {
  if (ACTIVE_LOW) digitalWrite(pin, on ? LOW : HIGH);
  else digitalWrite(pin, on ? HIGH : LOW);
}

void set_mask(const char *mask) {
  for (int i = 0; i < NVALVES; ++i) {
    bool on = (mask[i] == '1');
    write_valve_pin(valves[i], on);
    currentMask[i] = mask[i];
  }
  currentMask[4] = '\0';
}

void all_off() {
  for (int i = 0; i < NVALVES; ++i) write_valve_pin(valves[i], false);
  spraying = false;
}

void setup() {
  Serial.begin(115200); // change to 9600 if you prefer and set Serial Monitor same
  // pins
  for (int i = 0; i < NVALVES; ++i) {
    pinMode(valves[i], OUTPUT);
    write_valve_pin(valves[i], false); // ensure OFF
  }

  pinMode(startBtn, INPUT_PULLUP);
  pinMode(stopBtn, INPUT_PULLUP);

  // LCD
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0,0);
  lcd.print("Sprayer Ready");
  lcd.setCursor(0,1);
  lcd.print("Press Green Start");

  lastHeartbeat = millis();
}

void loop() {
  // --- Buttons (hardware start/stop)
  if (digitalRead(startBtn) == LOW) { // pressed (active low)
    systemEnabled = true;
    lcd.clear(); lcd.setCursor(0,0); lcd.print("System: RUNNING");
    Serial.println("BTN_START");
    delay(250); // debounce
  }
  if (digitalRead(stopBtn) == LOW) {
    systemEnabled = false;
    all_off();
    lcd.clear(); lcd.setCursor(0,0); lcd.print("System: STOPPED");
    Serial.println("BTN_STOP");
    delay(250);
  }

  if (!systemEnabled) {
    // do not process serial commands for spraying unless you want to allow remote start
    // but we will still parse HB so heartbeat keeps working
  }

  // --- Serial read (non-blocking)
  static char buf[128];
  if (Serial.available()) {
    size_t len = Serial.readBytesUntil('\n', buf, sizeof(buf)-1);
    if (len > 0) {
      if (buf[len-1] == '\r') { buf[len-1] = '\0'; len--; }
      else buf[len] = '\0';

      // HEARTBEAT
      if (strncmp(buf, "HB", 2) == 0) {
        lastHeartbeat = millis();
        Serial.println("HB_ACK");
      }
      // MASKxxxx
      else if (strncmp(buf, "MASK", 4) == 0) {
        const char *mask = buf + 4;
        bool ok = true;
        for (int i=0;i<NVALVES;i++) if (!(mask[i]=='0' || mask[i]=='1')) ok = false;
        if (ok) {
          if (systemEnabled) {
            set_mask(mask);
            Serial.print("ACK MASK "); Serial.println(mask);
            lcd.clear(); lcd.print("MASK: "); lcd.print(mask);
          } else {
            Serial.println("ERR NOT_ENABLED");
          }
        } else {
          Serial.println("ERR BAD_MASK");
        }
      }
      // SPRAYxxxx DDDD
      else if (strncmp(buf, "SPRAY", 5) == 0) {
        char mask[5] = "0000";
        int duration = 0;
        if (sscanf(buf+5, "%4s %d", mask, &duration) == 2) {
          bool ok = true;
          for (int i=0;i<NVALVES;i++) if (!(mask[i]=='0' || mask[i]=='1')) ok = false;
          if (ok && duration > 0 && duration <= (int)MAX_SPRAY_MS) {
            if (systemEnabled) {
              set_mask(mask);
              spraying = true;
              sprayEndAt = millis() + (unsigned long) duration;
              Serial.print("ACK SPRAY "); Serial.print(mask); Serial.print(" "); Serial.println(duration);
              lcd.clear(); lcd.print("SPRAY: "); lcd.print(mask);
              lcd.setCursor(0,1); lcd.print(duration); lcd.print(" ms");
            } else {
              Serial.println("ERR NOT_ENABLED");
            }
          } else Serial.println("ERR BAD_SPRAY_PARAMS");
        } else Serial.println("ERR SPRAY_PARSE");
      }
      // legacy 2-char e.g., "10"
      else if (len == 2 && ((buf[0]=='0'||buf[0]=='1') && (buf[1]=='0'||buf[1]=='1'))) {
        char mask2[5] = "0000";
        mask2[0] = buf[0];
        mask2[1] = buf[1];
        if (systemEnabled) {
          set_mask(mask2);
          Serial.print("ACK LEGACY "); Serial.println(mask2);
          lcd.clear(); lcd.print("LEGACY: "); lcd.print(mask2);
        } else {
          Serial.println("ERR NOT_ENABLED");
        }
      }
      else {
        Serial.print("ERR UNKNOWN: "); Serial.println(buf);
      }
    }
  }

  // --- spraying non-blocking finish
  if (spraying && millis() >= sprayEndAt) {
    all_off();
    spraying = false;
    Serial.println("DONE_SPRAY");
    lcd.clear(); lcd.print("DONE SPRAY");
  }

  // --- safety heartbeat
  if (millis() - lastHeartbeat > HEARTBEAT_TIMEOUT) {
    // no heartbeat from controller -> shut valves for safety
    all_off();
  }

  // small delay to reduce CPU
  delay(10);
}

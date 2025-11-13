// Relay Test Code for Arduino Nano
// ใช้ทดสอบการทำงานของรีเลย์ 4 ช่อง (Active LOW)

const int relays[] = {7, 8, 9, 10}; // ขารีเลย์ IN1–IN4
const bool ACTIVE_LOW = false;        // ปรับตามโมดูล (ส่วนใหญ่ = true)
const int N = 4;

void setup() {
  Serial.begin(115200);
  Serial.println("Relay Test Start");
  for (int i = 0; i < N; i++) {
    pinMode(relays[i], OUTPUT);
    digitalWrite(relays[i], ACTIVE_LOW ? HIGH : LOW); // ปิดทุกตัว
  }
}

void loop() {
  for (int i = 0; i < N; i++) {
    Serial.print("Relay "); Serial.print(i + 1); Serial.println(" ON");
    digitalWrite(relays[i], ACTIVE_LOW ? LOW : HIGH);  // เปิดรีเลย์
    delay(1000);                                       // เปิดค้าง 1 วินาที
    Serial.print("Relay "); Serial.print(i + 1); Serial.println(" OFF");
    digitalWrite(relays[i], ACTIVE_LOW ? HIGH : LOW);  // ปิดรีเลย์
    delay(500);                                        // เว้นจังหวะ 0.5 วินาที
  }

  // ทดสอบเปิดพร้อมกันทุกช่อง
  Serial.println("All relays ON");
  for (int i = 0; i < N; i++) digitalWrite(relays[i], ACTIVE_LOW ? LOW : HIGH);
  delay(2000);
  Serial.println("All relays OFF");
  for (int i = 0; i < N; i++) digitalWrite(relays[i], ACTIVE_LOW ? HIGH : LOW);
  delay(2000);
}

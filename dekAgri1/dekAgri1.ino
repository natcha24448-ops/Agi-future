void setup() {
    Serial.begin(115200);  // ต้องตรงกับ Python
    pinMode(7, OUTPUT);    // รีเลย์ซ้าย
    pinMode(8, OUTPUT);    // รีเลย์ขวา
}

void loop() {
    if (Serial.available()) {
        String command = Serial.readStringUntil('\n'); // รับค่าที่ส่งจาก Python

        if (command.length() == 2) { // คำสั่งต้องมี 2 ตัวอักษร "10" หรือ "01" หรือ "11" หรือ "00"
            if (command[0] == '1') {
                digitalWrite(7, HIGH); // เปิดรีเลย์ซ้าย
            } else {
                digitalWrite(7, LOW);  // ปิดรีเลย์ซ้าย
            }

            if (command[1] == '1') {
                digitalWrite(8, HIGH); // เปิดรีเลย์ขวา
            } else {
                digitalWrite(8, LOW);  // ปิดรีเลย์ขวา
            }
            
            Serial.print("รับคำสั่ง: ");
            Serial.println(command);
        }
    }
}
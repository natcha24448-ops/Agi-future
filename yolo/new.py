import serial
import time

# เปลี่ยน COM3 เป็นพอร์ตของ Arduino ที่ใช้งานจริง
arduino = serial.Serial('COM3', 9600, timeout=1)
time.sleep(2)  # รอให้ Arduino พร้อมทำงาน

while True:
    cmd = input("พิมพ์ ON หรือ OFF: ").strip()
    if cmd in ["ON", "OFF"]:
        arduino.write((cmd + "\n").encode())  # ส่งคำสั่งไปยัง Arduino
        print(f"ส่ง: {cmd}")
        time.sleep(1)
        
        while arduino.in_waiting:  # อ่านค่าที่ Arduino ส่งกลับมา
            print("Arduino:", arduino.readline().decode().strip())
    else:
        print("กรุณาพิมพ์ ON หรือ OFF")

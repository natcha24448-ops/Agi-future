import serial
import time
import cv2
from ultralytics import YOLO
import threading

# เชื่อมต่อกับ Arduino Nano ผ่าน USB (Windows ใช้ COM พอร์ต เช่น COM3 หรือ COM4)
try:
    ser = serial.Serial('COM6', 115200, timeout=1)  # เปลี่ยนพอร์ตตามจริง
except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
    exit(1)

time.sleep(2)  # รอให้การเชื่อมต่อเสร็จสิ้น

# โหลดโมเดล YOLOv11 จากไฟล์ .pt
model = YOLO('best.pt')  # เปลี่ยนพาธไฟล์ตามจริง

# กำหนดค่า confidence threshold
conf_threshold = 0.6

# ตัวแปรสำหรับเก็บสถานะการตรวจจับ
person_detected = False

# ตัวแปรสำหรับคำนวณ FPS
fps = 0
frame_count = 0
skip_frame = 5
start_time = time.time()

def process_camera():
    global person_detected, fps, frame_count, start_time

    # เปิดกล้อง
    cap = cv2.VideoCapture("D:yolo/test/IMG_6051.MOV")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # ย่อขนาดภาพสำหรับการประมวลผล
        frame = cv2.resize(frame, (640, 640))

        if frame_count % skip_frame == 0:
            # ตรวจจับวัตถุ
            results = model(frame, conf=conf_threshold)
            person_detected = False

            # ประมวลผลผลลัพธ์
            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = box.conf[0]
                    class_id = int(box.cls[0])

                    if class_id == 0:  # คน (person)
                        color = (0, 0, 255)
                        label = f'Person: {confidence:.2f}'
                        person_detected = True  # อัปเดตสถานะการตรวจจับ
                    else:
                        color = (255, 255, 0)
                        label = f'Other: {confidence:.2f}'

                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness=2)
                    cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        # อัปเดตค่า FPS
        frame_count += 1
        if time.time() - start_time >= 1.0:  # ทุกๆ 1 วินาที
            fps = frame_count
            frame_count = 0
            start_time = time.time()

        # แสดงภาพ
        display_frame(frame)

        # ส่งข้อมูลไปยัง Arduino
        send_data_to_arduino()

    cap.release()

def send_data_to_arduino():
    global person_detected
    if person_detected:
        ser.write(b'1')  # ส่งข้อมูลไปยัง Arduino เมื่อพบคน
        print("ส่งคำสั่ง: พบคน -> Arduino")
    else:
        ser.write(b'0')  # ส่งข้อมูลไปยัง Arduino เมื่อไม่พบคน
        print("ส่งคำสั่ง: ไม่พบคน -> Arduino")
    time.sleep(1.0)  # หน่วงเวลาเพื่อป้องกันการส่งข้อมูลซ้ำซ้อน

def display_frame(frame):
    global fps
    
    # แสดงค่า FPS
    cv2.putText(frame, f"FPS: {fps:.2f}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
    
    # แสดงผลลัพธ์
    cv2.imshow("Person Detection", frame)
    
    # ออกเมื่อกดปุ่ม 'q'
    if cv2.waitKey(1) & 0xFF == ord('q'):
        cv2.destroyAllWindows()
        exit(0)

# สร้างเธรดสำหรับการประมวลผลกล้อง
camera_thread = threading.Thread(target=process_camera)
camera_thread.daemon = True
camera_thread.start()

# รอจนกว่าจะมีการออกจากโปรแกรม
while True:
    time.sleep(1)

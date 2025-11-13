import serial
import time
import cv2
from ultralytics import YOLO
import threading

# กำหนดค่าพอร์ตของ Arduino Nano
try:
    ser = serial.Serial('COM7', 115200, timeout=1)  # เปลี่ยน COM ให้ตรงกับ Arduino
except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
    exit(1)

time.sleep(2)  # รอให้การเชื่อมต่อเสร็จสิ้น

# โหลดโมเดล YOLO
model = YOLO('D:\\yolo\\best.pt')  # เปลี่ยนพาธไฟล์ให้ถูกต้อง

# ตั้งค่า confidence threshold
conf_threshold = 0.6

# ตัวแปรสำหรับเก็บสถานะการตรวจจับ
spray_left = False
spray_right = False

# ใช้วิดีโอแทนการใช้กล้อง
video_path = "D:/yolo/test/IMG_6051.MOV"  # เปลี่ยนพาธให้ถูกต้อง
cap_left = cv2.VideoCapture(0)  # ใช้แทนกล้องซ้าย
cap_right = cv2.VideoCapture(1)  # ใช้แทนกล้องขวา (เปิด 2 ตัวพร้อมกัน)

# ตัวแปรเก็บภาพจากกล้องซ้าย/ขวา
frame_left = None
frame_right = None

# ตัวแปรควบคุมการทำงานของ Threads
running = True

def process_camera(cap, camera_side):
    global spray_left, spray_right, frame_left, frame_right, running

    while running:
        ret, frame = cap.read()
        
        # **ถ้าถึงจุดสิ้นสุดของวิดีโอ ให้เล่นใหม่**
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # รีเซ็ตไปที่เฟรมแรก
            continue

        # ปรับขนาดภาพ
        frame = cv2.resize(frame, (640, 640))

        # กำหนดตำแหน่งเส้นแนวนอน
        line_y1 = 240  # เส้นบน
        line_y2 = 400  # เส้นล่าง

        # วาดเส้นแนวนอน 2 เส้น
        cv2.line(frame, (0, line_y1), (640, line_y1), (0, 255, 255), 2)  # เส้นบน (สีเหลือง)
        cv2.line(frame, (0, line_y2), (640, line_y2), (0, 255, 255), 2)  # เส้นล่าง (สีเหลือง)

        # ตรวจจับวัตถุ
        results = model(frame, conf=conf_threshold)
        spray = False  # ค่าตั้งต้น ไม่ฉีดยา

        # ประมวลผลผลลัพธ์
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                confidence = box.conf[0]
                class_id = int(box.cls[0])

                if class_id == 1:  # Weed (วัชพืช)
                    color = (0, 255, 0)  # สีเขียว
                    label = f"Weed: {confidence:.2f}"

                    # ตรวจสอบว่าวัชพืชอยู่ระหว่างเส้นหรือไม่
                    if line_y1 < y1 and y2 < line_y2:
                        spray = True  # ฉีดยา
                        color = (0, 0, 255)  # สีแดง แสดงว่าพร้อมฉีด
                        label += " (Spraying)"

                else:
                    color = (255, 255, 0)  # สีฟ้า
                    label = f"Other: {confidence:.2f}"

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness=4)
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        # อัปเดตสถานะการฉีดยา
        if camera_side == "left":
            spray_left = spray
            frame_left = frame.copy()
        else:
            spray_right = spray
            frame_right = frame.copy()

        # ส่งข้อมูลไปยัง Arduino
        send_data_to_arduino()

def send_data_to_arduino():
    """
    ฟังก์ชันส่งข้อมูลไปยัง Arduino ควบคุมรีเลย์ซ้าย/ขวา
    """
    global spray_left, spray_right
    command_left = '1' if spray_left else '0'
    command_right = '1' if spray_right else '0'
    
    command = f"{command_left}{command_right}\n"  # ส่งค่ารูปแบบ "10" หรือ "01" หรือ "00" หรือ "11"
    ser.write(command.encode())  
    print(f"ส่งคำสั่ง: ซ้าย {'ฉีดยา' if spray_left else 'ไม่ฉีด'} | ขวา {'ฉีดยา' if spray_right else 'ไม่ฉีด'} -> Arduino")

def display_combined_frame():
    """
    รวมภาพจากกล้องซ้ายและขวา แล้วแสดงผลในหน้าต่างเดียว
    """
    global frame_left, frame_right, running

    while running:
        if frame_left is not None and frame_right is not None:
            # รวมภาพแนวนอน
            combined_frame = cv2.hconcat([frame_left, frame_right])

            # แสดงสถานะการฉีดยา
            spray_status = f"Spray: LEFT {'ON' if spray_left else 'OFF'} | RIGHT {'ON' if spray_right else 'OFF'}"
            cv2.putText(combined_frame, spray_status, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

            # แสดงภาพ
            cv2.imshow("Weed Detection", combined_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            running = False
            cap_left.release()
            cap_right.release()
            ser.close()
            cv2.destroyAllWindows()
            break

# สร้าง Thread แยกสำหรับวิดีโอซ้ายและขวา
left_thread = threading.Thread(target=process_camera, args=(cap_left, "left"))
right_thread = threading.Thread(target=process_camera, args=(cap_right, "right"))
display_thread = threading.Thread(target=display_combined_frame)

left_thread.start()
right_thread.start()
display_thread.start()

# รอจนกว่าจะมีการออกจากโปรแกรม
left_thread.join()
right_thread.join()
display_thread.join()

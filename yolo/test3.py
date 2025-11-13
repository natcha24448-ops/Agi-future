import serial
import time
import cv2
from ultralytics import YOLO
import threading

# กำหนดค่าพอร์ตของ Arduino Nano
try:
    ser = serial.Serial('COM6', 115200, timeout=1)  # เปลี่ยน COM ให้ตรงกับ Arduino
except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
    exit(1)

time.sleep(2)  # รอให้การเชื่อมต่อเสร็จสิ้น

# โหลดโมเดล YOLO
model = YOLO('best.pt')  # เปลี่ยนพาธไฟล์ให้ถูกต้อง

# ตั้งค่า confidence threshold
conf_threshold = 0.6

# ตัวแปรสำหรับเก็บสถานะการตรวจจับ
weed_detected_left = False
weed_detected_right = False

# เปิดกล้อง 2 ตัว
cap_left = cv2.VideoCapture(0)  # กล้องซ้าย
cap_right = cv2.VideoCapture(1)  # กล้องขวา

def process_camera(cap, camera_side):
    global weed_detected_left, weed_detected_right

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # ปรับขนาดภาพ
        frame = cv2.resize(frame, (640, 640))

        # ตรวจจับวัตถุ
        results = model(frame, conf=conf_threshold)
        weed_detected = False  # กำหนดค่าเริ่มต้น

        # ประมวลผลผลลัพธ์
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                confidence = box.conf[0]
                class_id = int(box.cls[0])

                if class_id == 1:  # Weed (วัชพืช)
                    color = (0, 255, 0)  # สีเขียว
                    label = f"Weed: {confidence:.2f}"
                    weed_detected = True
                else:
                    color = (255, 255, 0)  # สีฟ้า
                    label = f"Other: {confidence:.2f}"

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness=4)
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        # อัปเดตสถานะการตรวจจับ
        if camera_side == "left":
            weed_detected_left = weed_detected
            global frame_left
            frame_left = frame.copy()
        else:
            weed_detected_right = weed_detected
            global frame_right
            frame_right = frame.copy()

        # ส่งข้อมูลไปยัง Arduino
        send_data_to_arduino()

    cap.release()

def send_data_to_arduino():
    """
    ฟังก์ชันส่งข้อมูลไปยัง Arduino ควบคุมรีเลย์ซ้าย/ขวา
    """
    global weed_detected_left, weed_detected_right
    command_left = '1' if weed_detected_left else '0'
    command_right = '1' if weed_detected_right else '0'
    
    command = f"{command_left}{command_right}\n"  # ส่งค่ารูปแบบ "10" หรือ "01" หรือ "00" หรือ "11"
    ser.write(command.encode())  
    print(f"ส่งคำสั่ง: ซ้าย {'พบวัชพืช' if weed_detected_left else 'ไม่พบ'} | ขวา {'พบวัชพืช' if weed_detected_right else 'ไม่พบ'} -> Arduino")

    time.sleep(1)  # หน่วงเวลา

def display_combined_frame():
    """
    รวมภาพจากกล้องซ้ายและขวา แล้วแสดงผลในหน้าต่างเดียว
    """
    global frame_left, frame_right

    while True:
        if 'frame_left' in globals() and 'frame_right' in globals():
            combined_frame = cv2.hconcat([frame_left, frame_right])  # รวมภาพแนวนอน
            
            # แสดงภาพ
            cv2.imshow("Weed Detection", combined_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            cv2.destroyAllWindows()
            exit(0)

# สร้าง Thread แยกสำหรับกล้องซ้ายและขวา
left_thread = threading.Thread(target=process_camera, args=(cap_left, "left"))
right_thread = threading.Thread(target=process_camera, args=(cap_right, "right"))
display_thread = threading.Thread(target=display_combined_frame)

left_thread.daemon = True
right_thread.daemon = True
display_thread.daemon = True

left_thread.start()
right_thread.start()
display_thread.start()

# รอจนกว่าจะมีการออกจากโปรแกรม
while True:
    time.sleep(1)

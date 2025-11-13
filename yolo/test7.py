import serial
import time
import cv2
from ultralytics import YOLO
import threading

# กำหนดค่าพอร์ตของ Arduino Nano
try:
    ser = serial.Serial('COM3', 115200, timeout=1)
except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
    exit(1)

time.sleep(2)

# โหลดโมเดล YOLO
model = YOLO('D:\\yolo\\best.pt')
conf_threshold = 0.6

# ใช้กล้องซ้ายและขวา
cap_left = cv2.VideoCapture(0)  # กล้องซ้าย
cap_right = cv2.VideoCapture(0)  # กล้องขวา

if not cap_left.isOpened() or not cap_right.isOpened():
    print("Error: Cannot open camera")
    exit()

# ปรับความละเอียดของกล้อง
cap_left.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap_left.set(cv2.CAP_PROP_FRAME_HEIGHT, 640)
cap_right.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap_right.set(cv2.CAP_PROP_FRAME_HEIGHT, 640)

# ตัวแปรเก็บภาพ
frame_left = None
frame_right = None
spray_left = False
spray_right = False
is_running = True  # ใช้สำหรับหยุดโปรแกรมอย่างปลอดภัย

def process_camera(cap, camera_side):
    global spray_left, spray_right, frame_left, frame_right, is_running

    while is_running:
        ret, frame = cap.read()
        if not ret:
            continue

        frame = cv2.resize(frame, (640, 640))
        line_y1, line_y2 = 150, 500
        cv2.line(frame, (0, line_y1), (640, line_y1), (0, 255, 255), 2)
        cv2.line(frame, (0, line_y2), (640, line_y2), (0, 255, 255), 2)
        
        results = model(frame, conf=conf_threshold)
        spray = False
        
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                confidence = box.conf[0]
                class_id = int(box.cls[0])

                if class_id == 1 and line_y1 < y1 < line_y2:
                    spray = True
                    color = (0, 0, 255)
                    label = f"Weed: {confidence:.2f} (Spraying)"
                else:
                    color = (255, 255, 0)
                    label = f"Other: {confidence:.2f}"

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        if camera_side == "left":
            spray_left = spray
            frame_left = frame.copy()
        else:
            spray_right = spray
            frame_right = frame.copy()
        
        send_data_to_arduino()

def send_data_to_arduino():
    command = f"{int(spray_left)}{int(spray_right)}\n"
    ser.write(command.encode())
    print(f"ส่งคำสั่ง: ซ้าย {'ON' if spray_left else 'OFF'} | ขวา {'ON' if spray_right else 'OFF'}")
    time.sleep(0.1)

def display_combined_frame():
    global frame_left, frame_right, is_running
    while is_running:
        if frame_left is not None and frame_right is not None:
            combined_frame = cv2.hconcat([frame_left, frame_right])
            status = f"Spray: LEFT {'ON' if spray_left else 'OFF'} | RIGHT {'ON' if spray_right else 'OFF'}"
            cv2.putText(combined_frame, status, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.imshow("Weed Detection", combined_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            is_running = False
            break
        
        time.sleep(0.05)

left_thread = threading.Thread(target=process_camera, args=(cap_left, "left"), daemon=True)
right_thread = threading.Thread(target=process_camera, args=(cap_right, "right"), daemon=True)
display_thread = threading.Thread(target=display_combined_frame, daemon=True)

left_thread.start()
right_thread.start()
display_thread.start()

try:
    while is_running:
        time.sleep(1)
except KeyboardInterrupt:
    is_running = False

cap_left.release()
cap_right.release()
cv2.destroyAllWindows()
ser.close()

import serial
import time
import cv2
from ultralytics import YOLO
import threading
import torch

# ตั้งค่าพอร์ตของ Arduino Nano
try:
    ser = serial.Serial('COM6', 115200, timeout=1)
    time.sleep(2)  # รอให้พอร์ตพร้อมใช้งาน
except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
    exit(1)

# ตรวจสอบ CUDA (GPU) หรือใช้ CPU
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Using device: {device}")

# โหลดโมเดล YOLO
model = YOLO("D:\yolo\runs\detect\train5\weights\best.pt").to(device)
conf_threshold = 0.6

# เปิดกล้อง
cap_left = cv2.VideoCapture(1)
cap_right = cv2.VideoCapture(2)

if not cap_left.isOpened() or not cap_right.isOpened():
    print("Error: Cannot open one or both cameras")
    exit()

frame_left, frame_right = None, None
spray_left, spray_right = False, False
running = True  # ใช้ควบคุมการทำงานของเธรด

def process_camera(cap, camera_side):
    global spray_left, spray_right, frame_left, frame_right, running
    while running:
        ret, frame = cap.read()
        if not ret:
            print(f"Error: Cannot read frame from {camera_side} camera")
            continue

        frame = cv2.resize(frame, (640, 640))
        line_y1, line_y2 = 150, 500
        cv2.line(frame, (0, line_y1), (640, line_y1), (0, 255, 255), 2)
        cv2.line(frame, (0, line_y2), (640, line_y2), (0, 255, 255), 2)

        results = model(frame, conf=conf_threshold, device=device)
        spray = False

        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                confidence = box.conf[0]
                class_id = int(box.cls[0])

                if class_id == 0 and line_y1 < y1 < line_y2:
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
    
    cap.release()

def send_data_to_arduino():
    command = f"{int(spray_left)}{int(spray_right)}\n"
    ser.write(command.encode())
    print(f"Sending command: LEFT {'ON' if spray_left else 'OFF'} | RIGHT {'ON' if spray_right else 'OFF'}")
    time.sleep(0.1)

def display_combined_frame():
    global frame_left, frame_right, running
    while running:
        if frame_left is not None and frame_right is not None:
            try:
                combined_frame = cv2.hconcat([frame_left, frame_right])
                status = f"Spray: LEFT {'ON' if spray_left else 'OFF'} | RIGHT {'ON' if spray_right else 'OFF'}"
                cv2.putText(combined_frame, status, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                cv2.imshow("Weed Detection", combined_frame)
            except Exception as e:
                print(f"Error combining frames: {e}")
                continue
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        time.sleep(0.01)
    
    print("Stopping threads...")
    running = False
    left_thread.join()
    right_thread.join()

    cap_left.release()
    cap_right.release()
    ser.close()
    cv2.destroyAllWindows()
    print("Program exited successfully")
    exit()

# สร้างเธรดสำหรับกล้อง
left_thread = threading.Thread(target=process_camera, args=(cap_left, "left"), daemon=True)
right_thread = threading.Thread(target=process_camera, args=(cap_right, "right"), daemon=True)

left_thread.start()
right_thread.start()

display_combined_frame()
import cv2
import time
import threading
import queue
import numpy as np
import serial
import torch
from ultralytics import YOLO

# ========== CONFIG (ปรับให้ตรงระบบคุณ) ==========
SERIAL_PORT = 'COM3'            # <-- เปลี่ยนเป็นพอร์ต Arduino ของคุณ
BAUDRATE = 115200
CAM_INDICES = [0, 1, 2, 3]      # <-- mapping: [L1, L2, R1, R2]
MODEL_PATH = "yolo11n.pt"       # <-- หรือ path ไปยัง best.pt ของคุณ
CONF_THRESHOLD = 0.6
FRAME_SIZE = (640, 640)         # inference size (w,h)
# per-valve parameters (index อิงตาม CAM_INDICES)
SPRAY_DURATION_MS_PER_VALVE = [300, 300, 300, 300]  # ms per valve
MIN_SPRAY_INTERVAL_PER_VALVE = [1.0, 1.0, 1.0, 1.0] # s debounce per valve
FRAME_CONFIRM_COUNT = [2, 2, 2, 2]                  # ต้องเห็น N เฟรมติดต่อกันก่อนพ่น
HEARTBEAT_INTERVAL = 0.8    # s
MIN_SPRAY_INTERVAL_GLOBAL = 0.2  # global throttle (s) - ป้องกันส่งคำสั่งเร็วเกิน
NUM_VALVES = len(CAM_INDICES)
# ==================================================

# serial queue and object
serial_q = queue.Queue()
ser = None

def open_serial():
    global ser
    try:
        ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
        time.sleep(2)  # allow Arduino reset
        print(f"[Serial] opened {SERIAL_PORT} @ {BAUDRATE}")
    except Exception as e:
        print("[Serial] failed to open:", e)
        ser = None

def serial_reader():
    """Thread: continuously read lines from serial and push into queue"""
    global ser, serial_q
    while True:
        try:
            if ser is None:
                time.sleep(0.5)
                continue
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line:
                serial_q.put(line)
        except Exception as e:
            print("[SerialReader] error:", e)
            time.sleep(0.5)

def send_serial(line):
    """Send a line to Arduino (with newline)"""
    global ser
    if ser is None:
        print("[Serial] not open, cannot send:", line)
        return
    try:
        ser.write((line + '\n').encode('utf-8'))
        print("[Sent]", line)
    except Exception as e:
        print("[Serial] send error:", e)

# Heartbeat thread: send HB periodically and print responses
hb_running = True
def heartbeat_loop():
    while hb_running:
        try:
            send_serial("HB")
            # read immediate responses (non-blocking)
            start = time.time()
            got_ack = False
            while time.time() - start < 0.6:
                try:
                    resp = serial_q.get_nowait()
                    print("[Arduino]", resp)
                    if resp.startswith("HB_ACK"):
                        got_ack = True
                except queue.Empty:
                    time.sleep(0.02)
            if not got_ack:
                print("[Heartbeat] No HB_ACK")
        except Exception as e:
            print("[Heartbeat] error:", e)
        time.sleep(HEARTBEAT_INTERVAL)

# Load model
device = "cuda" if torch.cuda.is_available() else "cpu"
print("[Model] device:", device)
model = YOLO(MODEL_PATH).to(device)

# Open cameras
caps = []
for idx in CAM_INDICES:
    cap = cv2.VideoCapture(idx)
    if not cap.isOpened():
        print(f"[Camera] Warning: camera index {idx} cannot be opened")
    else:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_SIZE[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_SIZE[1])
    caps.append(cap)

# Shared states
frames = [None] * NUM_VALVES
detections = [False] * NUM_VALVES
_detect_counters = [0] * NUM_VALVES
last_spray_time = [0.0] * NUM_VALVES
last_command_sent = 0.0

def camera_worker(i, cap):
    """Thread: read frames from camera i and run inference (per-camera)"""
    global frames, detections, model
    while True:
        if cap is None or not cap.isOpened():
            frames[i] = None
            detections[i] = False
            time.sleep(0.2)
            continue
        ret, frame = cap.read()
        if not ret:
            frames[i] = None
            detections[i] = False
            time.sleep(0.1)
            continue

        img = cv2.resize(frame, FRAME_SIZE)
        found = False
        try:
            results = model(img, conf=CONF_THRESHOLD, device=device, verbose=False)
            r = results[0]
            # iterate detection boxes
            for box in r.boxes:
                # xyxy and class/conf extraction
                try:
                    xyxy = box.xyxy[0].tolist()
                    x1, y1, x2, y2 = map(int, xyxy)
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                except Exception:
                    # fallback if structure differs
                    continue
                # Assume class 0 = weed (adjust if your labels differ)
                if cls == 0 and conf >= CONF_THRESHOLD:
                    found = True
                    cv2.rectangle(img, (x1,y1), (x2,y2), (0,0,255), 2)
                    cv2.putText(img, f"Weed {conf:.2f}", (x1, y1-6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,0,255), 1)
                else:
                    cv2.rectangle(img, (x1,y1), (x2,y2), (255,255,0), 1)
        except Exception as e:
            # model error -> mark no detection
            print(f"[ModelErr cam{i}]:", e)
            found = False

        frames[i] = img
        detections[i] = found
        time.sleep(0.01)

def build_mask():
    """Return mask string L1L2R1R2"""
    return ''.join('1' if d else '0' for d in detections)

def send_spray_if_needed_per_valve():
    """Per-valve logic: smoothing + debounce + send SPRAY for single valve"""
    global _detect_counters, last_spray_time, last_command_sent
    now = time.time()
    for i in range(NUM_VALVES):
        det = detections[i]
        # temporal smoothing (count consecutive frames)
        if det:
            _detect_counters[i] += 1
        else:
            _detect_counters[i] = 0

        if _detect_counters[i] >= FRAME_CONFIRM_COUNT[i]:
            # check per-valve debounce
            if now - last_spray_time[i] >= MIN_SPRAY_INTERVAL_PER_VALVE[i] and now - last_command_sent >= MIN_SPRAY_INTERVAL_GLOBAL:
                mask_list = ['0'] * NUM_VALVES
                mask_list[i] = '1'
                mask = ''.join(mask_list)
                duration_ms = SPRAY_DURATION_MS_PER_VALVE[i]
                cmd = f"SPRAY{mask} {duration_ms}"
                send_serial(cmd)
                # wait short for ACK or ERR
                start = time.time()
                got_ack = False
                while time.time() - start < 1.5:
                    try:
                        resp = serial_q.get(timeout=0.2)
                        print("[Arduino]", resp)
                        if resp.startswith("ACK SPRAY") or resp.startswith("ACK MASK"):
                            got_ack = True
                            break
                        if resp.startswith("ERR"):
                            print("[ArduinoERR]", resp)
                            got_ack = True
                            break
                    except queue.Empty:
                        pass
                if not got_ack:
                    print(f"[Warning] No ACK for valve {i} spray (mask {mask})")
                last_spray_time[i] = now
                last_command_sent = now
                _detect_counters[i] = 0  # reset after sending
        # else: not enough frames yet

def display_loop():
    win = "Sprayer View (L1,L2,R1,R2)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    while True:
        imgs = []
        for f in frames:
            if f is None:
                imgs.append(np.zeros((FRAME_SIZE[1], FRAME_SIZE[0], 3), dtype=np.uint8))
            else:
                imgs.append(f)
        try:
            combined = cv2.hconcat(imgs)
        except Exception:
            combined = np.zeros((FRAME_SIZE[1], FRAME_SIZE[0]*NUM_VALVES, 3), dtype=np.uint8)
        status = f"Mask:{build_mask()}  Dur(ms):{SPRAY_DURATION_MS_PER_VALVE}  Conf:{CONF_THRESHOLD}"
        cv2.putText(combined, status, (10,30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
        # show small labels per camera
        for idx in range(NUM_VALVES):
            label = f"C{idx+1}:{'WEED' if detections[idx] else 'OK'} cnt:{_detect_counters[idx]}"
            cv2.putText(combined, label, (10 + idx*FRAME_SIZE[0], 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2)

        cv2.imshow(win, combined)
        # run control logic here
        send_spray_if_needed_per_valve()

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        time.sleep(0.02)

    # cleanup
    for c in caps:
        if c and c.isOpened(): c.release()
    cv2.destroyAllWindows()
    try:
        if ser:
            ser.close()
    except:
        pass
    print("[Main] exit")
    raise SystemExit

# ========== main ==========
if __name__ == "__main__":
    open_serial()
    # start serial reader thread
    t_sr = threading.Thread(target=serial_reader, daemon=True)
    t_sr.start()
    # start heartbeat
    t_hb = threading.Thread(target=heartbeat_loop, daemon=True)
    t_hb.start()
    # start camera worker threads
    cam_threads = []
    for i, cap in enumerate(caps):
        t = threading.Thread(target=camera_worker, args=(i, cap), daemon=True)
        t.start()
        cam_threads.append(t)
    # start display + control
    display_loop()

from ultralytics import YOLO
import cv2

# โหลดโมเดล YOLO
model = YOLO("D:/yolo/runs/detect/train4/weights/best.pt")  

# เปิดวิดีโอ
video_path = "D:/yolo/test/IMG_6051.MOV"
cap = cv2.VideoCapture(video_path)

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # รันการตรวจจับ
    results = model(frame)

    # วาดผลลัพธ์ลงบนเฟรม
    for result in results:
        for box in result.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])  # ดึงค่ากล่องตรวจจับ
            conf = box.conf[0]  # ค่าความมั่นใจ
            cls = int(box.cls[0])  # คลาสของวัตถุที่ตรวจพบ
            
            # วาดกล่องสี่เหลี่ยมและใส่ชื่อคลาส
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f"Class {cls}: {conf:.2f}", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

    # แสดงผลวิดีโอ
    cv2.imshow("YOLO Detection", frame)

    # กด 'q' เพื่อออกจากโปรแกรม
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()

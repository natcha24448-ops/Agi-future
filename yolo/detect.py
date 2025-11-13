from ultralytics import YOLO

model = YOLO('D:/yolo/runs/detect/train4/weights/best.pt')

results = model("D:/yolo/test/IMG_6051.MOV")
results[0].show()   
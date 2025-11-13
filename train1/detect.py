from ultralytics import YOLO
 
model = YOLO('yolo11n.pt')

results = model("test/test5.jpg")
results = [0].show()
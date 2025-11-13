from ultralytics import YOLO

model = YOLO('D:\\train1\\runs\detect\\train5\\weights\\last.pt')


# Train the model on the COCO8 dataset for 100 epochs
train_results = model.train(
    data="D:/train1/data.yaml",  # Path to dataset configuration file
    epochs=100,  # Number of training epochs
    imgsz=640,  # Image size for training
    device="cpu",  # Device to run on (e.g., 'cpu', 0, [0,1,2,3])
    workers=0
)

matrics = model.val()
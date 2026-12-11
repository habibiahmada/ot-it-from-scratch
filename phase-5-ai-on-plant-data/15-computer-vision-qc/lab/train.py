"""Fine-tune a pretrained YOLO classification model on the OK / NG cap dataset.

Run (CPU only, about a few minutes on a laptop):
    uv run --with ultralytics --with torch --with torchvision \
        --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
        python train.py

The first run downloads the pretrained weights yolo26n-cls.pt (trained on
ImageNet) from the Ultralytics GitHub releases. Results go to runs/classify/caps/.
"""

from pathlib import Path

from ultralytics import YOLO

HERE = Path(__file__).parent

model = YOLO("yolo26n-cls.pt")          # pretrained backbone = transfer learning
model.train(
    data=str(HERE / "dataset"),          # folder with train/ val/ test/, one subfolder per class
    epochs=10,
    imgsz=64,                            # small images: fast on CPU, enough to see a cap
    batch=32,
    device="cpu",
    workers=0,
    seed=0,
    project=str(HERE / "runs" / "classify"),
    name="caps",
    exist_ok=True,
)

# Score the model once on images it has never seen during training.
metrics = model.val(data=str(HERE / "dataset"), split="test", imgsz=64, device="cpu")
print(f"test top1 accuracy: {metrics.top1:.3f}")

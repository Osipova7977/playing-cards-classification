from pathlib import Path
from functools import lru_cache
from threading import Lock
from PIL import Image, ImageOps
import torch
from torch import nn
import numpy as np

class CNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        layers = []
        channels = [3, 32, 64, 128, 256, 512, 1024]
        for i in range(6):
            layers.extend([nn.Conv2d(channels[i], channels[i+1], 3, padding=1),
                           nn.BatchNorm2d(channels[i+1]), nn.ReLU()])
            if i % 2 == 1:
                layers.append(nn.MaxPool2d(2))
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(1024, num_classes))

    def forward(self, x):
        return self.classifier(self.features(x))

lock = Lock()

@lru_cache(maxsize=1)
def load_model():
    torch.set_num_threads(1)
    checkpoint = torch.load(Path(__file__).parent / "cards_results" / "cards_cnn_best.pth", map_location="cpu", weights_only=True)
    names = checkpoint["class_names"]
    model = CNN(len(names))
    model.load_state_dict(checkpoint["model_state_dict"])
    return model.eval(), names, int(checkpoint["image_size"])

def recognize(stream):
    with lock:
        with Image.open(stream) as image:
            if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 20000000:
                raise ValueError("Unsupported image")
            image = ImageOps.exif_transpose(image).convert("RGB")
            model, names, size = load_model()
            image = image.resize((size, size), Image.Resampling.BILINEAR)
            x = torch.from_numpy(np.array(image)).permute(2, 0, 1).float().div_(255).unsqueeze(0)
        with torch.inference_mode():
            confidence, index = model(x).softmax(dim=1).max(dim=1)
        return names[index.item()], confidence.item()

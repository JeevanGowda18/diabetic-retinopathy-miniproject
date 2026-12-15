"""DR Vision AI model architecture (PyTorch).

Lightweight CNN designed for diabetic retinopathy classification.
Five output classes:
    0 - No DR
    1 - Mild NPDR
    2 - Moderate NPDR
    3 - Severe NPDR
    4 - Proliferative DR
"""
import torch
import torch.nn as nn


class ConvBlock(nn.Module):
    """A small convolutional block with BatchNorm, ReLU and max pooling."""

    def __init__(self, in_ch: int, out_ch: int, stride: int = 1):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, kernel_size=3, padding=1, stride=stride, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.conv(x)


class DRVisionAICNN(nn.Module):
    """
    Lightweight CNN backbone for DR screening.

    Architecture (approx. 2.5M parameters):
      ConvBlock(3->32, stride 2)
      ConvBlock(32->48, stride 2)
      ConvBlock(48->64, stride 2)
      ConvBlock(64->80, stride 2)
      Global average pool + dropout + Linear(80 -> 5)
    """

    def __init__(self, num_classes: int = 5, dropout: float = 0.4):
        super().__init__()
        self.features = nn.Sequential(
            ConvBlock(3, 32, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(32, 48, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(48, 64, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(64, 80, stride=2),
            nn.AdaptiveAvgPool2d((2, 2)),  # keeps a spatial map for Grad-CAM
        )
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(80 * 4, num_classes),
        )

    def forward(self, x):
        x = self.features(x)
        x = x.flatten(1)
        return self.classifier(x)

    # Target layer used by Grad-CAM (the final conv features)
    def features_module(self):
        return self.features


def build_model(num_classes: int = 5, device: str = "cpu") -> DRVisionAICNN:
    """Instantiate the model architecture on the given device."""
    model = DRVisionAICNN(num_classes=num_classes)
    return model.to(device)


if __name__ == "__main__":
    model = build_model()
    x = torch.randn(1, 3, 384, 384)
    out = model(x)
    print("Output shape:", out.shape)
    print("Parameters:", sum(p.numel() for p in model.parameters()))

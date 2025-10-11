"""
Accident detection model singleton
Loads the model once and provides prediction interface
"""
import torch
import torch.nn as nn
from torchvision.models import resnet50
import torchvision.transforms as transforms
from PIL import Image
import cv2
from config import MODEL_PATH, CLASS_NAMES


class AccidentDetector:
    """Singleton class for accident detection model"""

    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AccidentDetector, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not AccidentDetector._initialized:
            print("[INFO] Initializing accident detection model...")
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.model = self._load_model()
            self.preprocess = self._get_preprocessing()
            self.class_names = CLASS_NAMES
            AccidentDetector._initialized = True
            print(f"[INFO] Model loaded on device: {self.device}")

    def _load_model(self):
        """Load the trained ResNet50 model"""
        model = resnet50(weights=None)
        num_ftrs = model.fc.in_features
        model.fc = nn.Linear(num_ftrs, len(CLASS_NAMES))

        model.load_state_dict(torch.load(MODEL_PATH, map_location=self.device))
        model.to(self.device)
        model.eval()

        return model

    def _get_preprocessing(self):
        """Get image preprocessing pipeline"""
        return transforms.Compose([
            transforms.Resize((180, 180)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
        ])

    def predict(self, frame):
        """
        Predict if frame contains an accident

        Args:
            frame: OpenCV frame (BGR format)

        Returns:
            dict: {
                'label': str,           # 'Accident' or 'No Accident'
                'confidence': float,    # confidence percentage
                'index': int           # prediction index
            }
        """
        try:
            # Convert BGR to RGB
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            # Preprocess
            input_tensor = self.preprocess(image).unsqueeze(0).to(self.device)

            # Predict
            with torch.no_grad():
                output = self.model(input_tensor)

            # Get probabilities
            probabilities = torch.nn.functional.softmax(output[0], dim=0)
            prediction_index = torch.argmax(probabilities).item()
            confidence = probabilities[prediction_index].item() * 100
            prediction_label = self.class_names[prediction_index]

            return {
                'label': prediction_label,
                'confidence': confidence,
                'index': prediction_index
            }

        except Exception as e:
            print(f"[ERROR] Error in prediction: {e}")
            return {
                'label': 'Error',
                'confidence': 0.0,
                'index': -1
            }


# Global singleton instance
detector = AccidentDetector()

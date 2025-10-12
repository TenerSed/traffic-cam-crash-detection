

import torch
import torch.nn as nn
from torchvision.models import resnet50
import torchvision.transforms as transforms
from PIL import Image
import os
import sys
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

def define_model(num_classes=2):
    # defines the model architecture
    model = resnet50(weights=None)
    num_ftrs = model.fc.in_features
    model.fc = nn.Linear(num_ftrs, num_classes)
    return model

preprocess = transforms.Compose([
    transforms.Resize((180, 180)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
])
class_names = ['Accident', 'No Accident']

class ImageHandler(FileSystemEventHandler):
    # handles new images dropped into a directory
    def __init__(self, model, device, output_dir):
        self.model = model
        self.device = device
        self.output_dir = output_dir
        self.processed_files = set()

    def on_created(self, event):
        # called when a new file is created
        if not event.is_directory:
            time.sleep(1)
            self.process_file(event.src_path)

    def process_file(self, file_path):
        # processes a single image file
        try:
            if file_path in self.processed_files:
                return

            filename = os.path.basename(file_path)
            if not filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                return # Not an image file, ignore it

            print(f"image detected: {filename}")

            image = Image.open(file_path).convert('RGB')
            input_tensor = preprocess(image)
            input_batch = input_tensor.unsqueeze(0) #minibatching

            #cpu or gpu depending on cuda cores
            input_batch = input_batch.to(self.device)

            start_time = time.time()
            with torch.no_grad():
                output = self.model(input_batch)
            
            if self.device.type == 'cuda':
                torch.cuda.synchronize()
            
            end_time = time.time()

            probabilities = torch.nn.functional.softmax(output[0], dim=0)
            
            prediction_index = torch.argmax(probabilities).item()
            confidence = probabilities[prediction_index].item() * 100
            prediction_label = class_names[prediction_index]
            computation_time = (end_time - start_time) * 1000

            print(f"Prediction: '{prediction_label}' with {confidence:.2f}% confidence. (time: {computation_time:.2f} ms)")

            self.processed_files.add(file_path)
            output_path = os.path.join(self.output_dir, filename)
            
            if os.path.exists(output_path):
                name, ext = os.path.splitext(filename)
                timestamp = int(time.time())
                output_path = os.path.join(self.output_dir, f"{name}_{timestamp}{ext}")
            
            os.rename(file_path, output_path)
            print(f"Moved '{filename}' to '{self.output_dir}'\n")

        except Exception as e:
            print(f"Could not process file {file_path}. Error: {e}")
            self.processed_files.add(file_path)

if __name__ == "__main__":
    # parse command-line arguments
    if len(sys.argv) != 3:
        print("Usage: python run_inference.py <path_to_model.pth> <directory_to_watch>")
        sys.exit(1)

    model_path = sys.argv[1]
    watch_dir = sys.argv[2]
    output_dir = os.path.join(watch_dir, "processed")

    # create directories if they don't exist
    if not os.path.exists(watch_dir):
        print(f"create dir: {watch_dir}")
        os.makedirs(watch_dir)
    if not os.path.exists(output_dir):
        print(f"create output dir: {output_dir}")
        os.makedirs(output_dir)

    # set device to cuda or cpu
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using: {device}")

    # load the model
    print("loading model...")
    num_classes = 2
    model = define_model(num_classes=num_classes)
    
    try:
        model.load_state_dict(torch.load(model_path, map_location=device))
    except FileNotFoundError:
        print(f"Error: Model file not found at {model_path}")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading model state_dict. Message: {e}")
        sys.exit(1)
        
    model.to(device)
    model.eval() #evaluation mode
    print("Model loaded successfully.")

    # start the watchdog observer
    event_handler = ImageHandler(model, device, output_dir)
    observer = Observer()
    observer.schedule(event_handler, watch_dir, recursive=False)
    observer.start()
    print(f"Watching directory: '{watch_dir}'")
    print("drop files into folder to get predictions.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join();
    print("Exiting.")
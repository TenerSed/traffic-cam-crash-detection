
import torch
import torch.nn as nn
import torch.optim as optim
import torchvision.transforms as transforms
from torchvision.models import resnet50, ResNet50_Weights
from torchvision import datasets
from torch.utils.data import DataLoader, random_split
import os
import sys
import time
import matplotlib.pyplot as plt

def define_model(num_classes=2):
    # defines the model architecture
    model = resnet50(weights=None)
    num_ftrs = model.fc.in_features
    model.fc = nn.Linear(num_ftrs, num_classes)
    return model

transform = transforms.Compose([
    transforms.Resize((180, 180)),
    transforms.RandomHorizontalFlip(),
    transforms.RandomRotation(10),
    transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
])

def get_accuracy(loader, model, device):
    # calculates the accuracy of the model
    correct = 0
    total = 0
    with torch.no_grad():
        for data in loader:
            images, labels = data
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            _, predicted = torch.max(outputs.data, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()
    return 100 * correct / total

def plot_and_save_graphs(train_loss, val_loss, val_acc, epochs, output_prefix="training_plots"):
    # plots and saves the training graphs
    output_dir = "plots"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    epoch_range = range(1, epochs + 1)

    #graphs
    plt.figure(figsize=(10, 5))
    plt.plot(epoch_range, train_loss, marker='o', linestyle='-', label='Training Loss')
    plt.plot(epoch_range, val_loss, marker='o', linestyle='-', label='Validation Loss')
    plt.title('Training and Validation Loss Over Epochs')
    plt.xlabel('Epochs')
    plt.ylabel('Loss')
    plt.grid(True)
    plt.legend()
    loss_path = os.path.join(output_dir, f"{output_prefix}_loss_curve.png")
    plt.savefig(loss_path)
    plt.close()
    print(f"Loss curve saved to {loss_path}")

    plt.figure(figsize=(10, 5))
    plt.plot(epoch_range, val_acc, marker='o', linestyle='-', label='Validation Accuracy', color='green')
    plt.title('Validation Accuracy Over Epochs')
    plt.xlabel('Epochs')
    plt.ylabel('Accuracy (%)')
    plt.grid(True)
    plt.legend()
    acc_path = os.path.join(output_dir, f"{output_prefix}_accuracy_curve.png")
    plt.savefig(acc_path)
    plt.close()
    print(f"Accuracy curve saved to {acc_path}")
    
#training setup
if __name__ == "__main__":
    # parse command-line arguments
    if len(sys.argv) != 5:
        print("Usage: python continue_training.py <path_to_input_model.pth> <path_to_data_dir> <num_epochs> <path_to_output_model.pth>")
        print("       <path_to_data_dir> should contain 'train' and 'val' subdirectories.")
        sys.exit(1)

    input_model_path = sys.argv[1]
    data_dir = sys.argv[2]
    num_epochs = int(sys.argv[3])
    output_model_path = sys.argv[4]
    report_path = "validation_report.txt"

    # set device to cuda or cpu
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")

    # load the dataset
    print("Loading dataset")
    try:
        train_dir = os.path.join(data_dir, 'train')
        val_dir = os.path.join(data_dir, 'val')

        if not os.path.isdir(train_dir) or not os.path.isdir(val_dir):
            print(f"Error: The provided dir '{data_dir}' must have 'train' and 'val'.")
            sys.exit(1)

        train_dataset = datasets.ImageFolder(root=train_dir, transform=transform)
        val_dataset = datasets.ImageFolder(root=val_dir, transform=transform)
        
        train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
        val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
        
        print(f"Dataset loaded: {len(train_dataset)} training images, {len(val_dataset)} validation images.")
    except FileNotFoundError:
        print(f"Error: Data not found at '{data_dir}'. check path.")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading data: {e}")
        sys.exit(1)

    # load the model
    print(f"Loading model from {input_model_path}...")
    model = define_model(num_classes=2)
    try:
        model.load_state_dict(torch.load(input_model_path, map_location=device))
    except FileNotFoundError:
        print(f"Error: Model file not found at {input_model_path}")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading model state_dict. Details: {e}")
        sys.exit(1)

    model.to(device)
    print("Model loaded :).")

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=7, gamma=0.1)

    print(f"Starting training for {num_epochs} more epochs...")
    start_time = time.time()
    
    patience = 5
    min_delta = 0.001
    patience_counter = 0
    best_val_loss = float('inf')
    best_model_state = None
    
    train_losses, val_losses, val_accuracies = [], [], []

    #training loop
    for epoch in range(num_epochs):
        #one training cycle
        model.train()
        running_loss = 0.0
        for i, (images, labels) in enumerate(train_loader):
            images, labels = images.to(device), labels.to(device)
            
            outputs = model(images)
            loss = criterion(outputs, labels)
            
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            running_loss += loss.item()
        #one evaluation
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)
                val_loss += loss.item()
        
        train_loss_epoch = running_loss / len(train_loader)
        val_loss_epoch = val_loss / len(val_loader)
        val_acc_epoch = get_accuracy(val_loader, model, device)
        
        train_losses.append(train_loss_epoch)
        val_losses.append(val_loss_epoch)
        val_accuracies.append(val_acc_epoch)
        
        print(f"Epoch [{epoch+1}/{num_epochs}], Train Loss: {train_loss_epoch:.4f}, Val Loss: {val_loss_epoch:.4f}, Val Acc: {val_acc_epoch:.2f}%")
        #increment scheduler
        scheduler.step()

        # check threshold for if gradient descent is working
        if val_loss_epoch < best_val_loss - min_delta:
            best_val_loss = val_loss_epoch
            patience_counter = 0
            best_model_state = model.state_dict()
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print("No progress being made, stopping.")
                break

    end_time = time.time()
    print(f"Training finished in {(end_time - start_time)/60:.2f} minutes.")

    if best_model_state:
        print(f"Saving best model weights to {output_model_path}...")
        torch.save(best_model_state, output_model_path)
        print("Model saved.")
    else:
        print("No improvement, Model not saved.")

    print("Generating report...")
    final_val_loss = val_losses[-1]
    final_val_accuracy = val_accuracies[-1]

    with open(report_path, 'w') as f:
        f.write("--- Validation Report ---\n")
        f.write(f"Timestamp: {time.ctime()}\n")
        f.write(f"Source Model: {input_model_path}\n")
        f.write(f"Trained for: {num_epochs} additional epochs\n")
        f.write("-" * 25 + "\n")
        f.write(f"Final Validation Loss: {final_val_loss:.4f}\n")
        f.write(f"Final Validation Accuracy: {final_val_accuracy:.2f}%\n")
    
    print(f"Report saved to {report_path}.")
    
    print("Generating plots...")
    plot_and_save_graphs(train_losses, val_losses, val_accuracies, num_epochs)

    print("Done.")


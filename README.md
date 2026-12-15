
https://github.com/VagifXalilov/Smart-Desk-Object-Detection-with-esp32-and-yolov8/releases/download/v1.0.0/Object.Detection.Demo.mp4

# Smart Desk Object Detection System (ESP32 + ESP32-CAM + YOLOv8)

An end-to-end Edge AI and embedded computer vision prototype that detects desk objects in real time using an infrared (IR) sensor trigger, an ESP32-CAM Wi-Fi video stream, a custom-trained YOLOv8 model, and a `0.96"` OLED status display.

---

## Project Overview

Continuous computer vision inference wastes compute when nothing is in the workspace. This project solves that by combining **hardware event gating** with **deep learning object detection**:

1. **Hardware Trigger:** An IR obstacle avoidance sensor connected to a main ESP32 detects when an object is placed in the desk zone and sends `IR:1` over USB serial.
2. **Gated Inference:** A Python bridge script on the host laptop listens for the IR trigger, captures live MJPEG frames from the ESP32-CAM over Wi-Fi, and runs YOLOv8 object detection only while `IR:1` is active.
3. **Instant Visual Feedback:** Once an object is recognized above the confidence threshold, Python sends the predicted class name back over serial to display on the main ESP32's `0.96"` OLED screen (or `CLEAR` when `IR:0` / no object is detected).

---

## End-to-End Pipeline

### 1. Data Collection & Annotation
- **Custom Dataset:** Collected over **440 original photos** of common desk items across varying angles, distances, and lighting conditions.
- **Labeling & Augmentation:** Annotated **6 object classes** (`[Cup, Watch, Phone, Notebook, Wallet, Mouse]`) and applied preprocessing and data augmentations in **Roboflow**, expanding the dataset to **600 images** to improve generalization.

### 2. Model Training (YOLOv8)
- **Architecture:** Trained a custom **Ultralytics YOLOv8** object detection model (`best.pt`) in **Google Colab** using GPU acceleration.
- **Evaluation:** Validated bounding-box precision and confidence thresholds (`CONF_THRESHOLD = 0.50`) on unseen test frames before deploying to live camera inference.

### 3. Embedded Hardware & Firmware
- **Main ESP32 (`main_esp32_ir_oled.ino`):**
  - Reads digital state changes from the IR obstacle sensor on `GPIO 23`.
  - Transmits `IR:1` (object present) and `IR:0` (zone clear) over USB Serial at `9600` baud.
  - Receives newline-terminated labels from Python and renders centered text on the I2C `0.96"` SSD1306 OLED screen.
- **ESP32-CAM (`CameraWebServer`):**
  - Streams live MJPEG frames over local Wi-Fi (`http://<ESP32-CAM-IP>:81/stream`).
  - Mounted on its USB base board for independent 5V USB power and easy repositioning with removable mounting putty on a portable stand.

### 4. Python Serial & Inference Bridge
- **Bridge Script (`ir_gated_desk_detector.py`):**
  - Connects to the main ESP32 via `pyserial` (`9600` baud) and opens the ESP32-CAM stream via OpenCV (`cv2.VideoCapture`).
  - Gates YOLOv8 inference on `IR:1` events, displays live bounding boxes on screen, and sends the top detected class label back to the OLED.

## Evaluation & Metrics

### 1. YOLOv8 Training Metrics
| Metric | Value | Notes |
| :--- | :---: | :--- |
| **Precision** | `0.945` | Validation set (`best.pt`) |
| **Recall** | ` 0.902` | Validation set (`best.pt`) |
| **mAP@50** | `0.921` | IoU threshold 0.50 |
| **mAP@50-95** | `0.646` | Across IoU 0.50–0.95 |


---

## Hardware & Software Stack

| Category | Components / Tools |
| :--- | :--- |
| **Microcontrollers** | ESP32 Development Board, ESP32-CAM (OV2640) with USB Programmer Base |
| **Sensors & Display** | IR Obstacle Avoidance Sensor (`GPIO 23`), `0.96"` I2C OLED Display (`0x3C`) |
| **AI & Vision** | Python, Ultralytics YOLOv8, OpenCV, Roboflow, Google Colab |
| **Firmware & Comms** | Arduino IDE (C++), Adafruit GFX & SSD1306 Libraries, `pyserial`, Wi-Fi MJPEG |
| **Hardware Setup**| Tripod mount for ESP32-CAM (fixed camera angle) |
---

## Repository Structure

```text
smart-desk-object-detector/
├── firmware/
│   └── main_esp32_ir_oled/
│       └── main_esp32_ir_oled.ino
├── python/
│   └── ir_gated_desk_detector.py
├── models/
│   └── best.pt
├── notebooks/
│   └── train_yolov8_desk.ipynb
└── README.md

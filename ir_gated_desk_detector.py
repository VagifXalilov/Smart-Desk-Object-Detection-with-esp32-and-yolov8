import time
import cv2
import serial
from ultralytics import YOLO

# ================= CONFIGURATION =================
CAM_STREAM_URL = "http://192.168.1.151:81/stream"  
MODEL_PATH = "best.pt"                           # Path to your custom trained YOLOv8 weights

SERIAL_PORT = "COM5"                             # Windows: "COM3", Linux/macOS: "/dev/ttyUSB0"
BAUD_RATE = 9600                                 # Must match your main ESP32 Serial.begin(...)

CONF_THRESHOLD = 0.3                            # Minimum confidence score to accept a class
SEND_COOLDOWN_SEC = 1.0                          # Minimum seconds between repeating the same label
RECONNECT_DELAY_SEC = 2.0                        # Delay before retrying stream or serial connection
# =================================================


def open_serial(port: str, baud: int):
    try:
        ser = serial.Serial(port=port, baudrate=baud, timeout=0.1)
        time.sleep(2.0)  # Give main ESP32 time to settle after serial port opens
        print(f"[SERIAL] Connected to {port} at {baud} baud.")
        return ser
    except serial.SerialException as e:
        print(f"[SERIAL] Could not open {port}: {e}")
        return None


def open_stream(url: str):
    cap = cv2.VideoCapture(url)
    if not cap.isOpened():
        print(f"[CAM] Failed to open stream: {url}")
        return None
    print(f"[CAM] Connected to stream: {url}")
    return cap


def send_label(ser, label: str):
    if ser is not None and ser.is_open:
        try:
            ser.write(f"{label}\n".encode("utf-8"))
        except serial.SerialException as e:
            print(f"[SERIAL] Write error: {e}")


def poll_ir_state(ser, current_state: bool) -> bool:
    """Read any pending IR:1 / IR:0 lines from the main ESP32 without blocking."""
    ir_active = current_state
    if ser is None or not ser.is_open:
        return ir_active

    try:
        while ser.in_waiting > 0:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            if line == "IR:1":
                if not ir_active:
                    print("[IR GATE] IR:1 received -> Object present, vision active.")
                ir_active = True
            elif line == "IR:0":
                if ir_active:
                    print("[IR GATE] IR:0 received -> Desk clear, gating detections.")
                ir_active = False
            else:
                print(f"[ESP32 -> PC] {line}")
    except serial.SerialException as e:
        print(f"[SERIAL] Read error: {e}")

    return ir_active


def main():
    print(f"[MODEL] Loading weights from '{MODEL_PATH}'...")
    model = YOLO(MODEL_PATH)

    ser = open_serial(SERIAL_PORT, BAUD_RATE)
    cap = open_stream(CAM_STREAM_URL)

    ir_active = False
    last_sent_label = None
    last_sent_time = 0.0

    try:
        while True:
            # Always check for fresh IR:1 / IR:0 messages from the main ESP32
            ir_active = poll_ir_state(ser, ir_active)

            # Ensure ESP32-CAM video stream is connected
            if cap is None or not cap.isOpened():
                time.sleep(RECONNECT_DELAY_SEC)
                cap = open_stream(CAM_STREAM_URL)
                continue

            ret, frame = cap.read()
            if not ret or frame is None:
                print("[CAM] Frame grab failed; reconnecting stream...")
                cap.release()
                cap = None
                time.sleep(RECONNECT_DELAY_SEC)
                continue

            display_frame = frame.copy()
            now = time.monotonic()

            if not ir_active:
                # Gate closed (IR:0): do not send object labels; clear OLED once if needed
                label_to_send = "NONE"
                cv2.putText(
                    display_frame,
                    "IR GATE: OFF (Waiting for IR:1)",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 165, 255),
                    2,
                )
            else:
                # Gate open (IR:1): run custom YOLOv8 inference on the current frame
                results = model(frame, conf=CONF_THRESHOLD, verbose=False)
                display_frame = results[0].plot()

                detected_label = None
                best_conf = 0.0

                boxes = results[0].boxes
                if boxes is not None and len(boxes) > 0:
                    for box in boxes:
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        if conf > best_conf:
                            best_conf = conf
                            detected_label = model.names[cls_id]

                label_to_send = detected_label if detected_label is not None else "NONE"
                cv2.putText(
                    display_frame,
                    f"IR GATE: ON | Top: {label_to_send}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )

            should_send = (
                label_to_send != last_sent_label
                or (now - last_sent_time) >= SEND_COOLDOWN_SEC
            )

            if should_send:
                print(f"[SEND -> ESP32] {label_to_send}")
                send_label(ser, label_to_send)
                last_sent_label = label_to_send
                last_sent_time = now

            cv2.imshow("Smart Desk Object Detector (IR-Gated)", display_frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    except KeyboardInterrupt:
        print("\n[EXIT] Stopping script...")
    finally:
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()
        if ser is not None and ser.is_open:
            ser.close()
        print("[EXIT] Cleanup complete.")


if __name__ == "__main__":
    main()
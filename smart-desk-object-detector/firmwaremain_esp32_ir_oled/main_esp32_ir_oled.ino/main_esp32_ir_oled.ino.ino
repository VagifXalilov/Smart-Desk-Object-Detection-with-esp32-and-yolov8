#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// ================= HARDWARE SETTINGS =================
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_ADDR 0x3C        // Common 0.96" I2C OLED address (try 0x3D if needed)
#define OLED_RESET -1

#define IR_PIN 23             // IR obstacle sensor output pin
#define IR_ACTIVE_LOW true    // Set false if your IR sensor outputs HIGH when object is near
#define BAUD_RATE 9600        // Must match BAUD_RATE in ir_gated_desk_detector.py
// =====================================================

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

int lastIrState = -1;
String currentLabel = "READY";
String serialBuffer = "";

bool readIrDetected() {
  int raw = digitalRead(IR_PIN);
  return IR_ACTIVE_LOW ? (raw == LOW) : (raw == HIGH);
}

void drawOledLabel(const String& label) {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);

  if (label.length() == 0 || label == "NONE") {
    display.setTextSize(2);
    display.setCursor(10, 24);
    display.print("CLEAR");
  } else {
    // Scale font size slightly for longer object names so they fit on one line
    uint8_t textSize = (label.length() <= 8) ? 3 : 2;
    display.setTextSize(textSize);

    int16_t x1, y1;
    uint16_t w, h;
    display.getTextBounds(label, 0, 0, &x1, &y1, &w, &h);

    int cursorX = (SCREEN_WIDTH - (int)w) / 2;
    int cursorY = (SCREEN_HEIGHT - (int)h) / 2;
    if (cursorX < 0) cursorX = 0;
    if (cursorY < 0) cursorY = 0;

    display.setCursor(cursorX, cursorY);
    display.print(label);
  }

  display.display();
}

void setup() {
  Serial.begin(BAUD_RATE);
  pinMode(IR_PIN, INPUT);

  // If your working OLED sketch uses custom I2C pins, call Wire.begin(SDA_PIN, SCL_PIN);
  Wire.begin();

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    while (true) {
      delay(100);
    }
  }

  drawOledLabel(currentLabel);
}

void loop() {
  // 1. Check IR sensor on GPIO 23 and report changes to Python
  bool detected = readIrDetected();
  int stateCode = detected ? 1 : 0;

  if (stateCode != lastIrState) {
    lastIrState = stateCode;
    if (stateCode == 1) {
      Serial.println("IR:1");
    } else {
      Serial.println("IR:0");
    }
  }

  // 2. Read incoming object labels from Python (terminated by '\n')
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      serialBuffer.trim();
      if (serialBuffer.length() > 0) {
        currentLabel = serialBuffer;
        drawOledLabel(currentLabel);
      }
      serialBuffer = "";
    } else if (c != '\r') {
      serialBuffer += c;
    }
  }

  delay(20);
}
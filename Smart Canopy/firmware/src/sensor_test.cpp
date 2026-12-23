#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_BME280.h>
#include <Adafruit_VEML7700.h>

Adafruit_BME280 bme;
Adafruit_VEML7700 veml;

// Sensor pins
constexpr int SDA_PIN = 8;
constexpr int SCL_PIN = 9;
constexpr int RADAR_RX = 17;
constexpr int RADAR_TX = 18;

// Motor driver pins
constexpr int R_EN = 4;
constexpr int L_EN = 5;
constexpr int RPWM = 6;
constexpr int LPWM = 7;

bool bmeOK = false;
bool vemlOK = false;

unsigned long lastPrint = 0;
unsigned long radarBytes = 0;

void disableMotor() {
  digitalWrite(R_EN, LOW);
  digitalWrite(L_EN, LOW);
  digitalWrite(RPWM, LOW);
  digitalWrite(LPWM, LOW);
}

void testMotorOutput() {
  if (!Serial.available()) return;

  char cmd = Serial.read();
  disableMotor();

  if (cmd != 'f' && cmd != 'r') return;

  delay(20);

  digitalWrite(RPWM, cmd == 'f' ? HIGH : LOW);
  digitalWrite(LPWM, cmd == 'r' ? HIGH : LOW);

  digitalWrite(R_EN, HIGH);
  digitalWrite(L_EN, HIGH);

  delay(1000);
  disableMotor();

  Serial.println("Output test finished");
}

void setup() {
  disableMotor();

  pinMode(R_EN, OUTPUT);
  pinMode(L_EN, OUTPUT);
  pinMode(RPWM, OUTPUT);
  pinMode(LPWM, OUTPUT);

  disableMotor();

  Serial.begin(115200);
  Wire.begin(SDA_PIN, SCL_PIN);
  Serial1.begin(256000, SERIAL_8N1, RADAR_RX, RADAR_TX);

  bmeOK = bme.begin(0x76);
  if (!bmeOK) bmeOK = bme.begin(0x77);

  vemlOK = veml.begin();

  Serial.println("SHADY 2.0 Hardware Test");
}

void loop() {
  testMotorOutput();

  while (Serial1.available()) {
    Serial1.read();
    radarBytes++;
  }

  if (millis() - lastPrint >= 1000) {
    lastPrint = millis();

    Serial.println("--------------------");

    if (bmeOK) {
      Serial.printf("Temperature: %.2f C\n", bme.readTemperature());
      Serial.printf("Humidity: %.2f %%\n", bme.readHumidity());
      Serial.printf("Pressure: %.2f hPa\n", bme.readPressure() / 100.0);
    } else {
      Serial.println("BME280: Disconnected");
    }

    if (vemlOK) {
      Serial.printf("Light: %.2f lux\n", veml.readLux());
    } else {
      Serial.println("VEML7700: Disconnected");
    }

    if (radarBytes > 0) {
      Serial.printf("Radar: Receiving (%lu bytes)\n", radarBytes);
    } else {
      Serial.println("Radar: No data");
    }

    Serial.println("Motor: Disabled");

    radarBytes = 0;
  }
}
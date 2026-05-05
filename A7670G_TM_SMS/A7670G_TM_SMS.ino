
// Choose your modem model:
// #define TINY_GSM_MODEM_A7670   // Use this for LilyGo T-A7670G
#define TINY_GSM_MODEM_SIM7600 // Use this for LilyGo T-SIM7600G

#include "soc/rtc_cntl_reg.h"
#include "soc/soc.h"
#include <FS.h>
#include <HTTPClient.h>
#include <LiquidCrystal_I2C.h>
#include <MFRC522.h>
#include <SD.h>
#include <SPI.h>
#include <TinyGsmClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>
#include <time.h>

const char *WIFI_SSID = "asdasdasd";
const char *WIFI_PASS = "asdasdasd";

const char *SUPABASE_URL = "https://jfirhsvemawnmjsfbvlt.supabase.co";
const char *SUPABASE_KEY = "sb_publishable_56JeSmMAyi6bhbZj6dQokg_06XXLk8K";

// ------------------------------------
// I2C LCD PINS
// ------------------------------------
#define I2C_SDA 33 // Connect your LCD SDA here (change if needed)
#define I2C_SCL 32 // Connect your LCD SCL here (change if needed)
LiquidCrystal_I2C lcd(0x27, 20,
                      4); // Adjust address to 0x3F if 0x27 doesn't work

#define SerialMon Serial
#define SerialAT Serial1
// #define TINY_GSM_DEBUG SerialMon // Commented out to reduce serial clutter

// ------------------------------------
// ESP32 AND MODEM PINS (LilyGo T-A7670)
// ------------------------------------
#define UART_BAUD 115200
#define MODEM_RESET_PIN 5 // Note: Do NOT connect the RFID to pin 5!
#define MODEM_PWKEY 4
#define MODEM_POWER_ON 12
#define ADC_PIN 35 // LilyGo board battery voltage sensing pin
#define MODEM_TX 26
#define MODEM_RX 27
#define MODEM_RESET_LEVEL HIGH

// ------------------------------------
// RC522 RFID PINS
// ------------------------------------
#define RC522_SS_PIN 21
#define RC522_RST_PIN                                                          \
  -1 // Use -1 and DISCONNECT the wire from Pin 0 to fix upload errors!

// ------------------------------------
// SD CARD PINS (LilyGo T-A7670G)
// ------------------------------------
#define SD_MISO 2
#define SD_MOSI 15
#define SD_SCLK 14
#define SD_CS 13

volatile bool wifiJustConnected = false;
void onWiFiEvent(WiFiEvent_t event) {
  if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
    wifiJustConnected = true;
  }
}
#define BUZZER_PIN 25

MFRC522 mfrc522(RC522_SS_PIN, RC522_RST_PIN);
TinyGsm modem(SerialAT);
SPIClass sdSPI(HSPI); // Dedicated SPI for SD card
// Note: gsmClient and wifiClient removed to simplify WiFi-only Supabase access

void setup() {
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG,
                 0); // Disable brownout detector for battery startup
  SerialMon.begin(115200);
  delay(100);

  // 0. Battery Safety Check (Early warning for battery users)
  pinMode(ADC_PIN, INPUT);
  float startV = getBatteryVoltage();
  if (startV < 3.5 && !isBatteryCharging(startV)) {
    // Initialize LCD just for the error message
    Wire.begin(I2C_SDA, I2C_SCL);
    lcd.init();
    lcd.backlight();
    lcd.clear();
    centerText("LOW BATTERY!", 0);
    centerText(String(startV) + "V", 1);
    centerText("Please Charge", 2);
    SerialMon.printf("CRITICAL: Battery too low (%.2fV). Halting.\n", startV);
    while (1)
      delay(1000);
  }

  // Initialize LCD
  Wire.begin(I2C_SDA, I2C_SCL);
  Wire.setClock(100000); // 100kHz for stability
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("System Starting...");

  // Initialize Philippine Time (PHT) settings globally
  // We use 0 offset here and rely on TZ="PHT-8" for the actual shift
  // This is the most reliable method for ESP32 and prevents double offsets.
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  setenv("TZ", "PHT-8", 1);
  tzset();
  SerialMon.println("Timezone initialized: PHT (UTC+8)");

  // 1. WiFi Initialization (Connect First to Stagger Power)
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  // Reduced Transmission Power to 8.5dBm to minimize EMI (interference) with
  // the LCD
  WiFi.setTxPower(WIFI_POWER_8_5dBm);

  SerialMon.printf("Connecting WiFi: %s\n", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.onEvent(onWiFiEvent);
  WiFi.setAutoReconnect(true);

  int w_attempts = 0;
  while (WiFi.status() != WL_CONNECTED &&
         w_attempts < 60) { // Increased to 30s timeout
    delay(500);
    SerialMon.print(".");

    // Animate LCD
    lcd.setCursor(18, 1);
    const char anim[] = "|/-\\";
    lcd.print(anim[w_attempts % 4]);

    if (w_attempts % 20 == 0 && w_attempts > 0)
      SerialMon.println();

    // Retry trigger if stuck in WL_IDLE_STATUS
    if (w_attempts == 20 && WiFi.status() == WL_IDLE_STATUS) {
      SerialMon.print("\nWiFi Idle. Retrying begin...");
      WiFi.begin(WIFI_SSID, WIFI_PASS);
    }

    w_attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    lcd.init(); // CRITICAL: Re-init LCD to clear noise after WiFi connection
    lcd.backlight();
    centerText("WiFi: Connected", 1);
    SerialMon.println("WiFi connected. NTP Sync running in background...");
  } else {
    // CRITICAL: Turn off WiFi radio completely to save power for Modem
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
    SerialMon.println("WiFi Failed. Radio DISABLED to preserve power.");

    String reason = "Unknown";
    // NOTE: syncTimeFromModem() moved after modem initialization
    switch (WiFi.status()) {
    case WL_NO_SSID_AVAIL:
      reason = "No SSID Found";
      break;
    case WL_CONNECT_FAILED:
      reason = "Wrong Password";
      break;
    case WL_IDLE_STATUS:
      reason = "Idle/Stalled";
      break;
    case WL_DISCONNECTED:
      reason = "Disconnected";
      break;
    default:
      reason = "Status: " + String(WiFi.status());
      break;
    }

    if (String(WIFI_SSID) == "asdasdasd")
      reason = "Check SSID!";

    SerialMon.printf("\nWiFi Failed! Reason: %s\n", reason.c_str());
    lcd.setCursor(0, 1);
    lcd.print("WiFi: " + reason);
  }
  delay(1500);

  delay(1000);

  // 2. Initialize RC522 RFID
  SPI.begin();
  mfrc522.PCD_Init();
  SerialMon.println("RFID Scanner Initialized");

  // 3. Modem Power-on sequence (Aggressive Power Management)
  centerText("Starting Modem...", 1);
  delay(2000); // Wait for system to settle

  // Turn off LCD backlight temporarily to reduce peak current draw
  lcd.noBacklight();
  SerialMon.println("LCD Backlight OFF for modem startup...");

  pinMode(MODEM_POWER_ON, OUTPUT);
  digitalWrite(MODEM_POWER_ON, HIGH);
  pinMode(MODEM_RESET_PIN, OUTPUT);
  digitalWrite(MODEM_RESET_PIN, !MODEM_RESET_LEVEL);
  delay(100);
  digitalWrite(MODEM_RESET_PIN, MODEM_RESET_LEVEL);
  delay(1000);
  digitalWrite(MODEM_RESET_PIN, !MODEM_RESET_LEVEL);
  pinMode(MODEM_PWKEY, OUTPUT);
  digitalWrite(MODEM_PWKEY, LOW);
  delay(100);
  digitalWrite(MODEM_PWKEY, HIGH);
  delay(1000);
  digitalWrite(MODEM_PWKEY, LOW);

  SerialMon.println("Powering on Modem (In-Progress)...");
  SerialAT.begin(115200, SERIAL_8N1, MODEM_RX, MODEM_TX);

  // Restore LCD
  delay(1000);
  lcd.init(); // CRITICAL: Re-init LCD after Modem power spike
  lcd.backlight();
  SerialMon.println("LCD Backlight RESTORED.");
  delay(2000);

  // 4. Initialize Modem & Network (NON-BLOCKING)
  SerialMon.println("Initializing modem...");
  modem.init();

  SerialMon.print("Checking cellular network (max 10s wait)...");
  if (!modem.waitForNetwork(10000L)) {
    SerialMon.println(" taking too long. Proceeding Anyway.");
  } else {
    SerialMon.println(" success!");
    // Sync time now that we have network signal
    if (WiFi.status() != WL_CONNECTED) {
      SerialMon.println("Syncing time from Cellular Network...");
      syncTimeFromModem();
    }
  }

  // Power on GNSS
  delay(1000); // Give the system a moment to stabilize after network search
  SerialMon.println("Powering on GNSS...");
#if defined(TINY_GSM_MODEM_A7670)
  SerialAT.println("AT+CGNSSPWR=1");
  delay(500);
  SerialAT.println("AT+CGPS=1");
#elif defined(TINY_GSM_MODEM_SIM7600)
  SerialAT.println("AT+CGPS=1");
#endif
  delay(1000);

  // Force SMS Text Mode and GSM Character Set for reliability
  SerialAT.println("AT+CMGF=1");
  delay(100);
  SerialAT.println("AT+CSCS=\"GSM\"");
  delay(100);

  SerialMon.println("================================");

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("SYSTEM READY");
  lcd.setCursor(0, 1);
  float voltage = getBatteryVoltage();
  int pct = getBatteryPercent(voltage);
  String bStr = "BATT: " + String(pct) + "%";
  if (isBatteryCharging(voltage))
    bStr += " [CHG]";
  lcd.print(bStr + "         ");

  // Initialize SD Card
  SerialMon.print("Initializing SD Card...");
  sdSPI.begin(SD_SCLK, SD_MISO, SD_MOSI, SD_CS);
  if (!SD.begin(SD_CS, sdSPI)) {
    SerialMon.println(" failed! (Local Storage Off)");
  } else {
    SerialMon.println(" success!");
    if (WiFi.status() == WL_CONNECTED || connectSupabase()) {
      SerialMon.println("Syncing members from Supabase...");
      syncAllMembers();
    }
    // file checks...
    if (!SD.exists("/attendance.csv")) {
      File file = SD.open("/attendance.csv", FILE_WRITE);
      if (file) {
        file.println("UID,PersonType,Name,Status,Timestamp,Latitude,Longitude");
        file.close();
      }
    }
    if (!SD.exists("/members.csv")) {
      File file = SD.open("/members.csv", FILE_WRITE);
      if (file) {
        file.println("UID,Type,Name,Phone,Status,Extra1,Extra2");
        file.close();
      }
    }
    if (!SD.exists("/pending.csv")) {
      File file = SD.open("/pending.csv", FILE_WRITE);
      if (file) {
        file.println("UID,Status,Timestamp,Table");
        file.close();
      }
    }
  }

  showIdleScreen();
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  // Flush stale modem responses (like OK/ERROR from early commands)
  while (SerialAT.available())
    SerialAT.read();

  // NOTE: Brownout detector is LEFT DISABLED to prevent restarts during power
  // spikes.
}

void syncTimeFromModem() {
  int yr, mo, dy, hr, mn, sc;
  float tz;
  if (modem.getNetworkTime(&yr, &mo, &dy, &hr, &mn, &sc, &tz)) {
    struct tm t;
    memset(&t, 0, sizeof(t)); // Clear struct to avoid garbage values
    // modem returns year like 2026. struct tm wants years since 1900.
    t.tm_year = (yr < 100) ? (yr + 2000 - 1900) : (yr - 1900);
    t.tm_mon = mo - 1;
    t.tm_mday = dy;
    t.tm_hour = hr;
    t.tm_min = mn;
    t.tm_sec = sc;
    t.tm_isdst = -1; // Let the system handle DST

    // mktime converts local time components (using TZ) to UTC time_t
    time_t now = mktime(&t);
    if (now > 0) {
      struct timeval tv = {.tv_sec = now};
      settimeofday(&tv, NULL);
      SerialMon.println("System clock synced from Modem!");
    }
  }
}

void centerText(String text, int row) {
  int len = text.length();
  if (len > 20)
    text = text.substring(0, 20);
  int pos = (20 - text.length()) / 2;
  lcd.setCursor(pos, row);
  lcd.print(text);
}

void updateLCDClock() {
  struct tm timeinfo;
  if (!getLocalTime(&timeinfo))
    return;

  char dateStr[21];
  strftime(dateStr, sizeof(dateStr), "%b %d, %Y  %a", &timeinfo);
  lcd.setCursor(0, 2);
  lcd.print(dateStr);

  char timeStr[21];
  strftime(timeStr, sizeof(timeStr), "    %I:%M:%S %p    ", &timeinfo);
  lcd.setCursor(0, 3);
  lcd.print(timeStr);
}

void showIdleScreen() {
  lcd.clear();
  centerText("VILLA NUEVA S.H.S", 0);
  centerText("ATTENDANCE SYSTEM", 1);

  // Show Battery on Idle
  float v = getBatteryVoltage();
  int pct = getBatteryPercent(v);
  String bStr = "BATT: " + String(pct) + "%";
  if (isBatteryCharging(v))
    bStr += " [CHG]";
  lcd.setCursor(0, 2);
  centerText(bStr, 2);

  updateLCDClock();
}

String getISO8601PHT() {
  struct tm timeinfo;
  char buffer[35];
  if (getLocalTime(&timeinfo)) {
    strftime(buffer, sizeof(buffer), "%Y-%m-%dT%H:%M:%S+08:00", &timeinfo);
    return String(buffer);
  }

  // Fallback to modem
  int yr, mo, dy, hr, mn, sc;
  float tz;
  if (modem.getNetworkTime(&yr, &mo, &dy, &hr, &mn, &sc, &tz)) {
    if (yr < 100)
      yr += 2000;
    sprintf(buffer, "%04d-%02d-%02dT%02d:%02d:%02d+08:00", yr, mo, dy, hr, mn,
            sc);
    return String(buffer);
  }
  return "";
}

bool isSystemOnline() { return (WiFi.status() == WL_CONNECTED); }

bool connectSupabase() { return (WiFi.status() == WL_CONNECTED); }

void logToSD(String uid, String type, String name, String status,
             String timestamp, String lat, String lon) {
  File file = SD.open("/attendance.csv", FILE_APPEND);
  if (file) {
    file.print(uid);
    file.print(",");
    file.print(type);
    file.print(",");
    file.print(name);
    file.print(",");
    file.print(status);
    file.print(",");
    file.print(timestamp);
    file.print(",");
    file.print(lat);
    file.print(",");
    file.println(lon);
    file.close();
    SerialMon.println("Local log updated with GNSS.");
  }
}

void triggerBuzzer() {
  for (int i = 0; i < 3; i++) {
    digitalWrite(BUZZER_PIN, HIGH);
    delay(100);
    digitalWrite(BUZZER_PIN, LOW);
    delay(50);
  }
}

void logToPending(String uid, String status, String timestamp,
                  String tableName) {
  File file = SD.open("/pending.csv", FILE_APPEND);
  if (file) {
    file.print(uid);
    file.print(",");
    file.print(status);
    file.print(",");
    file.print(timestamp);
    file.print(",");
    file.println(tableName);
    file.close();
    SerialMon.println("Added to pending sync: " + uid + " (" + status +
                      ") Table: " + tableName);
  } else {
    SerialMon.println("SD Error: Failed to open /pending.csv");
  }
}

String getGNSS() {
  // Clear any leftover data in buffer
  while (SerialAT.available())
    SerialAT.read();

#if defined(TINY_GSM_MODEM_SIM7600)
  SerialAT.println("AT+CGPSINFO");
#else
  SerialAT.println("AT+CGNSSINFO");
#endif

  // Wait for response with timeout
  unsigned long start = millis();
  String res = "";
  while (millis() - start < 1000) { // Max 1s wait
    while (SerialAT.available()) {
      res += (char)SerialAT.read();
    }
    if (res.indexOf("OK") != -1 || res.indexOf("ERROR") != -1)
      break;
    delay(10);
  }

  // Parse response
  int idx = -1;
#if defined(TINY_GSM_MODEM_SIM7600)
  idx = res.indexOf("+CGPSINFO:");
  int offset = 10;
#else
  idx = res.indexOf("+CGNSSINFO:");
  int offset = 11;
#endif

  if (idx >= 0) {
    int endIdx = res.indexOf("\r\n", idx);
    String dataRow = (endIdx != -1) ? res.substring(idx + offset, endIdx)
                                    : res.substring(idx + offset);

    // Parse comma separated values
    int c[6];
    c[0] = dataRow.indexOf(","); // after mode
    for (int i = 1; i < 6; i++) {
      c[i] = dataRow.indexOf(",", c[i - 1] + 1);
    }

    if (c[4] > c[3] && c[3] > c[2]) {
      String latRaw = dataRow.substring(c[0] + 1, c[1]);
      String latSide = dataRow.substring(c[1] + 1, c[2]);
      String lonRaw = dataRow.substring(c[2] + 1, c[3]);
      String lonSide = dataRow.substring(c[3] + 1, c[4]);

      if (latRaw.length() > 0 && lonRaw.length() > 0) {
        return (latSide == "S" ? "-" : "") + latRaw + "," +
               (lonSide == "W" ? "-" : "") + lonRaw;
      }
    }
  }

  // If we get here, no fix yet or error
  return "No Fix,No Fix";
}

bool checkLocalMember(String uid, String &name, String &type, String &phone,
                      String &lastStatus, String &extra1, String &extra2) {
  File file = SD.open("/members.csv", FILE_READ);
  if (!file)
    return false;
  while (file.available()) {
    String line = file.readStringUntil('\n');
    if (line.startsWith(uid + ",")) {
      int c1 = line.indexOf(",");
      int c2 = line.indexOf(",", c1 + 1);
      int c3 = line.indexOf(",", c2 + 1);
      int c4 = line.indexOf(",", c3 + 1);
      int c5 = line.indexOf(",", c4 + 1);
      int c6 = line.indexOf(",", c5 + 1);

      type = (c2 > c1) ? line.substring(c1 + 1, c2) : "";
      name = (c3 > c2) ? line.substring(c2 + 1, c3) : "";
      phone = (c4 > c3) ? line.substring(c3 + 1, c4) : "";
      lastStatus = (c5 > c4) ? line.substring(c4 + 1, c5) : "TIME OUT";
      extra1 = (c6 > c5) ? line.substring(c5 + 1, c6)
                         : (c5 > 0 ? line.substring(c5 + 1) : "");
      extra2 = (c6 > 0) ? line.substring(c6 + 1) : "";

      name.trim();
      phone.trim();
      lastStatus.trim();
      extra1.trim();
      extra2.trim();
      file.close();
      SerialMon.println("DEBUG: Card recognized as: " + name + " (" + type +
                        ")");
      return true;
    }
  }
  file.close();
  return false;
}

String extractJSONValue(String json, String key) {
  String searchKey = "\"" + key + "\"";
  int keyIdx = json.indexOf(searchKey);
  if (keyIdx == -1)
    return "";

  int colonIdx = json.indexOf(":", keyIdx + searchKey.length());
  if (colonIdx == -1)
    return "";

  // Find start of value after colon
  int startPos = colonIdx + 1;
  while (startPos < json.length() && isspace(json[startPos]))
    startPos++;

  if (json[startPos] == '\"') {
    // Quoted string value
    int endQuote = json.indexOf("\"", startPos + 1);
    if (endQuote != -1) {
      String val = json.substring(startPos + 1, endQuote);
      val.replace(",", " "); // Sanitize for CSV
      val.trim();
      return val;
    }
  } else {
    // Non-quoted value (number, null, boolean)
    int endVal = json.indexOf(",", startPos);
    if (endVal == -1)
      endVal = json.indexOf("}", startPos);
    if (endVal != -1) {
      String val = json.substring(startPos, endVal);
      val.trim();
      if (val == "null")
        return "";
      val.replace(",", " ");
      return val;
    }
  }
  return "";
}

void syncMemberToSD(String uid, String type, String name, String phone,
                    String status, String extra1, String extra2) {
  // Only update if it's a new member or a registration placeholder
  // This avoids rewriting the entire file on every scan which wears out SD
  // cards.
  String oldName, oldType, oldPhone, oldStatus, oldEx1, oldEx2;
  bool exists = checkLocalMember(uid, oldName, oldType, oldPhone, oldStatus,
                                 oldEx1, oldEx2);

  if (exists && !oldName.equalsIgnoreCase("P_REG") &&
      !name.equalsIgnoreCase("P_REG")) {
    if (oldStatus == status)
      return; // No change needed, skip rewrite
  }

  File readFile = SD.open("/members.csv", FILE_READ);
  File writeFile = SD.open("/temp_mem.csv", FILE_WRITE);

  if (!writeFile) {
    SerialMon.println("SD Error: Could not create temp file for sync");
    if (readFile)
      readFile.close();
    return;
  }

  bool found = false;
  String newEntry = uid + "," + type + "," + name + "," + phone + "," + status +
                    "," + extra1 + "," + extra2;

  if (readFile) {
    while (readFile.available()) {
      String line = readFile.readStringUntil('\n');
      line.trim();
      if (line.length() < 5)
        continue;

      if (line.startsWith(uid + ",")) {
        writeFile.println(newEntry);
        found = true;
      } else {
        writeFile.println(line);
      }
    }
    readFile.close();
  }

  if (!found)
    writeFile.println(newEntry);
  writeFile.close();

  SD.remove("/members.csv");
  if (!SD.rename("/temp_mem.csv", "/members.csv")) {
    // Fallback if rename fails
    File src = SD.open("/temp_mem.csv", FILE_READ);
    File dst = SD.open("/members.csv", FILE_WRITE);
    if (src && dst) {
      while (src.available())
        dst.write(src.read());
      src.close();
      dst.close();
    }
    SD.remove("/temp_mem.csv");
  }

  SerialMon.println("Member database updated: " + uid);
}

void parseAndSync(const String &payload, String type, String phoneKey,
                  File &f) {
  int pos = 0;
  SerialMon.println("Parsing " + type + " data (Robust Mode)...");
  while ((pos = payload.indexOf("{", pos)) != -1) {
    int end = payload.indexOf("}", pos);
    if (end == -1)
      break;
    String obj = payload.substring(pos, end + 1);

    String uid = extractJSONValue(obj, "uid");
    String fn = extractJSONValue(obj, "first_name");
    String ln = extractJSONValue(obj, "last_name");
    String ph = extractJSONValue(obj, phoneKey);
    String st = extractJSONValue(obj, "status");
    if (st == "")
      st = "TIME OUT";

    String ex1 = "", ex2 = "";
    if (type == "Student") {
      ex1 = extractJSONValue(obj, "guardian_name");
      ex2 = extractJSONValue(obj, "grade_level");
    } else {
      ex1 = extractJSONValue(obj, "position");
      ex2 = extractJSONValue(obj, "schedule");
    }

    String fullName = fn;
    if (ln.length() > 0) {
      if (fullName.length() > 0)
        fullName += " ";
      fullName += ln;
    }

    uid.trim();
    if (uid.length() > 0) {
      f.print(uid);
      f.print(",");
      f.print(type);
      f.print(",");
      f.print(fullName);
      f.print(",");
      f.print(ph);
      f.print(",");
      f.print(st);
      f.print(",");
      f.print(ex1);
      f.print(",");
      f.println(ex2);
    }
    pos = end + 1;
  }
}

bool fetchIndividualMember(String uid) {
  if (WiFi.status() != WL_CONNECTED)
    return false;

  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;

  String tables[] = {"students", "faculty", "staff"};
  String types[] = {"Student", "Faculty", "Staff"};
  String phoneKeys[] = {"guardian_number", "phone", "phone"};

  for (int i = 0; i < 3; i++) {
    String url = String(SUPABASE_URL) + "/rest/v1/" + tables[i] + "?uid=eq." +
                 uid + "&select=*";
    http.begin(client, url);
    http.addHeader("apikey", SUPABASE_KEY);
    http.addHeader("Authorization", "Bearer " + String(SUPABASE_KEY));

    int code = http.GET();
    if (code == 200) {
      String payload = http.getString();
      if (payload.indexOf("{") != -1) {
        // Found! Save to SD and return
        String fn = extractJSONValue(payload, "first_name");
        String ln = extractJSONValue(payload, "last_name");
        String ph = extractJSONValue(payload, phoneKeys[i]);
        String st = extractJSONValue(payload, "status");
        if (st == "")
          st = "TIME OUT";

        String ex1 = "", ex2 = "";
        if (i == 0) {
          ex1 = extractJSONValue(payload, "guardian_name");
          ex2 = extractJSONValue(payload, "grade_level");
        } else {
          ex1 = extractJSONValue(payload, "position");
          ex2 = extractJSONValue(payload, "schedule");
        }

        String fullName = fn + (ln.length() > 0 ? " " + ln : "");
        syncMemberToSD(uid, types[i], fullName, ph, st, ex1, ex2);
        http.end();
        return true;
      }
    }
    http.end();
  }
  return false;
}

void syncAllMembers() {
  if (WiFi.status() != WL_CONNECTED)
    return;

  SerialMon.println("\n[--- STARTING FULL MEMBER RE-SYNC ---]");
  File f = SD.open("/temp_members.csv", FILE_WRITE);
  if (!f) {
    SerialMon.println("SD Error: Could not create temp file");
    return;
  }
  f.println("UID,Type,Name,Phone,Status,Extra1,Extra2");

  struct SyncTask {
    String url;
    String type;
    String phoneKey;
  };
  SyncTask tasks[] = {
      {String(SUPABASE_URL) + "/rest/v1/"
                              "students?select=uid,first_name,last_name,"
                              "guardian_number,status,guardian_name,grade_level",
       "Student", "guardian_number"},
      {String(SUPABASE_URL) + "/rest/v1/"
                              "faculty?select=uid,first_name,last_name,phone,"
                              "status,position,schedule",
       "Faculty", "phone"},
      {String(SUPABASE_URL) + "/rest/v1/"
                              "staff?select=uid,first_name,last_name,phone,"
                              "status,position,schedule",
       "Staff", "phone"}};

  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;

  for (int i = 0; i < 3; i++) {
    http.begin(client, tasks[i].url);
    http.addHeader("apikey", SUPABASE_KEY);
    http.addHeader("Authorization", String("Bearer ") + String(SUPABASE_KEY));
    int code = http.GET();
    if (code == 200) {
      parseAndSync(http.getString(), tasks[i].type, tasks[i].phoneKey, f);
      SerialMon.println("Synced " + tasks[i].type + "...");
    } else {
      SerialMon.println("Failed to sync " + tasks[i].type +
                        ". Code: " + String(code));
    }
    http.end();
  }

  f.close();

  // Safe Swap
  if (SD.exists("/members.csv"))
    SD.remove("/members.csv");
  File fS = SD.open("/temp_members.csv", FILE_READ);
  File fD = SD.open("/members.csv", FILE_WRITE);
  if (fS && fD) {
    while (fS.available())
      fD.write(fS.read());
    fS.close();
    fD.close();
    SD.remove("/temp_members.csv");
    SerialMon.println("[--- FULL SYNC COMPLETE ---]\n");
  } else {
    SerialMon.println("Critical Error swapping files!");
  }
}

float getBatteryVoltage() {
  uint32_t raw = 0;
  for (int i = 0; i < 10; i++) {
    raw += analogRead(ADC_PIN);
    delay(5);
  }
  raw /= 10;
  float voltage =
      (raw / 4095.0) * 2.0 * 3.3 * 1.1; // 2:1 divider + 3.3V ref + 1.1 offset
  return voltage;
}

bool isBatteryCharging(float voltage) {
  // If voltage is significantly higher than the typical battery max (4.2V),
  // it implies USB power is connected and actively charging.
  return (voltage > 4.25);
}

int getBatteryPercent(float voltage) {
  if (voltage > 4.2)
    return 100; // Cap at 100%
  int percent = (int)((voltage - 3.4) / (4.2 - 3.4) * 100.0);
  if (percent < 0)
    percent = 0;
  return percent;
}

String getStudentStatus(int hour, int minute) {
  int totalMins = hour * 60 + minute;

  // Morning Session
  if (totalMins >= 360 && totalMins <= 480)
    return "TIME IN"; // 6:00 - 8:00 AM
  if (totalMins >= 481 && totalMins <= 630)
    return "LATE"; // 8:01 - 10:30 AM
  if (totalMins >= 631 && totalMins <= 740)
    return "TIME OUT"; // 10:31 - 12:20 PM

  // Afternoon Session
  if (totalMins >= 741 && totalMins <= 840)
    return "TIME IN"; // 12:21 - 2:00 PM
  if (totalMins >= 841 && totalMins <= 960)
    return "LATE"; // 2:01 - 4:00 PM
  if (totalMins >= 961 && totalMins <= 1080)
    return "TIME OUT"; // 4:01 - 6:00 PM

  return "OUT OF RANGE";
}

String getStaffStatus(int hour, int minute) {
  int totalMins = hour * 60 + minute;
  if (totalMins >= 360 && totalMins < 720)
    return "TIME IN"; // 6:00 AM - 12:00 PM (Noon)
  if (totalMins >= 720 && totalMins <= 1080)
    return "TIME OUT"; // 12:00 PM - 6:00 PM
  return "OUT OF RANGE";
}

bool sendToSupabase(String uid, String status, String isoTimestamp,
                    String tableName) {
  if (WiFi.status() != WL_CONNECTED)
    return false;

  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;

  String json = "{\"uid\":\"" + uid + "\", \"status\":\"" + status + "\"";
  if (isoTimestamp.length() > 5) {
    json += ", \"timestamp\":\"" + isoTimestamp + "\"";
  }
  json += "}";

  bool success = false;

  // 1. Post to scans table
  http.begin(client, String(SUPABASE_URL) + "/rest/v1/scans");
  http.addHeader("apikey", SUPABASE_KEY);
  http.addHeader("Authorization", "Bearer " + String(SUPABASE_KEY));
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(json);

  if (code == 201 || code == 200) {
    // 2. Patch member status (Skip for UNKNOWN cards as they have no row to
    // update)
    if (status != "UNKNOWN") {
      http.end();
      http.begin(client, String(SUPABASE_URL) + "/rest/v1/" + tableName +
                             "?uid=eq." + uid);
      http.addHeader("apikey", SUPABASE_KEY);
      http.addHeader("Authorization", "Bearer " + String(SUPABASE_KEY));
      http.addHeader("Content-Type", "application/json");
      http.sendRequest("PATCH", "{\"status\":\"" + status + "\"}");
    }
    success = true;
  }

  http.end();
  return success;
}

bool syncPendingScans(bool onlyOne = false) {
  if (WiFi.status() != WL_CONNECTED)
    return false;
  if (!SD.exists("/pending.csv"))
    return false;

  File readFile = SD.open("/pending.csv", FILE_READ);
  if (!readFile)
    return false;

  // Read header
  if (readFile.available())
    readFile.readStringUntil('\n');

  if (!readFile.available()) {
    readFile.close();
    SD.remove("/pending.csv");
    return false;
  }

  // We only show the "Syncing" message in the Serial Monitor now
  // to avoid blocking the LCD for students who want to scan!

  File tempFile = SD.open("/temp_pending.csv", FILE_WRITE);
  if (!tempFile) {
    readFile.close();
    return false;
  }
  tempFile.println("UID,Status,Timestamp,Table"); // Header

  int syncCount = 0;
  bool moreData = false;
  bool processed = false;

  while (readFile.available()) {
    String line = readFile.readStringUntil('\n');
    line.trim();
    if (line.length() < 5)
      continue;

    if (!processed) {
      processed = true;
      int c1 = line.indexOf(",");
      int c2 = line.indexOf(",", c1 + 1);
      int c3 = line.indexOf(",", c2 + 1);

      if (c1 > 0 && c2 > c1) {
        String uid = line.substring(0, c1);
        String st = line.substring(c1 + 1, c2);
        String ts = (c3 > c2) ? line.substring(c2 + 1, c3) : "";
        String tbl = (c3 > 0) ? line.substring(c3 + 1) : "students";

        uid.trim();
        st.trim();
        ts.trim();
        tbl.trim();

        if (sendToSupabase(uid, st, ts, tbl)) {
          syncCount++;
        } else {
          tempFile.println(line);
        }
      }

      if (onlyOne) { // In individual mode, we stop here and copy the rest
        while (readFile.available())
          tempFile.println(readFile.readStringUntil('\n'));
        moreData = true;
        break;
      }
    } else {
      tempFile.println(line);
      moreData = true;
    }
  }

  readFile.close();
  tempFile.close();

  SD.remove("/pending.csv");
  if (SD.exists("/temp_pending.csv")) {
    SD.rename("/temp_pending.csv", "/pending.csv");
  }

  if (syncCount > 0) {
    SerialMon.println("[Background Sync] Sent 1 offline record.");
  }

  return moreData;
}

void updateAttendance(String uid) {
  String timeString = "Just Now";
  String isoTimestamp = "";
  int year = 0, month = 0, day = 0, hour = 0, minute = 0, second = 0;
  float timezone = 0;

  isoTimestamp = getISO8601PHT();

  // Use current values for status calculation
  struct tm ti;
  if (getLocalTime(&ti) && ti.tm_year > 100) { // Valid if year > 2000
    hour = ti.tm_hour;
    minute = ti.tm_min;
    year = ti.tm_year + 1900;
    month = ti.tm_mon + 1;
    day = ti.tm_mday;
  } else if (modem.getNetworkTime(&year, &month, &day, &hour, &minute, &second,
                                  &timezone)) {
    if (year < 100)
      year += 2000;
    syncTimeFromModem(); // Update system clock too
  }

  String ampm = (hour >= 12) ? "PM" : "AM";
  int h12 = hour % 12;
  if (h12 == 0)
    h12 = 12;
  timeString = String(h12) + ":" + (minute < 10 ? "0" : "") + String(minute) +
               ampm + " " + String(month) + "/" + String(day) + "/" +
               String(year);

  // 2. Process Member Logic locally using SD members.csv
  String name, type, phone, lastStatus, ex1, ex2;
  String nextStatus = "UNKNOWN";
  String tableName = "students"; // Default

  bool foundLocally =
      checkLocalMember(uid, name, type, phone, lastStatus, ex1, ex2);

  if (!foundLocally || name.equalsIgnoreCase("P_REG")) {
    SerialMon.println("New or pending card. Checking online...");
    if (isSystemOnline() && fetchIndividualMember(uid)) {
      checkLocalMember(uid, name, type, phone, lastStatus, ex1, ex2);
    }
  }

  if (name.length() > 0 && !name.equalsIgnoreCase("P_REG")) {
    if (type.equalsIgnoreCase("Student")) {
      nextStatus = getStudentStatus(hour, minute);
      if (nextStatus == "OUT OF RANGE")
        nextStatus = (lastStatus.equalsIgnoreCase("TIME IN") ||
                      lastStatus.equalsIgnoreCase("LATE"))
                         ? "TIME OUT"
                         : "TIME IN";
      tableName = "students";
    } else if (type.equalsIgnoreCase("Staff")) {
      nextStatus = getStaffStatus(hour, minute);
      if (nextStatus == "OUT OF RANGE")
        nextStatus =
            (lastStatus.equalsIgnoreCase("TIME IN")) ? "TIME OUT" : "TIME IN";
      tableName = "staff";
    } else {
      // Faculty
      nextStatus =
          (lastStatus.equalsIgnoreCase("TIME IN")) ? "TIME OUT" : "TIME IN";
      tableName = "faculty";
    }

    lcd.clear();
    centerText("** " + nextStatus + " **", 0);
    centerText(name, 1);
    if (type.equalsIgnoreCase("Student")) {
      centerText("Grade Level: " + ex2, 2);
    } else {
      centerText("Type: " + type, 2);
    }
    centerText("Time: " + timeString.substring(0, 11), 3);

    // Immediate Local Updates & Logging
    String loc = getGNSS();
    int comma = loc.indexOf(",");
    logToSD(uid, type, name, nextStatus, timeString, loc.substring(0, comma),
            loc.substring(comma + 1));

    // Real-time Dashboard Update (if online)
    if (isSystemOnline() &&
        sendToSupabase(uid, nextStatus, isoTimestamp, tableName)) {
      SerialMon.println("Real-time sync success!");
      delay(1000); // Recovery breath
    } else {
      logToPending(uid, nextStatus, isoTimestamp, tableName);
    }

    syncMemberToSD(uid, type, name, phone, nextStatus, ex1, ex2);
    triggerBuzzer();

    // Send SMS immediately if phone number exists
    if (phone.length() > 5) {
      String cleanPhone = phone;
      cleanPhone.replace(" ", ""); // Remove spaces
      cleanPhone.trim();

      // Auto-prefix for Philippines (09xxxxxxxxx -> +639xxxxxxxxx)
      if (cleanPhone.startsWith("09") && cleanPhone.length() == 11) {
        cleanPhone = "+63" + cleanPhone.substring(1);
      }

      String msg = "";
      if (type.equalsIgnoreCase("Student")) {
        msg = "Good day Mr./Ms. " + ex1 + ",\n" + name + " has " + nextStatus +
              " at " + timeString +
              " today at Villanueva Senior High School. Thank you.";
      } else if (type.equalsIgnoreCase("Faculty")) {
        msg = name + ", " + ex1 + "\n" + nextStatus + ": " + timeString +
              " | Schedule: " + ex2;
      } else {
        msg = name + "\n" + nextStatus + ": " + timeString + "\n" + ex1;
      }

      SerialMon.println("Sending SMS to " + cleanPhone + "...");
      if (modem.sendSMS(cleanPhone, msg)) {
        SerialMon.println("-> SMS Sent Successfully!");
      } else {
        SerialMon.println("-> SMS Sending FAILED!");
      }
      delay(1000); // Recovery breath from high GSM current draw
    }
  } else {
    // Unknown Card Handling
    lcd.clear();
    centerText("UNKNOWN CARD!", 0);
    centerText("UID: " + uid, 1);
    centerText("Please register", 2);
    centerText("via Desktop App", 3);

    // Prioritize signaling the desktop immediately
    if (isSystemOnline() &&
        sendToSupabase(uid, "UNKNOWN", isoTimestamp, "students")) {
      SerialMon.println("New card signaled to desktop instantly.");
      delay(1000); // Recovery breath
    } else {
      logToPending(uid, "UNKNOWN", isoTimestamp, "students");
    }

    // Capture location and log to SD AFTER the signal is sent
    String loc = getGNSS();
    int comma = loc.indexOf(",");
    logToSD(uid, "UNKNOWN", "N/A", "REGISTER", timeString,
            loc.substring(0, comma), loc.substring(comma + 1));
    syncMemberToSD(uid, "UNKNOWN", "P_REG", "N/A", "REGISTER", "N/A", "N/A");
  }

  delay(1500);
  showIdleScreen();
}

void loop() {
  if (mfrc522.PICC_IsNewCardPresent() && mfrc522.PICC_ReadCardSerial()) {
    String uid = "";
    for (byte i = 0; i < mfrc522.uid.size; i++) {
      uid += String(mfrc522.uid.uidByte[i] < 0x10 ? "0" : "");
      uid += String(mfrc522.uid.uidByte[i], HEX);
    }
    uid.toUpperCase();

    SerialMon.println("\n[--- CARD SCANNED: " + uid + " ---]");
    centerText("Processing...", 1);

    updateAttendance(uid);

    mfrc522.PICC_HaltA();
    mfrc522.PCD_StopCrypto1();
  }

  // Periodic Sync Check
  static unsigned long lastSyncCheck = 0;
  if (millis() - lastSyncCheck > 5000) { // Check every 5 seconds
    lastSyncCheck = millis();
    if (isSystemOnline() || wifiJustConnected) {
      if (wifiJustConnected)
        wifiJustConnected = false;

      // Non-blocking sync: process only ONE record per loop cycle
      if (syncPendingScans(true)) {
        lastSyncCheck = millis() - 4500; // Fast-track: check again in 500ms
      }

      // Periodic Full Sync (every 30 mins)
      static unsigned long lastFullSync = 0;
      if (millis() - lastFullSync > 1800000) {
        lastFullSync = millis();
        syncAllMembers();
      }
    }
  }
  // Update real-time clock on LCD
  static unsigned long lastClockTick = 0;
  if (millis() - lastClockTick >= 1000) {
    lastClockTick = millis();
    updateLCDClock();
  }

  // Robust Offline Time Sync Retry (every 10 minutes)
  static unsigned long lastOfflineTimeSync = 0;
  if (WiFi.status() != WL_CONNECTED && (millis() - lastOfflineTimeSync > 600000)) {
    lastOfflineTimeSync = millis();
    SerialMon.println("[Background] Checking Modem Time Sync...");
    syncTimeFromModem();
  }

  while (SerialAT.available())
    SerialMon.write(SerialAT.read());
  delay(10); // Yield to background WiFi tasks
}

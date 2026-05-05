# 📌 Villa Nueva S.H.S Attendance System - User Manual

![System Banner](file:///C:/Users/kimjie/.gemini/antigravity/brain/b32b8247-aec0-40e0-a0dc-4e40c6d0e3c2/system_overview_banner_1776916084759.png)

Welcome to the official User Manual for the **Villa Nueva S.H.S RFID Attendance System**. This system integrates hardware-based card scanning with a cloud-synced desktop application to provide real-time attendance tracking and automated SMS notifications.

### 🌟 Key Features
- **Instant SMS**: Automatically notifies parents/guardians the moment a student scans in.
- **Offline Resilience**: Automatically logs attendance to the SD card if WiFi is down, syncing later.
- **Auto-Registration**: The desktop station immediately focuses on the registration form for new cards.
- **Multi-Shift Logic**: Specialized reporting for Morning/Afternoon sessions and Late detection.
- **Professional Exports**: Categorized Excel reports organized by Grade, Section, and Position.

### 📑 Master System Flowchart

This diagram shows the complete end-to-end lifecycle of the system, from initial setup to daily report generation.

![Master Flowchart Rendered](file:///C:/Users/kimjie/.gemini/antigravity/brain/b32b8247-aec0-40e0-a0dc-4e40c6d0e3c2/master_system_flowchart_v2_rendered_1776917065048.png)

```mermaid
flowchart TD
    %% Initial Phase
    Start([SYSTEM POWER ON]) --> Init[Initialize Hardware & WiFi]
    Init --> Idle[Idle: LCD Displays Time & Battery]
    
    %% Operational Phase
    Idle --> Scan[RFID Card Tapped]
    Scan --> Check{Check SD/Cloud}
    
    %% Decision Branch
    Check -- KNOWN --> Sync[Log to Supabase & Send SMS]
    Check -- UNKNOWN --> Reg[Desktop App: Registration Prompt]
    
    %% Registration Step
    Reg --> Input[Admin: Input Member Details]
    Input --> Save[Save to DB: Account Activated]
    Save --> Idle
    
    %% Data Flow
    Sync --> Dash[Update Live Dashboard]
    Dash --> Idle
    
    %% Admin Phase
    Idle -- PERIODIC --> Export[Admin: Trigger Excel Export]
    Export --> Files[Reports Categorized by Grade/Section]
    Files --> Done([CYCLE COMPLETE])
```

---

## 🏗️ System Architecture

![System Diagram](file:///C:/Users/kimjie/.gemini/antigravity/brain/b32b8247-aec0-40e0-a0dc-4e40c6d0e3c2/ttgo_a7670g_system_diagram_1776916273466.png)

The system follows a structured four-tier architecture:

```mermaid
graph TD
    subgraph Layer1 [HARDWARE LAYER]
        A[TTGO T-A7670G]
        B[RFID Scanner]
        C[LCD Display]
    end
    
    subgraph Layer2 [NETWORK LAYER]
        D((WiFi SYNC))
        E((LTE / SMS))
    end
    
    subgraph Layer3 [CLOUD LAYER]
        F[(Supabase DB)]
    end
    
    subgraph Layer4 [APPLICATION LAYER]
        G[Desktop Dashboard]
        H[Excel Reports]
    end

    A <--> D
    A --> E
    D <--> F
    F <--> G
    G --> H
```

---

## 🛠 Hardware Setup (TTGO T-A7670G Focus)

### 1. Board Preparation
- **SIM Card**: Insert a Nano SIM card into the slot. Ensure it has SMS credits/load.
- **Antennas**: Connect both the **LTE/GSM Antenna** and the **GPS/GNSS Antenna** to their respective U.FL connectors.
- **Battery**: Use a 3.7V Li-ion battery (JST-PH 2.0 connector).
- **SD Card**: Insert a FAT32-formatted MicroSD card (max 32GB) for local data logging.

### 2. Component List
- **Controller**: LilyGo T-A7670G (ESP32-based)
- **Scanner**: RC522 RFID Module
- **Display**: LCD 20x4 with I2C Adapter
- **Feedback**: 5V Active Buzzer
- **Power**: 18650 Li-ion Battery or USB-C (5V/2A)

### 3. Detailed Wiring Diagram
| Component | ESP32 Pin | Logic |
| :--- | :--- | :--- |
| **LCD SDA** | Pin 33 | I2C Data |
| **LCD SCL** | Pin 32 | I2C Clock |
| **Buzzer** | Pin 25 | Active High |
| **RFID SS (SDA)**| Pin 21 | SPI Chip Select |
| **SD CS** | Pin 13 | SPI Chip Select |
| **SD MOSI** | Pin 15 | SPI Master Out |
| **SD MISO** | Pin 2 | SPI Master In |
| **SD SCLK** | Pin 14 | SPI Clock |
| **Modem RX/TX** | Pins 27 / 26 | UART Communication |
| **Modem Power** | Pin 12 | Hardware Power Toggle |
| **Modem PWRKEY**| Pin 4 | Soft Power Key |
| **Modem Reset** | Pin 5 | Hardware Reset |
| **Battery ADC** | Pin 35 | Voltage Sensing (0 - 4.2V) |

> [!WARNING]
> **RFID RST Pin**: Do NOT connect the RST pin of the RC522 to the ESP32. Leave it disconnected to prevent interference with firmware uploading.

---

## 💻 Software Installation Flow

```mermaid
flowchart LR
    A[Hardware Setup] --> B[Flash ESP32 Firmware]
    B --> C[Install Python 3.10+]
    C --> D[Install requirements.txt]
    D --> E[Run main.py Station]
    E --> F[System Ready!]
```

### 1. Hardware Firmware (Arduino IDE)
1.  Open `A7670G_TM_SMS.ino`.
2.  Install libraries: `TinyGsm`, `MFRC522`, `LiquidCrystal_I2C`, `HTTPClient`.
3.  Select Board: **ESP32 Dev Module** and click **Upload**.

### 2. Desktop Application (Python)
1.  Navigate to the `desktop_app` folder.
2.  Install dependencies: `pip install -r requirements.txt`.
3.  Run the application: `python main.py`.

---

## 📖 Daily Operation

### 1. Scanning In/Out
1.  Ensure the Handheld Device shows **"SYSTEM READY"** and a valid battery percentage.
2.  Tap an RFID Card on the scanner.
3.  **Success**: The device will beep 3 times and display the member's name.
4.  **Unknown**: The device will beep and notify the Desktop Station.

### 2. Registering New Members
When an unknown card is tapped:
1.  The Desktop App will automatically switch to the **Registration** tab.
2.  The `UID` is pre-filled.
3.  Select the **Account Type** (Student, Faculty, or Staff).
4.  Fill in the details (Name, Grade, Guardian Number, etc.).
5.  Click **Save Member**. The card is now permanently registered!

### 3. Generating Reports
1.  Go to the **Export Stats** tab in the Desktop App.
2.  Click **Generate Excel Report**.
3.  The system will create a folder in your **Downloads** called `Attendance_Reports`, containing:
    - Daily attendance for each Grade and Section.
    - Master logs for Faculty and Staff.

---

## 🔄 System Logic Flow

![System Workflow rendered](file:///C:/Users/kimjie/.gemini/antigravity/brain/b32b8247-aec0-40e0-a0dc-4e40c6d0e3c2/system_workflow_flowchart_rendered_1776916632168.png)

```mermaid
flowchart TD
    A[Card Tapped] --> B{Recognized?}
    B -- YES --> C[Log to Cloud & SD]
    C --> D[Send SMS to Parent]
    D --> E[Update Dashboard]
    
    B -- NO --> F[Notify Desktop App]
    F --> G[Pop-up Registration Form]
    G --> H[Admin Saves Details]
    H --> E
```

---

## ❓ Troubleshooting

| Issue | Solution |
| :--- | :--- |
| **"WiFi Failed" on LCD** | Check your SSID and Password in the `.ino` file. Ensure the 2.4GHz network is active. |
| **Card not scanning** | Check the SPI wiring. Ensure the RFID module is getting sufficient 3.3V power. |
| **SMS not sending** | Ensure the SIM card has load/balance and the signal indicator shows `[📶]`. |
| **Desktop App not syncing** | Ensure the PC has internet access and the Supabase API keys are correct. |

---

> [!TIP]
> Always keep the Handheld Device's battery above 20% to ensure stable GSM transmission. For long-term use, keep it plugged into a 5V/2A power source.

*Built for Villa Nueva Senior High School.*

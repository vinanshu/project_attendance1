# Component Flowcharts

Below are the individual logic flows for the Handheld Device (Hardware) and the Desktop Application (Software).

---

## 1. Handheld Device Flow (ESP32 + A7670G)
This flowchart shows exactly what happens inside the device when a card is scanned.

```mermaid
flowchart TD
    Start([CARD SCANNED]) --> ReadUID[Read RFID UID]
    ReadUID --> SDCheck[Check local SD: members.csv]
    
    SDCheck -- FOUND --> Known[Identify Name & Next Status]
    SDCheck -- NOT FOUND --> Unknown[Mark as P_REG]
    
    Known --> LogSD[Log to attendance.csv]
    Unknown --> LogSD
    
    LogSD --> Online{Is WiFi Online?}
    
    Online -- YES --> SyncSupabase[Send to Supabase INSTANTLY]
    Online -- NO --> SyncPending[Add to pending.csv for later]
    
    SyncSupabase --> Action{Is it Known?}
    Action -- YES --> SMS[Send Automated SMS via GSM]
    Action -- NO --> Done([RE-ID REQUIRED])
    
    SMS --> Done
```

---

## 2. Desktop Application Flow (Python)
This flowchart shows how the desktop app handles background data and the user interface.

```mermaid
flowchart TD
    Init([APP START]) --> UI[Initialize Dashboards & Tabs]
    UI --> Thread[START POLLING THREAD]
    
    subgraph BackgroundThread [Polling Loop (Every 0.2s)]
        direction TB
        Fetch[Get Latest Scans from Supabase] --> Detect{New Unknown UID?}
        Detect -- YES --> Alert[Trigger Registration Auto-Switch]
        Detect -- NO --> UpdateDash[Update Dashboard Lists]
    end
    
    Alert --> Focus[Switch to Reg Tab & Focus Name Field]
    UpdateDash --> Refresh[Refresh UI View]
    
    subgraph AdminActions [User Actions]
        direction TB
        Input[Fill Registration Details] --> Submit[POST to Students/Faculty Table]
        Submit --> Clean[Clear Form & Set Scan as REGISTERED]
    end
    
    Focus --> Input
```

---

### Comparison Table

| Feature | Handheld Device (A7670G) | Desktop Application |
| :--- | :--- | :--- |
| **Primary Job** | Collect scans and send SMS | User Management and Live Display |
| **Speed** | Sends data in < 0.5s | Checks database every 0.2s |
| **Storage** | Local SD card backup | Cloud (Supabase) and Excel Reports |
| **Registration** | Creates temporary "P_REG" entry | Saves final member details |

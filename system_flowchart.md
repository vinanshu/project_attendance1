# System Flowchart - RFID Attendance System

This diagram illustrates the step-by-step logic of the system, from the initial RFID scan to the final dashboard update or user registration.

```mermaid
flowchart TD
    %% Step 1
    Start([CARD SCAN]) --> Step1[<b>STEP 1</b><br/>RFID Card is tapped on<br/>Handheld Device]
    
    %% Step 2
    Step1 --> Step2[<b>STEP 2</b><br/>Device beeps and sends<br/>instant signal to Cloud]
    
    %% Step 3
    Step2 --> Step3{<b>STEP 3</b><br/>Is the card known?}
    
    %% Step 4 - Path A (Known)
    Step3 -- YES --> Step4A[<b>STEP 4a</b><br/>Update Dashboard<br/>Student List]
    Step4A --> Step5A[<b>STEP 5a</b><br/>Send SMS to<br/>Parent/Member]
    Step5A --> End([DONE])
    
    %% Step 4 - Path B (Unknown)
    Step3 -- NO --> Step4B[<b>STEP 4b</b><br/>Desktop App Pops Up<br/>Registration Form]
    Step4B --> Step5B[<b>STEP 5b</b><br/>Admin Types Details into<br/>Focused Name Field]
    Step5B --> Step6B[<b>STEP 6b</b><br/>Card is Registered<br/>permanently]
    Step6B --> End
    
    %% Styling
    style Start fill:#f9f,stroke:#333,stroke-width:2px
    style End fill:#f9f,stroke:#333,stroke-width:2px
    style Step3 fill:#fff9c4,stroke:#fbc02d,stroke-width:2px
    style Step2 fill:#e3f2fd,stroke:#1e88e5,stroke-width:1px
    style Step4B fill:#fce4ec,stroke:#d81b60,stroke-width:2px
```

## Where is this implemented?

If you want to see the actual code for these steps, you can find them here:

*   **STEP 1 & 2 (Hardware)**: Inside `A7670G_TM_SMS.ino` in the `loop()` and `updateAttendance()` functions.
*   **STEP 3 & 4 (Cloud)**: This happens in **Supabase** when the device sends data to the `scans` table.
*   **STEP 4b (Desktop Pop-up)**: Inside `main.py` in the `poll_scans()` and `select_uid()` functions.
*   **STEP 5a (SMS)**: Inside `A7670G_TM_SMS.ino` at the end of the `updateAttendance()` function.

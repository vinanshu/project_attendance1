# Walkthrough - Faculty Support for A7670G RFID System

The RFID attendance system has been updated to support faculty members. The ESP32 firmware now recognizes both students and faculty, allowing for unified attendance tracking and automated SMS notifications.

## Changes Made

### ESP32 Firmware Update
Modified [A7670G_TM_SMS.ino](file:///c:/Users/kimjie/OneDrive/Desktop/sms/A7670G_TM_SMS.ino) to:
- **Multi-Table Query**: The system now searches the `students` table first; if the card is not found, it automatically checks the `faculty` table.
- **Dynamic Contact Information**:
  - For **Students**, it retrieves the `guardian_number`.
  - For **Faculty**, it retrieves the `phone` field.
- **Unified Attendance Tracking**: The scan status (TIME IN/TIME OUT) is updated in the specific table where the user was found.
- **Improved Error Handling**: Added robust reporting for Supabase connection issues.

## Verification Results

The code was verified through static analysis and logic review to ensure correct field mapping and database interaction.

### Manual Testing Steps for the User
1. **Upload Code**: Flash the updated [A7670G_TM_SMS.ino](file:///c:/Users/kimjie/OneDrive/Desktop/sms/A7670G_TM_SMS.ino) to your T-A7670G module.
2. **Faculty Scan**:
   - Register a faculty member in the Desktop App.
   - Scan their RFID card.
   - **Expected**: LCD shows `Faculty: [Name]`, `Status: TIME IN`, and the faculty member receives an SMS on their phone.
3. **Student Scan**:
   - Scan a registered student card.
   - **Expected**: LCD shows `Student: [Name]`, `Status: TIME IN/OUT`, and the guardian receives an SMS.
4. **Desktop Sync**:
   - Open the "Attendance Dashboard" in the Desktop App.
   - **Expected**: Both student and faculty scans appear in the live feed with correct icons (🎓 for Faculty, ✅/🔴 for Students).

## Summary of Logic
```mermaid
graph TD
    A[Card Scanned] --> B{Search Students}
    B -- Found --> C[Student Path]
    B -- Not Found --> D{Search Faculty}
    D -- Found --> E[Faculty Path]
    D -- Not Found --> F[Unknown Path]
    
    C --> G[Use Guardian Number]
    E --> H[Use Faculty Phone]
    
    G --> I[Notify & Update DB]
    H --> I
    F --> J[Mark as Unknown]
```

import PyInstaller.__main__
import os

def build_setup():
    print("--- Building Professional Setup Executable ---")
    
    # We bundle the previously built main app EXE as a data file into this setup EXE
    exe_to_bundle = os.path.join('dist', 'RFID_Attendance_System.exe')
    icon_png = 'app_icon.png'
    icon_ico = 'app_icon.ico'
    
    if not os.path.exists(exe_to_bundle):
        print(f"Error: {exe_to_bundle} not found! Run build_app.py first.")
        return

    params = [
        'installer_source.py',
        '--onefile',
        '--windowed',
        '--name=RFID_Attendance_Setup',
        f'--add-data={exe_to_bundle};.',
        f'--add-data={icon_ico};.',
        f'--icon={icon_ico}',
        '--clean',
        '--noconfirm'
    ]
    
    PyInstaller.__main__.run(params)
    print("--- Setup EXE Build Complete! Check 'dist/RFID_Attendance_Setup.exe' ---")

if __name__ == "__main__":
    build_setup()

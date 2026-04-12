import PyInstaller.__main__
import os
import sys

def build():
    # Define paths
    script_name = 'main.py'
    icon_png = 'app_icon.png'
    icon_ico = 'app_icon.ico'
    
    print(f"--- Starting Build for RFID Attendance System ---")
    
    if not os.path.exists(script_name):
        print(f"Error: {script_name} not found!")
        return

    # PyInstaller Arguments
    params = [
        script_name,
        '--onefile',
        '--windowed',
        '--name=RFID_Attendance_System',
        '--clean',
        '--noconfirm',
        '--collect-all=customtkinter'
    ]
    
    # Add ico for exe icon if exists
    if os.path.exists(icon_ico):
        params.append(f'--icon={icon_ico}')
        params.append(f'--add-data={icon_ico};.')
    
    # Add png for runtime fallback if exists
    if os.path.exists(icon_png):
        params.append(f'--add-data={icon_png};.')
    
    print(f"Running PyInstaller with params: {params}")
    PyInstaller.__main__.run(params)
    print(f"--- Build Complete! Check the 'dist' folder ---")

if __name__ == "__main__":
    build()

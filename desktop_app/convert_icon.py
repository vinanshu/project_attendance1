import os
from PIL import Image

def generate_ico():
    """
    Converts app_icon.png to app_icon.ico with multiple sizes 
    for professional Windows display (16x16 to 256x256).
    """
    png_path = "app_icon.png"
    ico_path = "app_icon.ico"
    
    if not os.path.exists(png_path):
        print(f"\n[!] Error: '{png_path}' not found.")
        print("    Please save the school logo as 'app_icon.png' in the 'desktop_app' folder first.")
        return

    print(f"\n[*] Processing '{png_path}'...")
    try:
        img = Image.open(png_path)
        
        # Standard Windows icon sizes (Multi-resolution)
        sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        
        # Save as multi-size ICO
        img.save(ico_path, format='ICO', sizes=sizes)
        print(f"[+] Success! Created professional icon: '{ico_path}'")
        print("    You can now use this for your PyInstaller build and Inno Setup.")
        
    except Exception as e:
        print(f"[!] Conversion failed: {e}")

if __name__ == "__main__":
    generate_ico()

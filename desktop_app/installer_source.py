import os
import sys
import shutil
import subprocess
import tkinter as tk
from tkinter import messagebox, ttk

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class InstallerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("RFID Attendance System Setup")
        self.root.geometry("500x350")
        self.root.resizable(False, False)
        
        # Branding
        self.app_name = "RFID Attendance System"
        self.exe_name = "RFID_Attendance_System.exe"
        self.install_dir = os.path.join(os.environ["LOCALAPPDATA"], "RFID_Attendance_System")
        
        # UI
        self.label = tk.Label(root, text=f"Welcome to the {self.app_name} Setup", font=("Helvetica", 16, "bold"), pady=20)
        self.label.pack()
        
        self.info = tk.Label(root, text=f"This will install the application to:\n{self.install_dir}", pady=10)
        self.info.pack()
        
        self.progress = ttk.Progressbar(root, orient="horizontal", length=400, mode="determinate")
        self.progress.pack(pady=20)
        
        self.status = tk.Label(root, text="Ready to install...", fg="gray")
        self.status.pack()
        
        self.btn_install = tk.Button(root, text="INSTALL NOW", font=("Helvetica", 12, "bold"), bg="#43A047", fg="white", 
                                    padx=20, pady=10, command=self.run_install)
        self.btn_install.pack(pady=20)

    def create_shortcut(self, target, shortcut_path, icon_path):
        shell_cmd = f'$s=(New-Object -ComObject WScript.Shell).CreateShortcut("{shortcut_path}");$s.TargetPath="{target}";$s.WorkingDirectory="{os.path.dirname(target)}";$s.IconLocation="{icon_path}";$s.Save()'
        subprocess.run(["powershell", "-Command", shell_cmd], capture_output=True)

    def run_install(self):
        self.btn_install.config(state="disabled")
        try:
            # 1. Create directory
            self.status.config(text="Creating directory...")
            self.progress["value"] = 20
            self.root.update()
            if not os.path.exists(self.install_dir):
                os.makedirs(self.install_dir)
            
            # 2. Extract files
            self.status.config(text="Extracting application files...")
            self.progress["value"] = 50
            self.root.update()
            source_exe = resource_path(self.exe_name)
            dest_exe = os.path.join(self.install_dir, self.exe_name)
            shutil.copy2(source_exe, dest_exe)
            
            source_icon = resource_path("app_icon.ico")
            dest_icon = os.path.join(self.install_dir, "app_icon.ico")
            if os.path.exists(source_icon):
                shutil.copy2(source_icon, dest_icon)
            
            # 3. Create Shortcuts
            self.status.config(text="Creating Desktop shortcut...")
            self.progress["value"] = 80
            self.root.update()
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            shortcut_path = os.path.join(desktop, f"{self.app_name}.lnk")
            self.create_shortcut(dest_exe, shortcut_path, dest_icon)
            
            # 4. Finish
            self.progress["value"] = 100
            self.status.config(text="Installation Successful!", fg="green")
            messagebox.showinfo("Success", f"{self.app_name} has been installed successfully!\n\nYou can now find it on your Desktop.")
            self.root.destroy()
            
        except Exception as e:
            messagebox.showerror("Installation Error", str(e))
            self.btn_install.config(state="normal")

if __name__ == "__main__":
    root = tk.Tk()
    app = InstallerApp(root)
    root.mainloop()

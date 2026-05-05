import customtkinter as ctk
import pandas as pd
from supabase import create_client, Client
import threading
import time
from datetime import datetime, timedelta
import os
import sys
from PIL import Image, ImageTk
import tkinter.messagebox as messagebox
import webbrowser

try:
    import winsound
except ImportError:
    winsound = None

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

# ==========================================
# CONFIGURATION & CREDENTIALS
# ==========================================
SUPABASE_URL = "https://jfirhsvemawnmjsfbvlt.supabase.co"
SUPABASE_KEY = "sb_publishable_56JeSmMAyi6bhbZj6dQokg_06XXLk8K"

# Modern Premium Theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class AttendanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Standard Settings
        self.title("VILLA NUEVA S.H.S - Desktop Attendance Station")
        self.geometry("1280x800")

        # Load Application Icon (Logo)
        try:
            icon_ico = resource_path("app_icon.ico")
            icon_png = resource_path("app_icon.png")
            
            if os.path.exists(icon_ico):
                self.iconbitmap(icon_ico)
            elif os.path.exists(icon_png):
                # Fallback to PNG if ICO isn't generated yet
                icon_img = ImageTk.PhotoImage(file=icon_png)
                self.wm_iconphoto(True, icon_img)
        except Exception as e:
            print(f"Icon Load Error: {e}")
        
        # Power User settings: Fullscreen
        self.is_fullscreen = True
        self.after(200, lambda: self.attributes("-fullscreen", True)) # Delayed for reliability
        self.state("zoomed") # Fallback maximization
        self.bind("<Escape>", lambda e: self.toggle_fullscreen(False))
        self.bind("<F11>", lambda e: self.toggle_fullscreen())

        # Supabase Client
        try:
            self.supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed to connect to Supabase: {e}")
            self.destroy()
            return

        # Voice Engine
        self.engine = None
        if pyttsx3:
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty('rate', 150)
            except:
                self.engine = None

        # State variables
        self.current_view = "dashboard"
        self.last_scan_id = None
        self.polling_active = True
        self.auto_reg_enabled = True
        self.is_edit_mode = False
        self.edit_uid = None
        self.member_data = {} # UID -> {name: x, type: y, ...}
        
        # UI Setup
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.setup_header()
        self.setup_sidebar()
        self.setup_views()
        
        # Start Clock & Polling
        self.update_clock()
        self.start_polling_thread()

    def toggle_fullscreen(self, val=None):
        if val is None:
            self.is_fullscreen = not self.is_fullscreen
        else:
            self.is_fullscreen = val
        self.attributes("-fullscreen", self.is_fullscreen)

    def setup_header(self):
        self.header = ctk.CTkFrame(self, height=80, corner_radius=0, fg_color="#0f172a")
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.header.grid_columnconfigure(1, weight=1)

        # Left: School Logo/Name
        self.school_info = ctk.CTkFrame(self.header, fg_color="transparent")
        self.school_info.grid(row=0, column=0, padx=30, pady=10)
        
        ctk.CTkLabel(self.school_info, text="VILLA NUEVA S.H.S", font=ctk.CTkFont(size=22, weight="bold"), text_color="#38bdf8").pack(anchor="w")
        ctk.CTkLabel(self.school_info, text="ATTENDANCE MONITORING STATION", font=ctk.CTkFont(size=11), text_color="gray").pack(anchor="w")

        # Center: Massive Clock
        self.clock_label = ctk.CTkLabel(self.header, text="00:00:00 AM", font=ctk.CTkFont(size=36, weight="bold"), text_color="white")
        self.clock_label.grid(row=0, column=1)
        
        self.date_label = ctk.CTkLabel(self.header, text="---, --- --, 202-", font=ctk.CTkFont(size=14), text_color="gray")
        self.date_label.place(relx=0.5, rely=0.85, anchor="center")

        # Right: Status Indicators
        self.status_panel = ctk.CTkFrame(self.header, fg_color="transparent")
        self.status_panel.grid(row=0, column=2, padx=30)
        
        self.db_status = ctk.CTkLabel(self.status_panel, text="● DB ONLINE", font=ctk.CTkFont(size=12, weight="bold"), text_color="#22c55e")
        self.db_status.pack(side="right", padx=10)

    def update_clock(self):
        now = datetime.now()
        self.clock_label.configure(text=now.strftime("%I:%M:%S %p"))
        self.date_label.configure(text=now.strftime("%A, %B %d, %Y"))
        self.after(1000, self.update_clock)

    def setup_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=150, corner_radius=0, fg_color="#1e293b")
        self.sidebar.grid(row=1, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(10, weight=1)

        # Nav Buttons
        self.nav_btns = {}
        self.create_nav_btn("DASHBOARD", "dashboard", 1)
        self.create_nav_btn("REGISTRATION", "registration", 2)
        self.create_nav_btn("MANAGEMENT", "management", 3)
        self.create_nav_btn("EXPORT STATS", "export", 4)

        self.quit_btn = ctk.CTkButton(self.sidebar, text="EXIT STATION", command=self.destroy, fg_color="transparent", text_color="#ef4444", hover_color="#450a0a", height=40)
        self.quit_btn.grid(row=11, column=0, padx=10, pady=20, sticky="ew")

    def create_nav_btn(self, text, view, row):
        btn = ctk.CTkButton(self.sidebar, text=text, command=lambda: self.switch_view(view),
                            fg_color="transparent", text_color="gray90", hover_color="#334155",
                            height=50, corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"), anchor="w")
        btn.grid(row=row, column=0, padx=10, pady=5, sticky="ew")
        self.nav_btns[view] = btn

    def setup_views(self):
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=1, column=1, sticky="nsew", padx=20, pady=20)
        self.main_container.grid_columnconfigure(0, weight=1)
        self.main_container.grid_rowconfigure(0, weight=1)

        # 1. Dashboard View
        self.dashboard_view = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.dashboard_view.grid_columnconfigure(0, weight=3) # Focus area
        self.dashboard_view.grid_columnconfigure(1, weight=2) # Tabs area
        self.dashboard_view.grid_rowconfigure(1, weight=1)

        # Stats Cards Top
        self.stats_cont = ctk.CTkFrame(self.dashboard_view, fg_color="transparent", height=100)
        self.stats_cont.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        self.stat_cards = {}
        self.create_stat_card("TOTAL MEMBERS", "total", "#38bdf8", 0)
        self.create_stat_card("STUDENTS", "student", "#10b981", 1)
        self.create_stat_card("FACULTY", "faculty", "#8b5cf6", 2)
        self.create_stat_card("STAFF", "staff", "#f59e0b", 3)

        # Large Focus Card
        self.focus_panel = ctk.CTkFrame(self.dashboard_view, fg_color="#1e293b", corner_radius=20)
        self.focus_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        
        self.focus_title = ctk.CTkLabel(self.focus_panel, text="RECENT ACTIVITY", font=ctk.CTkFont(size=14, weight="bold"), text_color="gray")
        self.focus_title.pack(pady=(30, 0))

        self.focus_name = ctk.CTkLabel(self.focus_panel, text="NO ACTIVITY", font=ctk.CTkFont(size=56, weight="bold"), text_color="white", wraplength=500)
        self.focus_name.pack(pady=(40, 10))
        
        self.focus_type = ctk.CTkLabel(self.focus_panel, text="SYSTEM INITIALIZED", font=ctk.CTkFont(size=18), text_color="#38bdf8")
        self.focus_type.pack()

        self.focus_status = ctk.CTkLabel(self.focus_panel, text="STANDBY", font=ctk.CTkFont(size=32, weight="bold"), fg_color="#334155", corner_radius=10, height=80, width=400)
        self.focus_status.pack(pady=50)
        
        self.focus_time = ctk.CTkLabel(self.focus_panel, text="--:--:-- --", font=ctk.CTkFont(size=20), text_color="gray")
        self.focus_time.pack(side="bottom", pady=40)

        # Tabs Card
        self.feed_panel = ctk.CTkFrame(self.dashboard_view, fg_color="#1e293b", corner_radius=20)
        self.feed_panel.grid(row=1, column=1, sticky="nsew", padx=(10, 0))
        
        self.feed_tabview = ctk.CTkTabview(self.feed_panel, fg_color="transparent")
        self.feed_tabview.pack(fill="both", expand=True, padx=10, pady=10)
        self.tabs = {}
        for name in ["ALL LOGS", "STUDENTS", "FACULTY", "STAFF"]:
            tab = self.feed_tabview.add(name)
            frame = ctk.CTkScrollableFrame(tab, fg_color="transparent")
            frame.pack(fill="both", expand=True)
            self.tabs[name] = frame

        # Common Views
        self.setup_common_views()
        self.switch_view("dashboard")

    def create_stat_card(self, label, key, color, col):
        card = ctk.CTkFrame(self.stats_cont, fg_color="#1e293b", height=100)
        card.grid(row=0, column=col, padx=10, pady=5, sticky="nsew")
        self.stats_cont.grid_columnconfigure(col, weight=1)
        ctk.CTkLabel(card, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color="gray").pack(pady=(15, 0))
        lbl = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=32, weight="bold"), text_color=color)
        lbl.pack(pady=(0, 15))
        self.stat_cards[key] = lbl

    def setup_common_views(self):
        # 2. Registration View
        self.registration_view = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.registration_view.grid_columnconfigure(0, weight=1)
        self.registration_view.grid_columnconfigure(1, weight=1)
        
        self.reg_left = ctk.CTkFrame(self.registration_view, fg_color="transparent")
        self.reg_left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.reg_right = ctk.CTkFrame(self.registration_view, fg_color="transparent")
        self.reg_right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        
        ctk.CTkLabel(self.reg_left, text="PENDING REGISTRATIONS", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(0, 20), anchor="w")
        self.unreg_table = ctk.CTkScrollableFrame(self.reg_left, height=500, fg_color="#1e293b")
        self.unreg_table.pack(fill="both", expand=True)
        
        self.reg_form_cont = ctk.CTkScrollableFrame(self.reg_right, fg_color="#1e293b", corner_radius=15)
        self.reg_form_cont.pack(fill="both", expand=True)
        ctk.CTkLabel(self.reg_form_cont, text="MEMBER FORM", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=20)
        
        self.form_fields = {}
        self.add_field("UID", "uid", placeholder="Select card or scan...")
        self.add_field("ACCOUNT TYPE", "type", field_type="option", values=["Student", "Faculty", "Staff"], command=self.on_type_change)
        self.add_field("FIRST NAME", "first_name")
        self.add_field("LAST NAME", "last_name")
        
        self.dynamic_form = ctk.CTkFrame(self.reg_form_cont, fg_color="transparent")
        self.dynamic_form.pack(fill="x") # Removed extra padding to match static fields
        self.submit_btn = ctk.CTkButton(self.reg_form_cont, text="SAVE MEMBER", command=self.submit_registration, height=50, fg_color="#10b981", font=ctk.CTkFont(size=14, weight="bold"))
        self.submit_btn.pack(pady=30, padx=30, fill="x")
        self.on_type_change("Student")

        # 3. Management View
        self.management_view = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.mgmt_top_cont = ctk.CTkFrame(self.management_view, fg_color="transparent")
        self.mgmt_top_cont.pack(fill="x", pady=(0, 10))
        self.search_entry = ctk.CTkEntry(self.mgmt_top_cont, placeholder_text="Search Name or UID...", width=400, height=40)
        self.search_entry.pack(side="left", padx=10)
        self.search_entry.bind("<KeyRelease>", lambda e: self.update_management_list())

        self.mgmt_tabview = ctk.CTkTabview(self.management_view, fg_color="#1e293b")
        self.mgmt_tabview.pack(fill="both", expand=True)
        self.mgmt_tabs = {}
        for name in ["ALL", "STUDENTS", "FACULTY", "STAFF"]:
            tab = self.mgmt_tabview.add(name)
            frame = ctk.CTkScrollableFrame(tab, fg_color="transparent")
            frame.pack(fill="both", expand=True)
            self.mgmt_tabs[name] = frame

        # 4. Export View
        self.export_view = ctk.CTkFrame(self.main_container, fg_color="#1e293b", corner_radius=20)
        ctk.CTkLabel(self.export_view, text="EXPORT STATION LOGS", font=ctk.CTkFont(size=32, weight="bold")).pack(pady=40)
        ctk.CTkButton(self.export_view, text="GENERATE EXCEL REPORT", command=self.export_to_excel, height=60, width=300, fg_color="#8b5cf6").pack(pady=10)

    def add_field(self, label, name, field_type="entry", values=None, command=None, placeholder="", parent=None):
        if parent is None: parent = self.reg_form_cont
        # Enhanced Label: Larger font and clearer positioning
        ctk.CTkLabel(parent, text=label, font=ctk.CTkFont(size=12, weight="bold"), text_color="#38bdf8").pack(pady=(15, 0), padx=30, anchor="w")
        if field_type == "entry": 
            widget = ctk.CTkEntry(parent, height=40, placeholder_text=placeholder, font=ctk.CTkFont(size=13))
        else: 
            widget = ctk.CTkOptionMenu(parent, values=values, command=command, height=40, font=ctk.CTkFont(size=13))
        widget.pack(pady=5, padx=30, fill="x")
        self.form_fields[name] = widget
        return widget

    def on_type_change(self, p_type):
        for child in self.dynamic_form.winfo_children(): child.destroy()
        for key in list(self.form_fields.keys()):
            if key not in ["uid", "type", "first_name", "last_name"]: del self.form_fields[key]
        if (p_type == "Student"):
            self.add_field("LRN", "lrn", placeholder="12-digit Learner Reference Number", parent=self.dynamic_form)
            self.add_field("GRADE LEVEL", "grade_level", field_type="option", values=[str(i) for i in range(1, 13)], parent=self.dynamic_form)
            self.add_field("COURSE/STRAND", "course", placeholder="e.g. STEM, HUMSS, ABM", parent=self.dynamic_form)
            self.add_field("SECTION", "section", placeholder="e.g. A, B, Section-1", parent=self.dynamic_form)
            self.add_field("GUARDIAN NAME", "guardian_name", parent=self.dynamic_form)
            self.add_field("GUARDIAN PHONE", "guardian_number", parent=self.dynamic_form)
        elif p_type == "Faculty":
            self.add_field("POSITION", "position", parent=self.dynamic_form)
            self.add_field("ADDRESS", "address", parent=self.dynamic_form)
            self.add_field("PHONE", "phone", parent=self.dynamic_form)
            self.add_field("SCHEDULE", "schedule", field_type="option", values=["7:30am - 4:30pm", "5:00pm - 4:30am"], parent=self.dynamic_form)
        elif p_type == "Staff":
            self.add_field("POSITION", "position", parent=self.dynamic_form)
            self.add_field("PHONE", "phone", parent=self.dynamic_form)
            self.add_field("EMAIL", "email", parent=self.dynamic_form)
            self.add_field("SCHEDULE", "schedule", field_type="option", values=["6am - 6pm","8am - 5pm","7am - 4pm","6pm - 6am"], parent=self.dynamic_form)

    def switch_view(self, name):
        self.current_view = name
        self.dashboard_view.grid_forget()
        self.registration_view.grid_forget()
        self.management_view.grid_forget()
        self.export_view.grid_forget()
        for k, v in self.nav_btns.items(): v.configure(fg_color="transparent", text_color="gray")
        self.nav_btns[name].configure(fg_color="#38bdf8", text_color="white")
        if name == "dashboard": self.dashboard_view.grid(row=0, column=0, sticky="nsew")
        elif name == "registration": 
            self.registration_view.grid(row=0, column=0, sticky="nsew")
            self.update_unregistered_table()
        elif name == "management":
            self.management_view.grid(row=0, column=0, sticky="nsew")
            self.update_management_list()
        elif name == "export": self.export_view.grid(row=0, column=0, sticky="nsew")

    def start_polling_thread(self):
        threading.Thread(target=self.poll_loop, daemon=True).start()

    def poll_loop(self):
        self.fetch_all_members()
        while self.polling_active:
            try:
                response = self.supabase.table("scans").select("*").order("timestamp", desc=True).limit(20).execute()
                scans = response.data
                if scans:
                    latest = scans[0]
                    if latest['id'] != self.last_scan_id:
                        self.last_scan_id = latest['id']
                        if latest['status'] == 'REGISTERED': self.fetch_all_members()
                        if latest['status'] == 'UNKNOWN' and self.auto_reg_enabled:
                            self.after(0, lambda u=latest['uid']: self.handle_unknown_scan(u))
                        self.after(0, lambda: self.update_dashboard_display(latest))
                        self.after(0, lambda: self.update_feed(scans))
            except Exception as e: print(f"Poll error: {e}")
            time.sleep(1)

    def handle_unknown_scan(self, uid):
        self.form_fields["uid"].delete(0, 'end')
        self.form_fields["uid"].insert(0, uid.upper())
        if self.current_view != "registration": self.switch_view("registration")
        self.speak(f"New card detected.")

    def update_dashboard_display(self, scan):
        uid, status = scan['uid'], scan['status']
        time_str = self.format_pht_time(scan['timestamp'])
        member = self.member_data.get(uid)
        
        if member:
            self.focus_name.configure(text=member['name'].upper())
            self.focus_type.configure(text=member['type'].upper(), text_color="#38bdf8")
            self.speak(f"{member['name']}, {status}")
        else:
            self.focus_name.configure(text=uid)
            self.focus_type.configure(text="UNKNOWN CARD", text_color="#ef4444")

        color = "#22c55e" if "IN" in status else "#f59e0b"
        if status == "UNKNOWN": color = "#ef4444"
        self.focus_status.configure(text=status, fg_color=color)
        self.focus_time.configure(text=time_str)
        self.update_stat_counts()

    def update_stat_counts(self):
        try:
            counts = {"total": 0, "Student": 0, "Faculty": 0, "Staff": 0}
            for m in self.member_data.values():
                counts["total"] += 1
                counts[m['type']] += 1
            for k, v in counts.items():
                key = k.lower()
                if key in self.stat_cards: self.stat_cards[key].configure(text=str(v))
        except: pass

    def update_feed(self, scans):
        for frame in self.tabs.values():
            for child in frame.winfo_children(): child.destroy()

        for scan in scans:
            member = self.member_data.get(scan['uid'])
            name = member['name'] if member else scan['uid']
            m_type = member['type'] if member else "UNKNOWN"
            time_str = self.format_pht_time(scan['timestamp'])
            
            # Target tabs
            target_tabs = ["ALL LOGS"]
            if m_type == "Student": target_tabs.append("STUDENTS")
            elif m_type == "Faculty": target_tabs.append("FACULTY")
            elif m_type == "Staff": target_tabs.append("STAFF")

            for tab_name in target_tabs:
                row = ctk.CTkFrame(self.tabs[tab_name], fg_color="#334155", height=40)
                row.pack(fill="x", pady=2, padx=5)
                ctk.CTkLabel(row, text=time_str, width=80).pack(side="left", padx=10)
                ctk.CTkLabel(row, text=name, font=ctk.CTkFont(weight="bold"), anchor="w", width=200).pack(side="left")
                ctk.CTkLabel(row, text=scan['status'], text_color="#38bdf8", width=100).pack(side="right", padx=10)

    def speak(self, text):
        if self.engine: threading.Thread(target=lambda: (self.engine.say(text), self.engine.runAndWait()), daemon=True).start()

    def fetch_all_members(self):
        try:
            temp_data = {}
            for table in ["students", "faculty", "staff"]:
                res = self.supabase.table(table).select("*").execute()
                for m in res.data:
                    temp_data[m['uid']] = {"name": f"{m['first_name']} {m['last_name']}", "type": table.capitalize().replace("Students", "Student")}
            self.member_data = temp_data
            self.after(0, self.update_stat_counts)
        except: pass

    def format_pht_time(self, ts):
        try:
            if '+08' in ts: dt = datetime.fromisoformat(ts.split('+')[0])
            else: dt = datetime.fromisoformat(ts.replace("Z", "+00:00")) + timedelta(hours=8)
            return dt.strftime("%I:%M:%S %p")
        except: return ts

    def submit_registration(self):
        uid, p_type = self.form_fields["uid"].get().strip().upper(), self.form_fields["type"].get()
        fname, lname = self.form_fields["first_name"].get().strip(), self.form_fields["last_name"].get().strip()
        if not uid or not fname or not lname:
            messagebox.showwarning("Incomplete", "Fill Name and UID.")
            return

        table = {"Student": "students", "Faculty": "faculty", "Staff": "staff"}[p_type]
        data = {"uid": uid, "first_name": fname, "last_name": lname, "status": "TIME OUT"}
        for k, w in self.form_fields.items():
            if k not in ["uid", "type", "first_name", "last_name"]: data[k] = w.get().strip()

        try:
            if self.is_edit_mode: self.supabase.table(table).update(data).eq("uid", self.edit_uid).execute()
            else:
                self.supabase.table(table).insert(data).execute()
                self.supabase.table("scans").update({"status": "REGISTERED"}).eq("uid", uid).eq("status", "UNKNOWN").execute()
            self.fetch_all_members()
            self.switch_view("dashboard")
            messagebox.showinfo("Success", f"{fname} saved.")
        except Exception as e: messagebox.showerror("Error", str(e))

    def update_unregistered_table(self):
        try:
            res = self.supabase.table("scans").select("uid, timestamp").eq("status", "UNKNOWN").order("timestamp", desc=True).execute()
            seen, unique = set(), []
            for u in res.data:
                if u['uid'] not in seen: unique.append(u); seen.add(u['uid'])
            for c in self.unreg_table.winfo_children(): c.destroy()
            for s in unique:
                btn = ctk.CTkButton(self.unreg_table, text=f"UID: {s['uid']}\n{s['timestamp'][:10]}", command=lambda u=s['uid']: self.select_uid(u), fg_color="#334155")
                btn.pack(fill="x", pady=2, padx=5)
        except: pass

    def select_uid(self, uid):
        self.form_fields["uid"].delete(0, 'end'); self.form_fields["uid"].insert(0, uid.upper())
        self.form_fields["first_name"].focus_set()

    def update_management_list(self):
        q = self.search_entry.get().lower()
        for f in self.mgmt_tabs.values():
            for c in f.winfo_children(): c.destroy()
        try:
            members = []
            for table in ["students", "faculty", "staff"]:
                res = self.supabase.table(table).select("*").execute()
                for m in res.data: m["_type"] = table.capitalize(); members.append(m)
            filtered = [m for m in members if q in f"{m['first_name']} {m['last_name']}".lower() or q in m['uid'].lower()]
            for m in filtered:
                m_type = m["_type"].replace("Students", "Student")
                
                # Determine target tabs
                target_tabs = ["ALL"]
                if m_type == "Student": target_tabs.append("STUDENTS")
                elif m_type == "Faculty": target_tabs.append("FACULTY")
                elif m_type == "Staff": target_tabs.append("STAFF")

                for tab_name in target_tabs:
                    parent = self.mgmt_tabs[tab_name]
                    frame = ctk.CTkFrame(parent, fg_color="#334155")
                    frame.pack(fill="x", pady=2, padx=5)
                    
                    ctk.CTkLabel(frame, text=f"{m['first_name']} {m['last_name']}", font=ctk.CTkFont(weight="bold"), anchor="w", width=200).pack(side="left", padx=10)
                    ctk.CTkLabel(frame, text=m['uid'], text_color="gray", width=120, font=ctk.CTkFont(size=11)).pack(side="left")
                    
                    # Action Buttons
                    ctk.CTkButton(frame, text="EDIT", width=60, height=24, command=lambda x=m: self.prepare_edit(x)).pack(side="right", padx=5)
                    ctk.CTkButton(frame, text="DEL", width=40, height=24, fg_color="#ef4444", command=lambda u=m['uid'], t=m_type: self.delete_member(u, t)).pack(side="right", padx=5)
        except: pass

    def delete_member(self, uid, m_type):
        if messagebox.askyesno("Confirm", f"Delete {uid}?"):
            try:
                table = {"Student": "students", "Faculty": "faculty", "Staff": "staff"}[m_type]
                self.supabase.table(table).delete().eq("uid", uid).execute()
                self.fetch_all_members(); self.update_management_list()
            except: pass

    def prepare_edit(self, member):
        self.is_edit_mode = True; self.edit_uid = member["uid"]
        self.switch_view("registration"); self.submit_btn.configure(text="UPDATE MEMBER", fg_color="#38bdf8")
        self.form_fields["uid"].insert(0, member["uid"])
        self.form_fields["type"].set(member["_type"].replace("Students", "Student"))
        self.on_type_change(member["_type"].replace("Students", "Student"))
        
        # Populate all fields for editing
        fields_to_sync = ["first_name", "last_name", "lrn", "grade_level", "course", "section", 
                          "guardian_name", "guardian_number", "position", "phone", "email", 
                          "address", "schedule", "department"]
        
        for k in fields_to_sync:
            if k in member and k in self.form_fields:
                self.form_fields[k].delete(0, 'end') if hasattr(self.form_fields[k], 'delete') else None
                if isinstance(self.form_fields[k], ctk.CTkEntry):
                    self.form_fields[k].insert(0, member[k])
                elif isinstance(self.form_fields[k], ctk.CTkOptionMenu):
                    self.form_fields[k].set(member[k])

    def export_to_excel(self):
        try:
            # 1. Fetch all data
            res_scans = self.supabase.table("scans").select("*").execute()
            df_scans = pd.DataFrame(res_scans.data)
            if df_scans.empty:
                messagebox.showinfo("No Data", "No attendance records found to export.")
                return

            # Fetch all members for metadata join
            all_members = []
            for table in ["students", "faculty", "staff"]:
                res = self.supabase.table(table).select("*").execute()
                for m in res.data:
                    m["_type"] = table
                    all_members.append(m)
            # Prep df_members: drop 'status' and 'created_at' to prevent merge naming collisions (e.g. status_x, status_y)
            # as we only need the scan's status for the report logic.
            df_members = pd.DataFrame(all_members)
            if not df_members.empty:
                df_members = df_members.drop(columns=["status", "created_at"], errors="ignore")
            
            # Final merged data
            df_raw = pd.merge(df_scans, df_members, on="uid", how="left")
            
            # --- DATA TRANSFORMATION (PIVOTING) ---
            # Clean Timestamps
            # Clean Timestamps and ensure Philippine Time (PHT) shift
            # Supabase stores in UTC, so we convert to UTC-naive and add 8 hours
            df_raw["dt_obj"] = pd.to_datetime(df_raw["timestamp"]).dt.tz_convert('UTC').dt.tz_localize(None) + pd.Timedelta(hours=8)
            df_raw["DATE"] = df_raw["dt_obj"].dt.strftime("%Y-%m-%d")
            df_raw["TIME"] = df_raw["dt_obj"].dt.strftime("%I:%M %p")
            
            # Group by person and date to get In/Out on one line
            pivot_data = []
            grouped = df_raw.groupby(["uid", "DATE"])
            for (uid, date), group in grouped:
                first_name = group["first_name"].iloc[0]
                last_name = group["last_name"].iloc[0]
                m_type = group["_type"].iloc[0]
                
                # Basic Row with Metadata
                row = {
                    "DATE": date, "FIRST NAME": first_name, "LAST NAME": last_name,
                    "uid": uid, "_type": m_type
                }
                meta_cols = ["course", "section", "lrn", "grade_level", "position", "phone", "email", "address", "department", "schedule"]
                for col in meta_cols:
                    if col in group.columns: row[col.upper()] = group[col].iloc[0]

                if m_type == "students":
                    # 6-Column Multi-Shift Logic
                    am_in = am_late = am_out = pm_in = pm_late = pm_out = "--"
                    am_count = pm_count = 0
                    
                    for _, scan in group.iterrows():
                        hour, minute = scan["dt_obj"].hour, scan["dt_obj"].minute
                        totalMins = hour * 60 + minute
                        st, t_str = scan["status"], scan["TIME"]
                        
                        # Morning: Until 12:20 PM (740 mins)
                        if totalMins <= 740:
                            am_count += 1
                            if st == "TIME IN" and am_in == "--": am_in = t_str
                            elif st == "LATE" and am_late == "--": am_late = t_str
                            elif st == "TIME OUT": am_out = t_str
                        # Afternoon: From 12:21 PM onwards
                        else:
                            pm_count += 1
                            if st == "TIME IN" and pm_in == "--": pm_in = t_str
                            elif st == "LATE" and pm_late == "--": pm_late = t_str
                            elif st == "TIME OUT": pm_out = t_str
                    
                    # New: If NO scans exist for a specific session, mark as ABSENT
                    if am_count == 0:
                        am_in = am_late = am_out = "ABSENT"
                    if pm_count == 0:
                        pm_in = pm_late = pm_out = "ABSENT"
                        
                    row.update({
                        "MORNING IN": am_in, "MORNING LATE": am_late, "MORNING OUT": am_out,
                        "AFTERNOON IN": pm_in, "AFTERNOON LATE": pm_late, "AFTERNOON OUT": pm_out
                    })
                else:
                    # Standard 2-Column Logic for Faculty/Staff
                    ins = group[group["status"] == "TIME IN"]["TIME"]
                    outs = group[group["status"] == "TIME OUT"]["TIME"]
                    row.update({
                        "TIME IN": ins.min() if not ins.empty else "--",
                        "TIME OUT": outs.max() if not outs.empty else "--"
                    })
                
                pivot_data.append(row)
            
            # --- INJECT ABSENTEES ---
            all_dates = df_raw["DATE"].unique()
            for d in all_dates:
                scanned_for_day = set(df_raw[df_raw["DATE"] == d]["uid"].fillna(""))
                for _, member in df_members.iterrows():
                    if member["uid"] not in scanned_for_day:
                        m_type = member["_type"]
                        abs_row = {
                            "DATE": d, "FIRST NAME": member.get("first_name", "--"), 
                            "LAST NAME": member.get("last_name", "--"),
                            "uid": member["uid"], "_type": m_type
                        }
                        for col in meta_cols: abs_row[col.upper()] = member.get(col, "--")
                        
                        if m_type == "students":
                            abs_row.update({
                                "MORNING IN": "ABSENT", "MORNING LATE": "ABSENT", "MORNING OUT": "ABSENT",
                                "AFTERNOON IN": "ABSENT", "AFTERNOON LATE": "ABSENT", "AFTERNOON OUT": "ABSENT"
                            })
                        else:
                            abs_row.update({"TIME IN": "ABSENT", "TIME OUT": "ABSENT"})
                        
                        pivot_data.append(abs_row)
            
            df_final = pd.DataFrame(pivot_data)
            
            # 2. Define Base Path (Downloads folder)
            base_dir = os.path.join(os.path.expanduser("~"), "Downloads", "Attendance_Reports")
            os.makedirs(base_dir, exist_ok=True)
            
            # 3. Process each group with column filtering
            groups = [
                ("students", "Students", ["uid", "id", "created_at", "POSITION", "PHONE", "EMAIL", "DEPARTMENT", "SCHEDULE", "ADDRESS"]),
                ("faculty", "Faculty", ["uid", "id", "created_at", "COURSE", "SECTION", "LRN", "GRADE_LEVEL", "MORNING IN", "MORNING LATE", "MORNING OUT", "AFTERNOON IN", "AFTERNOON LATE", "AFTERNOON OUT"]),
                ("staff", "Staff", ["uid", "id", "created_at", "COURSE", "SECTION", "LRN", "GRADE_LEVEL", "MORNING IN", "MORNING LATE", "MORNING OUT", "AFTERNOON IN", "AFTERNOON LATE", "AFTERNOON OUT"])
            ]
            
            for m_type_key, folder_name, to_drop in groups:
                df_grp = df_final[df_final["_type"] == m_type_key].copy()
                if df_grp.empty: continue
                
                # Drop unwanted columns
                cols_to_drop = [c for c in to_drop if c in df_grp.columns]
                df_grp = df_grp.drop(columns=cols_to_drop + ["_type"])
                
                # Reorder: Date, Name, In, Out, others...
                if m_type_key == "students":
                    cols = ["DATE", "FIRST NAME", "LAST NAME", "MORNING IN", "MORNING LATE", "MORNING OUT", "AFTERNOON IN", "AFTERNOON LATE", "AFTERNOON OUT"]
                else:
                    cols = ["DATE", "FIRST NAME", "LAST NAME", "TIME IN", "TIME OUT"]
                
                other_cols = [c for c in df_grp.columns if c not in cols]
                df_grp = df_grp[cols + other_cols]

                if m_type_key == "students":
                    # Reorganize: Students > Grade Level > Course > Section
                    for grade, g_group in df_grp.groupby("GRADE_LEVEL"):
                        for course, c_group in g_group.groupby("COURSE"):
                            for section, s_group in c_group.groupby("SECTION"):
                                s_path = os.path.join(base_dir, "Students", str(grade), str(course), str(section))
                                os.makedirs(s_path, exist_ok=True)
                                fname = f"Attendance_{grade}_{course}_{section}_{date}.xlsx"
                                s_group.to_excel(os.path.join(s_path, fname), index=False)
                else:
                    for pos, p_group in df_grp.groupby("POSITION"):
                        p_path = os.path.join(base_dir, folder_name, str(pos))
                        os.makedirs(p_path, exist_ok=True)
                        fname = f"Attendance_{pos}_{date}.xlsx"
                        p_group.to_excel(os.path.join(p_path, fname), index=False)

            # Master log (pivoted)
            df_final.drop(columns=["_type", "uid"], errors="ignore").to_excel(os.path.join(base_dir, f"Master_Attendance_{int(time.time())}.xlsx"), index=False)

            messagebox.showinfo("Export Successful", f"Professional Reports generated in:\n{base_dir}")
            os.startfile(base_dir)
            
        except Exception as e:
            messagebox.showerror("Export Failed", f"Detailed Error: {e}")

if __name__ == "__main__":
    app = AttendanceApp()
    app.mainloop()

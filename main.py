import tkinter as tk
from tkinter import ttk
from components.ripe_lookup import RIPELookupTab
from components.looking_glass import LookingGlassTab
from components.prefix_availability import PrefixAvailabilityTab
from components.bgp_rpki_auditor import BGPRPKIAuditorTab
from components.ripe_as_explorer import RIPEASExplorerTab
from components.settings import SettingsTab
from components.about import AboutTab
from utils.config import load_settings, load_prefixes
from utils.network import get_ripe_db_info
import requests

class AdvancedRIPEIPLookup:
    def __init__(self, root):
        self.root = root
        self.root.title("Advanced RIPE IP Lookup Tool V2.0")
        self.root.geometry("1200x800")
        self.root.minsize(800, 600)  # تنظیم حداقل اندازه پنجره
        
        # تنظیم چیدمان grid برای پنجره اصلی
        self.root.grid_rowconfigure(0, weight=1)  # نوت‌بوک فضای اصلی را بگیرد
        self.root.grid_rowconfigure(1, weight=0)  # فریم پایین فضای ثابت
        self.root.grid_columnconfigure(0, weight=1)
        
        # بارگذاری تنظیمات و prefixها
        self.prefix_file = 'prefixes.json'
        self.settings_file = 'settings.json'
        self.prefix_list = load_prefixes(self.prefix_file)
        self.settings = load_settings(self.settings_file)
        
        # ایجاد نوار تب‌ها
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)  # کاهش pady برای آزاد کردن فضا
        
        # ایجاد تب‌ها
        self.ripe_lookup_tab = RIPELookupTab(self.notebook, self)
        self.notebook.add(self.ripe_lookup_tab.frame, text="RIPE Lookup")
        
        self.looking_glass_tab = LookingGlassTab(self.notebook, self)
        self.notebook.add(self.looking_glass_tab.frame, text="Looking Glass")
        
        self.prefix_availability_tab = PrefixAvailabilityTab(self.notebook, self)
        self.notebook.add(self.prefix_availability_tab.frame, text="Prefix Availability")
        
        self.bgp_rpki_auditor_tab = BGPRPKIAuditorTab(self.notebook, self)
        self.notebook.add(self.bgp_rpki_auditor_tab.frame, text="BGP RPKI Auditor")
        
        self.ripe_as_explorer_tab = RIPEASExplorerTab(self.notebook, self)
        self.notebook.add(self.ripe_as_explorer_tab.frame, text="RIPE AS Explorer")
        
        self.settings_tab = SettingsTab(self.notebook, self)
        self.notebook.add(self.settings_tab.frame, text="Settings")
        
        self.about_tab = AboutTab(self.notebook)
        self.notebook.add(self.about_tab.frame, text="About")
        
        # فریم پایین برای برچسب‌ها
        bottom_frame = tk.Frame(self.root)
        bottom_frame.grid(row=1, column=0, sticky="ew", pady=20)  # افزایش pady برای بالا آوردن
        
        # برچسب وضعیت شبکه
        self.network_status_label = tk.Label(bottom_frame, text="Network Status: Checking...", fg="black", font=("Arial", 10))
        self.network_status_label.pack(side="left", padx=10, pady=10)
        
        self.check_network_status()

    def check_network_status(self):
        import socket
        try:
            socket.setdefaulttimeout(2)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect(('8.8.8.8', 53))
            sock.close()
            self.network_status_label.config(text="Network Status: OK", fg="green")
        except (socket.timeout, socket.error):
            self.network_status_label.config(text="Network Status: Down", fg="red")
        self.root.after(10000, self.check_network_status)

    def get_as_name_and_netname(self, prefix, asn):
        try:
            # برای netname از prefix
            info = get_ripe_db_info(prefix)
            netname = info.get('netname', 'Unknown')
            # برای AS Name از ASN
            if asn == -1 or asn == 'OWN':
                as_name = 'OWN'
            else:
                url = f"https://stat.ripe.net/data/as-overview/data.json?resource=AS{asn}"
                response = requests.get(url, timeout=10)
                data = response.json()
                as_name = data.get('data', {}).get('holder', 'Unknown')
            return as_name, netname
        except Exception as e:
            return "Unknown", "Unknown"

if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedRIPEIPLookup(root)
    root.mainloop()
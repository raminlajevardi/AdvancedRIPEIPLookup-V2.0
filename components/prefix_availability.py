import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import ipaddress
from datetime import datetime
import pandas as pd
from utils.network import query_looking_glass_api, get_more_specifics_ripe, get_asn_prefixes_bgpview
from utils.config import save_prefixes
from threading import Thread
import smtplib
from email.message import EmailMessage

class PrefixAvailabilityTab:
    def __init__(self, parent, main_app):
        # فریم اصلی تب
        self.frame = tk.Frame(parent)
        parent.add(self.frame, text="Prefix Availability")

        # کانتینر داخلی برای مدیریت grid
        self.container = tk.Frame(self.frame)
        self.container.pack(fill="both", expand=True)

        self.main_app = main_app
        self.monitoring = False
        self.refresh_interval = 5  # دقیقه
        self.countdown_seconds = 0
        self.after_id = None
        self.countdown_after_id = None
        self.start_time = None

        self.setup_ui()

    def setup_ui(self):
        # فریم ورودی Prefix
        input_frame = tk.LabelFrame(self.container, text="Add Prefix", padx=10, pady=10)
        input_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=5)

        self.prefix_label = tk.Label(input_frame, text="Prefix (e.g., 212.16.64.0/24):")
        self.prefix_label.grid(row=0, column=0, padx=5, pady=5)
        self.prefix_entry = tk.Entry(input_frame, width=30)
        self.prefix_entry.grid(row=0, column=1, padx=5, pady=5)
        self.add_button = tk.Button(input_frame, text="Add", command=self.add_prefix)
        self.add_button.grid(row=0, column=2, padx=5, pady=5)
        self.import_button = tk.Button(input_frame, text="Import File", command=self.import_file)
        self.import_button.grid(row=0, column=3, padx=5, pady=5)
        self.supernet_var = tk.BooleanVar()
        self.supernet_analyzer_check = tk.Checkbutton(input_frame, text="Supernet Analyzer", variable=self.supernet_var, command=self.update_prefix_label)
        self.supernet_analyzer_check.grid(row=0, column=4, padx=5, pady=5)

        # فریم مانیتورینگ
        monitor_frame = tk.LabelFrame(self.container, text="Monitoring", padx=10, pady=10)
        monitor_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=5)

        tk.Label(monitor_frame, text="Refresh Time (minutes):").grid(row=0, column=0, padx=5, pady=5)
        self.refresh_entry = tk.Entry(monitor_frame, width=5)
        self.refresh_entry.insert(0, str(self.refresh_interval))
        self.refresh_entry.grid(row=0, column=1, padx=5, pady=5)
        self.start_button = tk.Button(monitor_frame, text="Start Monitoring", command=self.start_monitoring)
        self.start_button.grid(row=0, column=2, padx=5, pady=5)
        self.stop_button = tk.Button(monitor_frame, text="Stop Monitoring", command=self.stop_monitoring)
        self.stop_button.grid(row=0, column=3, padx=5, pady=5)
        self.beep_var = tk.BooleanVar()
        tk.Checkbutton(monitor_frame, text="Enable Beep", variable=self.beep_var).grid(row=0, column=4, padx=5, pady=5)
        self.email_var = tk.BooleanVar()
        self.email_checkbox = tk.Checkbutton(monitor_frame, text="Enable Email Alarm", variable=self.email_var)
        self.email_checkbox.grid(row=0, column=5, padx=5, pady=5)
        self.monitor_status_label = tk.Label(monitor_frame, text="Monitoring: Inactive", fg="red")
        self.monitor_status_label.grid(row=0, column=6, padx=10)
        self.countdown_label = tk.Label(monitor_frame, text="", fg="blue")
        self.countdown_label.grid(row=0, column=7, padx=10)
        self.start_time_label = tk.Label(monitor_frame, text="", fg="blue")
        self.start_time_label.grid(row=0, column=8, padx=10)

        # جدول نمایش Prefixها
        self.tree = ttk.Treeview(self.container, columns=("#", "Prefix", "ASN Origin", "Last Update", "Status"), show="headings")
        self.tree.heading("#", text="#")
        self.tree.heading("Prefix", text="Prefix")
        self.tree.heading("ASN Origin", text="ASN Origin")
        self.tree.heading("Last Update", text="Last Update")
        self.tree.heading("Status", text="Status")
        self.tree.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)
        self.tree.column("#", width=50, anchor="w")
        self.tree.column("Prefix", width=150, anchor="w")
        self.tree.column("ASN Origin", width=150, anchor="w")
        self.tree.column("Last Update", width=150, anchor="w")
        self.tree.column("Status", width=100, anchor="w")
        self.tree.tag_configure('available', background='lightgreen')
        self.tree.tag_configure('not_available', background='lightcoral')

        # اسکرول‌بار برای جدول
        scrollbar = ttk.Scrollbar(self.container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.grid(row=2, column=1, sticky="ns")

        # دکمه‌های پایین
        button_frame = tk.Frame(self.container)
        button_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=5)

        self.delete_button = tk.Button(button_frame, text="Delete Selected", command=self.delete_selected)
        self.delete_button.pack(side="left", padx=5)
        self.delete_all_button = tk.Button(button_frame, text="Delete All", command=self.delete_all)
        self.delete_all_button.pack(side="left", padx=5)
        self.export_button = tk.Button(button_frame, text="Export to Excel", command=self.export_to_excel)
        self.export_button.pack(side="left", padx=5)

        # تنظیم weight برای ریسایز درست
        self.container.grid_rowconfigure(2, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        # نمایش لیست اولیه
        self.display_prefix_list()

    # ------------------ متدهای کمکی ------------------

    def update_prefix_label(self):
        if self.supernet_var.get():
            self.prefix_label.config(text="Enter IP prefix or ASN (e.g., 212.16.64.0/19 or AS12345):")
        else:
            self.prefix_label.config(text="Prefix (e.g., 212.16.64.0/24):")

    def send_email(self, subject, body):
        settings = self.main_app.settings
        if not all([settings.get(k) for k in ["smtp_server", "smtp_port", "smtp_user", "smtp_pass", "email_from", "email_to"]]):
            messagebox.showerror("Error", "Email settings are incomplete")
            return

        try:
            msg = EmailMessage()
            msg.set_content(body)
            msg["Subject"] = subject
            msg["From"] = settings["email_from"]
            msg["To"] = settings["email_to"]
            with smtplib.SMTP(settings["smtp_server"], int(settings["smtp_port"])) as server:
                server.starttls()
                server.login(settings["smtp_user"], settings["smtp_pass"])
                server.send_message(msg)
            print(f"Email sent at {datetime.now()} - prefix_availability.py:136")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send email: {str(e)}")

    def export_to_excel(self):
        filename = filedialog.asksaveasfilename(title="Save Prefix Availability to Excel", defaultextension=".xlsx", filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")))
        if not filename:
            return
        try:
            data = [self.tree.item(item)["values"] for item in self.tree.get_children()]
            if not data:
                messagebox.showwarning("Warning", "No data to export")
                return
            df = pd.DataFrame(data, columns=self.tree["columns"])
            df.to_excel(filename, index=False)
            messagebox.showinfo("Success", f"Data exported to {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting to Excel: {str(e)}")

    def add_prefix(self):
        prefix_or_asn = self.prefix_entry.get().strip()
        if not prefix_or_asn:
            messagebox.showerror("Error", "Please enter a prefix or ASN")
            return
        try:
            if self.supernet_var.get():
                if prefix_or_asn.startswith("AS") or prefix_or_asn.isdigit():
                    asn = prefix_or_asn.replace("AS", "")
                    prefixes = get_asn_prefixes_bgpview(asn)
                    for prefix in prefixes:
                        self.add_single_prefix(prefix)
                else:
                    network = ipaddress.ip_network(prefix_or_asn, strict=False)
                    if network.prefixlen > 24:
                        messagebox.showerror("Error", "Supernet Analyzer only accepts prefixes larger than /24")
                        return
                    self.add_single_prefix(str(network))
                    more_specifics = get_more_specifics_ripe(prefix_or_asn)
                    for prefix, _ in more_specifics:
                        self.add_single_prefix(prefix)
            else:
                network = ipaddress.ip_network(prefix_or_asn, strict=False)
                if network.prefixlen < 24:
                    answer = messagebox.askyesno("Subnet Division", f"The entered range ({prefix_or_asn}) is larger than /24.\nDo you want to divide it into /24 subnets?")
                    if answer:
                        for subnet in network.subnets(new_prefix=24):
                            self.add_single_prefix(str(subnet))
                    else:
                        self.add_single_prefix(prefix_or_asn)
                else:
                    self.add_single_prefix(prefix_or_asn)
            self.display_prefix_list()
            save_prefixes(self.main_app.prefix_list, self.main_app.prefix_file)
            self.prefix_entry.delete(0, tk.END)
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid prefix or ASN: {str(e)}")
        except Exception as e:
            messagebox.showerror("Error", f"Error processing input: {str(e)}")

    def add_single_prefix(self, prefix):
        if prefix not in [p['prefix'] for p in self.main_app.prefix_list]:
            self.main_app.prefix_list.append({"prefix": prefix, "asn_origin": "", "last_update": "", "status": ""})

    def import_file(self):
        filetypes = (("Excel files", "*.xlsx;*.xls"), ("Text files", "*.txt;*.csv"), ("All files", "*.*"))
        filename = filedialog.askopenfilename(title="Select input file", filetypes=filetypes)
        if filename:
            try:
                if filename.endswith(('.xlsx', '.xls')):
                    df = pd.read_excel(filename)
                    prefixes = df.iloc[:, 0].astype(str).tolist()
                else:
                    with open(filename, 'r') as f:
                        prefixes = [line.strip() for line in f if line.strip()]
                for prefix in prefixes:
                    self.add_prefix_from_file(prefix)
                self.display_prefix_list()
                save_prefixes(self.main_app.prefix_list, self.main_app.prefix_file)
            except Exception as e:
                messagebox.showerror("Error", f"Error importing file: {str(e)}")

    def add_prefix_from_file(self, prefix):
        try:
            network = ipaddress.ip_network(prefix, strict=False)
            if network.prefixlen < 24:
                answer = messagebox.askyesno("Subnet Division", f"The imported range ({prefix}) is larger than /24.\nDo you want to divide it into /24 subnets?")
                if answer:
                    for subnet in network.subnets(new_prefix=24):
                        self.add_single_prefix(str(subnet))
                    else:
                        self.add_single_prefix(prefix)
                else:
                    self.add_single_prefix(prefix)
            else:
                self.add_single_prefix(prefix)
        except ValueError:
            pass

    def display_prefix_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        sorted_list = sorted(self.main_app.prefix_list, key=lambda x: x["status"] != "Not Available")
        for idx, entry in enumerate(sorted_list, start=1):
            values = (str(idx), entry["prefix"], entry["asn_origin"], entry["last_update"], entry["status"])
            tag = 'available' if entry["status"] == "Available" else 'not_available'
            self.tree.insert("", "end", values=values, tags=(tag,))

    def delete_selected(self):
        if self.monitoring:
            messagebox.showwarning("Warning", "Cannot delete while monitoring is active")
            return
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "No items selected")
            return
        prefixes_to_delete = [self.tree.item(item)['values'][1] for item in selected]
        self.main_app.prefix_list = [p for p in self.main_app.prefix_list if p['prefix'] not in prefixes_to_delete]
        self.display_prefix_list()
        save_prefixes(self.main_app.prefix_list, self.main_app.prefix_file)

    def delete_all(self):
        if self.monitoring:
            messagebox.showwarning("Warning", "Cannot delete while monitoring is active")
            return
        if messagebox.askyesno("Confirm", "Delete all prefixes?"):
            self.main_app.prefix_list = []
            self.display_prefix_list()
            save_prefixes(self.main_app.prefix_list, self.main_app.prefix_file)

    def start_monitoring(self):
        if self.monitoring:
            return
        try:
            refresh_time = int(self.refresh_entry.get())
            if refresh_time <= 0:
                raise ValueError
            self.refresh_interval = refresh_time
        except ValueError:
            messagebox.showerror("Error", "Invalid refresh time (must be positive integer)")
            return
        self.monitoring = True
        self.monitor_status_label.config(text="Monitoring: Active", fg="green")
        self.refresh_entry.config(state='disabled')
        self.prefix_entry.config(state='disabled')
        self.add_button.config(state='disabled')
        self.import_button.config(state='disabled')
        self.delete_button.config(state='disabled')
        self.delete_all_button.config(state='disabled')
        self.export_button.config(state='disabled')
        self.supernet_analyzer_check.config(state='disabled')
        self.tree.config(selectmode='none')
        self.refresh_interval_ms = self.refresh_interval * 60 * 1000
        self.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.start_time_label.config(text=f"Started at: {self.start_time}")
        self.countdown_seconds = self.refresh_interval * 60
        if self.countdown_after_id:
            self.main_app.root.after_cancel(self.countdown_after_id)
        self.update_countdown()
        Thread(target=self.update_prefixes_thread).start()
        self.after_id = self.main_app.root.after(self.calculate_update_time(self.refresh_interval_ms), self.monitor_update, self.refresh_interval_ms)
        if self.email_var.get():
            try:
                alarm_interval = int(self.main_app.settings.get('alarm_interval', 5))
                if alarm_interval <= 0:
                    raise ValueError
                self.alarm_interval_ms = alarm_interval * 60 * 1000
                self.main_app.root.after(self.alarm_interval_ms, self.alarm_email_update, self.alarm_interval_ms)
            except ValueError:
                messagebox.showerror("Error", "Invalid alarm interval (must be positive integer)")

    def stop_monitoring(self):
        self.monitoring = False
        self.monitor_status_label.config(text="Monitoring: Inactive", fg="red")
        self.refresh_entry.config(state='normal')
        self.prefix_entry.config(state='normal')
        self.add_button.config(state='normal')
        self.import_button.config(state='normal')
        self.delete_button.config(state='normal')
        self.delete_all_button.config(state='normal')
        self.export_button.config(state='normal')
        self.supernet_analyzer_check.config(state='normal')
        self.tree.config(selectmode='extended')
        self.countdown_label.config(text="")
        self.countdown_seconds = 0
        self.start_time_label.config(text="")
        self.start_time = None
        if self.after_id:
            self.main_app.root.after_cancel(self.after_id)
            self.after_id = None
        if self.countdown_after_id:
            self.main_app.root.after_cancel(self.countdown_after_id)
            self.countdown_after_id = None

    def update_countdown(self):
        if not self.monitoring or self.countdown_seconds <= 0:
            return
        minutes = self.countdown_seconds // 60
        seconds = self.countdown_seconds % 60
        self.countdown_label.config(text=f"Next Update: {minutes:02d}:{seconds:02d}")
        self.countdown_seconds -= 1
        self.countdown_after_id = self.main_app.root.after(1000, self.update_countdown)

    def calculate_update_time(self, interval_ms):
        num_prefixes = len(self.main_app.prefix_list)
        estimated_time = num_prefixes * 1000
        adjusted_time = interval_ms - estimated_time
        return max(adjusted_time, 0)

    def monitor_update(self, interval_ms):
        if not self.monitoring:
            return
        Thread(target=self.update_prefixes_thread).start()
        self.after_id = self.main_app.root.after(self.calculate_update_time(interval_ms), self.monitor_update, interval_ms)

    def update_prefixes_thread(self):
        has_not_available = False
        for entry in self.main_app.prefix_list:
            data = query_looking_glass_api(entry["prefix"])
            if data and data.get("data", {}).get("rrcs"):
                peers = data["data"]["rrcs"][0].get("peers", [])
                if peers:
                    entry["asn_origin"] = peers[0].get("asn_origin", "")
                    entry["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    entry["status"] = "Available"
                else:
                    entry["asn_origin"] = ""
                    entry["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    entry["status"] = "Not Available"
                    has_not_available = True
            else:
                entry["asn_origin"] = ""
                entry["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                entry["status"] = "Not Available"
                has_not_available = True
        if self.beep_var.get() and has_not_available:
            try:
                import winsound
                winsound.Beep(500, 1000)
            except ImportError:
                print("\a - prefix_availability.py:375")
        self.main_app.root.after(0, self.display_prefix_list)
        save_prefixes(self.main_app.prefix_list, self.main_app.prefix_file)
        self.countdown_seconds = self.refresh_interval * 60
        if self.countdown_after_id:
            self.main_app.root.after_cancel(self.countdown_after_id)
        self.update_countdown()

    def alarm_email_update(self, interval_ms):
        if not self.monitoring or not self.email_var.get():
            return
        not_available_prefixes = [p["prefix"] for p in self.main_app.prefix_list if p["status"] == "Not Available"]
        if not_available_prefixes:
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            subject = f"No Route Available for the Following IP Addresses - {current_time}"
            body = "This is to inform you that currently no route exists for the following IP addresses:\n\n" + "\n".join(not_available_prefixes)
            self.send_email(subject, body)
        self.main_app.root.after(interval_ms, self.alarm_email_update, interval_ms)
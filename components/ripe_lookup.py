import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import pandas as pd
import ipaddress
from threading import Thread
from utils.network import get_ripe_db_info

class RIPELookupTab:
    def __init__(self, parent, app):
        self.app = app
        self.frame = ttk.Frame(parent)
        self.single_ip = tk.StringVar()
        self.setup_ui()

    def setup_ui(self):
        # فریم جستجوی تک IP
        single_frame = tk.LabelFrame(self.frame, text="Ripe Lookup", padx=5, pady=5)
        single_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(single_frame, text="IP Address/Range:").pack(side="left")
        tk.Entry(single_frame, textvariable=self.single_ip, width=30).pack(side="left", padx=5)
        tk.Button(single_frame, text="Lookup", command=self.lookup_single_ip).pack(side="left", padx=5)

        # فریم نتایج
        result_frame = tk.LabelFrame(self.frame, text="Results", padx=5, pady=5)
        result_frame.pack(fill="both", expand=True, padx=10, pady=5)
        scroll_y = ttk.Scrollbar(result_frame)
        scroll_y.pack(side="right", fill="y")
        scroll_x = ttk.Scrollbar(result_frame, orient="horizontal")
        scroll_x.pack(side="bottom", fill="x")
        self.tree = ttk.Treeview(result_frame, yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.tag_configure('has_route', background='white')
        self.tree.tag_configure('no_route', background='#d4edda')
        scroll_y.config(command=self.tree.yview)
        scroll_x.config(command=self.tree.xview)

        # دکمه‌ها
        button_frame = tk.Frame(self.frame)
        button_frame.pack(fill="x", padx=10, pady=5)
        tk.Button(button_frame, text="Import File", command=self.import_file).pack(side="left", padx=5)
        tk.Button(button_frame, text="Export to Excel", command=self.export_to_excel).pack(side="left", padx=5)
        tk.Button(button_frame, text="Clear Results", command=self.clear_results).pack(side="left", padx=5)

        self.configure_treeview()

    def configure_treeview(self):
        columns = ["IP Address", "inetnum", "netname", "country", "admin-c", "tech-c", "abuse-c", "status", "mnt-by", "route", "descr", "origin", "org", "created", "last-modified"]
        self.tree["columns"] = columns
        self.tree.column("#0", width=0, stretch=tk.NO)
        column_widths = {"IP Address": 100, "inetnum": 150, "netname": 120, "country": 30, "admin-c": 100, "tech-c": 100, "abuse-c": 100, "status": 100, "mnt-by": 120, "created": 100, "last-modified": 100, "route": 100, "descr": 150, "origin": 120, "org": 120}
        for col in columns:
            self.tree.column(col, width=column_widths.get(col, 100), anchor="w", minwidth=50, stretch=tk.YES)
            self.tree.heading(col, text=col)

    def import_file(self):
        filetypes = (("Excel files", "*.xlsx;*.xls"), ("Text files", "*.txt;*.csv"), ("All files", "*.*"))
        filename = filedialog.askopenfilename(title="Select input file", filetypes=filetypes)
        if not filename:
            return
        try:
            if filename.endswith(('.xlsx', '.xls')):
                df = pd.read_excel(filename)
                ips = df.iloc[:, 0].astype(str).tolist()
            else:
                with open(filename, 'r') as f:
                    ips = [line.strip() for line in f if line.strip()]
            self.clear_results()
            Thread(target=self.process_ips, args=(ips,)).start()
        except Exception as e:
            messagebox.showerror("Error", f"Error processing file: {str(e)}")

    def lookup_single_ip(self):
        ip_input = self.single_ip.get().strip()
        if not ip_input:
            messagebox.showerror("Error", "Please enter an IP address or range")
            return
        try:
            if '/' in ip_input:
                network = ipaddress.ip_network(ip_input, strict=False)
                if network.prefixlen < 24:
                    answer = messagebox.askyesno("Subnet Division", f"The entered range ({ip_input}) is larger than /24.\nDo you want to divide it into /24 subnets and check each one?")
                    if answer:
                        Thread(target=self.process_subnets, args=(network,)).start()
                        return
            Thread(target=self.process_single_ip, args=(ip_input,)).start()
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid IP address or range: {str(e)}")
        except Exception as e:
            messagebox.showerror("Error", f"Error processing IP: {str(e)}")

    def process_subnets(self, network):
        for subnet in network.subnets(new_prefix=24):
            result = self.lookup_ip(str(subnet))
            if result:
                self.app.root.after(0, lambda r=result: self.display_single_result(r))

    def process_single_ip(self, ip_input):
        result = self.lookup_ip(ip_input)
        if result:
            self.app.root.after(0, lambda r=result: self.display_single_result(r))

    def process_ips(self, ips):
        for ip in ips:
            result = self.lookup_ip(ip)
            if result:
                self.app.root.after(0, lambda r=result: self.display_single_result(r))

    def display_single_result(self, result):
        values = [result.get(col, "") for col in self.tree["columns"]]
        tags = ['has_route'] if result.get("route", "").strip() else ['no_route']
        self.tree.insert("", "end", values=values, tags=tuple(tags))

    def lookup_ip(self, ip):
        try:
            ripe_result = get_ripe_db_info(ip)
            ripe_result["IP Address"] = ip
            return ripe_result
        except Exception as e:
            messagebox.showerror("Error", f"Error looking up IP {ip}: {str(e)}")
            return None

    def export_to_excel(self):
        filetypes = (("Excel files", "*.xlsx"), ("All files", "*.*"))
        output_file = filedialog.asksaveasfilename(title="Save output file", defaultextension=".xlsx", filetypes=filetypes)
        if not output_file:
            return
        try:
            data = [self.tree.item(item)["values"] for item in self.tree.get_children()]
            if not data:
                messagebox.showwarning("Warning", "No data to export")
                return
            df = pd.DataFrame(data, columns=self.tree["columns"])
            df.to_excel(output_file, index=False)
            messagebox.showinfo("Success", f"Data exported to {output_file}")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting to Excel: {str(e)}")

    def clear_results(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
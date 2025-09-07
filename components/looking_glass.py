import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
from threading import Thread
from datetime import datetime
from utils.network import query_looking_glass_api
from utils.helpers import extract_last_as

class LookingGlassTab:
    def __init__(self, parent, app):
        self.app = app
        self.frame = ttk.Frame(parent)
        self.lg_ip = tk.StringVar()
        self.location_colors = {}  # برای نگاشت Location به رنگ‌ها
        self.color_list = ["lightblue", "lightgreen", "lightyellow", "lightpink", "lightcyan", "lightgray"]  # لیست رنگ‌ها
        self.setup_ui()

    def setup_ui(self):
        # فریم ورودی
        input_frame = tk.LabelFrame(self.frame, text="Looking Glass Query", padx=5, pady=5)
        input_frame.pack(fill="x", padx=10, pady=5)
        input_subframe = tk.Frame(input_frame)
        input_subframe.pack(fill="x", padx=5, pady=5)
        tk.Label(input_subframe, text="IP Address/Range:").pack(side="left")
        tk.Entry(input_subframe, textvariable=self.lg_ip, width=30).pack(side="left", padx=5)
        tk.Button(input_subframe, text="Query", command=self.lg_query).pack(side="left", padx=5)

        # فریم نتایج
        result_frame = tk.LabelFrame(self.frame, text="Results", padx=5, pady=5)
        result_frame.pack(fill="both", expand=True, padx=10, pady=5)
        scroll_y = ttk.Scrollbar(result_frame)
        scroll_y.pack(side="right", fill="y")
        scroll_x = ttk.Scrollbar(result_frame, orient="horizontal")
        scroll_x.pack(side="bottom", fill="x")
        self.lg_tree = ttk.Treeview(result_frame, yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.lg_tree.pack(fill="both", expand=True)
        scroll_y.config(command=self.lg_tree.yview)
        scroll_x.config(command=self.lg_tree.xview)
        columns = ["Location", "Peer", "Prefix", "AS Origin", "AS Path", "Last AS", "Community", "Origin", "Last Update"]
        self.lg_tree["columns"] = columns
        self.lg_tree.column("#0", width=0, stretch=tk.NO)
        for col in columns:
            self.lg_tree.column(col, width=150, anchor="w", minwidth=50, stretch=tk.YES)
            self.lg_tree.heading(col, text=col)

        # دکمه‌ها
        button_frame = tk.Frame(self.frame)
        button_frame.pack(fill="x", padx=10, pady=5)
        tk.Button(button_frame, text="Export to Excel", command=self.export_to_excel).pack(side="left", padx=5)
        tk.Button(button_frame, text="Clear Results", command=self.clear_results).pack(side="left", padx=5)

    def lg_query(self):
        ip_input = self.lg_ip.get().strip()
        if not ip_input:
            messagebox.showerror("Error", "Please enter an IP address or range")
            return
        try:
            Thread(target=self.process_query, args=(ip_input,)).start()
        except Exception as e:
            messagebox.showerror("Error", f"Error processing query: {str(e)}")

    def process_query(self, ip_input):
        try:
            result = query_looking_glass_api(ip_input)
            if result.get("error"):
                self.app.root.after(0, lambda: messagebox.showerror("Error", f"API error: {result['error']}"))
                return
            rrcs = result.get("data", {}).get("rrcs", [])
            if not rrcs:
                self.app.root.after(0, lambda: messagebox.showwarning("Warning", "No routing data found"))
                return
            self.app.root.after(0, self.clear_results)
            for rrc in rrcs:
                location = rrc.get("location", rrc.get("rrc", ""))  # استفاده از location به جای rrc
                # تخصیص رنگ به Location
                if location not in self.location_colors:
                    color_index = len(self.location_colors) % len(self.color_list)
                    self.location_colors[location] = self.color_list[color_index]
                    self.lg_tree.tag_configure(f"color_{location}", background=self.location_colors[location])
                # محدود کردن به 3 Peer برای هر Location
                peers = rrc.get("peers", [])[:3]
                for peer in peers:
                    as_path = peer.get("as_path", "")
                    if isinstance(as_path, list):
                        as_path = " ".join(str(asn) for asn in as_path)  # تبدیل لیست به رشته
                    values = [
                        location,  # Location
                        peer.get("peer", ""),  # Peer
                        peer.get("prefix", ip_input),  # Prefix
                        peer.get("asn_origin", ""),  # AS Origin
                        as_path,  # AS Path
                        extract_last_as(as_path),  # Last AS
                        peer.get("community", ""),  # Community
                        peer.get("origin", ""),  # Origin
                        peer.get("last_updated", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))  # Last Update
                    ]
                    self.app.root.after(0, lambda v=values, loc=location: self.display_single_result(v, f"color_{loc}"))
        except Exception as e:
            self.app.root.after(0, lambda: messagebox.showerror("Error", f"Error processing query: {str(e)}"))

    def display_single_result(self, values, tag):
        self.lg_tree.insert("", "end", values=values, tags=(tag,))

    def export_to_excel(self):
        output_file = filedialog.asksaveasfilename(title="Save output file", defaultextension=".xlsx", filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")))
        if not output_file:
            return
        try:
            data = [self.lg_tree.item(item)["values"] for item in self.lg_tree.get_children()]
            if not data:
                messagebox.showwarning("Warning", "No data to export")
                return
            df = pd.DataFrame(data, columns=self.lg_tree["columns"])
            df.to_excel(output_file, index=False)
            messagebox.showinfo("Success", f"Data exported to {output_file}")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting to Excel: {str(e)}")

    def clear_results(self):
        for item in self.lg_tree.get_children():
            self.lg_tree.delete(item)
        self.location_colors = {}  # بازنشانی رنگ‌ها
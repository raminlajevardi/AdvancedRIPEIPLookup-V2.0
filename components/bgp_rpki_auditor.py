import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import csv
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from utils.validator import RPKIValidator
from utils.parser import parse_text_bgp, match_community
from utils.network import ssh_collect_output, telnet_collect_output
from utils.models.route_item import RouteItem
import pandas as pd

class BGPRPKIAuditorTab:
    def __init__(self, parent, app):
        self.app = app
        self.frame = ttk.Frame(parent)
        self.bgprpki_host = tk.StringVar()
        self.bgprpki_port = tk.StringVar(value="22")
        self.bgprpki_user = tk.StringVar()
        self.bgprpki_pass = tk.StringVar()
        self.bgprpki_protocol = tk.StringVar(value="ssh")
        self.bgprpki_vendor = tk.StringVar(value="auto")
        self.bgprpki_afi = tk.StringVar(value="ipv4")
        self.bgprpki_filter_asn = tk.StringVar()
        self.bgprpki_filter_asn.set("e.g. 12880 or AS12880")
        self.bgprpki_filter_comm = tk.StringVar()
        self.bgprpki_filter_comm.set("e.g. 65001:100 or 65001:*")
        self.bgprpki_limit = tk.StringVar(value="20")
        self.bgprpki_concurrency = tk.StringVar(value="1")
        self.bgprpki_only_bad = tk.BooleanVar(value=False)
        self.bgprpki_enable_rpki = tk.BooleanVar(value=True)  # New: Enable RPKI by default
        self.bgprpki_select_all = tk.BooleanVar(value=False)
        self.bgprpki_worker = None
        self.bgprpki_total_expected = 0
        self.port_entry = None
        self.setup_ui()

    def setup_ui(self):
        form_frame = tk.LabelFrame(self.frame, text="Settings", padx=5, pady=5)
        form_frame.pack(fill="x", padx=10, pady=5)
        form_grid = tk.Frame(form_frame)
        form_grid.pack(fill="x", padx=5, pady=5)

        tk.Label(form_grid, text="Router IP").grid(row=0, column=0, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_host, width=20).grid(row=0, column=1, padx=5)
        tk.Label(form_grid, text="Username").grid(row=0, column=2, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_user, width=20).grid(row=0, column=3, padx=5)

        tk.Label(form_grid, text="Protocol").grid(row=1, column=0, sticky="w", padx=5)
        protocol_combo = ttk.Combobox(form_grid, textvariable=self.bgprpki_protocol, values=["ssh", "telnet"], width=10)
        protocol_combo.grid(row=1, column=1, padx=5)
        tk.Label(form_grid, text="Password").grid(row=1, column=2, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_pass, show="*", width=20).grid(row=1, column=3, padx=5)

        tk.Label(form_grid, text="Port").grid(row=2, column=0, sticky="w", padx=5)
        self.port_entry = tk.Entry(form_grid, textvariable=self.bgprpki_port, width=10)
        self.port_entry.grid(row=2, column=1, padx=5)

        def on_protocol_change(*args):
            protocol = self.bgprpki_protocol.get()
            if protocol == "ssh":
                self.bgprpki_port.set("22")
                self.port_entry.config(state="normal")
            elif protocol == "telnet":
                self.bgprpki_port.set("")
                self.port_entry.config(state="disabled")
        self.bgprpki_protocol.trace('w', on_protocol_change)

        tk.Label(form_grid, text="Vendor").grid(row=3, column=0, sticky="w", padx=5)
        vendor_combo = ttk.Combobox(form_grid, textvariable=self.bgprpki_vendor, values=["auto", "ios-xe", "ios-xr"], width=17)
        vendor_combo.grid(row=3, column=1, padx=5)
        tk.Label(form_grid, text="AFI").grid(row=3, column=2, sticky="w", padx=5)
        afi_combo = ttk.Combobox(form_grid, textvariable=self.bgprpki_afi, values=["ipv4", "ipv6", "both"], width=17)
        afi_combo.grid(row=3, column=3, padx=5)

        tk.Label(form_grid, text="Filter ASN").grid(row=4, column=0, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_filter_asn, width=20).grid(row=4, column=1, padx=5)
        tk.Label(form_grid, text="Filter Community").grid(row=4, column=2, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_filter_comm, width=20).grid(row=4, column=3, padx=5)

        tk.Label(form_grid, text="Max Prefixes (0=all)").grid(row=5, column=0, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_limit, width=10).grid(row=5, column=1, padx=5)
        tk.Label(form_grid, text="Concurrency").grid(row=5, column=2, sticky="w", padx=5)
        tk.Entry(form_grid, textvariable=self.bgprpki_concurrency, width=10).grid(row=5, column=3, padx=5)

        tk.Checkbutton(form_grid, text="Show only Invalid/Not Found", variable=self.bgprpki_only_bad).grid(row=6, column=0, columnspan=2, sticky="w", padx=5)
        tk.Checkbutton(form_grid, text="Enable RPKI Validation", variable=self.bgprpki_enable_rpki).grid(row=6, column=2, columnspan=2, sticky="w", padx=5)

        manual_frame = tk.LabelFrame(self.frame, text="Manual Entry", padx=5, pady=5)
        manual_frame.pack(fill="x", padx=10, pady=5)
        manual_grid = tk.Frame(manual_frame)
        manual_grid.pack(fill="x", padx=5, pady=5)
        tk.Label(manual_grid, text="Manual Network").grid(row=0, column=0, sticky="w", padx=5)
        self.bgprpki_manual_network = tk.StringVar()
        tk.Entry(manual_grid, textvariable=self.bgprpki_manual_network, width=20).grid(row=0, column=1, padx=5)
        tk.Label(manual_grid, text="Manual AS").grid(row=0, column=2, sticky="w", padx=5)
        self.bgprpki_manual_as = tk.StringVar()
        tk.Entry(manual_grid, textvariable=self.bgprpki_manual_as, width=20).grid(row=0, column=3, padx=5)
        tk.Button(manual_grid, text="Add Manual", command=self.add_manual_entry).grid(row=0, column=4, padx=5)

        button_frame = tk.Frame(self.frame)
        button_frame.pack(fill="x", padx=10, pady=5)
        self.bgprpki_start_button = tk.Button(button_frame, text="Start", command=self.bgprpki_on_start)
        self.bgprpki_start_button.pack(side="left", padx=5)
        self.bgprpki_stop_button = tk.Button(button_frame, text="Stop", command=self.bgprpki_on_stop)
        self.bgprpki_stop_button.pack(side="left", padx=5)
        self.bgprpki_stop_button.config(state="disabled")
        self.bgprpki_revalidate_button = tk.Button(button_frame, text="Revalidate RPKI", command=self.bgprpki_revalidate)
        self.bgprpki_revalidate_button.pack(side="left", padx=5)
        self.bgprpki_lookup_button = tk.Button(button_frame, text="Lookup Query", command=self.bgprpki_lookup_query)
        self.bgprpki_lookup_button.pack(side="left", padx=5)
        tk.Button(button_frame, text="Import File", command=self.bgprpki_import_file).pack(side="left", padx=5)
        self.bgprpki_clear_button = tk.Button(button_frame, text="Clear Result", command=self.bgprpki_clear_result)
        self.bgprpki_clear_button.pack(side="left", padx=5)
        tk.Label(button_frame, text="").pack(side="left", expand=True, fill="x")
        self.bgprpki_export_button = tk.Button(button_frame, text="Export CSV", command=self.bgprpki_on_export)
        self.bgprpki_export_button.pack(side="left", padx=5)
        self.bgprpki_export_button.config(state="disabled")

        self.bgprpki_progress = ttk.Progressbar(self.frame, mode="determinate")
        self.bgprpki_progress.pack(fill="x", padx=10, pady=5)

        result_frame = tk.LabelFrame(self.frame, text="BGP Routes", padx=5, pady=5)
        result_frame.pack(fill="both", expand=True, padx=10, pady=5)
        scroll_y = ttk.Scrollbar(result_frame)
        scroll_y.pack(side="right", fill="y")
        scroll_x = ttk.Scrollbar(result_frame, orient="horizontal")
        scroll_x.pack(side="bottom", fill="x")
        self.bgprpki_tree = ttk.Treeview(result_frame, yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set, selectmode="extended")
        self.bgprpki_tree.pack(fill="both", expand=True)
        scroll_y.config(command=self.bgprpki_tree.yview)
        scroll_x.config(command=self.bgprpki_tree.xview)
        columns = ["network", "next_hop", "origin", "path", "community", "rpki_status", "as_name", "netname", "detail", "validating_roas"]
        self.bgprpki_tree["columns"] = columns
        self.bgprpki_tree.column("#0", width=30, minwidth=30, stretch=tk.NO)
        self.bgprpki_tree.heading("#0", text="", anchor="w")
        for col in columns:
            width = 200 if col == "validating_roas" else 150
            self.bgprpki_tree.column(col, width=width, anchor="w", minwidth=50, stretch=tk.YES)
            self.bgprpki_tree.heading(col, text=col.capitalize(), command=lambda c=col: self.sort_by_column(c, False))
        self.bgprpki_tree.tag_configure("valid", background="lightgreen")
        self.bgprpki_tree.tag_configure("invalid", background="lightcoral")
        self.bgprpki_tree.tag_configure("invalid_asn", background="lightcoral")
        self.bgprpki_tree.tag_configure("not-found", background="orange")
        self.bgprpki_tree.tag_configure("error", background="lightblue")
        self.bgprpki_tree.tag_configure("pending", background="lightblue")
        self.bgprpki_tree.tag_configure("disabled", background="lightgrey")
        tk.Checkbutton(result_frame, text="Select All", variable=self.bgprpki_select_all, command=self.toggle_select_all).pack(anchor="w", padx=5)

        tk.Label(self.frame, text="Log").pack(anchor="w", padx=10)
        self.bgprpki_log = tk.Text(self.frame, height=4, state="disabled")
        self.bgprpki_log.pack(fill="x", padx=10, pady=5)
        self.adjust_layout_for_low_resolution()

    def adjust_layout_for_low_resolution(self):
        screen_width = self.app.root.winfo_screenwidth()
        screen_height = self.app.root.winfo_screenheight()
        if screen_height < 720:
            self.bgprpki_log.config(height=3)

    def sort_by_column(self, col, reverse):
        l = [(self.bgprpki_tree.set(k, col), k) for k in self.bgprpki_tree.get_children('')]
        if col in ["origin", "rpki_status"]:
            l = [(int(val[2:]) if val.startswith("AS") and val[2:].isdigit() else (0 if val == "OWN" else val), k) for val, k in l]
        l.sort(reverse=reverse, key=lambda x: x[0] if isinstance(x[0], (int, str)) else str(x[0]))
        for index, (_, k) in enumerate(l):
            self.bgprpki_tree.move(k, '', index)
        self.bgprpki_tree.heading(col, command=lambda: self.sort_by_column(col, not reverse))

    def toggle_select_all(self):
        if self.bgprpki_select_all.get():
            self.bgprpki_tree.selection_set(self.bgprpki_tree.get_children())
        else:
            self.bgprpki_tree.selection_remove(self.bgprpki_tree.get_children())

    def bgprpki_append_log(self, text):
        self.bgprpki_log.config(state="normal")
        self.bgprpki_log.insert(tk.END, text + "\n")
        self.bgprpki_log.see(tk.END)
        self.bgprpki_log.config(state="disabled")

    def ensure_ui_update(self, callback):
        self.app.root.after(0, callback)

    def add_manual_entry(self):
        network = self.bgprpki_manual_network.get().strip()
        origin_as = self.bgprpki_manual_as.get().strip().replace("AS", "")
        if not network or not origin_as:
            messagebox.showwarning("Warning", "Please enter both Network and AS.")
            return
        self.bgprpki_append_log(f"Adding manual entry: {network}, AS{origin_as}")
        origin = "OWN" if not origin_as.isdigit() else f"AS{origin_as}"
        for item in self.bgprpki_tree.get_children():
            values = self.bgprpki_tree.item(item)["values"]
            if values[0] == network and values[2] == origin:
                self.bgprpki_append_log(f"Skipping duplicate manual entry: {network}, {origin}")
                return
        rpki_status = "disabled" if not self.bgprpki_enable_rpki.get() else "pending"
        values = [network, "", origin, "", "", rpki_status, "", "", "", ""]
        tags = ("disabled",) if not self.bgprpki_enable_rpki.get() else ("pending",)
        iid = self.bgprpki_tree.insert("", "end", values=values, tags=tags)
        self.ensure_ui_update(lambda: self.bgprpki_tree.yview_moveto(1))
        self.bgprpki_export_button.config(state="normal")
        return iid

    def bgprpki_import_file(self):
        file_path = filedialog.askopenfilename(title="Import File", filetypes=(("CSV Files", "*.csv"), ("Text Files", "*.txt"), ("All files", "*.*")))
        if not file_path:
            return
        try:
            df = pd.read_csv(file_path, sep=',', dtype=str)
            if 'network' not in df.columns or 'origin' not in df.columns:
                raise ValueError("File must contain 'network' and 'origin' columns.")
            existing_entries = {(self.bgprpki_tree.item(item)["values"][0], self.bgprpki_tree.item(item)["values"][2]) for item in self.bgprpki_tree.get_children()}
            rpki_status = "disabled" if not self.bgprpki_enable_rpki.get() else "pending"
            tags = ("disabled",) if not self.bgprpki_enable_rpki.get() else ("pending",)
            for _, row in df.iterrows():
                network = row['network'].strip()
                origin_as = row['origin'].strip().replace("AS", "")
                origin = "OWN" if not origin_as.isdigit() else f"AS{origin_as}"
                if (network, origin) in existing_entries:
                    self.bgprpki_append_log(f"Skipping duplicate imported entry: {network}, {origin}")
                    continue
                self.bgprpki_append_log(f"Importing: {network}, {origin}")
                values = [network, "", origin, "", "", rpki_status, "", "", "", ""]
                iid = self.bgprpki_tree.insert("", "end", values=values, tags=tags)
                existing_entries.add((network, origin))
            self.ensure_ui_update(lambda: self.bgprpki_tree.yview_moveto(1))
            self.bgprpki_export_button.config(state="normal")
        except Exception as e:
            self.bgprpki_append_log(f"Error importing file: {str(e)}")
            messagebox.showerror("Error", f"Failed to import file: {str(e)}")

    def bgprpki_clear_result(self):
        for item in self.bgprpki_tree.get_children():
            self.bgprpki_tree.delete(item)
        self.bgprpki_append_log("Table cleared.")
        self.bgprpki_export_button.config(state="disabled")
        self.bgprpki_select_all.set(False)

    def bgprpki_revalidate(self):
        if self.bgprpki_worker and self.bgprpki_worker.is_alive():
            messagebox.showwarning("Warning", "A job is already running.")
            return
        self.bgprpki_worker = RevalidateWorker(self)
        self.bgprpki_worker.start()

    def bgprpki_on_start(self):
        if self.bgprpki_worker and self.bgprpki_worker.is_alive():
            messagebox.showwarning("Warning", "A job is already running.")
            return
        host = self.bgprpki_host.get().strip()
        user = self.bgprpki_user.get().strip()
        pwd = self.bgprpki_pass.get().strip() or None
        protocol = self.bgprpki_protocol.get().lower()
        if not host or not user:
            messagebox.showwarning("Warning", "Please fill Router IP/Username.")
            return
        try:
            port = int(self.bgprpki_port.get()) if protocol == "ssh" and self.bgprpki_port.get() else None
            limit = int(self.bgprpki_limit.get())
            concurrency = int(self.bgprpki_concurrency.get())
        except ValueError:
            messagebox.showerror("Error", "Max Prefixes and Concurrency must be valid numbers.")
            return
        params = {
            "host": host,
            "port": port,
            "username": user,
            "password": pwd,
            "protocol": protocol,
            "vendor": self.bgprpki_vendor.get(),
            "afi": self.bgprpki_afi.get(),
            "filter_asn": self.bgprpki_filter_asn.get() if self.bgprpki_filter_asn.get() != "e.g. 12880 or AS12880" else None,
            "filter_comm": self.bgprpki_filter_comm.get() if self.bgprpki_filter_comm.get() != "e.g. 65001:100 or 65001:*" else None,
            "limit": limit,
            "concurrency": max(1, concurrency),
            "only_bad": self.bgprpki_only_bad.get(),
            "enable_rpki": self.bgprpki_enable_rpki.get(),
        }
        for item in self.bgprpki_tree.get_children():
            self.bgprpki_tree.delete(item)
        self.bgprpki_progress["maximum"] = 100
        self.bgprpki_progress["value"] = 0
        self.bgprpki_log.config(state="normal")
        self.bgprpki_log.delete("1.0", tk.END)
        self.bgprpki_log.config(state="disabled")
        self.bgprpki_start_button.config(state="disabled")
        self.bgprpki_revalidate_button.config(state="disabled")
        self.bgprpki_stop_button.config(state="normal")
        self.bgprpki_export_button.config(state="disabled")
        self.bgprpki_select_all.set(False)
        self.bgprpki_worker = AuditWorker(params, self)
        self.bgprpki_worker.start()

    def bgprpki_on_stop(self):
        if self.bgprpki_worker and self.bgprpki_worker.is_alive():
            self.bgprpki_worker.stop()
            self.bgprpki_append_log("Requested stop...")
        self.bgprpki_start_button.config(state="normal")
        self.bgprpki_revalidate_button.config(state="normal")
        self.bgprpki_stop_button.config(state="disabled")
        self.bgprpki_export_button.config(state="disabled" if not self.bgprpki_tree.get_children() else "normal")
        self.bgprpki_select_all.set(False)

    def bgprpki_on_status(self, msg):
        self.bgprpki_append_log(msg)

    def bgprpki_on_progress(self, processed, total):
        self.bgprpki_total_expected = total
        if total <= 0:
            self.bgprpki_progress["maximum"] = 100
            self.bgprpki_progress["value"] = 0
            return
        self.bgprpki_progress["maximum"] = total
        self.bgprpki_progress["value"] = processed

    def bgprpki_on_route_parsed(self, prefix, next_hop, origin_as, path, communities):
        origin = "OWN" if origin_as == -1 else f"AS{origin_as}"
        for item in self.bgprpki_tree.get_children():
            values = self.bgprpki_tree.item(item)["values"]
            if values[0] == prefix and values[2] == origin:
                self.bgprpki_append_log(f"Skipping duplicate prefix: {prefix}, {origin}")
                return None
        rpki_status = "disabled" if not self.bgprpki_enable_rpki.get() else "pending"
        tags = ("disabled",) if not self.bgprpki_enable_rpki.get() else ("pending",)
        self.bgprpki_append_log(f"Parsed route: prefix={prefix}, next_hop={next_hop}, origin={origin}, path={path}, communities={communities}")
        values = [prefix, next_hop, origin, path, communities, rpki_status, "", "", "", ""]
        iid = self.bgprpki_tree.insert("", "end", values=values, tags=tags)
        self.ensure_ui_update(lambda: self.bgprpki_tree.yview_moveto(1))
        return iid

    def bgprpki_on_route_validated(self, iid, prefix, origin_as, path, next_hop, communities, validity, roas_str):
        origin = "OWN" if origin_as == -1 else f"AS{origin_as}"
        self.bgprpki_append_log(f"Validated route: prefix={prefix}, origin={origin}, validity={validity}, ROAs={roas_str}")
        def update_ui():
            if self.bgprpki_only_bad.get() and validity not in ["invalid", "not-found", "invalid_asn"]:
                if iid and self.bgprpki_tree.exists(iid):
                    self.bgprpki_tree.delete(iid)
                    self.bgprpki_append_log(f"Removed {prefix}, {origin} due to 'Show only Invalid/Not Found'")
                return
            if iid and self.bgprpki_tree.exists(iid):
                values = self.bgprpki_tree.item(iid)["values"]
                new_values = list(values)
                new_values[5] = validity
                new_values[9] = roas_str
                self.bgprpki_tree.item(iid, values=new_values, tags=(validity,))
                self.bgprpki_append_log(f"Updated existing row {iid} for {prefix}, {origin}")
            else:
                for item in self.bgprpki_tree.get_children():
                    values = self.bgprpki_tree.item(item)["values"]
                    if values[0] == prefix and values[2] == origin:
                        self.bgprpki_append_log(f"Skipping duplicate validated route: {prefix}, {origin}")
                        return
                values = [prefix, next_hop, origin, path, communities, validity, "", "", "", roas_str]
                new_iid = self.bgprpki_tree.insert("", "end", values=values, tags=(validity,))
                self.bgprpki_append_log(f"Inserted new row {new_iid} for {prefix}, {origin}")
            self.bgprpki_tree.yview_moveto(1)
            self.bgprpki_export_button.config(state="normal")
        self.ensure_ui_update(update_ui)

    def bgprpki_on_summary(self, data):
        self.bgprpki_append_log("=== Summary ===")
        self.bgprpki_append_log(f"Total: {data.get('total', 0)}")
        self.bgprpki_append_log(f"Valid: {data.get('valid', 0)}")
        self.bgprpki_append_log(f"Invalid: {data.get('invalid', 0)}")
        self.bgprpki_append_log(f"Not Found: {data.get('not_found', 0)}")
        self.bgprpki_append_log(f"Errors: {data.get('error', 0)}")
        self.bgprpki_append_log(f"Invalid ASN: {data.get('invalid_asn', 0)}")
        self.ensure_ui_update(lambda: self.bgprpki_start_button.config(state="normal"))
        self.ensure_ui_update(lambda: self.bgprpki_revalidate_button.config(state="normal"))
        self.ensure_ui_update(lambda: self.bgprpki_stop_button.config(state="disabled"))
        self.ensure_ui_update(lambda: self.bgprpki_export_button.config(state="normal" if len(self.bgprpki_tree.get_children()) > 0 else "disabled"))
        self.bgprpki_worker = None

    def bgprpki_lookup_query(self):
        selected = self.bgprpki_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select at least one prefix to lookup.")
            return
        for item in selected:
            values = self.bgprpki_tree.item(item)["values"]
            prefix = values[0]
            asn_str = values[2]
            asn = asn_str[2:] if asn_str.startswith("AS") else (-1 if asn_str == "OWN" else asn_str)
            self.bgprpki_append_log(f"Performing lookup for prefix={prefix}, ASN={asn}")
            try:
                as_name, netname = self.app.get_as_name_and_netname(prefix, asn)
                new_values = list(values)
                new_values[6] = as_name
                new_values[7] = netname
                self.ensure_ui_update(lambda: self.bgprpki_tree.item(item, values=new_values))
                self.bgprpki_append_log(f"Fetched AS Name and Netname for prefix={prefix}: AS Name={as_name}, Netname={netname}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to fetch AS Name and Netname for {prefix}: {str(e)}")
                self.bgprpki_append_log(f"Error fetching AS Name and Netname for {prefix}: {str(e)}")

    def bgprpki_on_export(self):
        path = filedialog.asksaveasfilename(title="Save CSV", defaultextension=".csv", filetypes=(("CSV Files", "*.csv"), ("All files", "*.*")))
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["network", "next_hop", "origin", "path", "community", "rpki_status", "as_name", "netname", "detail", "validating_roas"])
                for item in self.bgprpki_tree.get_children():
                    values = self.bgprpki_tree.item(item)["values"]
                    writer.writerow(values)
            messagebox.showinfo("Success", f"CSV saved: {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def update_pending_to_error(self):
        for item in self.bgprpki_tree.get_children():
            values = self.bgprpki_tree.item(item)["values"]
            if values[5] == "pending":
                new_values = list(values)
                new_values[5] = "error"
                new_values[8] = "Operation stopped"
                self.ensure_ui_update(lambda: self.bgprpki_tree.item(item, values=new_values, tags=("error",)))
        self.bgprpki_append_log("Updated pending routes to error due to stop.")

class AuditWorker(threading.Thread):
    def __init__(self, params, parent):
        super().__init__()
        self.params = params
        self.parent = parent
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            self._run_impl()
        except Exception as e:
            tb = ''.join(traceback.format_exc())
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Error: {str(e)}\n{tb}"))

    def _run_impl(self):
        start_time = time.time()
        p = self.params
        host = p["host"]
        port = p.get("port")
        user = p["username"]
        pwd = p["password"]
        protocol = p["protocol"]
        vendor = p.get("vendor", "auto")
        afi = p.get("afi", "ipv4")
        limit = int(p.get("limit", 0))
        only_bad = bool(p.get("only_bad", False))
        filter_asn = p.get("filter_asn")
        filter_comm = p.get("filter_comm")
        concurrency = max(1, int(p.get("concurrency", 8)))
        enable_rpki = bool(p.get("enable_rpki", True))

        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Connecting to router via {protocol.upper()} at {host}..."))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"RPKI validation {'enabled' if enable_rpki else 'disabled'}"))

        # Detect vendor if set to auto
        if vendor == "auto":
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status("Detecting vendor..."))
            try:
                output = (ssh_collect_output if protocol == "ssh" else telnet_collect_output)(host, user, pwd, ["show version"], port=port if protocol == "ssh" else None, timeout=5)
                if "Error" in output:
                    raise Exception(output)
                if "XR" in output.upper():
                    vendor = "ios-xr"
                elif "XE" in output.upper():
                    vendor = "ios-xe"
                else:
                    vendor = "ios-xe"
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Detected vendor: {vendor}"))
            except Exception as e:
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Connection or Vendor detection failed: {str(e)}. Using default ios-xe."))
                vendor = "ios-xe"

        # Construct BGP commands based on AFI and vendor
        cmds = []
        if afi == "both":
            if vendor == "ios-xe":
                cmds = ["show ip bgp", "show bgp ipv6 unicast"]
            elif vendor == "ios-xr":
                cmds = ["show bgp ipv4 unicast", "show bgp ipv6 unicast"]
        elif afi == "ipv4":
            if vendor == "ios-xe":
                cmds = ["show ip bgp"]
            elif vendor == "ios-xr":
                cmds = ["show bgp ipv4 unicast"]
        else:  # ipv6
            if vendor == "ios-xe":
                cmds = ["show bgp ipv6 unicast"]
            elif vendor == "ios-xr":
                cmds = ["show bgp ipv6 unicast"]

        # Apply filters to commands
        if filter_asn:
            try:
                asn = str(filter_asn).replace("AS", "").strip()
                cmds = [f"{cmd} regexp _{asn}$" for cmd in cmds]
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Using ASN filter commands: {', '.join(cmds)}"))
            except Exception as e:
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Invalid ASN filter: {str(e)}"))
                return
        elif filter_comm:
            community = str(filter_comm).strip()
            cmds = [f"{cmd} community {community}" for cmd in cmds]
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Using community filter commands: {', '.join(cmds)}"))

        # Execute commands and collect output
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Executing commands: {', '.join(cmds)}"))
        output = ""
        for cmd in cmds:
            try:
                cmd_start_time = time.time()
                cmd_output = (ssh_collect_output if protocol == "ssh" else telnet_collect_output)(host, user, pwd, [cmd], port=port if protocol == "ssh" else None, timeout=5)
                if "Error" in cmd_output:
                    raise Exception(cmd_output)
                output += cmd_output + "\n"
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Command '{cmd}' executed in {time.time() - cmd_start_time:.2f} seconds"))
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Raw output sample (first 500 chars): {cmd_output[:500]}"))
            except Exception as e:
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Command execution failed for {cmd}: {str(e)}"))
                return
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Commands executed in {time.time() - start_time:.2f} seconds. Parsing BGP output..."))

        # Parse BGP output
        routes = []
        for cmd, cmd_afi in zip(cmds, [afi] if afi != "both" else ["ipv4", "ipv6"]):
            parsed_routes = parse_text_bgp(output, vendor=vendor, afi=cmd_afi)
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Parsed {len(parsed_routes)} routes for {cmd_afi}"))
            for route in parsed_routes[:5]:
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Sample parsed route: prefix={route.prefix}, communities={route.communities}"))
            routes.extend(parsed_routes)

        if self._stop_event.is_set():
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status("Stopped."))
            self.parent.ensure_ui_update(self.parent.update_pending_to_error)
            return

        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Total routes parsed before filtering: {len(routes)}"))

        # Apply ASN filter only if command doesn't include regexp
        if filter_asn and not cmds[0].endswith("regexp"):
            try:
                fasn = int(str(filter_asn).replace("AS", "").strip())
                routes = [r for r in routes if r.origin_as == fasn]
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Filtered {len(routes)} routes by ASN {fasn}"))
            except Exception:
                pass

        # Apply limit if specified
        if limit and limit > 0:
            routes = routes[:limit]

        total = len(routes)
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Routes after filters: {total}"))

        # Add parsed routes to UI
        route_iids = {}
        for route in routes:
            iid = self.parent.bgprpki_on_route_parsed(route.prefix, route.next_hop, route.origin_as or -1, route.path, route.communities)
            if iid:
                route_iids[(route.prefix, route.origin_as or -1)] = iid

        # Remove duplicates
        unique_keys = set()
        uniq_routes = []
        for r in routes:
            key = (r.prefix, r.origin_as or -1)
            if key not in unique_keys:
                unique_keys.add(key)
                uniq_routes.append(r)

        total = len(uniq_routes)
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Unique (prefix, origin-AS) pairs to validate: {total}"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_progress(0, total))

        # Validate routes
        valid_count = invalid_count = notfound_count = error_count = invalid_asn_count = 0
        processed = 0

        if enable_rpki:
            validator = RPKIValidator(parent=self)
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Starting RPKI validation with concurrency={concurrency}..."))
            def job(route):
                if self._stop_event.is_set():
                    return route, "error", ""
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Validating {route.prefix}..."))
                validity, roas_str = validator.validate(route.prefix, route.origin_as or 0)
                retries = 0
                while validity == "error" and retries < 3:
                    time.sleep(1)
                    validity, roas_str = validator.validate(route.prefix, route.origin_as or 0)
                    retries += 1
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Validation result for {route.prefix}: {validity}, ROAs={roas_str}"))
                return route, validity, roas_str
        else:
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status("RPKI validation disabled, skipping validation..."))
            def job(route):
                return route, "disabled", ""

        with ThreadPoolExecutor(max_workers=concurrency) as ex:
            futures_map = {ex.submit(job, r): r for r in uniq_routes}
            for fut in as_completed(futures_map):
                if self._stop_event.is_set():
                    self.parent.ensure_ui_update(self.parent.update_pending_to_error)
                    break
                route, validity, roas_str = fut.result()
                processed += 1
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_progress(processed, total))
                origin_as = route.origin_as or -1
                path = getattr(route, 'path', '')
                next_hop = getattr(route, 'next_hop', '')
                communities = getattr(route, 'communities', '')
                iid = route_iids.get((route.prefix, origin_as), None)
                if validity == "valid":
                    valid_count += 1
                elif validity == "invalid":
                    invalid_count += 1
                elif validity == "not-found":
                    notfound_count += 1
                elif validity == "invalid_asn":
                    invalid_asn_count += 1
                elif validity == "error":
                    error_count += 1
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_route_validated(
                    iid, route.prefix, origin_as, path, next_hop, communities, validity, roas_str))

        # Display summary
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_summary({
            "total": total,
            "valid": valid_count,
            "invalid": invalid_count,
            "not_found": notfound_count,
            "error": error_count,
            "invalid_asn": invalid_asn_count
        }))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Done in {time.time() - start_time:.2f} seconds."))

class RevalidateWorker(threading.Thread):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            self._run_impl()
        except Exception as e:
            tb = ''.join(traceback.format_exc())
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Revalidation Error: {str(e)}\n{tb}"))

    def _run_impl(self):
        start_time = time.time()
        enable_rpki = self.parent.bgprpki_enable_rpki.get()
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"RPKI validation {'enabled' if enable_rpki else 'disabled'}"))
        validator = RPKIValidator(parent=self.parent) if enable_rpki else None
        concurrency = max(1, int(self.parent.bgprpki_concurrency.get() or 1))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_progress.configure(maximum=100, value=0))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_log.configure(state="normal"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_log.delete("1.0", tk.END))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_log.configure(state="disabled"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_start_button.configure(state="disabled"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_revalidate_button.configure(state="disabled"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_stop_button.configure(state="normal"))

        items = []
        if selected := self.parent.bgprpki_tree.selection():
            for item in selected:
                values = self.parent.bgprpki_tree.item(item)["values"]
                items.append((values[0], values[2], item))
        else:
            for item in self.parent.bgprpki_tree.get_children():
                values = self.parent.bgprpki_tree.item(item)["values"]
                items.append((values[0], values[2], item))

        total = len(items)
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_progress.configure(maximum=total, value=0))
        processed = 0

        def job(network, origin_as, iid):
            if self._stop_event.is_set():
                return iid, network, origin_as, "error", ""
            if not enable_rpki:
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"RPKI validation disabled for {network}"))
                return iid, network, origin_as, "disabled", ""
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Revalidating {network}..."))
            origin_as_int = int(origin_as[2:]) if origin_as.startswith("AS") else (-1 if origin_as == "OWN" else 0)
            validity, roas_str = validator.validate(network, origin_as_int)
            retries = 0
            while validity == "error" and retries < 3:
                time.sleep(1)
                validity, roas_str = validator.validate(network, origin_as_int)
                retries += 1
            self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Revalidation result for {network}: {validity}, ROAs={roas_str}"))
            return iid, network, origin_as, validity, roas_str

        with ThreadPoolExecutor(max_workers=concurrency) as ex:
            futures_map = {ex.submit(job, network, origin_as, iid): (network, origin_as, iid) for network, origin_as, iid in items}
            for fut in as_completed(futures_map):
                if self._stop_event.is_set():
                    self.parent.ensure_ui_update(self.parent.update_pending_to_error)
                    break
                processed += 1
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_progress(processed, total))
                iid, network, origin_as, validity, roas_str = fut.result()
                origin_as_int = int(origin_as[2:]) if origin_as.startswith("AS") else (-1 if origin_as == "OWN" else 0)
                self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_route_validated(
                    iid, network, origin_as_int, "", "", "", validity, roas_str))

        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_on_status(f"Revalidation complete: {processed} prefixes processed in {time.time() - start_time:.2f} seconds."))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_start_button.configure(state="normal"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_revalidate_button.configure(state="normal"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_stop_button.configure(state="disabled"))
        self.parent.ensure_ui_update(lambda: self.parent.bgprpki_export_button.config(state="normal" if len(self.parent.bgprpki_tree.get_children()) > 0 else "disabled"))
        self.parent.bgprpki_worker = None

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("BGP RPKI Auditor")
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.bgp_tab = BGPRPKIAuditorTab(self.notebook, self)
        self.notebook.add(self.bgp_tab.frame, text="BGP Auditor")
        
        self.notebook.add(self.about_tab.frame, text="About")

    def get_as_name_and_netname(self, prefix, asn):
        # Placeholder for AS name and netname lookup
        return "Unknown AS", "Unknown Netname"

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
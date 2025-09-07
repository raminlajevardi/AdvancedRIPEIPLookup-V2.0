import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
import re
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from openpyxl import Workbook
from openpyxl.drawing.image import Image
import os

API_BASE = "https://rest.db.ripe.net/search.json"
AS_REGEX = re.compile(r"\bAS(\d{1,10})\b", re.IGNORECASE)

class RIPEASExplorerTab:
    def __init__(self, parent, app):
        self.app = app
        self.frame = ttk.Frame(parent)
        self.entry_as = tk.StringVar()
        self.entry_check_as = tk.StringVar()
        self.canvas = None  # برای ذخیره canvas گراف
        self.current_as_info = {}  # مقداردهی اولیه برای جلوگیری از خطا
        self.current_imports = []
        self.current_exports = []
        self.current_check_as = ""
        self.current_relation = ""
        self.setup_ui()

    def setup_ui(self):
        # فریم ورودی‌ها
        input_frame = tk.LabelFrame(self.frame, text="AS Input", padx=5, pady=5)
        input_frame.pack(fill="x", padx=10, pady=5)
        
        tk.Label(input_frame, text="Primary AS:").pack(side="left", padx=5)
        tk.Entry(input_frame, textvariable=self.entry_as, width=15).pack(side="left", padx=5)
        
        tk.Label(input_frame, text="Check AS (Optional):").pack(side="left", padx=5)
        tk.Entry(input_frame, textvariable=self.entry_check_as, width=15).pack(side="left", padx=5)
        
        tk.Button(input_frame, text="Search", command=self.search_as).pack(side="left", padx=5)

        # فریم اطلاعات AS
        self.lbl_info = tk.Label(self.frame, text="AS information will be displayed here...", justify=tk.LEFT, anchor="w")
        self.lbl_info.pack(side="top", fill="x", padx=10, pady=5)
        
        # فریم بررسی روابط
        self.lbl_relation = tk.Label(self.frame, text="", justify=tk.LEFT, anchor="w", fg="blue")
        self.lbl_relation.pack(side="top", fill="x", padx=10, pady=5)

        # فریم جداول و گراف
        main_frame = tk.Frame(self.frame)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # فریم جداول
        tables_frame = tk.Frame(main_frame)
        tables_frame.pack(side="left", fill="y", padx=5, pady=5)

        # جدول Import
        tk.Label(tables_frame, text="Imports").pack()
        self.tree_import = ttk.Treeview(tables_frame, columns=("AS",), show="headings", height=10)
        self.tree_import.heading("AS", text="AS Number")
        self.tree_import.column("AS", width=100, anchor="w")
        self.tree_import.pack(fill="both", expand=True)

        # جدول Export
        tk.Label(tables_frame, text="Exports").pack()
        self.tree_export = ttk.Treeview(tables_frame, columns=("AS",), show="headings", height=10)
        self.tree_export.heading("AS", text="AS Number")
        self.tree_export.column("AS", width=100, anchor="w")
        self.tree_export.pack(fill="both", expand=True)

        # فریم گراف
        self.frame_graph = tk.Frame(main_frame)
        self.frame_graph.pack(side="right", fill="both", expand=True, padx=5, pady=5)

        # دکمه Export
        button_frame = tk.Frame(self.frame)
        button_frame.pack(fill="x", padx=10, pady=5)
        tk.Button(button_frame, text="Export to Excel", command=self.export_to_excel).pack(side="left", padx=5)

    def normalize_as(self, asn):
        asn = asn.strip().upper()
        if not asn.startswith("AS"):
            asn = "AS" + asn
        return asn

    def fetch_as_object(self, asn):
        params = {
            "query-string": asn,
            "type-filter": "aut-num",
            "flags": ["no-referenced", "no-irt"],
        }
        r = requests.get(API_BASE, params=params, timeout=20)
        r.raise_for_status()
        return r.json()

    def extract_attributes(self, obj_json):
        try:
            return obj_json["objects"]["object"][0]["attributes"]["attribute"]
        except Exception:
            return []

    def attrs_to_dict(self, attrs):
        d = {}
        for a in attrs:
            name = a.get("name")
            value = a.get("value")
            if not name:
                continue
            if name in d:
                if isinstance(d[name], list):
                    d[name].append(value)
                else:
                    d[name] = [d[name], value]
            else:
                d[name] = value
        return d

    def extract_neighbors(self, attrs):
        imports, exports = [], []
        for a in attrs:
            name = a.get("name", "").lower()
            val = a.get("value", "") or ""
            if name in ["import", "mp-import"]:
                found = AS_REGEX.findall(val)
                for num in found:
                    imports.append(f"AS{num}")
            elif name in ["export", "mp-export"]:
                found = AS_REGEX.findall(val)
                for num in found:
                    exports.append(f"AS{num}")
        return sorted(set(imports)), sorted(set(exports))

    def build_graph(self, center_as, imports, exports):
        G = nx.DiGraph()
        G.add_node(center_as)
        for n in imports:
            G.add_node(n)
            G.add_edge(n, center_as, relation="import")
        for n in exports:
            G.add_node(n)
            G.add_edge(center_as, n, relation="export")
        return G

    def search_as(self):
        asn = self.entry_as.get().strip()
        if not asn:
            messagebox.showerror("Error", "Please enter the Primary AS number.")
            return
        asn = self.normalize_as(asn)

        check_as = self.entry_check_as.get().strip()
        if check_as:
            check_as = self.normalize_as(check_as)

        try:
            data = self.fetch_as_object(asn)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to fetch data:\n{e}")
            return

        attrs = self.extract_attributes(data)
        if not attrs:
            messagebox.showwarning("Result", "No record found for this AS.")
            return

        info = self.attrs_to_dict(attrs)
        imports, exports = self.extract_neighbors(attrs)

        # نمایش اطلاعات AS
        self.lbl_info.config(
            text=f"AS Number: {info.get('aut-num', '-')}\n"
                 f"AS Name: {info.get('as-name', '-')}\n"
                 f"Organization: {info.get('org', '-')}\n"
                 f"Status: {info.get('status', '-')}\n"
                 f"Created: {info.get('created', '-')}\n"
                 f"Last Modified: {info.get('last-modified', '-')}"
        )

        # بررسی روابط AS دوم
        if check_as:
            in_imports = check_as in imports
            in_exports = check_as in exports
            if in_imports and in_exports:
                relation_text = f"{check_as} is present in both imports and exports."
            elif in_imports:
                relation_text = f"{check_as} is only present in imports."
            elif in_exports:
                relation_text = f"{check_as} is only present in exports."
            else:
                relation_text = f"{check_as} is not present in imports or exports."
            self.lbl_relation.config(text=relation_text)
        else:
            self.lbl_relation.config(text="")

        # نمایش جدول Import
        for row in self.tree_import.get_children():
            self.tree_import.delete(row)
        for i in imports:
            self.tree_import.insert("", "end", values=(i,))

        # نمایش جدول Export
        for row in self.tree_export.get_children():
            self.tree_export.delete(row)
        for e in exports:
            self.tree_export.insert("", "end", values=(e,))

        # ترسیم گراف
        if self.canvas:
            self.canvas.get_tk_widget().destroy()  # حذف گراف قبلی
        G = self.build_graph(asn, imports, exports)
        fig, ax = plt.subplots(figsize=(6, 4))
        pos = nx.spring_layout(G, seed=42)
        nx.draw_networkx_nodes(G, pos, ax=ax, node_size=600)
        nx.draw_networkx_labels(G, pos, ax=ax, font_size=8)
        nx.draw_networkx_edges(G, pos, ax=ax, arrows=True, arrowstyle="-|>", arrowsize=12)
        ax.axis("off")

        # نمایش در Tkinter
        self.canvas = FigureCanvasTkAgg(fig, master=self.frame_graph)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # ذخیره اطلاعات برای export
        self.current_as_info = info
        self.current_imports = imports
        self.current_exports = exports
        self.current_check_as = check_as
        self.current_relation = self.lbl_relation.cget("text")
        plt.close(fig)  # بستن شکل برای جلوگیری از نشت حافظه

    def export_to_excel(self):
        filetypes = (("Excel files", "*.xlsx"), ("All files", "*.*"))
        output_file = filedialog.asksaveasfilename(title="Save output file", defaultextension=".xlsx", filetypes=filetypes)
        if not output_file:
            return
        try:
            # بررسی وجود داده‌ها
            if not self.current_as_info:
                messagebox.showwarning("Warning", "No AS data to export. Please perform a search first.")
                return

            # آماده‌سازی داده‌های اطلاعات AS
            as_data = {
                "Field": ["AS Number", "AS Name", "Organization", "Status", "Created", "Last Modified", "Check AS", "Relation"],
                "Value": [
                    self.current_as_info.get('aut-num', '-'),
                    self.current_as_info.get('as-name', '-'),
                    self.current_as_info.get('org', '-'),
                    self.current_as_info.get('status', '-'),
                    self.current_as_info.get('created', '-'),
                    self.current_as_info.get('last-modified', '-'),
                    self.current_check_as or '-',
                    self.current_relation or '-'
                ]
            }
            df_as = pd.DataFrame(as_data)

            # آماده‌سازی داده‌های Imports
            df_imports = pd.DataFrame(self.current_imports if self.current_imports else ['-'], columns=["Imports"])

            # آماده‌سازی داده‌های Exports
            df_exports = pd.DataFrame(self.current_exports if self.current_exports else ['-'], columns=["Exports"])

            # ذخیره در فایل Excel
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                df_as.to_excel(writer, sheet_name="AS Info", index=False)
                df_imports.to_excel(writer, sheet_name="Imports", index=False)
                df_exports.to_excel(writer, sheet_name="Exports", index=False)

                # ایجاد شیت برای گراف
                workbook = writer.book
                graph_sheet = workbook.create_sheet("Graph")

                # ذخیره گراف به‌صورت موقت
                G = self.build_graph(self.current_as_info.get('aut-num', '-'), self.current_imports, self.current_exports)
                fig, ax = plt.subplots(figsize=(6, 4))
                pos = nx.spring_layout(G, seed=42)
                nx.draw_networkx_nodes(G, pos, ax=ax, node_size=600)
                nx.draw_networkx_labels(G, pos, ax=ax, font_size=8)
                nx.draw_networkx_edges(G, pos, ax=ax, arrows=True, arrowstyle="-|>", arrowsize=12)
                ax.axis("off")
                
                # ذخیره گراف به‌صورت فایل موقت PNG
                temp_png = "temp_graph.png"
                fig.savefig(temp_png, bbox_inches="tight")
                plt.close(fig)

                # افزودن گراف به شیت Graph
                img = Image(temp_png)
                img.anchor = 'A1'
                graph_sheet.add_image(img)

            # ذخیره گراف به‌صورت فایل PNG جداگانه
            fig, ax = plt.subplots(figsize=(6, 4))
            pos = nx.spring_layout(G, seed=42)
            nx.draw_networkx_nodes(G, pos, ax=ax, node_size=600)
            nx.draw_networkx_labels(G, pos, ax=ax, font_size=8)
            nx.draw_networkx_edges(G, pos, ax=ax, arrows=True, arrowstyle="-|>", arrowsize=12)
            ax.axis("off")
            fig.savefig(output_file.replace(".xlsx", ".png"), bbox_inches="tight")
            plt.close(fig)

            # حذف فایل موقت
            if os.path.exists(temp_png):
                os.remove(temp_png)

            messagebox.showinfo("Success", f"Data and graph exported to {output_file} and {output_file.replace('.xlsx', '.png')}")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting to Excel: {str(e)}")
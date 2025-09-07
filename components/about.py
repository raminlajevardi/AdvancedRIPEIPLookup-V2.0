import tkinter as tk
from tkinter import ttk

class AboutTab:
    def __init__(self, parent):
        self.frame = ttk.Frame(parent)
        self.setup_ui()

    def setup_ui(self):
        info_frame = tk.LabelFrame(self.frame, text="About Advanced Ripe IP Lookup Tool", padx=10, pady=10)
        info_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        tk.Label(info_frame, text="Creator: Ramin Lajevardi", font=("Arial", 12)).pack(anchor="w", pady=5)
        tk.Label(info_frame, text="Email: ramin.lajevardi@gmail.com", font=("Arial", 12)).pack(anchor="w", pady=5)
        tk.Label(info_frame, text="GitHub: https://github.com/raminlajevardi", font=("Arial", 12)).pack(anchor="w", pady=5)
        tk.Label(info_frame, text="Version: 2.0", font=("Arial", 12)).pack(anchor="w", pady=5)
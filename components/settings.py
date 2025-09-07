import tkinter as tk
from tkinter import ttk, messagebox
from utils.config import load_settings, save_settings

class SettingsTab:
    def __init__(self, parent, app):
        self.app = app
        self.frame = ttk.Frame(parent)
        self.smtp_server = tk.StringVar()
        self.smtp_port = tk.StringVar(value="587")
        self.smtp_user = tk.StringVar()
        self.smtp_pass = tk.StringVar()
        self.email_from = tk.StringVar()
        self.email_to = tk.StringVar()
        self.alarm_interval = tk.StringVar(value="5")
        self.setup_ui()
        self.load_settings()

    def setup_ui(self):
        # فریم تنظیمات ایمیل
        email_frame = tk.LabelFrame(self.frame, text="Email Settings", padx=5, pady=5)
        email_frame.pack(fill="x", padx=10, pady=5)
        
        tk.Label(email_frame, text="SMTP Server:").grid(row=0, column=0, sticky="w")
        tk.Entry(email_frame, textvariable=self.smtp_server, width=30).grid(row=0, column=1)
        
        tk.Label(email_frame, text="SMTP Port:").grid(row=0, column=2, sticky="w")
        tk.Entry(email_frame, textvariable=self.smtp_port, width=10).grid(row=0, column=3)
        
        tk.Label(email_frame, text="SMTP Username:").grid(row=1, column=0, sticky="w")
        tk.Entry(email_frame, textvariable=self.smtp_user, width=30).grid(row=1, column=1)
        
        tk.Label(email_frame, text="SMTP Password:").grid(row=1, column=2, sticky="w")
        tk.Entry(email_frame, textvariable=self.smtp_pass, show="*", width=30).grid(row=1, column=3)
        
        tk.Label(email_frame, text="Email From:").grid(row=2, column=0, sticky="w")
        tk.Entry(email_frame, textvariable=self.email_from, width=30).grid(row=2, column=1)
        
        tk.Label(email_frame, text="Email To:").grid(row=2, column=2, sticky="w")
        tk.Entry(email_frame, textvariable=self.email_to, width=30).grid(row=2, column=3)
        
        tk.Label(email_frame, text="Alarm Interval (minutes):").grid(row=3, column=0, sticky="w")
        tk.Entry(email_frame, textvariable=self.alarm_interval, width=10).grid(row=3, column=1)

        # دکمه‌ها
        button_frame = tk.Frame(self.frame)
        button_frame.pack(fill="x", padx=10, pady=5)
        tk.Button(button_frame, text="Save Settings", command=self.save_settings).pack(side="left", padx=5)
        tk.Button(button_frame, text="Test Email", command=self.test_email).pack(side="left", padx=5)

    def load_settings(self):
        settings = load_settings(self.app.settings_file)
        if settings:
            self.smtp_server.set(settings.get("smtp_server", ""))
            self.smtp_port.set(settings.get("smtp_port", "587"))
            self.smtp_user.set(settings.get("smtp_user", ""))
            self.smtp_pass.set(settings.get("smtp_pass", ""))
            self.email_from.set(settings.get("email_from", ""))
            self.email_to.set(settings.get("email_to", ""))
            self.alarm_interval.set(settings.get("alarm_interval", "5"))
            self.app.settings = settings

    def save_settings(self):
        settings = {
            "smtp_server": self.smtp_server.get().strip(),
            "smtp_port": self.smtp_port.get().strip(),
            "smtp_user": self.smtp_user.get().strip(),
            "smtp_pass": self.smtp_pass.get().strip(),
            "email_from": self.email_from.get().strip(),
            "email_to": self.email_to.get().strip(),
            "alarm_interval": self.alarm_interval.get().strip()
        }
        try:
            save_settings(settings, self.app.settings_file)
            self.app.settings = settings
            messagebox.showinfo("Success", "Settings saved successfully")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {str(e)}")

    def test_email(self):
        try:
            import smtplib
            from email.message import EmailMessage
            settings = {
                "smtp_server": self.smtp_server.get().strip(),
                "smtp_port": int(self.smtp_port.get().strip()),
                "smtp_user": self.smtp_user.get().strip(),
                "smtp_pass": self.smtp_pass.get().strip(),
                "email_from": self.email_from.get().strip(),
                "email_to": self.email_to.get().strip()
            }
            msg = EmailMessage()
            msg.set_content("This is a test email from the RIPE Lookup Tool.")
            msg["Subject"] = "Test Email"
            msg["From"] = settings["email_from"]
            msg["To"] = settings["email_to"]
            with smtplib.SMTP(settings["smtp_server"], settings["smtp_port"]) as server:
                server.starttls()
                server.login(settings["smtp_user"], settings["smtp_pass"])
                server.send_message(msg)
            messagebox.showinfo("Success", "Test email sent successfully")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send test email: {str(e)}")
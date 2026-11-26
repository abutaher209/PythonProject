import os
import shutil
import sqlite3
import random
import hashlib
import secrets
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

DB_NAME = "sonar_bank.db"
PHOTO_DIR = "profile_pics"

# Demo admin login. Change these credentials before real use.
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

# Demo users are created automatically on first run.
DEMO_ACCOUNTS = [
    {
        "account_no": 100100, "name": "Rahim Uddin", "father_name": "Karim Uddin",
        "phone": "01711111111", "email": "rahim@example.com", "balance": 25000.00,
        "pin": "1234"
    },
    {
        "account_no": 100200, "name": "Nusrat Jahan", "father_name": "Abdul Jalil",
        "phone": "01822222222", "email": "nusrat@example.com", "balance": 48500.00,
        "pin": "2222"
    },
    {
        "account_no": 100300, "name": "Sakib Hasan", "father_name": "Hasan Ali",
        "phone": "01933333333", "email": "sakib@example.com", "balance": 12000.00,
        "pin": "3333"
    },
]


def hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return salt, digest


def verify_pin(pin, salt, expected_hash):
    return secrets.compare_digest(hash_pin(pin, salt)[1], expected_hash)


class SonarBankApp:
    BG = "#F3F6FB"
    NAVY = "#14243A"
    BLUE = "#2563EB"
    TEAL = "#0F9D8A"
    TEXT = "#172B4D"
    MUTED = "#6B7890"
    WHITE = "#FFFFFF"
    RED = "#D64545"

    def __init__(self, root):
        self.root = root
        self.root.title("Sonar's Bank | Management System")
        self.root.geometry("1180x760")
        self.root.minsize(900, 620)
        self.root.configure(bg=self.BG)
        self.account_no = None
        self.photo_image = None
        os.makedirs(PHOTO_DIR, exist_ok=True)

        self.db = sqlite3.connect(DB_NAME)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                account_no INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                father_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 0,
                pin_salt TEXT NOT NULL,
                pin_hash TEXT NOT NULL,
                frozen INTEGER NOT NULL DEFAULT 0,
                photo_path TEXT DEFAULT ''
            )
        """)
        self.migrate_database()
        self.seed_demo_accounts()
        self.db.commit()

        self.configure_styles()
        self.show_home()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    def migrate_database(self):
        columns = {
            row[1] for row in self.db.execute("PRAGMA table_info(accounts)").fetchall()
        }
        # Upgrade databases created by the earlier version.
        if "cnic" in columns and "photo_path" not in columns:
            self.db.execute("ALTER TABLE accounts ADD COLUMN photo_path TEXT DEFAULT ''")
        if "photo_path" not in columns:
            self.db.execute("ALTER TABLE accounts ADD COLUMN photo_path TEXT DEFAULT ''")
        if "cnic" in columns:
            self.db.execute("ALTER TABLE accounts DROP COLUMN cnic")

    def seed_demo_accounts(self):
        count = self.db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        if count:
            return
        for item in DEMO_ACCOUNTS:
            salt, digest = hash_pin(item["pin"])
            self.db.execute("""
                INSERT INTO accounts
                (account_no, name, father_name, phone, email, balance,
                 pin_salt, pin_hash, frozen, photo_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, '')
            """, (
                item["account_no"], item["name"], item["father_name"],
                item["phone"], item["email"], item["balance"], salt, digest
            ))

    def configure_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=("Segoe UI", 10))
        style.configure("TFrame", background=self.BG)
        style.configure("Card.TFrame", background=self.WHITE)
        style.configure("TLabel", background=self.BG, foreground=self.TEXT)
        style.configure("Card.TLabel", background=self.WHITE, foreground=self.TEXT)
        style.configure("Muted.TLabel", background=self.WHITE, foreground=self.MUTED)
        style.configure("Title.TLabel", background=self.BG, foreground=self.NAVY,
                        font=("Segoe UI", 23, "bold"))
        style.configure("Subtitle.TLabel", background=self.BG, foreground=self.MUTED,
                        font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background=self.WHITE, foreground=self.NAVY,
                        font=("Segoe UI", 13, "bold"))
        style.configure("Primary.TButton", background=self.BLUE, foreground="white",
                        padding=(16, 10), borderwidth=0, font=("Segoe UI", 10, "bold"))
        style.map("Primary.TButton", background=[("active", "#1D4ED8")])
        style.configure("Success.TButton", background=self.TEAL, foreground="white",
                        padding=(14, 9), borderwidth=0, font=("Segoe UI", 10, "bold"))
        style.map("Success.TButton", background=[("active", "#0B8274")])
        style.configure("Danger.TButton", background=self.RED, foreground="white",
                        padding=(14, 9), borderwidth=0, font=("Segoe UI", 10, "bold"))
        style.map("Danger.TButton", background=[("active", "#B83232")])
        style.configure("Soft.TButton", background="#E8EEF8", foreground=self.NAVY,
                        padding=(14, 9), borderwidth=0)
        style.map("Soft.TButton", background=[("active", "#DCE6F5")])
        style.configure("TEntry", padding=9, fieldbackground="#F8FAFD")
        style.configure("Treeview", rowheight=32, background=self.WHITE,
                        fieldbackground=self.WHITE, foreground=self.TEXT)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#E9EFF8", foreground=self.NAVY, padding=8)

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()
        self.photo_image = None

    def page(self, title, subtitle=None):
        self.clear()
        outer = ttk.Frame(self.root, padding=(34, 26))
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=title, style="Title.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(outer, text=subtitle, style="Subtitle.TLabel").pack(
                anchor="w", pady=(4, 20)
            )
        return outer

    def card(self, parent, padding=22):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=padding)
        return frame

    def field(self, parent, label, show=None, default=""):
        wrap = ttk.Frame(parent, style="Card.TFrame")
        wrap.pack(fill="x", pady=7)
        ttk.Label(wrap, text=label, style="Muted.TLabel").pack(anchor="w", pady=(0, 5))
        entry = ttk.Entry(wrap, show=show)
        entry.pack(fill="x")
        if default:
            entry.insert(0, default)
        return entry

    def show_home(self):
        self.clear()
        # Top navigation bar: Admin Login is deliberately prominent and always visible.
        header = tk.Frame(self.root, bg=self.NAVY, height=76)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=self.NAVY)
        brand.pack(side="left", padx=30, pady=12)
        tk.Label(
            brand, text="Sonar'S BANK", bg=self.NAVY, fg="white",
            font=("Segoe UI", 19, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand, text="SMART BANKING • SIMPLE & SECURE", bg=self.NAVY,
            fg="#B9C9DF", font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")

        admin_nav = tk.Button(
            header, text="  ADMIN LOGIN  ", command=self.show_admin_login,
            bg="#F4B942", fg="#14243A", activebackground="#E7A92E",
            activeforeground="#14243A", relief="flat", bd=0,
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            padx=18, pady=11
        )
        admin_nav.pack(side="right", padx=28, pady=17)

        body = tk.Frame(self.root, bg=self.BG)
        body.pack(fill="both", expand=True, padx=42, pady=30)

        hero = tk.Frame(body, bg=self.BG)
        hero.pack(fill="x", pady=(8, 24))
        tk.Label(
            hero, text="Banking made easier.", bg=self.BG, fg=self.NAVY,
            font=("Segoe UI", 29, "bold")
        ).pack(anchor="w")
        tk.Label(
            hero, text="Manage your money and account from one simple place.",
            bg=self.BG, fg=self.MUTED, font=("Segoe UI", 12)
        ).pack(anchor="w", pady=(6, 0))

        cards = tk.Frame(body, bg=self.BG)
        cards.pack(fill="both", expand=True)

        self.home_tile(
            cards, "01", "USER LOGIN",
            "Sign in with your account number and PIN to check your balance or make transactions.",
            "USER LOGIN  →", self.show_user_login, self.BLUE
        )
        self.home_tile(
            cards, "02", "OPEN AN ACCOUNT",
            "Create your bank account, add your contact details and upload a profile picture.",
            "CREATE ACCOUNT  →", self.show_create, self.TEAL
        )
        self.home_tile(
            cards, "03", "ADMIN PORTAL",
            "Authorized administrators can review accounts, check balances, freeze or delete accounts.",
            "ADMIN LOGIN  →", self.show_admin_login, "#D99A19"
        )

        footer = tk.Frame(body, bg=self.BG)
        footer.pack(fill="x", pady=(18, 0))
        tk.Label(
            footer,
            text="DEMO USERS   100100 / PIN 1234     •     100200 / PIN 2222     •     100300 / PIN 3333",
            bg=self.BG, fg=self.MUTED, font=("Segoe UI", 9, "bold")
        ).pack(anchor="w")
        tk.Label(
            footer, text="Demo admin: admin  |  Password: admin123",
            bg=self.BG, fg=self.MUTED, font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(5, 0))

    def home_tile(self, parent, number, title, description, button_text, command, accent):
        tile = tk.Frame(
            parent, bg=self.WHITE, padx=22, pady=20,
            highlightthickness=1, highlightbackground="#E2E8F0"
        )
        tile.pack(side="left", fill="both", expand=True, padx=8, pady=5)

        tk.Label(
            tile, text=number, bg=self.WHITE, fg=accent,
            font=("Segoe UI", 11, "bold")
        ).pack(anchor="w")
        tk.Label(
            tile, text=title, bg=self.WHITE, fg=self.NAVY,
            font=("Segoe UI", 15, "bold")
        ).pack(anchor="w", pady=(13, 8))
        tk.Label(
            tile, text=description, bg=self.WHITE, fg=self.MUTED,
            font=("Segoe UI", 10), justify="left", wraplength=245
        ).pack(anchor="w", fill="x", pady=(0, 20))
        tk.Button(
            tile, text=button_text, command=command,
            bg=accent, fg="white", activebackground=accent,
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            padx=14, pady=11
        ).pack(anchor="w", side="bottom")

    def home_action(self, parent, title, description, button_text, command, accent):
        block = tk.Frame(parent, bg="#F7F9FD", highlightthickness=1,
                         highlightbackground="#E5EAF2", padx=18, pady=18)
        block.pack(fill="x", pady=8)
        tk.Label(block, text=title, bg="#F7F9FD", fg=accent,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(block, text=description, bg="#F7F9FD", fg=self.MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 12))
        ttk.Button(block, text=button_text, style="Primary.TButton",
                   command=command).pack(anchor="w")

    def show_create(self):
        outer = self.page("Create your account", "Fill in the details below to become a member.")
        card = self.card(outer)
        card.pack(fill="both", expand=True)
        left = ttk.Frame(card, style="Card.TFrame")
        right = ttk.Frame(card, style="Card.TFrame")
        left.pack(side="left", fill="both", expand=True, padx=(0, 18))
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))

        ttk.Label(left, text="Personal information", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        name = self.field(left, "Full name")
        father = self.field(left, "Father's name")
        phone = self.field(left, "Phone number")
        email = self.field(left, "Email address")

        ttk.Label(right, text="Account setup", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        amount = self.field(right, "Opening deposit")
        pin = self.field(right, "Create PIN (at least 4 digits)", show="*")
        confirm = self.field(right, "Confirm PIN", show="*")
        photo_var = tk.StringVar(value="")
        photo_label = ttk.Label(right, text="No profile picture selected", style="Muted.TLabel")
        photo_label.pack(anchor="w", pady=(12, 6))

        def choose_photo():
            path = filedialog.askopenfilename(
                title="Choose profile picture",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")]
            )
            if path:
                photo_var.set(path)
                photo_label.config(text=os.path.basename(path))

        ttk.Button(right, text="Choose profile picture", style="Soft.TButton",
                   command=choose_photo).pack(anchor="w")

        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.pack(side="bottom", fill="x", pady=(18, 0))

        def create():
            values = [name.get().strip(), father.get().strip(),
                      phone.get().strip(), email.get().strip()]
            if not all(values):
                messagebox.showerror("Missing information", "Please complete all personal information.")
                return
            if not pin.get().isdigit() or len(pin.get()) < 4:
                messagebox.showerror("Invalid PIN", "PIN must contain at least 4 digits.")
                return
            if pin.get() != confirm.get():
                messagebox.showerror("PIN mismatch", "The PINs do not match.")
                return
            try:
                initial = float(amount.get())
                if initial < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid deposit", "Enter a valid non-negative opening deposit.")
                return

            while True:
                account = random.randint(100000, 999999)
                if not self.db.execute(
                    "SELECT 1 FROM accounts WHERE account_no=?", (account,)
                ).fetchone():
                    break

            photo_path = self.copy_profile_photo(photo_var.get(), account)
            salt, digest = hash_pin(pin.get())
            self.db.execute("""
                INSERT INTO accounts
                (account_no, name, father_name, phone, email, balance,
                 pin_salt, pin_hash, frozen, photo_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """, (account, *values, initial, salt, digest, photo_path))
            self.db.commit()
            messagebox.showinfo(
                "Account created",
                f"Welcome to Sonar's Bank!\n\nYour account number: {account}\n"
                f"Opening balance: {initial:,.2f}\n\nKeep your account number and PIN safe."
            )
            self.show_home()

        ttk.Button(buttons, text="Create account", style="Primary.TButton",
                   command=create).pack(side="left")
        ttk.Button(buttons, text="Back to home", style="Soft.TButton",
                   command=self.show_home).pack(side="left", padx=10)

    def copy_profile_photo(self, source, account):
        if not source:
            return ""
        extension = os.path.splitext(source)[1].lower()
        if extension not in (".png", ".jpg", ".jpeg", ".gif", ".bmp"):
            return ""
        destination = os.path.join(PHOTO_DIR, f"{account}{extension}")
        try:
            shutil.copy2(source, destination)
            return destination
        except OSError:
            messagebox.showwarning("Photo not saved", "The profile picture could not be copied.")
            return ""

    def show_user_login(self):
        outer = self.page("User login", "Sign in with your account number and PIN.")
        card = self.card(outer, 30)
        card.pack(fill="x", pady=20)
        account = self.field(card, "Account number")
        pin = self.field(card, "PIN", show="*")

        def login():
            try:
                number = int(account.get())
            except ValueError:
                messagebox.showerror("Login failed", "Enter a valid account number.")
                return
            row = self.db.execute(
                "SELECT pin_salt, pin_hash, frozen FROM accounts WHERE account_no=?",
                (number,)
            ).fetchone()
            if not row or not verify_pin(pin.get(), row[0], row[1]):
                messagebox.showerror("Login failed", "Incorrect account number or PIN.")
                return
            self.account_no = number
            if row[2]:
                messagebox.showwarning(
                    "Account frozen",
                    "NOTICE: Your account has been frozen by the bank administrator.\n"
                    "You may view your profile, but deposits and withdrawals are disabled."
                )
            self.show_user_dashboard()

        ttk.Button(card, text="Login", style="Primary.TButton", command=login).pack(anchor="w", pady=(18, 8))
        ttk.Button(card, text="Back", style="Soft.TButton", command=self.show_home).pack(anchor="w")

    def get_account(self):
        return self.db.execute("""
            SELECT account_no, name, father_name, phone, email, balance,
                   frozen, photo_path
            FROM accounts WHERE account_no=?
        """, (self.account_no,)).fetchone()

    def load_photo(self, path, size=(112, 112)):
        if not path or not os.path.exists(path):
            return None
        try:
            try:
                from PIL import Image, ImageTk
                image = Image.open(path).convert("RGB")
                image.thumbnail(size)
                canvas = Image.new("RGB", size, "#E8EEF8")
                x = (size[0] - image.width) // 2
                y = (size[1] - image.height) // 2
                canvas.paste(image, (x, y))
                return ImageTk.PhotoImage(canvas)
            except ImportError:
                # Tkinter can display PNG/GIF without Pillow.
                image = tk.PhotoImage(file=path)
                factor = max(1, image.width() // size[0], image.height() // size[1])
                return image.subsample(factor, factor)
        except Exception:
            return None

    def show_user_dashboard(self):
        row = self.get_account()
        if not row:
            messagebox.showerror("Account unavailable", "This account no longer exists.")
            self.show_home()
            return
        outer = self.page("My dashboard", "Your account overview and banking services.")
        top = self.card(outer, 22)
        top.pack(fill="x", pady=(4, 14))
        photo = self.load_photo(row[7])
        if photo:
            self.photo_image = photo
            pic = tk.Label(top, image=photo, bg=self.WHITE)
        else:
            pic = tk.Label(top, text="👤", bg="#E8EEF8", fg=self.NAVY,
                           font=("Segoe UI Emoji", 38), width=5, height=2)
        pic.pack(side="left", padx=(0, 20))
        info = ttk.Frame(top, style="Card.TFrame")
        info.pack(side="left", fill="y")
        ttk.Label(info, text=row[1], style="CardTitle.TLabel",
                  font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(8, 5))
        ttk.Label(info, text=f"Account number: {row[0]}", style="Muted.TLabel").pack(anchor="w")
        status = "FROZEN" if row[6] else "ACTIVE"
        ttk.Label(info, text=f"Account status: {status}",
                  foreground=self.RED if row[6] else self.TEAL,
                  background=self.WHITE, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=5)

        balance = self.card(outer, 22)
        balance.pack(fill="x", pady=8)
        ttk.Label(balance, text="AVAILABLE BALANCE", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(balance, text=f"{row[5]:,.2f}", style="CardTitle.TLabel",
                  font=("Segoe UI", 27, "bold")).pack(anchor="w", pady=(4, 0))

        if row[6]:
            notice = tk.Label(
                outer, text="ACCOUNT FROZEN  •  Transactions are currently disabled.",
                bg="#FCE8E8", fg="#A52828", padx=14, pady=12,
                font=("Segoe UI", 10, "bold"), anchor="w"
            )
            notice.pack(fill="x", pady=8)
        else:
            actions = ttk.Frame(outer)
            actions.pack(fill="x", pady=12)
            ttk.Button(actions, text="＋  Deposit money", style="Success.TButton",
                       command=self.deposit).pack(side="left", padx=(0, 10))
            ttk.Button(actions, text="－  Withdraw money", style="Primary.TButton",
                       command=self.withdraw).pack(side="left")

        ttk.Button(outer, text="Refresh dashboard", style="Soft.TButton",
                   command=self.show_user_dashboard).pack(anchor="w", pady=(12, 6))
        ttk.Button(outer, text="Logout", style="Soft.TButton",
                   command=self.show_home).pack(anchor="w")

    def transact(self, kind):
        row = self.get_account()
        if not row:
            messagebox.showerror("Error", "Account not found.")
            self.show_home()
            return
        if row[6]:
            messagebox.showwarning("Account frozen", "This account is frozen. Transactions are disabled.")
            self.show_user_dashboard()
            return
        amount = simpledialog.askfloat(
            "Deposit money" if kind == "deposit" else "Withdraw money",
            "Enter amount:", parent=self.root, minvalue=0.01
        )
        if amount is None:
            return
        if kind == "withdraw" and amount > row[5]:
            messagebox.showerror("Insufficient balance", "You do not have enough balance.")
            return
        new_balance = row[5] + amount if kind == "deposit" else row[5] - amount
        cursor = self.db.execute(
            "UPDATE accounts SET balance=? WHERE account_no=? AND frozen=0",
            (new_balance, self.account_no)
        )
        self.db.commit()
        if cursor.rowcount != 1:
            messagebox.showwarning("Transaction blocked", "The account may have been frozen. Please refresh.")
            self.show_user_dashboard()
            return
        messagebox.showinfo("Transaction successful", f"New balance: {new_balance:,.2f}")
        self.show_user_dashboard()

    def deposit(self):
        self.transact("deposit")

    def withdraw(self):
        self.transact("withdraw")

    def show_admin_login(self):
        outer = self.page("Administrator portal", "Authorized staff access only.")
        card = self.card(outer, 30)
        card.pack(fill="x", pady=20)
        username = self.field(card, "Admin username")
        password = self.field(card, "Password", show="*")

        def login():
            if username.get() == ADMIN_USERNAME and password.get() == ADMIN_PASSWORD:
                self.show_admin_dashboard()
            else:
                messagebox.showerror("Login failed", "Incorrect admin username or password.")

        ttk.Button(card, text="Sign in as admin", style="Primary.TButton",
                   command=login).pack(anchor="w", pady=(18, 8))
        ttk.Button(card, text="Back", style="Soft.TButton", command=self.show_home).pack(anchor="w")

    def show_admin_dashboard(self):
        outer = self.page("Admin dashboard", "Search accounts, review balances and manage account access.")
        stats = self.db.execute("""
            SELECT COUNT(*), COALESCE(SUM(balance), 0),
                   COALESCE(SUM(CASE WHEN frozen=1 THEN 1 ELSE 0 END), 0)
            FROM accounts
        """).fetchone()
        cards = ttk.Frame(outer)
        cards.pack(fill="x", pady=(0, 14))
        self.stat_card(cards, "TOTAL ACCOUNTS", str(stats[0]))
        self.stat_card(cards, "TOTAL DEPOSITS", f"{stats[1]:,.2f}")
        self.stat_card(cards, "FROZEN ACCOUNTS", str(stats[2]))

        panel = self.card(outer, 20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Find an account", style="CardTitle.TLabel").pack(anchor="w")
        search_row = ttk.Frame(panel, style="Card.TFrame")
        search_row.pack(fill="x", pady=10)
        acc_entry = ttk.Entry(search_row)
        acc_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        details = ttk.Label(panel, text="Enter an account number to view account details.",
                            style="Muted.TLabel", justify="left")
        details.pack(anchor="w", pady=12)
        selected = {"account": None, "frozen": False}
        photo_holder = ttk.Label(panel, text="", style="Card.TLabel")
        photo_holder.pack(anchor="w")

        def search():
            try:
                number = int(acc_entry.get())
            except ValueError:
                messagebox.showerror("Invalid account", "Enter a valid account number.")
                return
            row = self.db.execute("""
                SELECT account_no, name, father_name, phone, email, balance, frozen, photo_path
                FROM accounts WHERE account_no=?
            """, (number,)).fetchone()
            if not row:
                selected["account"] = None
                details.config(text="No account found.")
                photo_holder.config(image="", text="")
                freeze_button.config(state="disabled", text="Freeze account")
                delete_button.config(state="disabled")
                return
            selected["account"] = number
            selected["frozen"] = bool(row[6])
            details.config(text=(
                f"Account number: {row[0]}\nCustomer name: {row[1]}\n"
                f"Father's name: {row[2]}\nPhone: {row[3]}\nEmail: {row[4]}\n"
                f"Balance: {row[5]:,.2f}\nStatus: {'FROZEN' if row[6] else 'ACTIVE'}"
            ))
            admin_photo = self.load_photo(row[7], (76, 76))
            if admin_photo:
                photo_holder.config(image=admin_photo, text="")
                photo_holder.image = admin_photo
            else:
                photo_holder.config(image="", text="No profile picture")
                photo_holder.image = None
            freeze_button.config(
                state="normal",
                text="Unfreeze account" if row[6] else "Freeze account"
            )
            delete_button.config(state="normal")

        def toggle_freeze():
            number = selected["account"]
            if number is None:
                return
            frozen = selected["frozen"]
            action = "unfreeze" if frozen else "freeze"
            if not messagebox.askyesno("Confirm action", f"Are you sure you want to {action} this account?"):
                return
            self.db.execute(
                "UPDATE accounts SET frozen=? WHERE account_no=?",
                (0 if frozen else 1, number)
            )
            self.db.commit()
            messagebox.showinfo("Account updated", f"Account {action}d successfully.")
            search()

        def delete_account():
            number = selected["account"]
            if number is None:
                return
            if not messagebox.askyesno(
                "Permanent deletion",
                f"Delete account {number} permanently? This cannot be undone."
            ):
                return
            row = self.db.execute(
                "SELECT photo_path FROM accounts WHERE account_no=?", (number,)
            ).fetchone()
            self.db.execute("DELETE FROM accounts WHERE account_no=?", (number,))
            self.db.commit()
            if row and row[0] and os.path.exists(row[0]):
                try:
                    os.remove(row[0])
                except OSError:
                    pass
            selected["account"] = None
            details.config(text="Account deleted successfully.")
            photo_holder.config(image="", text="")
            freeze_button.config(state="disabled", text="Freeze account")
            delete_button.config(state="disabled")
            messagebox.showinfo("Deleted", "The account has been permanently deleted.")

        ttk.Button(search_row, text="Search", style="Primary.TButton",
                   command=search).pack(side="left")
        action_row = ttk.Frame(panel, style="Card.TFrame")
        action_row.pack(anchor="w", pady=10)
        freeze_button = ttk.Button(action_row, text="Freeze account",
                                   style="Success.TButton", command=toggle_freeze,
                                   state="disabled")
        freeze_button.pack(side="left", padx=(0, 8))
        delete_button = ttk.Button(action_row, text="Delete account",
                                   style="Danger.TButton", command=delete_account,
                                   state="disabled")
        delete_button.pack(side="left")
        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Button(footer, text="View all accounts", style="Soft.TButton",
                   command=self.show_all_accounts).pack(side="left")
        ttk.Button(footer, text="Logout", style="Soft.TButton",
                   command=self.show_home).pack(side="right")

    def stat_card(self, parent, label, value):
        frame = self.card(parent, 16)
        frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        ttk.Label(frame, text=label, style="Muted.TLabel").pack(anchor="w")
        ttk.Label(frame, text=value, style="CardTitle.TLabel",
                  font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(5, 0))

    def show_all_accounts(self):
        rows = self.db.execute("""
            SELECT account_no, name, phone, balance, frozen
            FROM accounts ORDER BY account_no
        """).fetchall()
        win = tk.Toplevel(self.root)
        win.title("All bank accounts")
        win.geometry("760x420")
        win.configure(bg=self.BG)
        ttk.Label(win, text="All bank accounts", style="Title.TLabel").pack(
            anchor="w", padx=18, pady=16
        )
        tree = ttk.Treeview(
            win, columns=("account", "name", "phone", "balance", "status"),
            show="headings"
        )
        for col, title in [
            ("account", "Account number"), ("name", "Customer"),
            ("phone", "Phone"), ("balance", "Balance"), ("status", "Status")
        ]:
            tree.heading(col, text=title)
        tree.column("account", width=125)
        tree.column("name", width=175)
        tree.column("phone", width=130)
        tree.column("balance", width=130)
        tree.column("status", width=100)
        tree.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        for row in rows:
            tree.insert("", "end", values=(
                row[0], row[1], row[2], f"{row[3]:,.2f}",
                "FROZEN" if row[4] else "ACTIVE"
            ))

    def close_app(self):
        self.db.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SonarBankApp(root)
    root.mainloop()

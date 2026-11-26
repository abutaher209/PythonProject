import hashlib
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk

# Optional third-party libraries with graceful fallbacks
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as pdf_canvas
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


DB_FILE = "grocery_shop.db"
ASSETS_DIR = "shop_assets"


def hash_password(password: str, salt: str = None) -> str:
    """Generate salted SHA-256 password hash."""
    if not salt:
        salt = os.urandom(16).hex()
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plain password against stored salt$hash."""
    try:
        salt, digest = stored_hash.split("$", 1)
        check = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
        return check == digest
    except Exception:
        return False


class DatabaseManager:
    """SQLite database management, schema creation, seeding, backup & restore."""

    DEFAULT_CATEGORIES = [
        ("Fruits", "Fresh seasonal and imported fruits"),
        ("Vegetables", "Farm-fresh daily vegetables"),
        ("Rice & Grains", "Rice, lentils, wheat, and whole grains"),
        ("Fish & Meat", "Fresh fish, beef, mutton, and poultry"),
        ("Milk & Dairy", "Milk, butter, cheese, yogurt, and eggs"),
        ("Snacks & Biscuits", "Chips, crackers, cookies, and snacks"),
        ("Beverages", "Tea, coffee, juices, water, and drinks"),
        ("Cooking Oil", "Soybean oil, mustard oil, and ghee"),
        ("Spices", "Whole and ground spices and masalas"),
        ("Bakery Items", "Bread, buns, cakes, and pastries"),
        ("Frozen Foods", "Frozen snacks, nuggets, and vegetables"),
        ("Personal Care", "Soap, shampoo, toothpaste, and hygiene"),
        ("Household Items", "Detergents, cleaners, and home essentials"),
    ]

    def __init__(self, db_path: str = DB_FILE):
        self.db_path = db_path
        os.makedirs(ASSETS_DIR, exist_ok=True)
        self.init_database()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_database(self):
        """Create all required tables and seed initial data if empty."""
        try:
            with self.connect() as conn:
                cur = conn.cursor()

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Admin (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        full_name TEXT NOT NULL,
                        phone TEXT,
                        email TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Categories (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT UNIQUE NOT NULL,
                        description TEXT
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Products (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        product_id TEXT UNIQUE NOT NULL,
                        name TEXT NOT NULL,
                        category TEXT NOT NULL,
                        brand TEXT,
                        purchase_price REAL NOT NULL DEFAULT 0,
                        selling_price REAL NOT NULL DEFAULT 0,
                        discount_price REAL NOT NULL DEFAULT 0,
                        quantity REAL NOT NULL DEFAULT 0,
                        unit TEXT NOT NULL DEFAULT 'piece',
                        barcode TEXT UNIQUE NOT NULL,
                        expiry_date TEXT,
                        description TEXT,
                        image_path TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Customers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        customer_id TEXT UNIQUE NOT NULL,
                        full_name TEXT NOT NULL,
                        phone TEXT,
                        email TEXT,
                        address TEXT,
                        total_purchase REAL NOT NULL DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Suppliers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        supplier_id TEXT UNIQUE NOT NULL,
                        name TEXT NOT NULL,
                        contact_person TEXT,
                        phone TEXT,
                        email TEXT,
                        address TEXT,
                        total_purchased REAL NOT NULL DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Sales (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        invoice_no TEXT UNIQUE NOT NULL,
                        customer_id TEXT,
                        customer_name TEXT,
                        subtotal REAL NOT NULL DEFAULT 0,
                        discount REAL NOT NULL DEFAULT 0,
                        vat REAL NOT NULL DEFAULT 0,
                        grand_total REAL NOT NULL DEFAULT 0,
                        paid_amount REAL NOT NULL DEFAULT 0,
                        change_amount REAL NOT NULL DEFAULT 0,
                        payment_method TEXT DEFAULT 'Cash',
                        sale_date TEXT NOT NULL
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS SaleItems (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        sale_id INTEGER NOT NULL,
                        product_id TEXT NOT NULL,
                        product_name TEXT NOT NULL,
                        unit_price REAL NOT NULL,
                        purchase_cost REAL NOT NULL DEFAULT 0,
                        quantity REAL NOT NULL,
                        line_total REAL NOT NULL,
                        FOREIGN KEY (sale_id) REFERENCES Sales(id) ON DELETE CASCADE
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Purchases (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        purchase_no TEXT UNIQUE NOT NULL,
                        supplier_id TEXT,
                        supplier_name TEXT,
                        total_amount REAL NOT NULL DEFAULT 0,
                        purchase_date TEXT NOT NULL,
                        notes TEXT
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS PurchaseItems (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        purchase_id INTEGER NOT NULL,
                        product_id TEXT NOT NULL,
                        product_name TEXT NOT NULL,
                        quantity REAL NOT NULL,
                        purchase_price REAL NOT NULL,
                        line_total REAL NOT NULL,
                        FOREIGN KEY (purchase_id) REFERENCES Purchases(id) ON DELETE CASCADE
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Expenses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        expense_id TEXT UNIQUE NOT NULL,
                        category TEXT NOT NULL,
                        amount REAL NOT NULL,
                        expense_date TEXT NOT NULL,
                        description TEXT
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Orders (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        order_id TEXT UNIQUE NOT NULL,
                        order_date TEXT NOT NULL,
                        customer_id TEXT,
                        customer_name TEXT NOT NULL,
                        customer_phone TEXT,
                        items_summary TEXT NOT NULL,
                        total_amount REAL NOT NULL DEFAULT 0,
                        payment_status TEXT NOT NULL DEFAULT 'Unpaid',
                        order_status TEXT NOT NULL DEFAULT 'Pending'
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS StockHistory (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        product_id TEXT NOT NULL,
                        product_name TEXT NOT NULL,
                        change_type TEXT NOT NULL,
                        quantity_change REAL NOT NULL,
                        new_stock REAL NOT NULL,
                        note TEXT,
                        created_at TEXT NOT NULL
                    )
                """)

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS Settings (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        shop_name TEXT NOT NULL,
                        shop_logo TEXT,
                        address TEXT,
                        phone TEXT,
                        currency TEXT DEFAULT 'BDT ৳',
                        vat_rate REAL DEFAULT 5.0,
                        default_discount REAL DEFAULT 0.0,
                        low_stock_limit INTEGER DEFAULT 10
                    )
                """)

                self._seed_defaults(cur)
                conn.commit()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to initialize database:\n{e}")

    def _seed_defaults(self, cur: sqlite3.Cursor):
        cur.execute("SELECT COUNT(*) FROM Admin")
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO Admin (username, password_hash, full_name, phone, email)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "admin",
                    hash_password("admin123"),
                    "Store Administrator",
                    "+8801711000000",
                    "admin@greenbasket.bd",
                ),
            )

        cur.execute("SELECT COUNT(*) FROM Settings")
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO Settings (
                    id, shop_name, shop_logo, address, phone,
                    currency, vat_rate, default_discount, low_stock_limit
                ) VALUES (1, ?, '', ?, ?, 'BDT ৳', 5.0, 0.0, 10)
                """,
                (
                    "GreenBasket Super Grocery",
                    "42 Gulshan Avenue, Dhaka 1212, Bangladesh",
                    "+8801712345678",
                ),
            )

        for cat_name, cat_desc in self.DEFAULT_CATEGORIES:
            cur.execute(
                "INSERT OR IGNORE INTO Categories (name, description) VALUES (?, ?)",
                (cat_name, cat_desc),
            )

        cur.execute("SELECT COUNT(*) FROM Products")
        if cur.fetchone()[0] == 0:
            today = datetime.now().date()
            demo_products = [
                ("PRD-1001", "Miniket Premium Rice", "Rice & Grains", "Pran", 58.0, 68.0, 65.0, 120.0, "kg", "8941001001", (today + timedelta(days=240)).strftime("%Y-%m-%d"), "Aromatic polished parboiled rice", ""),
                ("PRD-1002", "Soybean Cooking Oil (5L)", "Cooking Oil", "Rupchanda", 790.0, 840.0, 820.0, 35.0, "litre", "8941001002", (today + timedelta(days=300)).strftime("%Y-%m-%d"), "Fortified refined soybean oil", ""),
                ("PRD-1003", "Fresh Pasteurized Milk (1L)", "Milk & Dairy", "Aarong Dairy", 78.0, 90.0, 0.0, 8.0, "litre", "8941001003", (today + timedelta(days=5)).strftime("%Y-%m-%d"), "Chilled liquid milk", ""),
                ("PRD-1004", "Farm Brown Eggs (12 pcs)", "Milk & Dairy", "Kazi Farms", 125.0, 145.0, 140.0, 45.0, "packet", "8941001004", (today + timedelta(days=14)).strftime("%Y-%m-%d"), "Fresh farm eggs pack of 12", ""),
                ("PRD-1005", "Red Potatoes", "Vegetables", "Local Farm", 32.0, 42.0, 0.0, 150.0, "kg", "8941001005", (today + timedelta(days=25)).strftime("%Y-%m-%d"), "Freshly harvested potatoes", ""),
                ("PRD-1006", "Fuji Apples", "Fruits", "Imported", 240.0, 290.0, 275.0, 6.0, "kg", "8941001006", (today + timedelta(days=20)).strftime("%Y-%m-%d"), "Crisp sweet red apples", ""),
                ("PRD-1007", "Rui Fish Steak", "Fish & Meat", "Padma Fresh", 360.0, 430.0, 0.0, 22.0, "kg", "8941001007", (today + timedelta(days=3)).strftime("%Y-%m-%d"), "Fresh river fish cut", ""),
                ("PRD-1008", "Turmeric Powder (500g)", "Spices", "Radhuni", 145.0, 175.0, 165.0, 40.0, "packet", "8941001008", (today + timedelta(days=365)).strftime("%Y-%m-%d"), "Pure ground turmeric spice", ""),
                ("PRD-1009", "Digestive Biscuits", "Snacks & Biscuits", "Olympic", 45.0, 60.0, 0.0, 60.0, "packet", "8941001009", (today + timedelta(days=150)).strftime("%Y-%m-%d"), "Crispy tea-time biscuits", ""),
                ("PRD-1010", "Green Tea Bags (100s)", "Beverages", "Ispahani", 180.0, 220.0, 210.0, 0.0, "packet", "8941001010", (today + timedelta(days=320)).strftime("%Y-%m-%d"), "Refreshing garden green tea", ""),
            ]
            for p in demo_products:
                cur.execute(
                    """
                    INSERT INTO Products (
                        product_id, name, category, brand, purchase_price, selling_price,
                        discount_price, quantity, unit, barcode, expiry_date, description, image_path
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    p,
                )
                cur.execute(
                    """
                    INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at)
                    VALUES (?, ?, 'Opening Stock', ?, ?, 'Initial demo inventory', ?)
                    """,
                    (p[0], p[1], p[7], p[7], datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )

        cur.execute("SELECT COUNT(*) FROM Customers")
        if cur.fetchone()[0] == 0:
            customers = [
                ("CUST-2001", "Walk-in Customer", "0000000000", "walkin@shop.local", "Counter Sale", 0.0),
                ("CUST-2002", "Nusrat Jahan", "+8801715001122", "nusrat.j@example.com", "House 14, Road 7, Banani, Dhaka", 1450.0),
                ("CUST-2003", "Tanvir Ahmed", "+8801819002233", "tanvir.ahmed@example.com", "Flat 4B, Dhanmondi 8A, Dhaka", 2380.0),
                ("CUST-2004", "Farhana Rahman", "+8801911003344", "farhana.r@example.com", "Sector 6, Uttara, Dhaka", 890.0),
            ]
            cur.executemany(
                """
                INSERT INTO Customers (customer_id, full_name, phone, email, address, total_purchase)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                customers,
            )

        cur.execute("SELECT COUNT(*) FROM Suppliers")
        if cur.fetchone()[0] == 0:
            suppliers = [
                ("SUP-3001", "Bengal Agro & Foods Ltd.", "Kamrul Hasan", "+8801713009988", "sales@bengalagro.com", "Tejgaon Industrial Area, Dhaka", 18500.0),
                ("SUP-3002", "FreshValley Dairy & Farm", "Mahmudul Karim", "+8801714007766", "orders@freshvalley.bd", "Savar Dairy Zone, Dhaka", 9400.0),
            ]
            cur.executemany(
                """
                INSERT INTO Suppliers (supplier_id, name, contact_person, phone, email, address, total_purchased)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                suppliers,
            )

        cur.execute("SELECT COUNT(*) FROM Expenses")
        if cur.fetchone()[0] == 0:
            today_str = datetime.now().strftime("%Y-%m-%d")
            cur.executemany(
                """
                INSERT INTO Expenses (expense_id, category, amount, expense_date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    ("EXP-4001", "Utility Bill", 3200.0, today_str, "Electricity and water bill"),
                    ("EXP-4002", "Shop Rent", 15000.0, today_str, "Monthly retail floor rent"),
                ],
            )

        cur.execute("SELECT COUNT(*) FROM Orders")
        if cur.fetchone()[0] == 0:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            cur.execute(
                """
                INSERT INTO Orders (order_id, order_date, customer_id, customer_name, customer_phone, items_summary, total_amount, payment_status, order_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ORD-5001",
                    now_str,
                    "CUST-2002",
                    "Nusrat Jahan",
                    "+8801715001122",
                    "Miniket Premium Rice (5 kg), Farm Brown Eggs (2 packet)",
                    605.0,
                    "Paid",
                    "Pending",
                ),
            )

    def backup_database(self, dest_path: str):
        with self.connect() as conn:
            backup_conn = sqlite3.connect(dest_path)
            with backup_conn:
                conn.backup(backup_conn)
            backup_conn.close()

    def restore_database(self, src_path: str):
        test_conn = sqlite3.connect(src_path)
        test_conn.execute("SELECT count(*) FROM sqlite_master")
        test_conn.close()
        shutil.copy2(src_path, self.db_path)
        self.init_database()


class GroceryApp(tk.Tk):
    """Main Tkinter application managing User Order Page, Login, Main Dashboard, and all modules."""

    COLORS = {
        "primary": "#1B5E20",
        "primary_light": "#2E7D32",
        "accent": "#43A047",
        "accent_soft": "#E8F5E9",
        "bg": "#F4F7F5",
        "card": "#FFFFFF",
        "border": "#DCE6DE",
        "text": "#1E2923",
        "muted": "#5C6F64",
        "danger": "#C62828",
        "warning": "#EF6C00",
        "success": "#2E7D32",
        "sidebar_bg": "#144318",
        "sidebar_active": "#2E7D32",
        "sidebar_hover": "#1E5923",
    }

    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self.current_user = None
        self.nav_buttons = {}
        self.active_nav_key = None
        self.photo_cache = []

        self.title("GreenBasket — Grocery Shop Management System")
        self.geometry("1280x780")
        self.minsize(1024, 660)
        self.configure(bg=self.COLORS["bg"])

        self._setup_styles()
        self.show_login_screen()

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background="#FFFFFF",
            foreground=self.COLORS["text"],
            rowheight=28,
            fieldbackground="#FFFFFF",
            bordercolor=self.COLORS["border"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background=self.COLORS["accent_soft"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map("Treeview.Heading", background=[("active", "#C8E6C9")])
        style.map(
            "Treeview",
            background=[("selected", self.COLORS["accent"])],
            foreground=[("selected", "#FFFFFF")],
        )

        style.configure("TCombobox", padding=4, font=("Segoe UI", 10))
        style.configure("TEntry", padding=4, font=("Segoe UI", 10))

    def clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.photo_cache.clear()

    def get_settings(self) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM Settings WHERE id = 1").fetchone()
            if row:
                return dict(row)
        return {
            "shop_name": "GreenBasket Super Grocery",
            "shop_logo": "",
            "address": "Dhaka, Bangladesh",
            "phone": "+8801700000000",
            "currency": "BDT ৳",
            "vat_rate": 5.0,
            "default_discount": 0.0,
            "low_stock_limit": 10,
        }

    def make_button(self, parent, text, command, bg=None, fg="#FFFFFF", padx=14, pady=6, font=("Segoe UI", 10, "bold")):
        bg_color = bg or self.COLORS["primary_light"]
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg_color,
            fg=fg,
            activebackground=self.COLORS["primary"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=padx,
            pady=pady,
            font=font,
        )
        return btn

    def next_code(self, table: str, column: str, prefix: str, start: int = 1001) -> str:
        with self.db.connect() as conn:
            rows = conn.execute(f"SELECT {column} FROM {table}").fetchall()
        max_num = start - 1
        for r in rows:
            val = str(r[0])
            if val.startswith(prefix + "-"):
                tail = val.split("-", 1)[1]
                if tail.isdigit():
                    max_num = max(max_num, int(tail))
        return f"{prefix}-{max_num + 1}"

    def _effective_price(self, p_row) -> float:
        sp = float(p_row["selling_price"])
        dp = float(p_row["discount_price"] or 0)
        return dp if 0 < dp < sp else sp

    # =========================================================================
    # USER / CUSTOMER ORDER PAGE (SELF-SERVICE ORDERING + LIVE TOTAL)
    # =========================================================================
    def show_user_order_page(self):
        self.clear_window()
        settings = self.get_settings()
        curr = settings["currency"]

        topbar = tk.Frame(self, bg=self.COLORS["primary"], height=56)
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)

        tk.Label(
            topbar,
            text=f"🛒 {settings['shop_name']} — Customer Order Page",
            bg=self.COLORS["primary"],
            fg="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
            padx=16,
        ).pack(side="left")

        right_top = tk.Frame(topbar, bg=self.COLORS["primary"])
        right_top.pack(side="right", padx=12)

        if self.current_user:
            self.make_button(
                right_top,
                "← Back to Admin Dashboard",
                self.show_main_dashboard,
                bg=self.COLORS["accent"],
                padx=12,
                pady=5,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left")
        else:
            self.make_button(
                right_top,
                "🔐 Admin Login",
                self.show_login_screen,
                bg=self.COLORS["accent"],
                padx=12,
                pady=5,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left")

        body = tk.Frame(self, bg=self.COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=6)
        body.columnconfigure(1, weight=5)
        body.rowconfigure(0, weight=1)

        # Left Panel: Product Catalog & Search
        left = tk.Frame(body, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=12)
        left.grid(row=0, column=0, padx=(0, 8), sticky="nsew")

        tk.Label(left, text="Select Grocery Products", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 8))

        filter_row = tk.Frame(left, bg=self.COLORS["card"])
        filter_row.pack(fill="x", pady=(0, 8))

        search_var = tk.StringVar()
        cat_var = tk.StringVar(value="All")

        tk.Label(filter_row, text="Search:", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        s_ent = ttk.Entry(filter_row, textvariable=search_var, width=22)
        s_ent.pack(side="left", padx=(4, 10))

        tk.Label(filter_row, text="Category:", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        cat_cb = ttk.Combobox(filter_row, textvariable=cat_var, values=["All"] + self._load_categories_list(), width=18, state="readonly")
        cat_cb.pack(side="left", padx=4)

        prod_cols = ("Code", "Product Name", "Category", "Unit Price", "Available")
        prod_tree = ttk.Treeview(left, columns=prod_cols, show="headings", height=16)
        for col, w in [("Code", 85), ("Product Name", 190), ("Category", 120), ("Unit Price", 95), ("Available", 85)]:
            prod_tree.heading(col, text=col)
            prod_tree.column(col, width=w, anchor="center" if col in ("Code", "Unit Price", "Available") else "w")
        prod_tree.pack(fill="both", expand=True)

        qty_pick_var = tk.StringVar(value="1")
        add_bar = tk.Frame(left, bg=self.COLORS["card"])
        add_bar.pack(fill="x", pady=(8, 0))

        tk.Label(add_bar, text="Quantity:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Entry(add_bar, textvariable=qty_pick_var, width=8).pack(side="left", padx=(6, 12))

        order_cart = []  # list of dicts

        # Right Panel: Selected Items, Live Total & Customer Order Form
        right = tk.Frame(body, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=12)
        right.grid(row=0, column=1, padx=(8, 0), sticky="nsew")

        tk.Label(right, text="Your Order Cart & Total", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 6))

        cart_cols = ("Product", "Price", "Qty", "Subtotal")
        cart_tree = ttk.Treeview(right, columns=cart_cols, show="headings", height=8)
        for col, w in [("Product", 180), ("Price", 75), ("Qty", 60), ("Subtotal", 90)]:
            cart_tree.heading(col, text=col)
            cart_tree.column(col, width=w, anchor="center" if col != "Product" else "w")
        cart_tree.pack(fill="both", expand=True)

        total_box = tk.Frame(right, bg=self.COLORS["accent_soft"], padx=12, pady=8)
        total_box.pack(fill="x", pady=8)

        items_count_lbl = tk.Label(total_box, text="Total Items: 0", bg=self.COLORS["accent_soft"], fg=self.COLORS["text"], font=("Segoe UI", 10, "bold"))
        items_count_lbl.pack(anchor="w")

        grand_total_lbl = tk.Label(
            total_box,
            text=f"Total Taka: {curr} 0.00",
            bg=self.COLORS["accent_soft"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 15, "bold"),
        )
        grand_total_lbl.pack(anchor="w", pady=(2, 0))

        def update_total_display():
            tot = sum(it["price"] * it["qty"] for it in order_cart)
            cnt = sum(it["qty"] for it in order_cart)
            items_count_lbl.config(text=f"Total Items / Qty: {cnt:g}")
            grand_total_lbl.config(text=f"Total Taka: {curr} {tot:,.2f}")
            return tot

        def refresh_order_cart():
            cart_tree.delete(*cart_tree.get_children())
            for idx, it in enumerate(order_cart):
                line_t = it["price"] * it["qty"]
                cart_tree.insert("", "end", iid=str(idx), values=(it["name"], f"{it['price']:.2f}", f"{it['qty']:g}", f"{line_t:.2f}"))
            update_total_display()

        def refresh_catalog(*_):
            q = search_var.get().strip().lower()
            cat = cat_var.get()
            prod_tree.delete(*prod_tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Products WHERE quantity > 0 ORDER BY name ASC").fetchall()
            for r in rows:
                if cat != "All" and r["category"] != cat:
                    continue
                if q and q not in r["name"].lower() and q not in r["product_id"].lower() and q not in r["category"].lower():
                    continue
                unit_p = self._effective_price(r)
                prod_tree.insert(
                    "",
                    "end",
                    iid=r["product_id"],
                    values=(r["product_id"], r["name"], r["category"], f"{curr} {unit_p:.2f}", f"{r['quantity']:g} {r['unit']}"),
                )

        def add_selected_to_order():
            sel = prod_tree.selection()
            if not sel:
                messagebox.showwarning("Select Product", "Please select a product from the list first.")
                return
            try:
                add_q = float(qty_pick_var.get())
                if add_q <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Quantity", "Please enter a valid quantity greater than 0.")
                return

            with self.db.connect() as conn:
                row = conn.execute("SELECT * FROM Products WHERE product_id = ?", (sel[0],)).fetchone()
            if not row:
                return

            avail = float(row["quantity"])
            price = self._effective_price(row)

            for it in order_cart:
                if it["product_id"] == row["product_id"]:
                    if it["qty"] + add_q > avail:
                        messagebox.showwarning("Stock Limit", f"Only {avail:g} {row['unit']} available.")
                        return
                    it["qty"] += add_q
                    refresh_order_cart()
                    return

            if add_q > avail:
                messagebox.showwarning("Stock Limit", f"Only {avail:g} {row['unit']} available.")
                return

            order_cart.append({
                "product_id": row["product_id"],
                "name": row["name"],
                "unit": row["unit"],
                "price": price,
                "qty": add_q,
                "max_qty": avail,
            })
            qty_pick_var.set("1")
            refresh_order_cart()

        def step_cart_qty(delta: float):
            sel = cart_tree.selection()
            if not sel:
                messagebox.showinfo("Select Item", "Select an item in your cart to change quantity.")
                return
            idx = int(sel[0])
            it = order_cart[idx]
            new_q = it["qty"] + delta
            if new_q <= 0:
                order_cart.pop(idx)
            elif new_q > it["max_qty"]:
                messagebox.showwarning("Stock Limit", f"Maximum available stock is {it['max_qty']:g} {it['unit']}.")
                return
            else:
                it["qty"] = new_q
            refresh_order_cart()

        def remove_selected_cart():
            sel = cart_tree.selection()
            if not sel:
                return
            order_cart.pop(int(sel[0]))
            refresh_order_cart()

        s_ent.bind("<KeyRelease>", refresh_catalog)
        cat_cb.bind("<<ComboboxSelected>>", refresh_catalog)
        prod_tree.bind("<Double-1>", lambda e: add_selected_to_order())

        self.make_button(add_bar, "+ Add to Order & Calculate Total", add_selected_to_order, padx=12, pady=5).pack(side="left")

        c_btns = tk.Frame(right, bg=self.COLORS["card"])
        c_btns.pack(fill="x", pady=(0, 6))
        self.make_button(c_btns, "+ Increase Qty", lambda: step_cart_qty(1), padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 5))
        self.make_button(c_btns, "- Decrease Qty", lambda: step_cart_qty(-1), bg="#EF6C00", padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 5))
        self.make_button(c_btns, "Remove", remove_selected_cart, bg=self.COLORS["danger"], padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left")

        # Customer Details Form
        cust_box = tk.LabelFrame(right, text="Customer Delivery Information", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 10, "bold"), padx=10, pady=8)
        cust_box.pack(fill="x", pady=(2, 8))

        c_name_var = tk.StringVar()
        c_phone_var = tk.StringVar()
        c_addr_var = tk.StringVar()

        for lbl, var in [
            ("Your Name *", c_name_var),
            ("Phone Number *", c_phone_var),
            ("Delivery Address", c_addr_var),
        ]:
            r_f = tk.Frame(cust_box, bg=self.COLORS["card"])
            r_f.pack(fill="x", pady=2)
            tk.Label(r_f, text=lbl, width=15, anchor="w", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
            ttk.Entry(r_f, textvariable=var).pack(side="left", fill="x", expand=True)

        def submit_user_order():
            if not order_cart:
                messagebox.showwarning("Empty Order", "Please select at least one product first.")
                return
            cname = c_name_var.get().strip()
            cphone = c_phone_var.get().strip()
            caddr = c_addr_var.get().strip()
            if not cname or not cphone:
                messagebox.showwarning("Required Fields", "Please enter your Name and Phone Number.")
                return

            total_taka = update_total_display()
            order_id = self.next_code("Orders", "order_id", "ORD", 5001)
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            summary = ", ".join(f"{it['name']} ({it['qty']:g} {it['unit']} @ {it['price']:.2f})" for it in order_cart)

            try:
                with self.db.connect() as conn:
                    conn.execute(
                        """
                        INSERT INTO Orders (
                            order_id, order_date, customer_id, customer_name, customer_phone,
                            items_summary, total_amount, payment_status, order_status
                        ) VALUES (?, ?, '', ?, ?, ?, ?, 'Unpaid', 'Pending')
                        """,
                        (order_id, now_str, cname, cphone, f"{summary}" + (f" | Addr: {caddr}" if caddr else ""), total_taka),
                    )

                    # Also register customer if phone not yet in Customers
                    existing_c = conn.execute("SELECT id FROM Customers WHERE phone = ?", (cphone,)).fetchone()
                    if not existing_c:
                        cust_code = self.next_code("Customers", "customer_id", "CUST", 2001)
                        conn.execute(
                            "INSERT INTO Customers (customer_id, full_name, phone, email, address, total_purchase) VALUES (?, ?, ?, '', ?, 0)",
                            (cust_code, cname, cphone, caddr),
                        )

                messagebox.showinfo(
                    "Order Placed",
                    f"Thank you, {cname}!\n\nOrder ID: {order_id}\nTotal Amount: {curr} {total_taka:,.2f}\nStatus: Pending",
                )
                order_cart.clear()
                c_name_var.set("")
                c_phone_var.set("")
                c_addr_var.set("")
                refresh_order_cart()
            except sqlite3.Error as e:
                messagebox.showerror("Order Error", f"Could not save order:\n{e}")

        self.make_button(
            right,
            "✅ Place Order Now",
            submit_user_order,
            bg=self.COLORS["primary"],
            pady=10,
            font=("Segoe UI", 11, "bold"),
        ).pack(fill="x")

        refresh_catalog()
        refresh_order_cart()

    # =========================================================================
    # 2. ADMIN LOGIN SYSTEM
    # =========================================================================
    def show_login_screen(self):
        self.clear_window()
        settings = self.get_settings()

        container = tk.Frame(self, bg=self.COLORS["bg"])
        container.pack(fill="both", expand=True)

        card = tk.Frame(
            container,
            bg=self.COLORS["card"],
            highlightbackground=self.COLORS["border"],
            highlightthickness=1,
            padx=40,
            pady=32,
        )
        card.place(relx=0.5, rely=0.5, anchor="center", width=450)

        badge = tk.Label(
            card,
            text="🥬 GROCERY POS & INVENTORY SUITE",
            bg=self.COLORS["accent_soft"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        badge.pack(pady=(0, 10))

        tk.Label(
            card,
            text=settings["shop_name"],
            bg=self.COLORS["card"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 20, "bold"),
        ).pack()

        tk.Label(
            card,
            text="Admin Sign In or Customer Order",
            bg=self.COLORS["card"],
            fg=self.COLORS["muted"],
            font=("Segoe UI", 11),
        ).pack(pady=(2, 18))

        tk.Label(
            card,
            text="Username",
            bg=self.COLORS["card"],
            fg=self.COLORS["text"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill="x")

        user_var = tk.StringVar(value="admin")
        user_entry = ttk.Entry(card, textvariable=user_var, font=("Segoe UI", 11))
        user_entry.pack(fill="x", pady=(4, 12))

        tk.Label(
            card,
            text="Password",
            bg=self.COLORS["card"],
            fg=self.COLORS["text"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill="x")

        pass_var = tk.StringVar(value="admin123")
        pass_entry = ttk.Entry(card, textvariable=pass_var, show="*", font=("Segoe UI", 11))
        pass_entry.pack(fill="x", pady=(4, 8))

        error_lbl = tk.Label(
            card,
            text="",
            bg=self.COLORS["card"],
            fg=self.COLORS["danger"],
            font=("Segoe UI", 9, "bold"),
            wraplength=370,
        )
        error_lbl.pack(fill="x", pady=(2, 8))

        def attempt_login(event=None):
            username = user_var.get().strip()
            password = pass_var.get()
            if not username or not password:
                error_lbl.config(text="Please enter both username and password.")
                return
            try:
                with self.db.connect() as conn:
                    row = conn.execute(
                        "SELECT * FROM Admin WHERE username = ?", (username,)
                    ).fetchone()
                if row and verify_password(password, row["password_hash"]):
                    self.current_user = dict(row)
                    self.show_main_dashboard()
                else:
                    error_lbl.config(text="Invalid username or password. Please try again.")
            except sqlite3.Error as e:
                error_lbl.config(text=f"Database error: {e}")

        pass_entry.bind("<Return>", attempt_login)
        user_entry.bind("<Return>", attempt_login)

        self.make_button(
            card,
            text="Login to Admin Dashboard",
            command=attempt_login,
            bg=self.COLORS["primary"],
            pady=10,
            font=("Segoe UI", 11, "bold"),
        ).pack(fill="x", pady=(4, 8))

        self.make_button(
            card,
            text="🛒 Go to User / Customer Order Page",
            command=self.show_user_order_page,
            bg=self.COLORS["accent"],
            pady=9,
            font=("Segoe UI", 10, "bold"),
        ).pack(fill="x", pady=(0, 12))

        tk.Label(
            card,
            text="Default Admin Login: admin / admin123",
            bg=self.COLORS["card"],
            fg=self.COLORS["muted"],
            font=("Segoe UI", 9),
        ).pack()

    def logout(self):
        if messagebox.askyesno("Confirm Logout", "Are you sure you want to log out?"):
            self.current_user = None
            self.show_login_screen()

    def open_change_password_modal(self):
        win = tk.Toplevel(self)
        win.title("Change Admin Password")
        win.geometry("380x280")
        win.configure(bg=self.COLORS["card"])
        win.transient(self)
        win.grab_set()

        tk.Label(
            win,
            text="Change Password",
            bg=self.COLORS["card"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(16, 10))

        form = tk.Frame(win, bg=self.COLORS["card"], padx=24)
        form.pack(fill="both", expand=True)

        old_var = tk.StringVar()
        new_var = tk.StringVar()
        conf_var = tk.StringVar()

        for label, var in [
            ("Current Password", old_var),
            ("New Password (min 6 chars)", new_var),
            ("Confirm New Password", conf_var),
        ]:
            tk.Label(form, text=label, bg=self.COLORS["card"], fg=self.COLORS["text"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            ttk.Entry(form, textvariable=var, show="*").pack(fill="x", pady=(2, 10))

        def save_pw():
            if not verify_password(old_var.get(), self.current_user["password_hash"]):
                messagebox.showerror("Error", "Current password is incorrect.", parent=win)
                return
            if len(new_var.get()) < 6:
                messagebox.showerror("Validation Error", "New password must be at least 6 characters.", parent=win)
                return
            if new_var.get() != conf_var.get():
                messagebox.showerror("Validation Error", "New passwords do not match.", parent=win)
                return
            new_hash = hash_password(new_var.get())
            try:
                with self.db.connect() as conn:
                    conn.execute(
                        "UPDATE Admin SET password_hash = ? WHERE id = ?",
                        (new_hash, self.current_user["id"]),
                    )
                self.current_user["password_hash"] = new_hash
                messagebox.showinfo("Success", "Password updated successfully.", parent=win)
                win.destroy()
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e), parent=win)

        self.make_button(form, "Update Password", save_pw, pady=7).pack(fill="x", pady=(6, 0))

    # =========================================================================
    # 1. MODERN UI & MAIN SHELL
    # =========================================================================
    def show_main_dashboard(self):
        self.clear_window()
        settings = self.get_settings()

        topbar = tk.Frame(self, bg=self.COLORS["primary"], height=56)
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)

        tk.Label(
            topbar,
            text=f"🛒 {settings['shop_name']}",
            bg=self.COLORS["primary"],
            fg="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
            padx=16,
        ).pack(side="left")

        right_top = tk.Frame(topbar, bg=self.COLORS["primary"])
        right_top.pack(side="right", padx=12)

        tk.Label(
            right_top,
            text=f"Admin: {self.current_user['full_name']} ({self.current_user['username']})",
            bg=self.COLORS["primary"],
            fg="#E8F5E9",
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 10))

        self.make_button(
            right_top,
            "User Order View",
            self.show_user_order_page,
            bg="#00796B",
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 6))

        self.make_button(
            right_top,
            "Change Password",
            self.open_change_password_modal,
            bg=self.COLORS["accent"],
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 6))

        self.make_button(
            right_top,
            "Logout",
            self.logout,
            bg=self.COLORS["danger"],
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        body = tk.Frame(self, bg=self.COLORS["bg"])
        body.pack(side="top", fill="both", expand=True)

        sidebar_outer = tk.Frame(body, bg=self.COLORS["sidebar_bg"], width=220)
        sidebar_outer.pack(side="left", fill="y")
        sidebar_outer.pack_propagate(False)

        sidebar_canvas = tk.Canvas(sidebar_outer, bg=self.COLORS["sidebar_bg"], highlightthickness=0)
        sidebar_canvas.pack(side="left", fill="both", expand=True)

        sidebar_inner = tk.Frame(sidebar_canvas, bg=self.COLORS["sidebar_bg"])
        canvas_window = sidebar_canvas.create_window((0, 0), window=sidebar_inner, anchor="nw")

        def _on_sidebar_configure(event):
            sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all"))
            sidebar_canvas.itemconfig(canvas_window, width=sidebar_outer.winfo_width())

        sidebar_inner.bind("<Configure>", _on_sidebar_configure)
        sidebar_outer.bind("<Configure>", _on_sidebar_configure)

        nav_items = [
            ("dashboard", "📊 Dashboard", self.render_dashboard),
            ("pos", "🧾 POS / Sales", self.render_pos),
            ("products", "📦 Products", self.render_products),
            ("categories", "🗂️ Categories", self.render_categories),
            ("inventory", "📋 Inventory", self.render_inventory),
            ("customers", "👥 Customers", self.render_customers),
            ("suppliers", "🚚 Suppliers", self.render_suppliers),
            ("purchases", "📥 Purchases", self.render_purchases),
            ("orders", "🛍️ Orders", self.render_orders),
            ("expenses", "💸 Expenses", self.render_expenses),
            ("barcode", "🏷️ Barcode System", self.render_barcode_system),
            ("reports", "📈 Reports", self.render_reports),
            ("settings", "⚙️ Settings", self.render_settings),
        ]

        self.nav_buttons.clear()
        for key, label, handler in nav_items:
            btn = tk.Button(
                sidebar_inner,
                text=label,
                anchor="w",
                bg=self.COLORS["sidebar_bg"],
                fg="#E8F5E9",
                activebackground=self.COLORS["sidebar_active"],
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=18,
                pady=10,
                font=("Segoe UI", 10, "bold"),
                command=lambda k=key, h=handler: self.select_nav(k, h),
            )
            btn.pack(fill="x")
            self.nav_buttons[key] = btn

        self.content_area = tk.Frame(body, bg=self.COLORS["bg"], padx=18, pady=14)
        self.content_area.pack(side="left", fill="both", expand=True)

        self.select_nav("dashboard", self.render_dashboard)

    def select_nav(self, key: str, handler):
        self.active_nav_key = key
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.config(bg=self.COLORS["sidebar_active"], fg="#FFFFFF")
            else:
                btn.config(bg=self.COLORS["sidebar_bg"], fg="#E8F5E9")

        for child in self.content_area.winfo_children():
            child.destroy()

        handler(self.content_area)

    # =========================================================================
    # 3. DASHBOARD
    # =========================================================================
    def render_dashboard(self, parent):
        settings = self.get_settings()
        curr = settings["currency"]
        low_limit = int(settings["low_stock_limit"] or 10)
        today_str = datetime.now().strftime("%Y-%m-%d")

        top_bar = tk.Frame(parent, bg=self.COLORS["bg"])
        top_bar.pack(fill="x", pady=(0, 10))
        tk.Label(
            top_bar,
            text="Dashboard Overview",
            bg=self.COLORS["bg"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 17, "bold"),
        ).pack(side="left")

        self.make_button(
            top_bar,
            "🔄 Refresh",
            lambda: self.select_nav("dashboard", self.render_dashboard),
            padx=12,
            pady=5,
        ).pack(side="right")

        with self.db.connect() as conn:
            total_products = conn.execute("SELECT COUNT(*) FROM Products").fetchone()[0]
            total_categories = conn.execute("SELECT COUNT(*) FROM Categories").fetchone()[0]
            total_customers = conn.execute("SELECT COUNT(*) FROM Customers").fetchone()[0]
            sales_stats = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(grand_total), 0) FROM Sales"
            ).fetchone()
            total_sales_count = sales_stats[0]
            total_revenue = float(sales_stats[1])
            total_orders = conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0]
            todays_sales = float(
                conn.execute(
                    "SELECT COALESCE(SUM(grand_total), 0) FROM Sales WHERE date(sale_date) = ?",
                    (today_str,),
                ).fetchone()[0]
            )
            low_stock_count = conn.execute(
                "SELECT COUNT(*) FROM Products WHERE quantity <= ?", (low_limit,)
            ).fetchone()[0]
            recent_sales = conn.execute(
                "SELECT invoice_no, customer_name, grand_total, payment_method, sale_date FROM Sales ORDER BY id DESC LIMIT 10"
            ).fetchall()
            expiring_soon = conn.execute(
                "SELECT name, quantity, unit, expiry_date FROM Products WHERE expiry_date != '' AND date(expiry_date) <= date('now', '+7 days') ORDER BY expiry_date ASC LIMIT 5"
            ).fetchall()

            daily_series = []
            for i in range(6, -1, -1):
                d = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                amt = float(
                    conn.execute(
                        "SELECT COALESCE(SUM(grand_total), 0) FROM Sales WHERE date(sale_date) = ?",
                        (d,),
                    ).fetchone()[0]
                )
                daily_series.append((d[5:], amt))

        cards_data = [
            ("Total Products", str(total_products), self.COLORS["primary_light"]),
            ("Total Categories", str(total_categories), "#00796B"),
            ("Total Customers", str(total_customers), "#0277BD"),
            ("Total Sales", str(total_sales_count), "#558B2F"),
            ("Total Orders", str(total_orders), "#6A1B9A"),
            ("Today's Sales", f"{curr} {todays_sales:,.2f}", "#2E7D32"),
            ("Low Stock Products", str(low_stock_count), self.COLORS["warning"]),
            ("Total Revenue", f"{curr} {total_revenue:,.2f}", self.COLORS["primary"]),
        ]

        cards_grid = tk.Frame(parent, bg=self.COLORS["bg"])
        cards_grid.pack(fill="x", pady=(0, 12))
        for c in range(4):
            cards_grid.columnconfigure(c, weight=1, uniform="dash_card")

        for idx, (title, value, color) in enumerate(cards_data):
            r, c = divmod(idx, 4)
            card = tk.Frame(
                cards_grid,
                bg=self.COLORS["card"],
                highlightbackground=self.COLORS["border"],
                highlightthickness=1,
                padx=14,
                pady=10,
            )
            card.grid(row=r, column=c, padx=5, pady=5, sticky="nsew")
            tk.Label(card, text=title, bg=self.COLORS["card"], fg=self.COLORS["muted"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
            tk.Label(card, text=value, bg=self.COLORS["card"], fg=color, font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(3, 0))

        lower = tk.Frame(parent, bg=self.COLORS["bg"])
        lower.pack(fill="both", expand=True)
        lower.columnconfigure(0, weight=1)
        lower.columnconfigure(1, weight=1)
        lower.rowconfigure(0, weight=1)

        chart_card = tk.Frame(
            lower,
            bg=self.COLORS["card"],
            highlightbackground=self.COLORS["border"],
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        chart_card.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        tk.Label(
            chart_card,
            text=f"Sales Analytics (Last 7 Days - {curr})",
            bg=self.COLORS["card"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        if HAS_MATPLOTLIB:
            fig = Figure(figsize=(5, 3.2), dpi=100)
            fig.patch.set_facecolor("#FFFFFF")
            ax = fig.add_subplot(111)
            labels = [x[0] for x in daily_series]
            values = [x[1] for x in daily_series]
            ax.bar(labels, values, color="#2E7D32", width=0.55)
            ax.set_facecolor("#F9FBF9")
            ax.tick_params(axis="both", labelsize=8)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            fig.tight_layout()
            canvas = FigureCanvasTkAgg(fig, master=chart_card)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True)
        else:
            fallback_box = tk.Frame(chart_card, bg="#F9FBF9", padx=10, pady=10)
            fallback_box.pack(fill="both", expand=True)
            for d_lbl, amt in daily_series:
                tk.Label(
                    fallback_box,
                    text=f"{d_lbl} : {curr} {amt:,.2f}",
                    bg="#F9FBF9",
                    fg=self.COLORS["text"],
                    font=("Segoe UI", 10),
                    anchor="w",
                ).pack(fill="x", pady=2)

        right_panel = tk.Frame(
            lower,
            bg=self.COLORS["card"],
            highlightbackground=self.COLORS["border"],
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        right_panel.grid(row=0, column=1, padx=(6, 0), sticky="nsew")

        tk.Label(
            right_panel,
            text="Recent Transactions",
            bg=self.COLORS["card"],
            fg=self.COLORS["primary"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        cols = ("Invoice", "Customer", "Total", "Date")
        tree = ttk.Treeview(right_panel, columns=cols, show="headings", height=7)
        for col, w in [("Invoice", 110), ("Customer", 130), ("Total", 95), ("Date", 130)]:
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="center" if col != "Customer" else "w")
        for s in recent_sales:
            tree.insert("", "end", values=(s["invoice_no"], s["customer_name"] or "Walk-in", f"{curr} {s['grand_total']:,.2f}", s["sale_date"]))
        tree.pack(fill="both", expand=True)

        if expiring_soon:
            alert_frame = tk.Frame(right_panel, bg="#FFF8E1", padx=8, pady=6)
            alert_frame.pack(fill="x", pady=(8, 0))
            tk.Label(
                alert_frame,
                text="⚠️ Expiring Within 7 Days:",
                bg="#FFF8E1",
                fg=self.COLORS["warning"],
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            for item in expiring_soon:
                tk.Label(
                    alert_frame,
                    text=f"• {item['name']} ({item['quantity']} {item['unit']}) — Exp: {item['expiry_date']}",
                    bg="#FFF8E1",
                    fg=self.COLORS["text"],
                    font=("Segoe UI", 9),
                ).pack(anchor="w")

    # =========================================================================
    # 4 & 5. PRODUCT MANAGEMENT & CATEGORIES
    # =========================================================================
    def _load_categories_list(self) -> list:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT name FROM Categories ORDER BY name ASC").fetchall()
        return [r[0] for r in rows]

    def render_products(self, parent):
        settings = self.get_settings()
        curr = settings["currency"]

        header = tk.Frame(parent, bg=self.COLORS["bg"])
        header.pack(fill="x", pady=(0, 10))
        tk.Label(header, text="Product Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(side="left")

        search_var = tk.StringVar()
        cat_filter_var = tk.StringVar(value="All")

        filter_bar = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        filter_bar.pack(fill="x", pady=(0, 10))

        tk.Label(filter_bar, text="Search:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        search_entry = ttk.Entry(filter_bar, textvariable=search_var, width=28)
        search_entry.pack(side="left", padx=(6, 12))

        tk.Label(filter_bar, text="Category:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        cat_combo = ttk.Combobox(filter_bar, textvariable=cat_filter_var, values=["All"] + self._load_categories_list(), width=20, state="readonly")
        cat_combo.pack(side="left", padx=(6, 12))

        cols = ("ID", "Name", "Category", "Brand", "Buy", "Sell", "Disc.", "Stock", "Unit", "Barcode", "Expiry")
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=16)
        widths = [85, 165, 120, 95, 70, 75, 75, 70, 65, 110, 95]
        for c, w in zip(cols, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c not in ("Name", "Category", "Brand") else "w")

        def refresh_products(*_):
            q = search_var.get().strip().lower()
            cat = cat_filter_var.get()
            tree.delete(*tree.get_children())
            sql = "SELECT * FROM Products WHERE 1=1"
            params = []
            if cat and cat != "All":
                sql += " AND category = ?"
                params.append(cat)
            if q:
                sql += " AND (lower(product_id) LIKE ? OR lower(name) LIKE ? OR lower(brand) LIKE ? OR lower(barcode) LIKE ?)"
                like = f"%{q}%"
                params.extend([like, like, like, like])
            sql += " ORDER BY id DESC"
            with self.db.connect() as conn:
                rows = conn.execute(sql, params).fetchall()
            for r in rows:
                tree.insert(
                    "",
                    "end",
                    iid=str(r["id"]),
                    values=(
                        r["product_id"],
                        r["name"],
                        r["category"],
                        r["brand"] or "-",
                        f"{r['purchase_price']:.2f}",
                        f"{r['selling_price']:.2f}",
                        f"{r['discount_price']:.2f}" if r["discount_price"] > 0 else "-",
                        f"{r['quantity']:g}",
                        r["unit"],
                        r["barcode"],
                        r["expiry_date"] or "-",
                    ),
                )

        search_entry.bind("<KeyRelease>", refresh_products)
        cat_combo.bind("<<ComboboxSelected>>", refresh_products)

        self.make_button(filter_bar, "+ Add Product", lambda: self.open_product_form(None, refresh_products), padx=12, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(filter_bar, "Edit", lambda: self._edit_selected_product(tree, refresh_products), bg="#0277BD", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(filter_bar, "Delete", lambda: self._delete_selected_product(tree, refresh_products), bg=self.COLORS["danger"], padx=10, pady=4).pack(side="right")

        tree_frame = tk.Frame(parent, bg=self.COLORS["card"])
        tree_frame.pack(fill="both", expand=True)
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        tk.Label(parent, text=f"Currency: {curr} | Double-click a row to edit", bg=self.COLORS["bg"], fg=self.COLORS["muted"], font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))
        tree.bind("<Double-1>", lambda e: self._edit_selected_product(tree, refresh_products))
        refresh_products()

    def _edit_selected_product(self, tree, on_done):
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Select Product", "Please select a product first.")
            return
        self.open_product_form(int(sel[0]), on_done)

    def _delete_selected_product(self, tree, on_done):
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Select Product", "Please select a product to delete.")
            return
        if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this product?"):
            return
        try:
            with self.db.connect() as conn:
                conn.execute("DELETE FROM Products WHERE id = ?", (int(sel[0]),))
            messagebox.showinfo("Deleted", "Product deleted.")
            on_done()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))

    def open_product_form(self, product_db_id, on_save_callback):
        win = tk.Toplevel(self)
        win.title("Add New Product" if product_db_id is None else "Edit Product")
        win.geometry("560x660")
        win.configure(bg=self.COLORS["card"])
        win.transient(self)
        win.grab_set()

        existing = None
        if product_db_id is not None:
            with self.db.connect() as conn:
                existing = conn.execute("SELECT * FROM Products WHERE id = ?", (product_db_id,)).fetchone()

        pid_var = tk.StringVar(value=existing["product_id"] if existing else self.next_code("Products", "product_id", "PRD", 1001))
        name_var = tk.StringVar(value=existing["name"] if existing else "")
        cats = self._load_categories_list() or ["Fruits"]
        cat_var = tk.StringVar(value=existing["category"] if existing else cats[0])
        brand_var = tk.StringVar(value=existing["brand"] if existing else "")
        buy_var = tk.StringVar(value=str(existing["purchase_price"]) if existing else "0.0")
        sell_var = tk.StringVar(value=str(existing["selling_price"]) if existing else "0.0")
        disc_var = tk.StringVar(value=str(existing["discount_price"]) if existing else "0.0")
        qty_var = tk.StringVar(value=str(existing["quantity"]) if existing else "0")
        unit_var = tk.StringVar(value=existing["unit"] if existing else "piece")
        barcode_var = tk.StringVar(value=existing["barcode"] if existing else f"894{random.randint(1000000, 9999999)}")
        expiry_var = tk.StringVar(value=existing["expiry_date"] if existing else (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d"))
        desc_var = tk.StringVar(value=existing["description"] if existing else "")
        img_var = tk.StringVar(value=existing["image_path"] if existing else "")

        frame = tk.Frame(win, bg=self.COLORS["card"], padx=20, pady=14)
        frame.pack(fill="both", expand=True)

        def add_row(label, widget):
            row = tk.Frame(frame, bg=self.COLORS["card"])
            row.pack(fill="x", pady=4)
            tk.Label(row, text=label, width=18, anchor="w", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
            widget.pack(side="left", fill="x", expand=True)

        pid_row = tk.Frame(frame, bg=self.COLORS["card"])
        ttk.Entry(pid_row, textvariable=pid_var).pack(side="left", fill="x", expand=True)
        if existing is None:
            self.make_button(pid_row, "Generate", lambda: pid_var.set(self.next_code("Products", "product_id", "PRD", 1001)), padx=8, pady=2, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(4, 0))
        add_row("Product ID *", pid_row)

        add_row("Product Name *", ttk.Entry(frame, textvariable=name_var))
        add_row("Category *", ttk.Combobox(frame, textvariable=cat_var, values=cats, state="readonly"))
        add_row("Brand", ttk.Entry(frame, textvariable=brand_var))
        add_row("Purchase Price *", ttk.Entry(frame, textvariable=buy_var))
        add_row("Selling Price *", ttk.Entry(frame, textvariable=sell_var))
        add_row("Discount Price", ttk.Entry(frame, textvariable=disc_var))
        add_row("Quantity / Stock *", ttk.Entry(frame, textvariable=qty_var))
        add_row("Unit *", ttk.Combobox(frame, textvariable=unit_var, values=["kg", "gram", "litre", "piece", "packet"], state="readonly"))

        bc_row = tk.Frame(frame, bg=self.COLORS["card"])
        ttk.Entry(bc_row, textvariable=barcode_var).pack(side="left", fill="x", expand=True)
        self.make_button(bc_row, "Gen Barcode", lambda: barcode_var.set(f"894{random.randint(1000000, 9999999)}"), padx=8, pady=2, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(4, 0))
        add_row("Barcode *", bc_row)

        add_row("Expiry (YYYY-MM-DD)", ttk.Entry(frame, textvariable=expiry_var))
        add_row("Description", ttk.Entry(frame, textvariable=desc_var))

        img_row = tk.Frame(frame, bg=self.COLORS["card"])
        ttk.Entry(img_row, textvariable=img_var).pack(side="left", fill="x", expand=True)

        def pick_image():
            path = filedialog.askopenfilename(
                parent=win,
                title="Select Product Image",
                filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All Files", "*.*")],
            )
            if path:
                dest = os.path.join(ASSETS_DIR, f"{pid_var.get()}_{os.path.basename(path)}")
                try:
                    shutil.copy2(path, dest)
                    img_var.set(dest)
                except Exception as e:
                    messagebox.showerror("Image Error", str(e), parent=win)

        self.make_button(img_row, "Upload", pick_image, padx=8, pady=2, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(4, 0))
        add_row("Product Image", img_row)

        def save_product():
            try:
                pid = pid_var.get().strip()
                pname = name_var.get().strip()
                pcat = cat_var.get().strip()
                pbrand = brand_var.get().strip()
                buy_p = float(buy_var.get())
                sell_p = float(sell_var.get())
                disc_p = float(disc_var.get() or 0)
                qty_v = float(qty_var.get())
                unit_v = unit_var.get().strip()
                bc_v = barcode_var.get().strip()
                exp_v = expiry_var.get().strip()
                desc_v = desc_var.get().strip()
                img_v = img_var.get().strip()

                if not pid or not pname or not pcat or not bc_v:
                    messagebox.showerror("Validation Error", "Product ID, Name, Category, and Barcode are required.", parent=win)
                    return
                if buy_p < 0 or sell_p < 0 or disc_p < 0 or qty_v < 0:
                    messagebox.showerror("Validation Error", "Prices and quantity cannot be negative.", parent=win)
                    return

                with self.db.connect() as conn:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    if existing is None:
                        conn.execute(
                            """
                            INSERT INTO Products (
                                product_id, name, category, brand, purchase_price, selling_price,
                                discount_price, quantity, unit, barcode, expiry_date, description, image_path
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (pid, pname, pcat, pbrand, buy_p, sell_p, disc_p, qty_v, unit_v, bc_v, exp_v, desc_v, img_v),
                        )
                        conn.execute(
                            """
                            INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at)
                            VALUES (?, ?, 'Added', ?, ?, 'Product created', ?)
                            """,
                            (pid, pname, qty_v, qty_v, now_str),
                        )
                    else:
                        old_qty = float(existing["quantity"])
                        conn.execute(
                            """
                            UPDATE Products SET
                                product_id=?, name=?, category=?, brand=?, purchase_price=?, selling_price=?,
                                discount_price=?, quantity=?, unit=?, barcode=?, expiry_date=?, description=?, image_path=?
                            WHERE id=?
                            """,
                            (pid, pname, pcat, pbrand, buy_p, sell_p, disc_p, qty_v, unit_v, bc_v, exp_v, desc_v, img_v, product_db_id),
                        )
                        if qty_v != old_qty:
                            diff = qty_v - old_qty
                            conn.execute(
                                """
                                INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at)
                                VALUES (?, ?, 'Adjusted', ?, ?, 'Edited in product form', ?)
                                """,
                                (pid, pname, diff, qty_v, now_str),
                            )
                messagebox.showinfo("Success", "Product saved successfully.", parent=win)
                win.destroy()
                on_save_callback()
            except ValueError:
                messagebox.showerror("Input Error", "Please enter valid numeric values for prices and quantity.", parent=win)
            except sqlite3.IntegrityError as e:
                messagebox.showerror("Duplicate Error", f"Product ID or Barcode already exists.\n{e}", parent=win)
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e), parent=win)

        self.make_button(frame, "Save Product", save_product, pady=8, font=("Segoe UI", 10, "bold")).pack(fill="x", pady=(14, 0))

    def render_categories(self, parent):
        tk.Label(parent, text="Product Categories", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 10))

        split = tk.Frame(parent, bg=self.COLORS["bg"])
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=2)
        split.columnconfigure(1, weight=1)

        left = tk.Frame(split, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=10)
        left.grid(row=0, column=0, padx=(0, 8), sticky="nsew")

        tree = ttk.Treeview(left, columns=("ID", "Category", "Description"), show="headings", height=18)
        tree.heading("ID", text="ID")
        tree.heading("Category", text="Category Name")
        tree.heading("Description", text="Description")
        tree.column("ID", width=55, anchor="center")
        tree.column("Category", width=180)
        tree.column("Description", width=260)
        tree.pack(fill="both", expand=True)

        right = tk.Frame(split, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=16, pady=14)
        right.grid(row=0, column=1, padx=(8, 0), sticky="nsew")

        tk.Label(right, text="Add / Edit Category", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))

        name_var = tk.StringVar()
        desc_var = tk.StringVar()
        selected_id = [None]

        tk.Label(right, text="Category Name *", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        ttk.Entry(right, textvariable=name_var).pack(fill="x", pady=(2, 10))

        tk.Label(right, text="Description", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
        ttk.Entry(right, textvariable=desc_var).pack(fill="x", pady=(2, 14))

        def load_cats():
            selected_id[0] = None
            name_var.set("")
            desc_var.set("")
            tree.delete(*tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Categories ORDER BY name ASC").fetchall()
            for r in rows:
                tree.insert("", "end", iid=str(r["id"]), values=(r["id"], r["name"], r["description"] or ""))

        def on_select_cat(event=None):
            sel = tree.selection()
            if not sel:
                return
            cid = int(sel[0])
            selected_id[0] = cid
            with self.db.connect() as conn:
                r = conn.execute("SELECT * FROM Categories WHERE id = ?", (cid,)).fetchone()
            if r:
                name_var.set(r["name"])
                desc_var.set(r["description"] or "")

        tree.bind("<<TreeviewSelect>>", on_select_cat)

        def save_cat():
            cname = name_var.get().strip()
            cdesc = desc_var.get().strip()
            if not cname:
                messagebox.showwarning("Validation", "Category name cannot be empty.")
                return
            try:
                with self.db.connect() as conn:
                    if selected_id[0] is None:
                        conn.execute("INSERT INTO Categories (name, description) VALUES (?, ?)", (cname, cdesc))
                    else:
                        conn.execute("UPDATE Categories SET name = ?, description = ? WHERE id = ?", (cname, cdesc, selected_id[0]))
                messagebox.showinfo("Saved", "Category saved.")
                load_cats()
            except sqlite3.IntegrityError:
                messagebox.showerror("Duplicate", "This category already exists.")
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e))

        def delete_cat():
            if selected_id[0] is None:
                messagebox.showwarning("Select", "Please select a category to delete.")
                return
            if not messagebox.askyesno("Confirm", "Delete selected category?"):
                return
            try:
                with self.db.connect() as conn:
                    conn.execute("DELETE FROM Categories WHERE id = ?", (selected_id[0],))
                messagebox.showinfo("Deleted", "Category deleted.")
                load_cats()
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e))

        btn_row = tk.Frame(right, bg=self.COLORS["card"])
        btn_row.pack(fill="x")
        self.make_button(btn_row, "Save", save_cat, padx=12, pady=6).pack(side="left", padx=(0, 6))
        self.make_button(btn_row, "Delete", delete_cat, bg=self.COLORS["danger"], padx=12, pady=6).pack(side="left", padx=(0, 6))
        self.make_button(btn_row, "Clear", load_cats, bg="#607D8B", padx=10, pady=6).pack(side="left")

        load_cats()

    # =========================================================================
    # 6. SALES / POS SYSTEM
    # =========================================================================
    def render_pos(self, parent):
        settings = self.get_settings()
        curr = settings["currency"]
        default_vat = float(settings["vat_rate"] or 0.0)
        default_disc = float(settings["default_discount"] or 0.0)

        tk.Label(parent, text="Point of Sale (POS)", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        main_grid = tk.Frame(parent, bg=self.COLORS["bg"])
        main_grid.pack(fill="both", expand=True)
        main_grid.columnconfigure(0, weight=5)
        main_grid.columnconfigure(1, weight=6)
        main_grid.rowconfigure(0, weight=1)

        left = tk.Frame(main_grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=10)
        left.grid(row=0, column=0, padx=(0, 6), sticky="nsew")

        search_var = tk.StringVar()
        tk.Label(left, text="Search Name / Barcode:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(anchor="w")
        s_entry = ttk.Entry(left, textvariable=search_var)
        s_entry.pack(fill="x", pady=(4, 8))

        prod_cols = ("Code", "Name", "Price", "Stock")
        prod_tree = ttk.Treeview(left, columns=prod_cols, show="headings", height=16)
        for col, w in [("Code", 90), ("Name", 180), ("Price", 80), ("Stock", 70)]:
            prod_tree.heading(col, text=col)
            prod_tree.column(col, width=w, anchor="center" if col in ("Code", "Price", "Stock") else "w")
        prod_tree.pack(fill="both", expand=True)

        cart = []

        def refresh_pos_products(event=None):
            q = search_var.get().strip().lower()
            prod_tree.delete(*prod_tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Products ORDER BY name ASC").fetchall()

            if event and event.keysym == "Return" and q:
                for r in rows:
                    if str(r["barcode"]).lower() == q or str(r["product_id"]).lower() == q:
                        add_to_cart(dict(r))
                        search_var.set("")
                        return

            for r in rows:
                if not q or q in str(r["name"]).lower() or q in str(r["barcode"]).lower() or q in str(r["product_id"]).lower():
                    price = self._effective_price(r)
                    prod_tree.insert("", "end", iid=r["product_id"], values=(r["product_id"], r["name"], f"{price:.2f}", f"{r['quantity']:g} {r['unit']}"))

        s_entry.bind("<KeyRelease>", refresh_pos_products)
        s_entry.bind("<Return>", refresh_pos_products)

        right = tk.Frame(main_grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=10)
        right.grid(row=0, column=1, padx=(6, 0), sticky="nsew")

        with self.db.connect() as conn:
            cust_rows = conn.execute("SELECT customer_id, full_name, phone FROM Customers ORDER BY id ASC").fetchall()
        cust_labels = [f"{c['customer_id']} - {c['full_name']} ({c['phone'] or ''})" for c in cust_rows]
        cust_var = tk.StringVar(value=cust_labels[0] if cust_labels else "CUST-2001 - Walk-in Customer")

        top_c = tk.Frame(right, bg=self.COLORS["card"])
        top_c.pack(fill="x", pady=(0, 6))
        tk.Label(top_c, text="Customer:", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Combobox(top_c, textvariable=cust_var, values=cust_labels, state="readonly").pack(side="left", fill="x", expand=True, padx=(6, 0))

        cart_cols = ("Product", "Price", "Qty", "Total")
        cart_tree = ttk.Treeview(right, columns=cart_cols, show="headings", height=9)
        for col, w in [("Product", 190), ("Price", 80), ("Qty", 65), ("Total", 90)]:
            cart_tree.heading(col, text=col)
            cart_tree.column(col, width=w, anchor="center" if col != "Product" else "w")
        cart_tree.pack(fill="both", expand=True)

        disc_var = tk.StringVar(value=f"{default_disc:.2f}")
        vat_var = tk.StringVar(value=f"{default_vat:.2f}")
        paid_var = tk.StringVar(value="0.00")

        subtotal_lbl = tk.Label(right, text=f"Subtotal: {curr} 0.00", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold"))
        grand_lbl = tk.Label(right, text=f"Grand Total: {curr} 0.00", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 13, "bold"))
        change_lbl = tk.Label(right, text=f"Change: {curr} 0.00", bg=self.COLORS["card"], fg=self.COLORS["success"], font=("Segoe UI", 10, "bold"))

        def recalculate(*_):
            subtotal = sum(item["price"] * item["qty"] for item in cart)
            try:
                disc = max(0.0, float(disc_var.get() or 0))
            except ValueError:
                disc = 0.0
            try:
                vat_pct = max(0.0, float(vat_var.get() or 0))
            except ValueError:
                vat_pct = 0.0
            taxable = max(0.0, subtotal - disc)
            vat_amt = taxable * (vat_pct / 100.0)
            grand = taxable + vat_amt
            try:
                paid = float(paid_var.get() or 0)
            except ValueError:
                paid = 0.0
            change = paid - grand
            subtotal_lbl.config(text=f"Subtotal: {curr} {subtotal:,.2f}")
            grand_lbl.config(text=f"Grand Total: {curr} {grand:,.2f}")
            change_lbl.config(text=f"Change: {curr} {change:,.2f}", fg=self.COLORS["danger"] if change < 0 else self.COLORS["success"])
            return subtotal, disc, vat_amt, grand, paid, change

        def refresh_cart():
            cart_tree.delete(*cart_tree.get_children())
            for idx, item in enumerate(cart):
                cart_tree.insert("", "end", iid=str(idx), values=(item["name"], f"{item['price']:.2f}", f"{item['qty']:g}", f"{item['price'] * item['qty']:.2f}"))
            recalculate()

        def add_to_cart(p_dict=None):
            if p_dict is None:
                sel = prod_tree.selection()
                if not sel:
                    messagebox.showwarning("Select Product", "Select a product from the list.")
                    return
                with self.db.connect() as conn:
                    row = conn.execute("SELECT * FROM Products WHERE product_id = ?", (sel[0],)).fetchone()
                if not row:
                    return
                p_dict = dict(row)

            avail = float(p_dict["quantity"])
            if avail <= 0:
                messagebox.showerror("Out of Stock", f"{p_dict['name']} is currently out of stock.")
                return

            for item in cart:
                if item["product_id"] == p_dict["product_id"]:
                    if item["qty"] + 1 > avail:
                        messagebox.showwarning("Stock Limit", f"Only {avail:g} {p_dict['unit']} available in stock.")
                        return
                    item["qty"] += 1
                    refresh_cart()
                    return

            cart.append({
                "product_id": p_dict["product_id"],
                "name": p_dict["name"],
                "price": self._effective_price(p_dict),
                "purchase_price": float(p_dict["purchase_price"]),
                "qty": 1.0,
                "max_qty": avail,
            })
            refresh_cart()

        def change_qty(delta: float):
            sel = cart_tree.selection()
            if not sel:
                return
            idx = int(sel[0])
            item = cart[idx]
            new_q = item["qty"] + delta
            if new_q <= 0:
                cart.pop(idx)
            elif new_q > item["max_qty"]:
                messagebox.showwarning("Stock Limit", f"Max available stock is {item['max_qty']:g}.")
                return
            else:
                item["qty"] = new_q
            refresh_cart()

        def remove_cart_item():
            sel = cart_tree.selection()
            if not sel:
                return
            cart.pop(int(sel[0]))
            refresh_cart()

        prod_tree.bind("<Double-1>", lambda e: add_to_cart())
        self.make_button(left, "+ Add Selected to Cart", lambda: add_to_cart(), pady=6).pack(fill="x", pady=(6, 0))

        qty_btns = tk.Frame(right, bg=self.COLORS["card"])
        qty_btns.pack(fill="x", pady=5)
        self.make_button(qty_btns, "+ Qty", lambda: change_qty(1), padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 4))
        self.make_button(qty_btns, "- Qty", lambda: change_qty(-1), bg="#EF6C00", padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 4))
        self.make_button(qty_btns, "Remove", remove_cart_item, bg=self.COLORS["danger"], padx=10, pady=3, font=("Segoe UI", 9, "bold")).pack(side="left")

        calc_grid = tk.Frame(right, bg=self.COLORS["accent_soft"], padx=10, pady=8)
        calc_grid.pack(fill="x", pady=4)

        subtotal_lbl.pack(in_=calc_grid, anchor="w")

        row_dv = tk.Frame(calc_grid, bg=self.COLORS["accent_soft"])
        row_dv.pack(fill="x", pady=3)
        tk.Label(row_dv, text=f"Discount ({curr}):", bg=self.COLORS["accent_soft"], font=("Segoe UI", 9, "bold")).pack(side="left")
        d_ent = ttk.Entry(row_dv, textvariable=disc_var, width=10)
        d_ent.pack(side="left", padx=(4, 12))
        tk.Label(row_dv, text="VAT (%):", bg=self.COLORS["accent_soft"], font=("Segoe UI", 9, "bold")).pack(side="left")
        v_ent = ttk.Entry(row_dv, textvariable=vat_var, width=8)
        v_ent.pack(side="left", padx=4)

        grand_lbl.pack(in_=calc_grid, anchor="w", pady=(2, 2))

        row_p = tk.Frame(calc_grid, bg=self.COLORS["accent_soft"])
        row_p.pack(fill="x", pady=2)
        tk.Label(row_p, text=f"Cash Paid ({curr}):", bg=self.COLORS["accent_soft"], font=("Segoe UI", 9, "bold")).pack(side="left")
        p_ent = ttk.Entry(row_p, textvariable=paid_var, width=12)
        p_ent.pack(side="left", padx=6)
        change_lbl.pack(in_=row_p, side="right")

        for ent in (d_ent, v_ent, p_ent):
            ent.bind("<KeyRelease>", recalculate)

        def complete_sale():
            if not cart:
                messagebox.showwarning("Empty Cart", "Please add at least one product to the cart.")
                return
            subtotal, disc, vat_amt, grand, paid, change = recalculate()
            if paid < grand:
                messagebox.showerror("Payment Error", "Cash paid is less than the Grand Total.")
                return

            c_sel = cust_var.get()
            c_id = c_sel.split(" - ", 1)[0] if " - " in c_sel else "CUST-2001"
            c_name = c_sel.split(" - ", 1)[1].split(" (")[0] if " - " in c_sel else "Walk-in Customer"
            inv_no = self.next_code("Sales", "invoice_no", "INV", 10001)
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            try:
                with self.db.connect() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        INSERT INTO Sales (
                            invoice_no, customer_id, customer_name, subtotal, discount,
                            vat, grand_total, paid_amount, change_amount, payment_method, sale_date
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Cash', ?)
                        """,
                        (inv_no, c_id, c_name, subtotal, disc, vat_amt, grand, paid, max(0.0, change), now_str),
                    )
                    sale_id = cur.lastrowid

                    for item in cart:
                        line_tot = item["price"] * item["qty"]
                        cur.execute(
                            """
                            INSERT INTO SaleItems (sale_id, product_id, product_name, unit_price, purchase_cost, quantity, line_total)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (sale_id, item["product_id"], item["name"], item["price"], item["purchase_price"], item["qty"], line_tot),
                        )
                        cur.execute(
                            "UPDATE Products SET quantity = quantity - ? WHERE product_id = ?",
                            (item["qty"], item["product_id"]),
                        )
                        rem_stock = cur.execute("SELECT quantity FROM Products WHERE product_id = ?", (item["product_id"],)).fetchone()[0]
                        cur.execute(
                            """
                            INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at)
                            VALUES (?, ?, 'Sale', ?, ?, ?, ?)
                            """,
                            (item["product_id"], item["name"], -item["qty"], rem_stock, f"Invoice {inv_no}", now_str),
                        )

                    cur.execute(
                        "UPDATE Customers SET total_purchase = total_purchase + ? WHERE customer_id = ?",
                        (grand, c_id),
                    )

                receipt_data = {
                    "invoice_no": inv_no,
                    "date": now_str,
                    "customer": c_name,
                    "items": list(cart),
                    "subtotal": subtotal,
                    "discount": disc,
                    "vat": vat_amt,
                    "grand_total": grand,
                    "paid": paid,
                    "change": max(0.0, change),
                }
                cart.clear()
                refresh_cart()
                refresh_pos_products()
                self.show_receipt_window(receipt_data)
            except sqlite3.Error as e:
                messagebox.showerror("Sale Error", f"Transaction failed:\n{e}")

        self.make_button(right, "✅ Complete Sale & Print Receipt", complete_sale, bg=self.COLORS["primary"], pady=9, font=("Segoe UI", 11, "bold")).pack(fill="x", pady=(6, 0))
        refresh_pos_products()

    def show_receipt_window(self, data: dict):
        settings = self.get_settings()
        curr = settings["currency"]

        win = tk.Toplevel(self)
        win.title(f"Money Receipt - {data['invoice_no']}")
        win.geometry("430x540")
        win.configure(bg="#FFFFFF")
        win.transient(self)

        lines = [
            "=" * 46,
            settings["shop_name"].center(46),
            (settings["address"] or "").center(46),
            f"Tel: {settings['phone'] or ''}".center(46),
            "=" * 46,
            f"Invoice : {data['invoice_no']}",
            f"Date    : {data['date']}",
            f"Customer: {data['customer']}",
            "-" * 46,
            f"{'Item':<20}{'Qty':>6}{'Price':>9}{'Total':>11}",
            "-" * 46,
        ]
        for it in data["items"]:
            nm = it["name"][:19]
            lines.append(f"{nm:<20}{it['qty']:>6g}{it['price']:>9.2f}{it['price'] * it['qty']:>11.2f}")
        lines.extend([
            "-" * 46,
            f"{'Subtotal:':<34}{curr} {data['subtotal']:>8.2f}",
            f"{'Discount:':<34}{curr} {data['discount']:>8.2f}",
            f"{'VAT:':<34}{curr} {data['vat']:>8.2f}",
            "=" * 46,
            f"{'GRAND TOTAL:':<34}{curr} {data['grand_total']:>8.2f}",
            f"{'Cash Paid:':<34}{curr} {data['paid']:>8.2f}",
            f"{'Change:':<34}{curr} {data['change']:>8.2f}",
            "=" * 46,
            "Thank you for shopping with us!".center(46),
        ])
        receipt_text = "\n".join(lines)

        txt = tk.Text(win, font=("Consolas", 9), bg="#FFFFFF", fg="#111111", padx=12, pady=12)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", receipt_text)
        txt.config(state="disabled")

        def print_receipt():
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt", mode="w", encoding="utf-8")
            tmp.write(receipt_text)
            tmp.close()
            try:
                if sys.platform.startswith("win"):
                    os.startfile(tmp.name, "print")
                else:
                    subprocess.run(["lp", tmp.name], check=False)
                messagebox.showinfo("Print Sent", f"Receipt sent to printer.\nSaved copy: {tmp.name}", parent=win)
            except Exception as e:
                messagebox.showinfo("Receipt Saved", f"Receipt saved to:\n{tmp.name}\n({e})", parent=win)

        self.make_button(win, "🖨️ Print Receipt", print_receipt, pady=8).pack(fill="x", padx=12, pady=(0, 12))

    # =========================================================================
    # 7. CUSTOMER MANAGEMENT
    # =========================================================================
    def render_customers(self, parent):
        curr = self.get_settings()["currency"]
        tk.Label(parent, text="Customer Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        bar = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        bar.pack(fill="x", pady=(0, 8))

        search_var = tk.StringVar()
        tk.Label(bar, text="Search:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        s_ent = ttk.Entry(bar, textvariable=search_var, width=28)
        s_ent.pack(side="left", padx=6)

        cols = ("ID", "Full Name", "Phone", "Email", "Address", "Total Purchase")
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=15)
        for c, w in [("ID", 95), ("Full Name", 170), ("Phone", 130), ("Email", 170), ("Address", 230), ("Total Purchase", 120)]:
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c in ("ID", "Phone", "Total Purchase") else "w")
        tree.pack(fill="both", expand=True)

        def load_customers(*_):
            q = search_var.get().strip().lower()
            tree.delete(*tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Customers ORDER BY id DESC").fetchall()
            for r in rows:
                if not q or q in r["full_name"].lower() or q in (r["phone"] or "").lower() or q in r["customer_id"].lower():
                    tree.insert("", "end", iid=str(r["id"]), values=(r["customer_id"], r["full_name"], r["phone"] or "-", r["email"] or "-", r["address"] or "-", f"{curr} {r['total_purchase']:,.2f}"))

        s_ent.bind("<KeyRelease>", load_customers)

        def open_cust_form(cust_id=None):
            win = tk.Toplevel(self)
            win.title("Add Customer" if cust_id is None else "Edit Customer")
            win.geometry("420x360")
            win.configure(bg=self.COLORS["card"])
            win.transient(self)
            win.grab_set()

            ex = None
            if cust_id is not None:
                with self.db.connect() as conn:
                    ex = conn.execute("SELECT * FROM Customers WHERE id = ?", (cust_id,)).fetchone()

            id_v = tk.StringVar(value=ex["customer_id"] if ex else self.next_code("Customers", "customer_id", "CUST", 2001))
            name_v = tk.StringVar(value=ex["full_name"] if ex else "")
            ph_v = tk.StringVar(value=ex["phone"] if ex else "")
            em_v = tk.StringVar(value=ex["email"] if ex else "")
            ad_v = tk.StringVar(value=ex["address"] if ex else "")

            f = tk.Frame(win, bg=self.COLORS["card"], padx=20, pady=16)
            f.pack(fill="both", expand=True)
            for lbl, var in [("Customer ID", id_v), ("Full Name *", name_v), ("Phone Number", ph_v), ("Email", em_v), ("Address", ad_v)]:
                tk.Label(f, text=lbl, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
                ttk.Entry(f, textvariable=var).pack(fill="x", pady=(2, 8))

            def save_c():
                if not name_v.get().strip():
                    messagebox.showwarning("Required", "Full name is required.", parent=win)
                    return
                try:
                    with self.db.connect() as conn:
                        if ex is None:
                            conn.execute(
                                "INSERT INTO Customers (customer_id, full_name, phone, email, address) VALUES (?, ?, ?, ?, ?)",
                                (id_v.get().strip(), name_v.get().strip(), ph_v.get().strip(), em_v.get().strip(), ad_v.get().strip()),
                            )
                        else:
                            conn.execute(
                                "UPDATE Customers SET full_name=?, phone=?, email=?, address=? WHERE id=?",
                                (name_v.get().strip(), ph_v.get().strip(), em_v.get().strip(), ad_v.get().strip(), cust_id),
                            )
                    win.destroy()
                    load_customers()
                except sqlite3.Error as e:
                    messagebox.showerror("Error", str(e), parent=win)

            self.make_button(f, "Save Customer", save_c, pady=7).pack(fill="x", pady=(8, 0))

        def del_cust():
            sel = tree.selection()
            if not sel:
                return
            if messagebox.askyesno("Confirm", "Delete selected customer?"):
                with self.db.connect() as conn:
                    conn.execute("DELETE FROM Customers WHERE id = ?", (int(sel[0]),))
                load_customers()

        def view_history():
            sel = tree.selection()
            if not sel:
                messagebox.showinfo("Select Customer", "Select a customer to view purchase history.")
                return
            with self.db.connect() as conn:
                c = conn.execute("SELECT * FROM Customers WHERE id = ?", (int(sel[0]),)).fetchone()
                sales = conn.execute("SELECT invoice_no, grand_total, sale_date FROM Sales WHERE customer_id = ? ORDER BY id DESC", (c["customer_id"],)).fetchall()
            hw = tk.Toplevel(self)
            hw.title(f"Purchase History - {c['full_name']}")
            hw.geometry("460x320")
            hw.configure(bg=self.COLORS["card"])
            tk.Label(hw, text=f"{c['full_name']} | Total: {curr} {c['total_purchase']:,.2f}", bg=self.COLORS["card"], font=("Segoe UI", 11, "bold"), fg=self.COLORS["primary"]).pack(pady=10)
            ht = ttk.Treeview(hw, columns=("Invoice", "Amount", "Date"), show="headings")
            for col in ("Invoice", "Amount", "Date"):
                ht.heading(col, text=col)
            for s in sales:
                ht.insert("", "end", values=(s["invoice_no"], f"{curr} {s['grand_total']:,.2f}", s["sale_date"]))
            ht.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.make_button(bar, "+ Add Customer", lambda: open_cust_form(None), padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Edit", lambda: open_cust_form(int(tree.selection()[0])) if tree.selection() else None, bg="#0277BD", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Delete", del_cust, bg=self.COLORS["danger"], padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "History", view_history, bg="#558B2F", padx=10, pady=4).pack(side="right")

        load_customers()

    # =========================================================================
    # 8. SUPPLIER MANAGEMENT
    # =========================================================================
    def render_suppliers(self, parent):
        curr = self.get_settings()["currency"]
        tk.Label(parent, text="Supplier Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        bar = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        bar.pack(fill="x", pady=(0, 8))

        cols = ("ID", "Supplier Name", "Contact", "Phone", "Email", "Address", "Total Purchased")
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=15)
        for c, w in [("ID", 90), ("Supplier Name", 170), ("Contact", 130), ("Phone", 125), ("Email", 150), ("Address", 190), ("Total Purchased", 120)]:
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c in ("ID", "Phone", "Total Purchased") else "w")
        tree.pack(fill="both", expand=True)

        def load_suppliers():
            tree.delete(*tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Suppliers ORDER BY id DESC").fetchall()
            for r in rows:
                tree.insert("", "end", iid=str(r["id"]), values=(r["supplier_id"], r["name"], r["contact_person"] or "-", r["phone"] or "-", r["email"] or "-", r["address"] or "-", f"{curr} {r['total_purchased']:,.2f}"))

        def open_sup_form(sup_id=None):
            win = tk.Toplevel(self)
            win.title("Add Supplier" if sup_id is None else "Edit Supplier")
            win.geometry("420x400")
            win.configure(bg=self.COLORS["card"])
            win.transient(self)
            win.grab_set()

            ex = None
            if sup_id is not None:
                with self.db.connect() as conn:
                    ex = conn.execute("SELECT * FROM Suppliers WHERE id = ?", (sup_id,)).fetchone()

            id_v = tk.StringVar(value=ex["supplier_id"] if ex else self.next_code("Suppliers", "supplier_id", "SUP", 3001))
            nm_v = tk.StringVar(value=ex["name"] if ex else "")
            cp_v = tk.StringVar(value=ex["contact_person"] if ex else "")
            ph_v = tk.StringVar(value=ex["phone"] if ex else "")
            em_v = tk.StringVar(value=ex["email"] if ex else "")
            ad_v = tk.StringVar(value=ex["address"] if ex else "")

            f = tk.Frame(win, bg=self.COLORS["card"], padx=20, pady=14)
            f.pack(fill="both", expand=True)
            for lbl, var in [("Supplier ID", id_v), ("Supplier Name *", nm_v), ("Contact Person", cp_v), ("Phone", ph_v), ("Email", em_v), ("Address", ad_v)]:
                tk.Label(f, text=lbl, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
                ttk.Entry(f, textvariable=var).pack(fill="x", pady=(2, 7))

            def save_s():
                if not nm_v.get().strip():
                    messagebox.showwarning("Required", "Supplier name is required.", parent=win)
                    return
                try:
                    with self.db.connect() as conn:
                        if ex is None:
                            conn.execute(
                                "INSERT INTO Suppliers (supplier_id, name, contact_person, phone, email, address) VALUES (?, ?, ?, ?, ?, ?)",
                                (id_v.get().strip(), nm_v.get().strip(), cp_v.get().strip(), ph_v.get().strip(), em_v.get().strip(), ad_v.get().strip()),
                            )
                        else:
                            conn.execute(
                                "UPDATE Suppliers SET name=?, contact_person=?, phone=?, email=?, address=? WHERE id=?",
                                (nm_v.get().strip(), cp_v.get().strip(), ph_v.get().strip(), em_v.get().strip(), ad_v.get().strip(), sup_id),
                            )
                    win.destroy()
                    load_suppliers()
                except sqlite3.Error as e:
                    messagebox.showerror("Error", str(e), parent=win)

            self.make_button(f, "Save Supplier", save_s, pady=7).pack(fill="x", pady=(8, 0))

        def del_sup():
            sel = tree.selection()
            if not sel:
                return
            if messagebox.askyesno("Confirm", "Delete selected supplier?"):
                with self.db.connect() as conn:
                    conn.execute("DELETE FROM Suppliers WHERE id = ?", (int(sel[0]),))
                load_suppliers()

        def view_sup_history():
            sel = tree.selection()
            if not sel:
                return
            with self.db.connect() as conn:
                s = conn.execute("SELECT * FROM Suppliers WHERE id = ?", (int(sel[0]),)).fetchone()
                pur = conn.execute("SELECT purchase_no, total_amount, purchase_date FROM Purchases WHERE supplier_id = ? ORDER BY id DESC", (s["supplier_id"],)).fetchall()
            hw = tk.Toplevel(self)
            hw.title(f"Purchase History - {s['name']}")
            hw.geometry("460x300")
            hw.configure(bg=self.COLORS["card"])
            tk.Label(hw, text=f"{s['name']} | Total: {curr} {s['total_purchased']:,.2f}", bg=self.COLORS["card"], font=("Segoe UI", 11, "bold"), fg=self.COLORS["primary"]).pack(pady=10)
            pt = ttk.Treeview(hw, columns=("Purchase No", "Amount", "Date"), show="headings")
            for c in ("Purchase No", "Amount", "Date"):
                pt.heading(c, text=c)
            for row in pur:
                pt.insert("", "end", values=(row["purchase_no"], f"{curr} {row['total_amount']:,.2f}", row["purchase_date"]))
            pt.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.make_button(bar, "+ Add Supplier", lambda: open_sup_form(None), padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Edit", lambda: open_sup_form(int(tree.selection()[0])) if tree.selection() else None, bg="#0277BD", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Delete", del_sup, bg=self.COLORS["danger"], padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "History", view_sup_history, bg="#558B2F", padx=10, pady=4).pack(side="right")

        load_suppliers()

    # =========================================================================
    # 9. PURCHASE MANAGEMENT
    # =========================================================================
    def render_purchases(self, parent):
        curr = self.get_settings()["currency"]
        tk.Label(parent, text="Purchase Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        grid = tk.Frame(parent, bg=self.COLORS["bg"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        left = tk.Frame(grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=10)
        left.grid(row=0, column=0, padx=(0, 6), sticky="nsew")

        with self.db.connect() as conn:
            sups = conn.execute("SELECT supplier_id, name FROM Suppliers ORDER BY name").fetchall()
            prods = conn.execute("SELECT product_id, name, purchase_price, unit FROM Products ORDER BY name").fetchall()

        sup_list = [f"{s['supplier_id']} - {s['name']}" for s in sups]
        prod_list = [f"{p['product_id']} - {p['name']} ({p['unit']})" for p in prods]
        prod_map = {f"{p['product_id']} - {p['name']} ({p['unit']})": dict(p) for p in prods}

        sup_var = tk.StringVar(value=sup_list[0] if sup_list else "")
        p_var = tk.StringVar(value=prod_list[0] if prod_list else "")
        p_qty_var = tk.StringVar(value="10")
        p_price_var = tk.StringVar(value=str(prods[0]["purchase_price"]) if prods else "0")
        p_date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))

        def on_prod_change(event=None):
            info = prod_map.get(p_var.get())
            if info:
                p_price_var.set(str(info["purchase_price"]))

        tk.Label(left, text="New Purchase Invoice", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))

        r1 = tk.Frame(left, bg=self.COLORS["card"])
        r1.pack(fill="x", pady=3)
        tk.Label(r1, text="Supplier:", width=10, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left")
        ttk.Combobox(r1, textvariable=sup_var, values=sup_list, state="readonly").pack(side="left", fill="x", expand=True)

        r2 = tk.Frame(left, bg=self.COLORS["card"])
        r2.pack(fill="x", pady=3)
        tk.Label(r2, text="Date:", width=10, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left")
        ttk.Entry(r2, textvariable=p_date_var).pack(side="left", fill="x", expand=True)

        r3 = tk.Frame(left, bg=self.COLORS["card"])
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Product:", width=10, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left")
        p_combo = ttk.Combobox(r3, textvariable=p_var, values=prod_list, state="readonly")
        p_combo.pack(side="left", fill="x", expand=True)
        p_combo.bind("<<ComboboxSelected>>", on_prod_change)

        r4 = tk.Frame(left, bg=self.COLORS["card"])
        r4.pack(fill="x", pady=3)
        tk.Label(r4, text="Qty:", width=6, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Entry(r4, textvariable=p_qty_var, width=8).pack(side="left", padx=(0, 8))
        tk.Label(r4, text="Buy Price:", width=8, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Entry(r4, textvariable=p_price_var, width=10).pack(side="left", padx=(0, 8))

        p_items = []
        p_tree = ttk.Treeview(left, columns=("Product", "Qty", "Price", "Total"), show="headings", height=7)
        for c, w in [("Product", 160), ("Qty", 60), ("Price", 75), ("Total", 85)]:
            p_tree.heading(c, text=c)
            p_tree.column(c, width=w, anchor="center" if c != "Product" else "w")
        p_tree.pack(fill="both", expand=True, pady=6)

        tot_p_lbl = tk.Label(left, text=f"Total Purchase: {curr} 0.00", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 11, "bold"))
        tot_p_lbl.pack(anchor="w")

        def add_p_item():
            info = prod_map.get(p_var.get())
            if not info:
                return
            try:
                q = float(p_qty_var.get())
                pr = float(p_price_var.get())
                if q <= 0 or pr < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Input", "Enter positive quantity and valid price.")
                return
            p_items.append({"product_id": info["product_id"], "name": info["name"], "qty": q, "price": pr, "total": q * pr})
            p_tree.insert("", "end", values=(info["name"], f"{q:g}", f"{pr:.2f}", f"{q * pr:.2f}"))
            tot_p_lbl.config(text=f"Total Purchase: {curr} {sum(x['total'] for x in p_items):,.2f}")

        self.make_button(r4, "+ Add", add_p_item, padx=8, pady=2, font=("Segoe UI", 8, "bold")).pack(side="left")

        right = tk.Frame(grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=10)
        right.grid(row=0, column=1, padx=(6, 0), sticky="nsew")
        tk.Label(right, text="Purchase History", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))

        hist_tree = ttk.Treeview(right, columns=("Pur No", "Supplier", "Total", "Date"), show="headings", height=14)
        for c, w in [("Pur No", 100), ("Supplier", 160), ("Total", 95), ("Date", 100)]:
            hist_tree.heading(c, text=c)
            hist_tree.column(c, width=w, anchor="center" if c != "Supplier" else "w")
        hist_tree.pack(fill="both", expand=True)

        def load_pur_history():
            hist_tree.delete(*hist_tree.get_children())
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Purchases ORDER BY id DESC").fetchall()
            for r in rows:
                hist_tree.insert("", "end", values=(r["purchase_no"], r["supplier_name"] or "-", f"{curr} {r['total_amount']:,.2f}", r["purchase_date"]))

        def save_purchase():
            if not p_items:
                messagebox.showwarning("Empty", "Add at least one product to purchase.")
                return
            s_val = sup_var.get()
            s_id = s_val.split(" - ", 1)[0] if " - " in s_val else ""
            s_name = s_val.split(" - ", 1)[1] if " - " in s_val else "General Supplier"
            p_no = self.next_code("Purchases", "purchase_no", "PUR", 6001)
            total_amt = sum(x["total"] for x in p_items)
            dt_str = p_date_var.get().strip() or datetime.now().strftime("%Y-%m-%d")
            now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            try:
                with self.db.connect() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "INSERT INTO Purchases (purchase_no, supplier_id, supplier_name, total_amount, purchase_date) VALUES (?, ?, ?, ?, ?)",
                        (p_no, s_id, s_name, total_amt, dt_str),
                    )
                    pur_id = cur.lastrowid
                    for it in p_items:
                        cur.execute(
                            "INSERT INTO PurchaseItems (purchase_id, product_id, product_name, quantity, purchase_price, line_total) VALUES (?, ?, ?, ?, ?, ?)",
                            (pur_id, it["product_id"], it["name"], it["qty"], it["price"], it["total"]),
                        )
                        cur.execute(
                            "UPDATE Products SET quantity = quantity + ?, purchase_price = ? WHERE product_id = ?",
                            (it["qty"], it["price"], it["product_id"]),
                        )
                        new_q = cur.execute("SELECT quantity FROM Products WHERE product_id = ?", (it["product_id"],)).fetchone()[0]
                        cur.execute(
                            "INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at) VALUES (?, ?, 'Purchase', ?, ?, ?, ?)",
                            (it["product_id"], it["name"], it["qty"], new_q, f"Purchase {p_no}", now_ts),
                        )
                    if s_id:
                        cur.execute("UPDATE Suppliers SET total_purchased = total_purchased + ? WHERE supplier_id = ?", (total_amt, s_id))

                messagebox.showinfo("Success", f"Purchase {p_no} recorded and stock updated.")
                p_items.clear()
                p_tree.delete(*p_tree.get_children())
                tot_p_lbl.config(text=f"Total Purchase: {curr} 0.00")
                load_pur_history()
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e))

        self.make_button(left, "💾 Save Purchase & Update Stock", save_purchase, bg=self.COLORS["primary"], pady=8).pack(fill="x", pady=(8, 0))
        load_pur_history()

    # =========================================================================
    # 10. INVENTORY MANAGEMENT
    # =========================================================================
    def render_inventory(self, parent):
        low_limit = int(self.get_settings()["low_stock_limit"] or 10)
        tk.Label(parent, text="Inventory Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        ctrl = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        ctrl.pack(fill="x", pady=(0, 8))

        filter_var = tk.StringVar(value="All")
        for lbl, val in [("All Stock", "All"), ("Low Stock", "Low"), ("Out of Stock", "Out"), ("Expiring Soon (7d)", "Expiry")]:
            self.make_button(
                ctrl,
                lbl,
                lambda v=val: (filter_var.set(v), refresh_inv()),
                bg=self.COLORS["accent"] if val != "All" else self.COLORS["primary_light"],
                padx=10,
                pady=4,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", padx=(0, 6))

        cols = ("Prod ID", "Product", "Category", "Stock", "Unit", "Expiry", "Status")
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=11)
        for c, w in [("Prod ID", 90), ("Product", 180), ("Category", 125), ("Stock", 80), ("Unit", 70), ("Expiry", 100), ("Status", 120)]:
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c not in ("Product", "Category") else "w")
        tree.pack(fill="both", expand=True)

        tk.Label(parent, text="Stock History Log", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(8, 4))
        hist_tree = ttk.Treeview(parent, columns=("Date", "Product", "Type", "Change", "New Stock", "Note"), show="headings", height=6)
        for c, w in [("Date", 130), ("Product", 160), ("Type", 100), ("Change", 85), ("New Stock", 90), ("Note", 180)]:
            hist_tree.heading(c, text=c)
            hist_tree.column(c, width=w, anchor="center" if c in ("Type", "Change", "New Stock") else "w")
        hist_tree.pack(fill="both", expand=True)

        def refresh_inv():
            mode = filter_var.get()
            tree.delete(*tree.get_children())
            today_d = datetime.now().date()
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Products ORDER BY quantity ASC").fetchall()
                h_rows = conn.execute("SELECT * FROM StockHistory ORDER BY id DESC LIMIT 40").fetchall()

            for r in rows:
                q = float(r["quantity"])
                exp_str = r["expiry_date"] or ""
                exp_soon = False
                if exp_str:
                    try:
                        exp_d = datetime.strptime(exp_str, "%Y-%m-%d").date()
                        exp_soon = (exp_d - today_d).days <= 7
                    except ValueError:
                        pass

                if q <= 0:
                    status = "Out of Stock"
                elif q <= low_limit:
                    status = "Low Stock"
                else:
                    status = "Available"
                if exp_soon:
                    status += " / Expiring"

                if mode == "Low" and not (0 < q <= low_limit):
                    continue
                if mode == "Out" and q > 0:
                    continue
                if mode == "Expiry" and not exp_soon:
                    continue

                tree.insert("", "end", iid=r["product_id"], values=(r["product_id"], r["name"], r["category"], f"{q:g}", r["unit"], exp_str or "-", status))

            hist_tree.delete(*hist_tree.get_children())
            for h in h_rows:
                hist_tree.insert("", "end", values=(h["created_at"], h["product_name"], h["change_type"], f"{h['quantity_change']:+g}", f"{h['new_stock']:g}", h["note"] or ""))

        def adjust_stock():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Select Product", "Select a product to adjust stock.")
                return
            pid = sel[0]
            win = tk.Toplevel(self)
            win.title("Stock Adjustment")
            win.geometry("340x220")
            win.configure(bg=self.COLORS["card"])
            win.transient(self)
            win.grab_set()

            delta_var = tk.StringVar(value="0")
            note_var = tk.StringVar(value="Manual stock count adjustment")

            tk.Label(win, text=f"Adjust Stock ({pid})", bg=self.COLORS["card"], font=("Segoe UI", 12, "bold"), fg=self.COLORS["primary"]).pack(pady=10)
            f = tk.Frame(win, bg=self.COLORS["card"], padx=20)
            f.pack(fill="both", expand=True)
            tk.Label(f, text="Quantity Change (e.g. +15 or -5):", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
            ttk.Entry(f, textvariable=delta_var).pack(fill="x", pady=(2, 8))
            tk.Label(f, text="Reason / Note:", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
            ttk.Entry(f, textvariable=note_var).pack(fill="x", pady=(2, 10))

            def apply_adj():
                try:
                    chg = float(delta_var.get())
                except ValueError:
                    messagebox.showerror("Invalid", "Enter a valid number.", parent=win)
                    return
                with self.db.connect() as conn:
                    p = conn.execute("SELECT name, quantity FROM Products WHERE product_id = ?", (pid,)).fetchone()
                    new_q = max(0.0, float(p["quantity"]) + chg)
                    conn.execute("UPDATE Products SET quantity = ? WHERE product_id = ?", (new_q, pid))
                    conn.execute(
                        "INSERT INTO StockHistory (product_id, product_name, change_type, quantity_change, new_stock, note, created_at) VALUES (?, ?, 'Adjustment', ?, ?, ?, ?)",
                        (pid, p["name"], chg, new_q, note_var.get().strip(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                    )
                win.destroy()
                refresh_inv()

            self.make_button(f, "Apply Adjustment", apply_adj, pady=6).pack(fill="x")

        self.make_button(ctrl, "Adjust Stock", adjust_stock, bg="#0277BD", padx=10, pady=4).pack(side="right")
        refresh_inv()

    # =========================================================================
    # 11. EXPENSE MANAGEMENT
    # =========================================================================
    def render_expenses(self, parent):
        curr = self.get_settings()["currency"]
        tk.Label(parent, text="Expense Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        grid = tk.Frame(parent, bg=self.COLORS["bg"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=2)

        form = tk.Frame(grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=14, pady=12)
        form.grid(row=0, column=0, padx=(0, 6), sticky="nsew")

        cat_v = tk.StringVar(value="Utility Bill")
        amt_v = tk.StringVar()
        dt_v = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        desc_v = tk.StringVar()
        sel_exp_id = [None]

        tk.Label(form, text="Add / Edit Expense", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 8))
        for lbl, wdg in [
            ("Category", ttk.Combobox(form, textvariable=cat_v, values=["Utility Bill", "Shop Rent", "Staff Salary", "Transport", "Packaging", "Maintenance", "Other"])),
            (f"Amount ({curr}) *", ttk.Entry(form, textvariable=amt_v)),
            ("Date (YYYY-MM-DD)", ttk.Entry(form, textvariable=dt_v)),
            ("Description", ttk.Entry(form, textvariable=desc_v)),
        ]:
            tk.Label(form, text=lbl, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(anchor="w")
            wdg.pack(fill="x", pady=(2, 8))

        right = tk.Frame(grid, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=10)
        right.grid(row=0, column=1, padx=(6, 0), sticky="nsew")

        sum_lbl = tk.Label(right, text="", bg=self.COLORS["card"], fg=self.COLORS["primary"], font=("Segoe UI", 10, "bold"))
        sum_lbl.pack(anchor="w", pady=(0, 6))

        tree = ttk.Treeview(right, columns=("ID", "Category", "Amount", "Date", "Description"), show="headings", height=15)
        for c, w in [("ID", 85), ("Category", 120), ("Amount", 95), ("Date", 95), ("Description", 200)]:
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c in ("ID", "Amount", "Date") else "w")
        tree.pack(fill="both", expand=True)

        def load_expenses():
            sel_exp_id[0] = None
            amt_v.set("")
            desc_v.set("")
            tree.delete(*tree.get_children())
            today_s = datetime.now().strftime("%Y-%m-%d")
            month_s = datetime.now().strftime("%Y-%m")
            d_tot = 0.0
            m_tot = 0.0
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM Expenses ORDER BY id DESC").fetchall()
            for r in rows:
                a = float(r["amount"])
                if r["expense_date"] == today_s:
                    d_tot += a
                if str(r["expense_date"]).startswith(month_s):
                    m_tot += a
                tree.insert("", "end", iid=str(r["id"]), values=(r["expense_id"], r["category"], f"{curr} {a:,.2f}", r["expense_date"], r["description"] or "-"))
            sum_lbl.config(text=f"Today's Expenses: {curr} {d_tot:,.2f}   |   This Month: {curr} {m_tot:,.2f}")

        def on_exp_sel(e=None):
            s = tree.selection()
            if not s:
                return
            eid = int(s[0])
            sel_exp_id[0] = eid
            with self.db.connect() as conn:
                r = conn.execute("SELECT * FROM Expenses WHERE id = ?", (eid,)).fetchone()
            if r:
                cat_v.set(r["category"])
                amt_v.set(str(r["amount"]))
                dt_v.set(r["expense_date"])
                desc_v.set(r["description"] or "")

        tree.bind("<<TreeviewSelect>>", on_exp_sel)

        def save_exp():
            try:
                amt = float(amt_v.get())
                if amt <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Amount", "Enter a valid positive expense amount.")
                return
            try:
                with self.db.connect() as conn:
                    if sel_exp_id[0] is None:
                        eid_code = self.next_code("Expenses", "expense_id", "EXP", 4001)
                        conn.execute(
                            "INSERT INTO Expenses (expense_id, category, amount, expense_date, description) VALUES (?, ?, ?, ?, ?)",
                            (eid_code, cat_v.get().strip(), amt, dt_v.get().strip(), desc_v.get().strip()),
                        )
                    else:
                        conn.execute(
                            "UPDATE Expenses SET category=?, amount=?, expense_date=?, description=? WHERE id=?",
                            (cat_v.get().strip(), amt, dt_v.get().strip(), desc_v.get().strip(), sel_exp_id[0]),
                        )
                load_expenses()
            except sqlite3.Error as e:
                messagebox.showerror("Error", str(e))

        def del_exp():
            if sel_exp_id[0] is None:
                return
            if messagebox.askyesno("Confirm", "Delete selected expense?"):
                with self.db.connect() as conn:
                    conn.execute("DELETE FROM Expenses WHERE id = ?", (sel_exp_id[0],))
                load_expenses()

        btns = tk.Frame(form, bg=self.COLORS["card"])
        btns.pack(fill="x", pady=6)
        self.make_button(btns, "Save", save_exp, padx=12, pady=6).pack(side="left", padx=(0, 6))
        self.make_button(btns, "Delete", del_exp, bg=self.COLORS["danger"], padx=12, pady=6).pack(side="left", padx=(0, 6))
        self.make_button(btns, "Clear", load_expenses, bg="#607D8B", padx=10, pady=6).pack(side="left")

        load_expenses()

    # =========================================================================
    # 12. ORDER MANAGEMENT
    # =========================================================================
    def render_orders(self, parent):
        curr = self.get_settings()["currency"]
        tk.Label(parent, text="Order Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        bar = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        bar.pack(fill="x", pady=(0, 8))

        status_filter = tk.StringVar(value="All")
        tk.Label(bar, text="Filter Status:", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
        st_combo = ttk.Combobox(bar, textvariable=status_filter, values=["All", "Pending", "Processing", "Completed", "Cancelled"], width=15, state="readonly")
        st_combo.pack(side="left", padx=6)

        cols = ("Order ID", "Date", "Customer", "Phone", "Items", "Amount", "Payment", "Status")
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=15)
        for c, w in [("Order ID", 90), ("Date", 115), ("Customer", 130), ("Phone", 115), ("Items", 210), ("Amount", 90), ("Payment", 85), ("Status", 95)]:
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c in ("Order ID", "Amount", "Payment", "Status") else "w")
        tree.pack(fill="both", expand=True)

        def load_orders(*_):
            st = status_filter.get()
            tree.delete(*tree.get_children())
            with self.db.connect() as conn:
                if st and st != "All":
                    rows = conn.execute("SELECT * FROM Orders WHERE order_status = ? ORDER BY id DESC", (st,)).fetchall()
                else:
                    rows = conn.execute("SELECT * FROM Orders ORDER BY id DESC").fetchall()
            for r in rows:
                tree.insert("", "end", iid=str(r["id"]), values=(r["order_id"], r["order_date"], r["customer_name"], r["customer_phone"] or "-", r["items_summary"], f"{curr} {r['total_amount']:,.2f}", r["payment_status"], r["order_status"]))

        st_combo.bind("<<ComboboxSelected>>", load_orders)

        def open_order_form(order_db_id=None):
            win = tk.Toplevel(self)
            win.title("Create New Order" if order_db_id is None else "Edit Order")
            win.geometry("450x460")
            win.configure(bg=self.COLORS["card"])
            win.transient(self)
            win.grab_set()

            ex = None
            if order_db_id is not None:
                with self.db.connect() as conn:
                    ex = conn.execute("SELECT * FROM Orders WHERE id = ?", (order_db_id,)).fetchone()

            oid_v = tk.StringVar(value=ex["order_id"] if ex else self.next_code("Orders", "order_id", "ORD", 5001))
            dt_v = tk.StringVar(value=ex["order_date"] if ex else datetime.now().strftime("%Y-%m-%d %H:%M"))
            cname_v = tk.StringVar(value=ex["customer_name"] if ex else "")
            cph_v = tk.StringVar(value=ex["customer_phone"] if ex else "")
            items_v = tk.StringVar(value=ex["items_summary"] if ex else "")
            amt_v = tk.StringVar(value=str(ex["total_amount"]) if ex else "0.0")
            pay_v = tk.StringVar(value=ex["payment_status"] if ex else "Unpaid")
            ord_st_v = tk.StringVar(value=ex["order_status"] if ex else "Pending")

            f = tk.Frame(win, bg=self.COLORS["card"], padx=20, pady=12)
            f.pack(fill="both", expand=True)

            fields = [
                ("Order ID", ttk.Entry(f, textvariable=oid_v)),
                ("Order Date", ttk.Entry(f, textvariable=dt_v)),
                ("Customer Name *", ttk.Entry(f, textvariable=cname_v)),
                ("Customer Phone", ttk.Entry(f, textvariable=cph_v)),
                ("Order Items *", ttk.Entry(f, textvariable=items_v)),
                (f"Total Amount ({curr}) *", ttk.Entry(f, textvariable=amt_v)),
                ("Payment Status", ttk.Combobox(f, textvariable=pay_v, values=["Paid", "Unpaid", "Partial"], state="readonly")),
                ("Order Status", ttk.Combobox(f, textvariable=ord_st_v, values=["Pending", "Processing", "Completed", "Cancelled"], state="readonly")),
            ]
            for lbl, wdg in fields:
                tk.Label(f, text=lbl, bg=self.COLORS["card"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
                wdg.pack(fill="x", pady=(1, 6))

            def save_o():
                if not cname_v.get().strip() or not items_v.get().strip():
                    messagebox.showwarning("Required", "Customer name and order items are required.", parent=win)
                    return
                try:
                    amt = float(amt_v.get())
                except ValueError:
                    messagebox.showerror("Invalid", "Enter a valid amount.", parent=win)
                    return
                try:
                    with self.db.connect() as conn:
                        if ex is None:
                            conn.execute(
                                "INSERT INTO Orders (order_id, order_date, customer_id, customer_name, customer_phone, items_summary, total_amount, payment_status, order_status) VALUES (?, ?, '', ?, ?, ?, ?, ?, ?)",
                                (oid_v.get().strip(), dt_v.get().strip(), cname_v.get().strip(), cph_v.get().strip(), items_v.get().strip(), amt, pay_v.get(), ord_st_v.get()),
                            )
                        else:
                            conn.execute(
                                "UPDATE Orders SET order_date=?, customer_name=?, customer_phone=?, items_summary=?, total_amount=?, payment_status=?, order_status=? WHERE id=?",
                                (dt_v.get().strip(), cname_v.get().strip(), cph_v.get().strip(), items_v.get().strip(), amt, pay_v.get(), ord_st_v.get(), order_db_id),
                            )
                    win.destroy()
                    load_orders()
                except sqlite3.Error as e:
                    messagebox.showerror("Error", str(e), parent=win)

            self.make_button(f, "Save Order", save_o, pady=7).pack(fill="x", pady=(8, 0))

        def cancel_order():
            sel = tree.selection()
            if not sel:
                return
            if messagebox.askyesno("Cancel Order", "Mark this order as Cancelled?"):
                with self.db.connect() as conn:
                    conn.execute("UPDATE Orders SET order_status = 'Cancelled' WHERE id = ?", (int(sel[0]),))
                load_orders()

        self.make_button(bar, "+ New Order", lambda: open_order_form(None), padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Edit Order", lambda: open_order_form(int(tree.selection()[0])) if tree.selection() else None, bg="#0277BD", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "Cancel Order", cancel_order, bg=self.COLORS["danger"], padx=10, pady=4).pack(side="right")

        load_orders()

    # =========================================================================
    # 14. BARCODE SYSTEM
    # =========================================================================
    def render_barcode_system(self, parent):
        tk.Label(parent, text="Barcode System & Label Generator", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        top = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=12, pady=10)
        top.pack(fill="x", pady=(0, 10))

        scan_var = tk.StringVar()
        tk.Label(top, text="Scan / Enter Barcode:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        s_ent = ttk.Entry(top, textvariable=scan_var, width=26)
        s_ent.pack(side="left", padx=8)

        result_lbl = tk.Label(parent, text="", bg=self.COLORS["card"], fg=self.COLORS["text"], font=("Segoe UI", 10), padx=14, pady=10, anchor="w", justify="left")
        result_lbl.pack(fill="x", pady=(0, 10))

        label_canvas = tk.Canvas(parent, bg="#FFFFFF", height=160, highlightbackground=self.COLORS["border"], highlightthickness=1)
        label_canvas.pack(fill="x", pady=(0, 10))

        def draw_barcode_label(product_row):
            label_canvas.delete("all")
            if not product_row:
                return
            code = str(product_row["barcode"])
            label_canvas.create_text(200, 22, text=f"{product_row['name']}  |  {self.get_settings()['currency']} {product_row['selling_price']:.2f}", font=("Segoe UI", 11, "bold"), fill="#1B5E20")
            x = 80
            for ch in code:
                w = 2 if int(ch) % 2 == 0 else 4
                label_canvas.create_rectangle(x, 42, x + w, 118, fill="#111111", outline="")
                x += w + 3
            label_canvas.create_text(200, 135, text=f"BARCODE: {code}  ({product_row['product_id']})", font=("Consolas", 10, "bold"), fill="#222222")

        def search_barcode(event=None):
            bc = scan_var.get().strip()
            if not bc:
                return
            with self.db.connect() as conn:
                row = conn.execute("SELECT * FROM Products WHERE barcode = ? OR product_id = ?", (bc, bc)).fetchone()
            if row:
                result_lbl.config(
                    text=f"Found: {row['name']} ({row['product_id']}) | Category: {row['category']} | Stock: {row['quantity']:g} {row['unit']} | Price: {self.get_settings()['currency']} {row['selling_price']:.2f}",
                    fg=self.COLORS["primary"],
                )
                draw_barcode_label(row)
            else:
                result_lbl.config(text=f"No product found for barcode '{bc}'.", fg=self.COLORS["danger"])
                label_canvas.delete("all")

        s_ent.bind("<Return>", search_barcode)

        def generate_new_barcode():
            bc = scan_var.get().strip()
            if not bc:
                bc = f"894{random.randint(1000000, 9999999)}"
                scan_var.set(bc)
            with self.db.connect() as conn:
                row = conn.execute("SELECT * FROM Products WHERE barcode = ?", (bc,)).fetchone()
            if row:
                draw_barcode_label(row)
                result_lbl.config(text=f"Label ready for {row['name']} ({bc}).", fg=self.COLORS["primary"])
            else:
                messagebox.showinfo("Barcode Generated", f"New Barcode generated: {bc}\nAssign it to a product in Product Management.")

        def print_label():
            txt = result_lbl.cget("text")
            if not txt or "No product" in txt:
                messagebox.showwarning("No Label", "Search a valid barcode first.")
                return
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt", mode="w", encoding="utf-8")
            tmp.write(f"BARCODE LABEL\n{txt}\nBarcode: {scan_var.get().strip()}\n")
            tmp.close()
            try:
                if sys.platform.startswith("win"):
                    os.startfile(tmp.name, "print")
                else:
                    subprocess.run(["lp", tmp.name], check=False)
                messagebox.showinfo("Label Print", f"Barcode label sent to print.\nFile: {tmp.name}")
            except Exception:
                messagebox.showinfo("Label Ready", f"Barcode label saved to:\n{tmp.name}")

        self.make_button(top, "Search", search_barcode, padx=10, pady=4).pack(side="left", padx=(0, 6))
        self.make_button(top, "Generate Barcode", generate_new_barcode, bg="#0277BD", padx=10, pady=4).pack(side="left", padx=(0, 6))
        self.make_button(top, "Add to POS", lambda: (self.select_nav("pos", self.render_pos)), bg="#558B2F", padx=10, pady=4).pack(side="left", padx=(0, 6))
        self.make_button(top, "🖨️ Print Label", print_label, bg=self.COLORS["primary"], padx=10, pady=4).pack(side="right")

    # =========================================================================
    # 13. REPORTS (PDF, EXCEL, PRINT)
    # =========================================================================
    def render_reports(self, parent):
        settings = self.get_settings()
        curr = settings["currency"]
        low_limit = int(settings["low_stock_limit"] or 10)

        tk.Label(parent, text="Reports & Analytics Export", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))

        bar = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=10, pady=8)
        bar.pack(fill="x", pady=(0, 8))

        report_types = [
            "Daily Sales Report",
            "Weekly Sales Report",
            "Monthly Sales Report",
            "Yearly Sales Report",
            "Profit & Loss Report",
            "Product Stock Report",
            "Low Stock Report",
            "Purchase Report",
            "Expense Report",
            "Customer Report",
        ]
        rep_var = tk.StringVar(value=report_types[0])
        tk.Label(bar, text="Report Type:", bg=self.COLORS["card"], font=("Segoe UI", 10, "bold")).pack(side="left")
        r_combo = ttk.Combobox(bar, textvariable=rep_var, values=report_types, width=24, state="readonly")
        r_combo.pack(side="left", padx=6)

        current_headers = []
        current_rows = []

        tree = ttk.Treeview(parent, show="headings", height=16)
        tree.pack(fill="both", expand=True)

        def generate_report(*_):
            nonlocal current_headers, current_rows
            rtype = rep_var.get()
            tree.delete(*tree.get_children())
            today = datetime.now().date()
            headers = []
            rows_out = []

            with self.db.connect() as conn:
                if "Sales Report" in rtype:
                    if rtype.startswith("Daily"):
                        cond = "date(sale_date) = ?"
                        params = (today.strftime("%Y-%m-%d"),)
                    elif rtype.startswith("Weekly"):
                        cond = "date(sale_date) >= ?"
                        params = ((today - timedelta(days=7)).strftime("%Y-%m-%d"),)
                    elif rtype.startswith("Monthly"):
                        cond = "strftime('%Y-%m', sale_date) = ?"
                        params = (today.strftime("%Y-%m"),)
                    else:
                        cond = "strftime('%Y', sale_date) = ?"
                        params = (today.strftime("%Y"),)
                    s_rows = conn.execute(f"SELECT invoice_no, customer_name, subtotal, discount, vat, grand_total, sale_date FROM Sales WHERE {cond} ORDER BY id DESC", params).fetchall()
                    headers = ["Invoice", "Customer", "Subtotal", "Discount", "VAT", "Grand Total", "Date"]
                    for r in s_rows:
                        rows_out.append([r["invoice_no"], r["customer_name"] or "Walk-in", f"{r['subtotal']:.2f}", f"{r['discount']:.2f}", f"{r['vat']:.2f}", f"{r['grand_total']:.2f}", r["sale_date"]])

                elif rtype == "Profit & Loss Report":
                    rev = float(conn.execute("SELECT COALESCE(SUM(grand_total), 0) FROM Sales").fetchone()[0])
                    cogs = float(conn.execute("SELECT COALESCE(SUM(purchase_cost * quantity), 0) FROM SaleItems").fetchone()[0])
                    exp = float(conn.execute("SELECT COALESCE(SUM(amount), 0) FROM Expenses").fetchone()[0])
                    gross = rev - cogs
                    net = gross - exp
                    headers = ["Metric", f"Amount ({curr})"]
                    rows_out = [
                        ["Total Sales Revenue", f"{rev:,.2f}"],
                        ["Cost of Goods Sold (COGS)", f"{cogs:,.2f}"],
                        ["Gross Profit", f"{gross:,.2f}"],
                        ["Total Operating Expenses", f"{exp:,.2f}"],
                        ["Net Profit / Loss", f"{net:,.2f}"],
                    ]

                elif rtype in ("Product Stock Report", "Low Stock Report"):
                    if rtype == "Low Stock Report":
                        p_rows = conn.execute("SELECT product_id, name, category, quantity, unit, selling_price FROM Products WHERE quantity <= ? ORDER BY quantity ASC", (low_limit,)).fetchall()
                    else:
                        p_rows = conn.execute("SELECT product_id, name, category, quantity, unit, selling_price FROM Products ORDER BY name ASC").fetchall()
                    headers = ["Product ID", "Name", "Category", "Stock", "Unit", f"Price ({curr})"]
                    for r in p_rows:
                        rows_out.append([r["product_id"], r["name"], r["category"], f"{r['quantity']:g}", r["unit"], f"{r['selling_price']:.2f}"])

                elif rtype == "Purchase Report":
                    pur_rows = conn.execute("SELECT purchase_no, supplier_name, total_amount, purchase_date FROM Purchases ORDER BY id DESC").fetchall()
                    headers = ["Purchase No", "Supplier", f"Total ({curr})", "Date"]
                    for r in pur_rows:
                        rows_out.append([r["purchase_no"], r["supplier_name"] or "-", f"{r['total_amount']:.2f}", r["purchase_date"]])

                elif rtype == "Expense Report":
                    exp_rows = conn.execute("SELECT expense_id, category, amount, expense_date, description FROM Expenses ORDER BY id DESC").fetchall()
                    headers = ["Expense ID", "Category", f"Amount ({curr})", "Date", "Description"]
                    for r in exp_rows:
                        rows_out.append([r["expense_id"], r["category"], f"{r['amount']:.2f}", r["expense_date"], r["description"] or "-"])

                elif rtype == "Customer Report":
                    c_rows = conn.execute("SELECT customer_id, full_name, phone, email, total_purchase FROM Customers ORDER BY total_purchase DESC").fetchall()
                    headers = ["Customer ID", "Name", "Phone", "Email", f"Total Purchase ({curr})"]
                    for r in c_rows:
                        rows_out.append([r["customer_id"], r["full_name"], r["phone"] or "-", r["email"] or "-", f"{r['total_purchase']:.2f}"])

            current_headers = headers
            current_rows = rows_out
            tree["columns"] = headers
            for col in headers:
                tree.heading(col, text=col)
                tree.column(col, width=130, anchor="center")
            for idx, r in enumerate(rows_out):
                tree.insert("", "end", iid=str(idx), values=r)

        r_combo.bind("<<ComboboxSelected>>", generate_report)

        def export_excel():
            if not current_headers:
                return
            path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")], initialfile=f"{rep_var.get().replace(' ', '_')}.xlsx")
            if not path:
                return
            if HAS_OPENPYXL and path.endswith(".xlsx"):
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = "Report"
                ws.append([settings["shop_name"], rep_var.get()])
                ws.append(current_headers)
                for r in current_rows:
                    ws.append(r)
                wb.save(path)
                messagebox.showinfo("Exported", f"Excel report saved to:\n{path}")
            else:
                csv_path = path if path.endswith(".csv") else path + ".csv"
                with open(csv_path, "w", encoding="utf-8") as f:
                    f.write(",".join(current_headers) + "\n")
                    for r in current_rows:
                        f.write(",".join(str(x).replace(",", " ") for x in r) + "\n")
                messagebox.showinfo("Exported", f"Report saved to:\n{csv_path}")

        def export_pdf():
            if not current_headers:
                return
            path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF File", "*.pdf")], initialfile=f"{rep_var.get().replace(' ', '_')}.pdf")
            if not path:
                return
            if HAS_REPORTLAB:
                c = pdf_canvas.Canvas(path, pagesize=A4)
                width, height = A4
                y = height - 45
                c.setFont("Helvetica-Bold", 14)
                c.drawString(40, y, f"{settings['shop_name']} - {rep_var.get()}")
                y -= 20
                c.setFont("Helvetica", 9)
                c.drawString(40, y, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                y -= 25
                c.setFont("Helvetica-Bold", 9)
                c.drawString(40, y, " | ".join(current_headers))
                y -= 16
                c.setFont("Helvetica", 9)
                for r in current_rows:
                    if y < 50:
                        c.showPage()
                        y = height - 50
                        c.setFont("Helvetica", 9)
                    c.drawString(40, y, " | ".join(str(x) for x in r))
                    y -= 15
                c.save()
                messagebox.showinfo("PDF Exported", f"PDF saved to:\n{path}")
            else:
                txt_path = path.rsplit(".", 1)[0] + "_report.txt"
                with open(txt_path, "w", encoding="utf-8") as f:
                    f.write(f"{settings['shop_name']} - {rep_var.get()}\n\n")
                    f.write(" | ".join(current_headers) + "\n")
                    for r in current_rows:
                        f.write(" | ".join(str(x) for x in r) + "\n")
                messagebox.showinfo("Saved", f"Reportlab not installed; saved text report to:\n{txt_path}")

        def print_report():
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt", mode="w", encoding="utf-8")
            tmp.write(f"{settings['shop_name']} - {rep_var.get()}\n")
            tmp.write("=" * 60 + "\n")
            tmp.write(" | ".join(current_headers) + "\n")
            for r in current_rows:
                tmp.write(" | ".join(str(x) for x in r) + "\n")
            tmp.close()
            try:
                if sys.platform.startswith("win"):
                    os.startfile(tmp.name, "print")
                else:
                    subprocess.run(["lp", tmp.name], check=False)
                messagebox.showinfo("Print", f"Report sent to printer.\nFile: {tmp.name}")
            except Exception:
                messagebox.showinfo("Report Ready", f"Report saved to:\n{tmp.name}")

        self.make_button(bar, "Generate", generate_report, padx=10, pady=4).pack(side="left", padx=(0, 8))
        self.make_button(bar, "📊 Export Excel", export_excel, bg="#1B5E20", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "📄 Export PDF", export_pdf, bg="#0277BD", padx=10, pady=4).pack(side="right", padx=(6, 0))
        self.make_button(bar, "🖨️ Print", print_report, bg="#558B2F", padx=10, pady=4).pack(side="right")

        generate_report()

    # =========================================================================
    # 15 & 16. SETTINGS & DATABASE BACKUP / RESTORE
    # =========================================================================
    def render_settings(self, parent):
        s = self.get_settings()
        tk.Label(parent, text="Shop Settings & Database Management", bg=self.COLORS["bg"], fg=self.COLORS["primary"], font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 10))

        card = tk.Frame(parent, bg=self.COLORS["card"], highlightbackground=self.COLORS["border"], highlightthickness=1, padx=20, pady=16)
        card.pack(fill="both", expand=True)

        name_v = tk.StringVar(value=s["shop_name"])
        logo_v = tk.StringVar(value=s["shop_logo"] or "")
        addr_v = tk.StringVar(value=s["address"] or "")
        ph_v = tk.StringVar(value=s["phone"] or "")
        curr_v = tk.StringVar(value=s["currency"] or "BDT ৳")
        vat_v = tk.StringVar(value=str(s["vat_rate"]))
        disc_v = tk.StringVar(value=str(s["default_discount"]))
        low_v = tk.StringVar(value=str(s["low_stock_limit"]))

        def row(lbl, wdg):
            f = tk.Frame(card, bg=self.COLORS["card"])
            f.pack(fill="x", pady=4)
            tk.Label(f, text=lbl, width=20, anchor="w", bg=self.COLORS["card"], font=("Segoe UI", 9, "bold")).pack(side="left")
            wdg.pack(side="left", fill="x", expand=True)

        row("Shop Name *", ttk.Entry(card, textvariable=name_v))

        logo_row = tk.Frame(card, bg=self.COLORS["card"])
        ttk.Entry(logo_row, textvariable=logo_v).pack(side="left", fill="x", expand=True)

        def choose_logo():
            p = filedialog.askopenfilename(parent=self, filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp")])
            if p:
                dest = os.path.join(ASSETS_DIR, f"logo_{os.path.basename(p)}")
                shutil.copy2(p, dest)
                logo_v.set(dest)

        self.make_button(logo_row, "Browse Logo", choose_logo, padx=8, pady=2, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(4, 0))
        row("Shop Logo", logo_row)

        row("Shop Address", ttk.Entry(card, textvariable=addr_v))
        row("Phone Number", ttk.Entry(card, textvariable=ph_v))
        row("Currency", ttk.Entry(card, textvariable=curr_v))
        row("Default VAT (%)", ttk.Entry(card, textvariable=vat_v))
        row("Default Discount", ttk.Entry(card, textvariable=disc_v))
        row("Low Stock Limit", ttk.Entry(card, textvariable=low_v))

        def save_settings():
            if not name_v.get().strip():
                messagebox.showwarning("Required", "Shop Name is required.")
                return
            try:
                vat_val = float(vat_v.get())
                disc_val = float(disc_v.get())
                low_val = int(float(low_v.get()))
                with self.db.connect() as conn:
                    conn.execute(
                        """
                        UPDATE Settings SET
                            shop_name=?, shop_logo=?, address=?, phone=?,
                            currency=?, vat_rate=?, default_discount=?, low_stock_limit=?
                        WHERE id = 1
                        """,
                        (name_v.get().strip(), logo_v.get().strip(), addr_v.get().strip(), ph_v.get().strip(), curr_v.get().strip(), vat_val, disc_val, low_val),
                    )
                messagebox.showinfo("Saved", "Settings updated successfully.")
                self.show_main_dashboard()
            except ValueError:
                messagebox.showerror("Input Error", "VAT, Discount, and Low Stock Limit must be valid numbers.")
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", str(e))

        def do_backup():
            dest = filedialog.asksaveasfilename(defaultextension=".db", filetypes=[("SQLite DB", "*.db")], initialfile=f"grocery_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
            if dest:
                try:
                    self.db.backup_database(dest)
                    messagebox.showinfo("Backup Complete", f"Database backed up to:\n{dest}")
                except Exception as e:
                    messagebox.showerror("Backup Failed", str(e))

        def do_restore():
            src = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db"), ("All Files", "*.*")])
            if src and messagebox.askyesno("Restore Database", "This will overwrite current database data. Continue?"):
                try:
                    self.db.restore_database(src)
                    messagebox.showinfo("Restore Complete", "Database restored successfully.")
                    self.show_main_dashboard()
                except Exception as e:
                    messagebox.showerror("Restore Failed", str(e))

        btn_bar = tk.Frame(card, bg=self.COLORS["card"])
        btn_bar.pack(fill="x", pady=(14, 0))
        self.make_button(btn_bar, "💾 Save Settings", save_settings, padx=14, pady=7).pack(side="left", padx=(0, 8))
        self.make_button(btn_bar, "📤 Backup Database", do_backup, bg="#0277BD", padx=12, pady=7).pack(side="left", padx=(0, 8))
        self.make_button(btn_bar, "📥 Restore Database", do_restore, bg=self.COLORS["warning"], padx=12, pady=7).pack(side="left", padx=(0, 8))
        self.make_button(btn_bar, "🔑 Change Admin Password", self.open_change_password_modal, bg="#558B2F", padx=12, pady=7).pack(side="right")


if __name__ == "__main__":
    app = GroceryApp()
    app.mainloop()
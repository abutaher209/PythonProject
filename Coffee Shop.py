import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import datetime

class CoffeePOS:
    def __init__(self, root):
        self.root = root
        self.root.title("Coffe Time | Coffee Shop")
        self.root.geometry("1200x760")
        self.root.minsize(1050, 680)
        self.root.configure(bg="#1d1510")

        self.bg = "#1d1510"
        self.panel = "#251a13"
        self.card = "#30241b"
        self.border = "#493426"
        self.orange = "#d87913"
        self.white = "#f5eee5"
        self.muted = "#ad9985"
        self.green = "#5aab78"

        # Demo admin credentials. Change these before real-world use.
        self.admin_username = "admin"
        self.admin_password = "admin123"

        self.products = [
            {"name": "Cappuccino", "category": "Coffees", "price": 4.50, "emoji": "☕", "desc": "Double espresso with steamed milk"},
            {"name": "Caffe Latte", "category": "Coffees", "price": 4.75, "emoji": "🥛", "desc": "Espresso with steamed milk"},
            {"name": "Espresso", "category": "Coffees", "price": 3.00, "emoji": "☕", "desc": "Single shot of house blend"},
            {"name": "Americano", "category": "Coffees", "price": 3.50, "emoji": "☕", "desc": "Espresso diluted with hot water"},
            {"name": "Flat White", "category": "Coffees", "price": 4.50, "emoji": "☕", "desc": "Smooth latte with less foam"},
            {"name": "Caffe Mocha", "category": "Coffees", "price": 5.25, "emoji": "🍫", "desc": "Espresso, chocolate and steamed milk"},
            {"name": "Macchiato", "category": "Coffees", "price": 4.00, "emoji": "☕", "desc": "Espresso marked with foam"},
            {"name": "Chai Tea Latte", "category": "Teas", "price": 4.50, "emoji": "🍵", "desc": "Spiced black tea with steamed milk"},
            {"name": "Green Tea", "category": "Teas", "price": 3.00, "emoji": "🍵", "desc": "Fresh green tea"},
            {"name": "Iced Coffee", "category": "Cold Drinks", "price": 4.00, "emoji": "🧋", "desc": "Cold brewed coffee"},
            {"name": "Chocolate Shake", "category": "Cold Drinks", "price": 5.00, "emoji": "🥤", "desc": "Creamy chocolate shake"},
            {"name": "Butter Croissant", "category": "Pastries", "price": 3.50, "emoji": "🥐", "desc": "Freshly baked croissant"},
            {"name": "Avocado Toast", "category": "Mains", "price": 14.00, "emoji": "🥑", "desc": "Fresh avocado toast"},
            {"name": "Chocolate Cake", "category": "Desserts", "price": 6.00, "emoji": "🍰", "desc": "Rich chocolate cake"},
            {"name": "Seasonal Special", "category": "Seasonal", "price": 5.50, "emoji": "✨", "desc": "Today's special selection"},
        ]

        self.categories = ["Hot Drinks", "Cold Drinks", "Pastries", "Mains", "Desserts", "Seasonal"]
        self.category_map = {
            "Hot Drinks": ["Coffees", "Teas"],
            "Cold Drinks": ["Cold Drinks"],
            "Pastries": ["Pastries"],
            "Mains": ["Mains"],
            "Desserts": ["Desserts"],
            "Seasonal": ["Seasonal"],
        }
        self.category_icons = {
            "Hot Drinks": "☕", "Cold Drinks": "🧋", "Pastries": "🥐",
            "Mains": "🍔", "Desserts": "🍰", "Seasonal": "✨"
        }

        self.cart = {}
        self.selected_category = "Hot Drinks"
        self.order_number = 392
        self.current_table = "12"
        self.tax_rate = 0.08
        self.preparation_minutes = 30
        self.countdown_seconds = 0
        self.timer_job = None
        self.notifications = []
        self.completed_orders = []
        self.unread_notifications = 0

        self.build_ui()
        self.show_products()

    def make_label(self, parent, text, size=10, color=None, bold=False, **kwargs):
        return tk.Label(
            parent, text=text,
            font=("Segoe UI", size, "bold" if bold else "normal"),
            bg=parent.cget("bg"), fg=color or self.white, **kwargs
        )

    def build_ui(self):
        header = tk.Frame(self.root, bg="#251a13", height=65)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="🍴  Coffe Time",
            font=("Segoe UI", 17, "bold"),
            bg="#251a13", fg=self.white
        ).pack(side="left", padx=20)

        tk.Label(
            header, text="│   🍽  Menu List",
            font=("Segoe UI", 11, "bold"),
            bg="#251a13", fg=self.orange
        ).pack(side="left", padx=15)

        self.search_var = tk.StringVar()
        self.search = tk.Entry(
            header, textvariable=self.search_var,
            font=("Segoe UI", 11), bg="#33271e", fg=self.white,
            insertbackground="white", relief="flat", width=25
        )
        self.search.pack(side="left", padx=20, ipady=10)
        self.search.insert(0, "Search menu...")
        self.search.bind("<FocusIn>", self.clear_search_placeholder)
        self.search.bind("<KeyRelease>", lambda _e: self.show_products())

        tk.Button(
            header, text="🔔 Notifications",
            command=self.show_notifications, bg="#33271e",
            fg=self.white, relief="flat", font=("Segoe UI", 9),
            cursor="hand2"
        ).pack(side="right", padx=8, pady=12)

        tk.Button(
            header, text="⚙ Admin Login",
            command=self.admin_login, bg=self.orange,
            fg="white", relief="flat", font=("Segoe UI", 9, "bold"),
            cursor="hand2"
        ).pack(side="right", padx=8, pady=12)

        main = tk.Frame(self.root, bg=self.bg)
        main.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(main, bg="#19130f", width=185)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.make_label(self.sidebar, "CATEGORIES", 9, self.muted, True).pack(
            anchor="w", padx=18, pady=(22, 15)
        )
        self.category_buttons = {}
        for category in self.categories:
            btn = tk.Button(
                self.sidebar,
                text=f"{self.category_icons[category]}   {category}",
                anchor="w",
                command=lambda c=category: self.select_category(c),
                bg="#19130f", fg=self.white,
                activebackground=self.orange, activeforeground="white",
                relief="flat", font=("Segoe UI", 9, "bold"),
                padx=12, pady=12, cursor="hand2"
            )
            btn.pack(fill="x", padx=10, pady=3)
            self.category_buttons[category] = btn
        self.update_category_buttons()

        tk.Label(
            self.sidebar, text="●  86 List",
            bg="#19130f", fg="#ed7777", font=("Segoe UI", 9)
        ).pack(side="bottom", anchor="w", padx=20, pady=20)

        self.center = tk.Frame(main, bg=self.bg)
        self.center.pack(side="left", fill="both", expand=True)

        self.breadcrumb = self.make_label(self.center, "Menu / Hot Drinks", 9, self.muted)
        self.breadcrumb.pack(anchor="w", padx=20, pady=(20, 3))

        title_row = tk.Frame(self.center, bg=self.bg)
        title_row.pack(fill="x", padx=20)
        self.page_title = self.make_label(title_row, "Hot Drinks", 20, self.white, True)
        self.page_title.pack(side="left")
        self.product_count = self.make_label(title_row, "", 9, self.muted)
        self.product_count.pack(side="right", pady=10)

        self.product_frame = tk.Frame(self.center, bg=self.bg)
        self.product_frame.pack(fill="both", expand=True, padx=15, pady=10)

        self.right = tk.Frame(main, bg="#251a13", width=285)
        self.right.pack(side="right", fill="y")
        self.right.pack_propagate(False)
        self.build_cart()

    def clear_search_placeholder(self, _event=None):
        if self.search.get() == "Search menu...":
            self.search.delete(0, "end")

    def update_category_buttons(self):
        for category, button in self.category_buttons.items():
            button.configure(
                bg=self.orange if category == self.selected_category else "#19130f"
            )

    def select_category(self, category):
        self.selected_category = category
        self.update_category_buttons()
        self.show_products()

    def show_products(self):
        for widget in self.product_frame.winfo_children():
            widget.destroy()

        query = self.search_var.get().strip().lower()
        if query == "search menu...":
            query = ""

        allowed = self.category_map[self.selected_category]
        items = [
            p for p in self.products
            if p["category"] in allowed and query in p["name"].lower()
        ]

        self.page_title.configure(text=self.selected_category)
        self.breadcrumb.configure(text=f"Menu / {self.selected_category}")
        self.product_count.configure(text=f"{len(items)} Products")

        for index, product in enumerate(items):
            row, col = divmod(index, 4)
            card = tk.Frame(
                self.product_frame, bg=self.card,
                highlightbackground=self.border, highlightthickness=1
            )
            card.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
            self.product_frame.grid_columnconfigure(col, weight=1)

            picture = tk.Frame(card, bg="#3b3027", height=105)
            picture.pack(fill="x")
            picture.pack_propagate(False)
            tk.Label(
                picture, text=product["emoji"],
                font=("Segoe UI Emoji", 42),
                bg="#3b3027", fg=self.white
            ).pack(expand=True)

            tk.Label(
                card, text=product["name"], bg=self.card, fg=self.white,
                font=("Segoe UI", 9, "bold"), anchor="w"
            ).pack(fill="x", padx=8, pady=(7, 2))

            tk.Label(
                card, text=product["desc"], bg=self.card, fg=self.muted,
                font=("Segoe UI", 8), wraplength=120, justify="left",
                height=2, anchor="nw"
            ).pack(fill="x", padx=8)

            bottom = tk.Frame(card, bg=self.card)
            bottom.pack(fill="x", padx=7, pady=7)
            tk.Label(
                bottom, text=f"${product['price']:.2f}",
                bg=self.card, fg=self.orange,
                font=("Segoe UI", 11, "bold")
            ).pack(side="left")
            tk.Button(
                bottom, text="+",
                command=lambda p=product: self.add_product(p),
                bg=self.orange, fg="white", activebackground="#ef9a34",
                relief="flat", font=("Segoe UI", 12, "bold"),
                width=2, cursor="hand2"
            ).pack(side="right")

        if not items:
            self.make_label(self.product_frame, "No products found.", 12, self.muted).pack(pady=40)

    def build_cart(self):
        for widget in self.right.winfo_children():
            widget.destroy()

        header = tk.Frame(self.right, bg="#30241b")
        header.pack(fill="x")
        tk.Label(
            header, text="Current Order", bg="#30241b", fg=self.white,
            font=("Segoe UI", 14, "bold")
        ).pack(anchor="w", padx=13, pady=(12, 3))
        tk.Label(
            header, text=f"Order #{self.order_number} • Table {self.current_table}",
            bg="#30241b", fg=self.muted, font=("Segoe UI", 8)
        ).pack(anchor="w", padx=13, pady=(0, 12))

        self.cart_items = tk.Frame(self.right, bg="#251a13")
        self.cart_items.pack(fill="both", expand=True, padx=8, pady=8)
        self.summary = tk.Frame(self.right, bg="#30241b")
        self.summary.pack(fill="x", side="bottom")
        self.refresh_cart()

    def add_product(self, product):
        name = product["name"]
        if name in self.cart:
            self.cart[name]["qty"] += 1
        else:
            self.cart[name] = {"product": product, "qty": 1}
        self.refresh_cart()

    def change_quantity(self, name, amount):
        if name not in self.cart:
            return
        self.cart[name]["qty"] += amount
        if self.cart[name]["qty"] <= 0:
            del self.cart[name]
        self.refresh_cart()

    def remove_item(self, name):
        self.cart.pop(name, None)
        self.refresh_cart()

    def get_subtotal(self):
        return sum(d["product"]["price"] * d["qty"] for d in self.cart.values())

    def refresh_cart(self):
        for widget in self.cart_items.winfo_children():
            widget.destroy()

        if not self.cart:
            tk.Label(
                self.cart_items, text="Your cart is empty",
                bg="#251a13", fg=self.muted, font=("Segoe UI", 10)
            ).pack(pady=30)
        else:
            for name, data in self.cart.items():
                product, qty = data["product"], data["qty"]
                item = tk.Frame(
                    self.cart_items, bg=self.card,
                    highlightbackground=self.border, highlightthickness=1
                )
                item.pack(fill="x", pady=5)

                top = tk.Frame(item, bg=self.card)
                top.pack(fill="x", padx=8, pady=7)
                tk.Label(
                    top, text=product["emoji"], bg=self.card,
                    font=("Segoe UI Emoji", 21)
                ).pack(side="left", padx=(0, 7))

                info = tk.Frame(top, bg=self.card)
                info.pack(side="left", fill="x", expand=True)
                tk.Label(
                    info, text=name, bg=self.card, fg=self.white,
                    font=("Segoe UI", 9, "bold")
                ).pack(anchor="w")
                tk.Label(
                    info, text=f"${product['price']:.2f} each",
                    bg=self.card, fg=self.muted, font=("Segoe UI", 8)
                ).pack(anchor="w")
                tk.Label(
                    top, text=f"${product['price'] * qty:.2f}",
                    bg=self.card, fg=self.white, font=("Segoe UI", 9, "bold")
                ).pack(side="right")

                controls = tk.Frame(item, bg=self.card)
                controls.pack(fill="x", padx=8, pady=(0, 7))
                tk.Button(
                    controls, text="−",
                    command=lambda n=name: self.change_quantity(n, -1),
                    bg="#49382a", fg=self.white, relief="flat", width=3
                ).pack(side="left")
                tk.Label(
                    controls, text=str(qty), bg=self.card, fg=self.white,
                    font=("Segoe UI", 10, "bold"), width=4
                ).pack(side="left")
                tk.Button(
                    controls, text="+",
                    command=lambda n=name: self.change_quantity(n, 1),
                    bg="#49382a", fg=self.white, relief="flat", width=3
                ).pack(side="left")
                tk.Button(
                    controls, text="✕",
                    command=lambda n=name: self.remove_item(n),
                    bg=self.card, fg="#e36b6b", relief="flat"
                ).pack(side="right")

        for widget in self.summary.winfo_children():
            widget.destroy()

        subtotal = self.get_subtotal()
        tax = subtotal * self.tax_rate
        total = subtotal + tax

        for title, amount in [("Subtotal", subtotal), ("Tax (8%)", tax)]:
            row = tk.Frame(self.summary, bg="#30241b")
            row.pack(fill="x", padx=12, pady=4)
            tk.Label(row, text=title, bg="#30241b", fg=self.muted,
                     font=("Segoe UI", 9)).pack(side="left")
            tk.Label(row, text=f"${amount:.2f}", bg="#30241b", fg=self.white,
                     font=("Segoe UI", 9)).pack(side="right")

        tk.Frame(self.summary, bg=self.border, height=1).pack(fill="x", padx=10, pady=7)
        row = tk.Frame(self.summary, bg="#30241b")
        row.pack(fill="x", padx=12)
        tk.Label(row, text="Total", bg="#30241b", fg=self.white,
                 font=("Segoe UI", 13, "bold")).pack(side="left")
        tk.Label(row, text=f"${total:.2f}", bg="#30241b", fg=self.white,
                 font=("Segoe UI", 14, "bold")).pack(side="right")

        buttons = tk.Frame(self.summary, bg="#30241b")
        buttons.pack(fill="x", padx=10, pady=12)
        tk.Button(
            buttons, text="▣ Save", command=self.save_order,
            bg="#30241b", fg=self.white, relief="solid", bd=1,
            font=("Segoe UI", 9, "bold"), cursor="hand2"
        ).pack(side="left", fill="x", expand=True, padx=3, ipady=8)
        tk.Button(
            buttons, text="Charge  ➜", command=self.charge_order,
            bg=self.orange, fg="white", relief="flat",
            font=("Segoe UI", 9, "bold"), cursor="hand2"
        ).pack(side="left", fill="x", expand=True, padx=3, ipady=8)

    def make_order_record(self):
        subtotal = self.get_subtotal()
        tax = subtotal * self.tax_rate
        return {
            "id": self.order_number,
            "table": self.current_table,
            "time": datetime.now().strftime("%d-%m-%Y %I:%M %p"),
            "items": [
                {"name": name, "qty": data["qty"], "price": data["product"]["price"]}
                for name, data in self.cart.items()
            ],
            "subtotal": subtotal,
            "tax": tax,
            "total": subtotal + tax
        }

    def save_order(self):
        if not self.cart:
            messagebox.showwarning("Empty Cart", "Please add products first.")
            return
        order = self.make_order_record()
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=f"Order_{order['id']}.txt",
            filetypes=[("Text File", "*.txt")]
        )
        if path:
            self.write_receipt(path, order)
            messagebox.showinfo("Saved", "Order saved successfully.")

    def write_receipt(self, path, order):
        with open(path, "w", encoding="utf-8") as file:
            file.write("          MIRACHPOS\n")
            file.write("       COFFEE SHOP RECEIPT\n")
            file.write("=" * 38 + "\n")
            file.write(f"Order: #{order['id']}\nDate: {order['time']}\nTable: {order.get('table', self.current_table)}\n")
            file.write("-" * 38 + "\n")
            for item in order["items"]:
                line_total = item["qty"] * item["price"]
                file.write(f"{item['name']} x {item['qty']}  ${line_total:.2f}\n")
            file.write("-" * 38 + "\n")
            file.write(f"Subtotal: ${order['subtotal']:.2f}\n")
            file.write(f"Tax (8%): ${order['tax']:.2f}\n")
            file.write(f"TOTAL:    ${order['total']:.2f}\n")
            file.write("\nTHANK YOU FOR YOUR ORDER!\n")

    def charge_order(self):
        if not self.cart:
            messagebox.showwarning("Empty Cart", "Please add products before checkout.")
            return

        order = self.make_order_record()
        if not self.show_checkout_confirmation(order):
            return

        self.completed_orders.append(order)
        self.notifications.append(
            f"NEW ORDER #{order['id']}\n"
            f"Table: {order['table']}\n"
            f"Total: ${order['total']:.2f}\n"
            f"Time: {order['time']}"
        )
        self.unread_notifications += 1

        self.cart.clear()
        self.build_cart()
        self.show_professional_bill(order)

        self.order_number += 1
        self.countdown_seconds = self.preparation_minutes * 60
        self.run_timer()

    def show_checkout_confirmation(self, order):
        """Compact, custom-styled checkout confirmation dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Confirm Checkout")
        dialog.configure(bg="#211811")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        width, height = 410, 370
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        dialog.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

        result = {"confirmed": False}

        header = tk.Frame(dialog, bg="#30241b", height=58)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header, text="☕", bg="#30241b", fg=self.orange,
            font=("Segoe UI Emoji", 19)
        ).pack(side="left", padx=(18, 9), pady=9)
        tk.Label(
            header, text="Review your order",
            bg="#30241b", fg=self.white,
            font=("Segoe UI", 14, "bold")
        ).pack(side="left", pady=10)

        body = tk.Frame(dialog, bg="#211811")
        body.pack(fill="both", expand=True, padx=22, pady=(17, 8))
        tk.Label(
            body, text=f"ORDER  #{order['id']}",
            bg="#211811", fg=self.muted,
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w")

        tk.Label(
            body, text="Which table is this order for?",
            bg="#211811", fg=self.white,
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(10, 4))

        table_entry = tk.Entry(
            body, bg="#30241b", fg=self.white,
            insertbackground="white", relief="flat",
            font=("Segoe UI", 11), width=12
        )
        table_entry.pack(anchor="w", ipady=6)
        table_entry.insert(0, str(order.get("table", self.current_table)))
        table_entry.focus_set()

        total_row = tk.Frame(body, bg="#211811")
        total_row.pack(fill="x", pady=(8, 4))
        tk.Label(
            total_row, text="Amount due",
            bg="#211811", fg=self.white,
            font=("Segoe UI", 11)
        ).pack(side="left")
        tk.Label(
            total_row, text=f"${order['total']:.2f}",
            bg="#211811", fg=self.orange,
            font=("Segoe UI", 19, "bold")
        ).pack(side="right")

        item_count = sum(item["qty"] for item in order["items"])
        tk.Label(
            body, text=f"{item_count} item(s)  •  Tax included",
            bg="#211811", fg=self.muted,
            font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(2, 12))
        tk.Frame(body, bg=self.border, height=1).pack(fill="x")
        tk.Label(
            body, text="Proceed with payment?",
            bg="#211811", fg=self.white,
            font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(12, 0))

        footer = tk.Frame(dialog, bg="#30241b")
        footer.pack(fill="x", side="bottom")

        def finish(confirmed):
            if confirmed:
                table_number = table_entry.get().strip()
                if not table_number.isdigit() or int(table_number) < 1:
                    messagebox.showwarning(
                        "Invalid Table Number",
                        "Please enter a valid table number (for example: 1, 2, 3).",
                        parent=dialog
                    )
                    return
                self.current_table = str(int(table_number))
                order["table"] = self.current_table
            result["confirmed"] = confirmed
            dialog.grab_release()
            dialog.destroy()

        tk.Button(
            footer, text="Cancel",
            command=lambda: finish(False),
            bg="#49382d", fg=self.white,
            activebackground="#5a4638", activeforeground=self.white,
            relief="flat", bd=0, font=("Segoe UI", 10, "bold"),
            cursor="hand2", width=12
        ).pack(side="right", padx=(6, 20), pady=13, ipady=7)
        tk.Button(
            footer, text="✓  Confirm Payment",
            command=lambda: finish(True),
            bg=self.orange, fg="white",
            activebackground="#ed922e", activeforeground="white",
            relief="flat", bd=0, font=("Segoe UI", 10, "bold"),
            cursor="hand2", width=18
        ).pack(side="right", padx=6, pady=13, ipady=7)

        dialog.bind("<Return>", lambda _event: finish(True))
        dialog.bind("<Escape>", lambda _event: finish(False))
        dialog.protocol("WM_DELETE_WINDOW", lambda: finish(False))
        self.root.wait_window(dialog)
        return result["confirmed"]

    def show_professional_bill(self, order):
        win = tk.Toplevel(self.root)
        win.title("MirachPOS - Order Receipt")
        win.geometry("420x590")
        win.configure(bg="#211811")
        win.resizable(False, False)
        win.transient(self.root)

        tk.Label(
            win, text="☕ MIRACHPOS", bg="#211811", fg=self.orange,
            font=("Georgia", 20, "bold")
        ).pack(pady=(18, 4))
        tk.Label(
            win, text="PREMIUM COFFEE SHOP", bg="#211811", fg=self.muted,
            font=("Segoe UI", 9)
        ).pack()
        tk.Frame(win, bg=self.orange, height=2).pack(fill="x", padx=28, pady=13)

        tk.Label(
            win, text="✓  PAYMENT SUCCESSFUL", bg="#211811", fg=self.green,
            font=("Segoe UI", 12, "bold")
        ).pack(pady=4)
        tk.Label(
            win, text=f"ORDER #{order['id']}  |  TABLE #{order.get('table', self.current_table)}",
            bg="#211811", fg=self.white, font=("Segoe UI", 10, "bold")
        ).pack(pady=4)
        tk.Label(
            win, text=order["time"], bg="#211811", fg=self.muted,
            font=("Segoe UI", 9)
        ).pack(pady=2)

        receipt = tk.Frame(win, bg="#30241b")
        receipt.pack(fill="x", padx=20, pady=9)
        for col, weight in enumerate((3, 1, 2)):
            receipt.grid_columnconfigure(col, weight=weight)

        for col, title in enumerate(("ITEM", "QTY", "PRICE")):
            tk.Label(
                receipt, text=title, bg="#30241b", fg=self.orange,
                font=("Segoe UI", 9, "bold")
            ).grid(row=0, column=col, sticky="w" if col == 0 else "e",
                   padx=10, pady=9)

        for row_num, item in enumerate(order["items"], start=1):
            values = (item["name"], str(item["qty"]),
                      f"${item['qty'] * item['price']:.2f}")
            for col, value in enumerate(values):
                tk.Label(
                    receipt, text=value, bg="#30241b", fg=self.white,
                    font=("Segoe UI", 9)
                ).grid(row=row_num, column=col,
                       sticky="w" if col == 0 else "e",
                       padx=10, pady=6)

        summary = tk.Frame(win, bg="#211811")
        summary.pack(fill="x", padx=28, pady=5)
        for title, amount in [
            ("Subtotal", order["subtotal"]),
            ("Tax (8%)", order["tax"]),
            ("GRAND TOTAL", order["total"])
        ]:
            row = tk.Frame(summary, bg="#211811")
            row.pack(fill="x", pady=5)
            tk.Label(
                row, text=title, bg="#211811", fg=self.white,
                font=("Segoe UI", 10, "bold")
            ).pack(side="left")
            tk.Label(
                row, text=f"${amount:.2f}", bg="#211811", fg=self.orange,
                font=("Segoe UI", 10, "bold")
            ).pack(side="right")

        tk.Frame(win, bg=self.border, height=1).pack(fill="x", padx=24, pady=7)
        tk.Label(
            win, text="THANK YOU FOR YOUR ORDER!",
            bg="#211811", fg=self.orange, font=("Georgia", 13, "bold")
        ).pack(pady=4)
        tk.Label(
            win, text="LIVE PREPARATION COUNTDOWN",
            bg="#211811", fg=self.muted, font=("Segoe UI", 9, "bold")
        ).pack(pady=(10, 2))

        self.timer_display_label = tk.Label(
            win, text="30:00",
            bg="#211811", fg=self.orange,
            font=("Segoe UI", 20, "bold")
        )
        self.timer_display_label.pack(pady=(0, 4))

        tk.Label(
            win, text="Estimated preparation time: 30 minutes",
            bg="#211811", fg=self.muted, font=("Segoe UI", 9)
        ).pack()

        buttons = tk.Frame(win, bg="#211811")
        buttons.pack(fill="x", padx=20, pady=10)

        def save_bill():
            path = filedialog.asksaveasfilename(
                defaultextension=".txt",
                initialfile=f"Receipt_{order['id']}.txt",
                filetypes=[("Text File", "*.txt")]
            )
            if path:
                self.write_receipt(path, order)
                messagebox.showinfo("Receipt Saved", "Bill saved successfully.")

        def print_bill():
            path = filedialog.asksaveasfilename(
                defaultextension=".txt",
                initialfile=f"Receipt_{order['id']}.txt",
                filetypes=[("Text File", "*.txt")]
            )
            if path:
                self.write_receipt(path, order)
                try:
                    os.startfile(path, "print")
                except Exception:
                    messagebox.showinfo(
                        "Print",
                        "Receipt saved. Open the file and print it manually."
                    )

        tk.Button(
            buttons, text="SAVE BILL", command=save_bill,
            bg="#493426", fg=self.white, relief="flat",
            font=("Segoe UI", 9, "bold"), cursor="hand2"
        ).pack(side="left", expand=True, fill="x", padx=5, ipady=10)
        tk.Button(
            buttons, text="PRINT  🖨", command=print_bill,
            bg=self.orange, fg="white", relief="flat",
            font=("Segoe UI", 9, "bold"), cursor="hand2"
        ).pack(side="left", expand=True, fill="x", padx=5, ipady=10)

    def run_timer(self):
        if self.timer_job:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.update_timer()

    def update_timer(self):
        mins, secs = divmod(max(0, self.countdown_seconds), 60)
        if hasattr(self, "timer_display_label") and self.timer_display_label.winfo_exists():
            self.timer_display_label.configure(text=f"{mins:02d}:{secs:02d}")

        if self.countdown_seconds <= 0:
            self.countdown_seconds = 0
            self.timer_job = None
            if hasattr(self, "timer_display_label") and self.timer_display_label.winfo_exists():
                self.timer_display_label.configure(text="ORDER READY!", fg=self.green)
            messagebox.showinfo("Order Ready", "Your order preparation time is complete!")
            return

        self.countdown_seconds -= 1
        self.timer_job = self.root.after(1000, self.update_timer)

    def show_notifications(self):
        win = tk.Toplevel(self.root)
        win.title("MirachPOS Notifications")
        win.geometry("440x430")
        win.configure(bg=self.bg)

        tk.Label(
            win, text="🔔 NOTIFICATIONS", bg=self.bg, fg=self.orange,
            font=("Segoe UI", 18, "bold")
        ).pack(pady=18)

        if not self.notifications:
            tk.Label(
                win, text="No notifications yet.", bg=self.bg,
                fg=self.muted, font=("Segoe UI", 11)
            ).pack(pady=35)
        else:
            for notification in reversed(self.notifications):
                tk.Label(
                    win, text=notification, bg=self.card, fg=self.white,
                    font=("Segoe UI", 10), wraplength=360,
                    justify="left", padx=12, pady=12
                ).pack(fill="x", padx=15, pady=5)

        self.unread_notifications = 0

    def admin_login(self):
        win = tk.Toplevel(self.root)
        win.title("Admin Login")
        win.geometry("380x330")
        win.configure(bg="#211811")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win, text="🔐 ADMIN LOGIN", bg="#211811", fg=self.orange,
            font=("Segoe UI", 19, "bold")
        ).pack(pady=24)

        tk.Label(win, text="Username", bg="#211811", fg=self.white).pack(anchor="w", padx=40)
        username = tk.Entry(
            win, bg="#33271e", fg="white", insertbackground="white",
            relief="flat", font=("Segoe UI", 11)
        )
        username.pack(fill="x", padx=40, ipady=8, pady=7)
        username.insert(0, self.admin_username)

        tk.Label(win, text="Password", bg="#211811", fg=self.white).pack(anchor="w", padx=40, pady=(8, 0))
        password = tk.Entry(
            win, show="*", bg="#33271e", fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 11)
        )
        password.pack(fill="x", padx=40, ipady=8, pady=7)

        def login():
            if username.get() == self.admin_username and password.get() == self.admin_password:
                win.destroy()
                self.admin_dashboard()
            else:
                messagebox.showerror("Login Failed", "Incorrect username or password.", parent=win)

        tk.Button(
            win, text="LOGIN", command=login, bg=self.orange, fg="white",
            relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2"
        ).pack(fill="x", padx=40, pady=20, ipady=8)
        password.bind("<Return>", lambda _e: login())

    def admin_dashboard(self):
        win = tk.Toplevel(self.root)
        win.title("MirachPOS Admin Dashboard")
        win.geometry("760x560")
        win.configure(bg=self.bg)

        tk.Label(
            win, text="ADMIN DASHBOARD", bg=self.bg, fg=self.orange,
            font=("Segoe UI", 21, "bold")
        ).pack(pady=18)

        revenue = sum(order["total"] for order in self.completed_orders)
        stats = tk.Frame(win, bg=self.bg)
        stats.pack(fill="x", padx=18)

        for title, value in [
            ("TOTAL ORDERS", str(len(self.completed_orders))),
            ("TOTAL SALES", f"${revenue:.2f}"),
            ("UNREAD ALERTS", str(self.unread_notifications))
        ]:
            card = tk.Frame(stats, bg=self.card, padx=12, pady=16)
            card.pack(side="left", expand=True, fill="x", padx=5)
            tk.Label(
                card, text=title, bg=self.card, fg=self.muted,
                font=("Segoe UI", 8, "bold")
            ).pack()
            tk.Label(
                card, text=value, bg=self.card, fg=self.orange,
                font=("Segoe UI", 18, "bold")
            ).pack(pady=5)

        tk.Label(
            win, text="RECENT ORDERS", bg=self.bg, fg=self.white,
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", padx=25, pady=15)

        area = tk.Frame(win, bg=self.card)
        area.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        if not self.completed_orders:
            tk.Label(
                area, text="No completed orders yet.",
                bg=self.card, fg=self.muted, font=("Segoe UI", 10)
            ).pack(pady=25)
        else:
            for order in reversed(self.completed_orders[-20:]):
                tk.Label(
                    area,
                    text=f"Order #{order['id']}  |  Table {order.get('table', '—')}  |  {order['time']}  |  ${order['total']:.2f}",
                    bg=self.card, fg=self.white,
                    font=("Segoe UI", 9), anchor="w"
                ).pack(fill="x", padx=12, pady=7)


if __name__ == "__main__":
    root = tk.Tk()
    app = CoffeePOS(root)
    root.mainloop()

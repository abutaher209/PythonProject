import hashlib
import os
import re
import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk


class DatabaseManager:
    """Handles SQLite database initialization, user persistence, and queries."""

    def __init__(self, db_name: str = "verdant_auth.db") -> None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.db_path = os.path.join(base_dir, db_name)
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize_database(self) -> None:
        """Creates the users table automatically if it does not exist."""
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        full_name TEXT NOT NULL,
                        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        password_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        last_login TEXT
                    )
                    """
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to initialize database: {exc}") from exc

    def username_exists(self, username: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM users WHERE LOWER(username) = LOWER(?)",
                (username.strip(),),
            ).fetchone()
            return row is not None

    def email_exists(self, email: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM users WHERE LOWER(email) = LOWER(?)",
                (email.strip(),),
            ).fetchone()
            return row is not None

    def create_user(
        self, full_name: str, username: str, email: str, password_hash: str
    ) -> tuple[bool, str]:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO users (full_name, username, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        full_name.strip(),
                        username.strip(),
                        email.strip().lower(),
                        password_hash,
                        created_at,
                    ),
                )
                conn.commit()
            return True, "Account created successfully."
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "username" in msg:
                return False, "That username is already taken."
            if "email" in msg:
                return False, "An account with that email address already exists."
            return False, "A duplicate account record prevented registration."
        except sqlite3.Error as exc:
            return False, f"Database error during sign-up: {exc}"

    def get_user_by_username(self, username: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(?)",
                (username.strip(),),
            ).fetchone()

    def get_user_by_username_and_email(
        self, username: str, email: str
    ) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT * FROM users
                WHERE LOWER(username) = LOWER(?) AND LOWER(email) = LOWER(?)
                """,
                (username.strip(), email.strip().lower()),
            ).fetchone()

    def update_last_login(self, user_id: int) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE users SET last_login = ? WHERE id = ?",
                    (now_str, user_id),
                )
                conn.commit()
        except sqlite3.Error:
            pass

    def update_password(self, user_id: int, new_password_hash: str) -> tuple[bool, str]:
        try:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (new_password_hash, user_id),
                )
                conn.commit()
            return True, "Password updated successfully."
        except sqlite3.Error as exc:
            return False, f"Database error while updating password: {exc}"


class SecurityManager:
    """Provides salted PBKDF2-HMAC-SHA256 password hashing and input checks."""

    EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
    USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,24}$")

    @staticmethod
    def hash_password(password: str, iterations: int = 120_000) -> str:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return f"{iterations}${salt.hex()}${digest.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        try:
            parts = stored_hash.split("$")
            if len(parts) != 3:
                return False
            iterations = int(parts[0])
            salt = bytes.fromhex(parts[1])
            expected_digest = bytes.fromhex(parts[2])
            candidate_digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, iterations
            )
            return hashlib.compare_digest(candidate_digest, expected_digest)
        except (ValueError, TypeError):
            return False

    @classmethod
    def is_valid_email(cls, email: str) -> bool:
        return bool(cls.EMAIL_REGEX.match(email.strip()))

    @classmethod
    def is_valid_username(cls, username: str) -> bool:
        return bool(cls.USERNAME_REGEX.match(username.strip()))


class RoundedButton(tk.Canvas):
    """Custom smooth rounded button widget built on tk.Canvas."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command,
        bg_color: str = "#198754",
        hover_color: str = "#146C43",
        fg_color: str = "#FFFFFF",
        border_color: str | None = None,
        hover_fg_color: str | None = None,
        font: tuple = ("Segoe UI", 10, "bold"),
        height: int = 42,
        radius: int = 10,
        width: int | None = None,
        parent_bg: str = "#FFFFFF",
    ) -> None:
        computed_width = width if width else max(120, len(text) * 9 + 36)
        super().__init__(
            parent,
            width=computed_width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.text = text
        self.command = command
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.fg_color = fg_color
        self.border_color = border_color or bg_color
        self.hover_fg_color = hover_fg_color or fg_color
        self.font = font
        self.radius = min(radius, height // 2)
        self._current_bg = bg_color
        self._current_fg = fg_color
        self._current_border = self.border_color
        self._enabled = True

        self.bind("<Configure>", self._on_resize)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        if not enabled:
            self._current_bg = "#CFE9DC"
            self._current_fg = "#6C757D"
            self._current_border = "#CFE9DC"
        else:
            self._current_bg = self.bg_color
            self._current_fg = self.fg_color
            self._current_border = self.border_color
        self._redraw()

    def _on_resize(self, event) -> None:
        if event.width > 4 and event.height > 4:
            self._redraw(event.width, event.height)

    def _on_enter(self, _event) -> None:
        if not self._enabled:
            return
        self._current_bg = self.hover_color
        self._current_fg = self.hover_fg_color
        self._current_border = self.hover_color
        self._redraw()

    def _on_leave(self, _event) -> None:
        if not self._enabled:
            return
        self._current_bg = self.bg_color
        self._current_fg = self.fg_color
        self._current_border = self.border_color
        self._redraw()

    def _on_press(self, _event) -> None:
        if self._enabled:
            self.move("all", 0, 1)

    def _on_release(self, event) -> None:
        if not self._enabled:
            return
        self.move("all", 0, -1)
        w = self.winfo_width()
        h = self.winfo_height()
        if 0 <= event.x <= w and 0 <= event.y <= h and callable(self.command):
            self.command()

    def _round_rect_points(self, x1: int, y1: int, x2: int, y2: int, r: int) -> list[float]:
        r = min(r, (x2 - x1) // 2, (y2 - y1) // 2)
        return [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]

    def _redraw(self, w: int | None = None, h: int | None = None) -> None:
        self.delete("all")
        width = w or self.winfo_reqwidth()
        height = h or self.winfo_reqheight()
        if width < 6 or height < 6:
            return
        pts = self._round_rect_points(1, 1, width - 1, height - 1, self.radius)
        self.create_polygon(
            pts,
            smooth=True,
            splinesteps=16,
            fill=self._current_bg,
            outline=self._current_border,
            width=1.5,
        )
        self.create_text(
            width / 2,
            height / 2,
            text=self.text,
            fill=self._current_fg,
            font=self.font,
        )


class AuthManagementApp:
    """Main Tkinter application managing Welcome, Login, Sign-Up, Forgot Password, and Dashboard."""

    BG_CANVAS = "#ECF6F0"
    BG_HEADER = "#0F5132"
    BG_HEADER_ACCENT = "#146C43"
    CARD_BG = "#FFFFFF"
    SURFACE_SOFT = "#F4FAF6"
    BORDER_LIGHT = "#D1E7DD"
    BORDER_FOCUS = "#198754"

    PRIMARY_GREEN = "#198754"
    PRIMARY_HOVER = "#146C43"
    DARK_GREEN = "#0F5132"
    MINT_TINT = "#E6F4EA"

    TEXT_DARK = "#14261C"
    TEXT_MUTED = "#52665B"
    TEXT_LIGHT = "#FFFFFF"
    TEXT_MINT = "#C7EBD6"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("VerdantID — Login & Registration Management System")
        self.root.geometry("980x680")
        self.root.minsize(720, 560)
        self.root.configure(bg=self.BG_CANVAS)

        self.db = DatabaseManager("verdant_auth.db")
        self.security = SecurityManager()
        self.current_user: dict | None = None

        self._configure_styles()
        self._center_window(980, 680)

        self.outer_frame = tk.Frame(self.root, bg=self.BG_CANVAS)
        self.outer_frame.pack(fill="both", expand=True)

        self._build_top_header()

        self.workspace = tk.Frame(self.outer_frame, bg=self.BG_CANVAS)
        self.workspace.pack(fill="both", expand=True, padx=24, pady=(14, 18))

        self.show_welcome_screen()

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Green.TEntry",
            fieldbackground="#FFFFFF",
            foreground=self.TEXT_DARK,
            bordercolor="#B8D8C8",
            lightcolor="#B8D8C8",
            darkcolor="#B8D8C8",
            padding=(12, 9),
            relief="flat",
            font=("Segoe UI", 10),
        )
        style.map(
            "Green.TEntry",
            bordercolor=[("focus", self.PRIMARY_GREEN)],
            lightcolor=[("focus", self.PRIMARY_GREEN)],
            darkcolor=[("focus", self.PRIMARY_GREEN)],
        )

    def _build_top_header(self) -> None:
        header = tk.Frame(self.outer_frame, bg=self.BG_HEADER, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        inner = tk.Frame(header, bg=self.BG_HEADER)
        inner.pack(fill="both", expand=True, padx=28)

        logo_canvas = tk.Canvas(
            inner,
            width=36,
            height=36,
            bg=self.BG_HEADER,
            highlightthickness=0,
        )
        logo_canvas.pack(side="left", pady=14)
        logo_canvas.create_oval(2, 2, 34, 34, fill="#FFFFFF", outline="#86EFAC", width=1.5)
        logo_canvas.create_polygon(
            18, 7, 27, 13, 25, 24, 18, 29, 11, 24, 9, 13,
            fill=self.PRIMARY_GREEN, outline=self.DARK_GREEN, width=1
        )
        logo_canvas.create_line(14, 18, 17, 21, fill="#FFFFFF", width=2, capstyle="round")
        logo_canvas.create_line(17, 21, 23, 15, fill="#FFFFFF", width=2, capstyle="round")

        title_box = tk.Frame(inner, bg=self.BG_HEADER)
        title_box.pack(side="left", padx=(12, 0), pady=10)

        tk.Label(
            title_box,
            text="VerdantID",
            bg=self.BG_HEADER,
            fg=self.TEXT_LIGHT,
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w")

        tk.Label(
            title_box,
            text="Access & Identity Management Suite",
            bg=self.BG_HEADER,
            fg=self.TEXT_MINT,
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        badge = tk.Canvas(
            inner,
            width=156,
            height=28,
            bg=self.BG_HEADER,
            highlightthickness=0,
        )
        badge.pack(side="right", pady=18)
        self._draw_pill(badge, 2, 2, 154, 26, 13, "#198754", "#34D399")
        badge.create_text(
            78,
            14,
            text="● SQLite + PBKDF2 Active",
            fill="#FFFFFF",
            font=("Segoe UI", 8, "bold"),
        )

    @staticmethod
    def _draw_pill(
        canvas: tk.Canvas,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        r: int,
        fill: str,
        outline: str,
    ) -> int:
        pts = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return canvas.create_polygon(pts, smooth=True, fill=fill, outline=outline, width=1)

    def _clear_workspace(self) -> None:
        for child in self.workspace.winfo_children():
            child.destroy()

    def _create_card(
        self,
        parent: tk.Misc,
        max_width: int = 460,
        pad_x: int = 34,
        pad_y: int = 28,
    ) -> tk.Frame:
        wrapper = tk.Frame(parent, bg=self.BG_CANVAS)
        wrapper.pack(fill="both", expand=True)
        wrapper.columnconfigure(0, weight=1)
        wrapper.rowconfigure(0, weight=1)

        border_frame = tk.Frame(
            wrapper,
            bg=self.BORDER_LIGHT,
            highlightbackground=self.BORDER_LIGHT,
            highlightthickness=1,
        )
        border_frame.grid(row=0, column=0, padx=10, pady=6)
        border_frame.grid_propagate(False)

        card = tk.Frame(border_frame, bg=self.CARD_BG, padx=pad_x, pady=pad_y)
        card.pack(fill="both", expand=True)

        def sync_width(_event=None) -> None:
            if not self.workspace.winfo_exists() or not border_frame.winfo_exists():
                return
            avail_w = max(320, self.workspace.winfo_width() - 48)
            target_w = min(max_width, avail_w)
            border_frame.configure(width=target_w)
            border_frame.update_idletasks()
            req_h = card.winfo_reqheight() + 4
            border_frame.configure(height=req_h)

        self.workspace.bind("<Configure>", sync_width)
        self.root.after(10, sync_width)
        return card

    def _create_status_banner(self, parent: tk.Misc) -> tuple[tk.Frame, tk.Label]:
        banner = tk.Frame(parent, bg=self.CARD_BG, padx=12, pady=8)
        lbl = tk.Label(
            banner,
            text="",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 9, "bold"),
            wraplength=360,
            justify="left",
        )
        lbl.pack(anchor="w")
        return banner, lbl

    @staticmethod
    def _set_banner(
        banner: tk.Frame,
        label: tk.Label,
        message: str,
        kind: str = "info",
    ) -> None:
        if kind == "success":
            bg, fg, border = "#D1E7DD", "#0A3622", "#198754"
        elif kind == "error":
            bg, fg, border = "#F8D7DA", "#842029", "#DC3545"
        else:
            bg, fg, border = "#E6F4EA", "#0F5132", "#198754"

        banner.configure(
            bg=bg,
            highlightbackground=border,
            highlightthickness=1,
        )
        label.configure(bg=bg, fg=fg, text=message)
        banner.pack(fill="x", pady=(0, 14))

    def _add_labeled_entry(
        self,
        parent: tk.Misc,
        label_text: str,
        placeholder: str = "",
        is_password: bool = False,
        icon: str = "•",
    ) -> tuple[tk.StringVar, ttk.Entry, tk.Button | None]:
        lbl_row = tk.Frame(parent, bg=self.CARD_BG)
        lbl_row.pack(fill="x", pady=(0, 5))

        tk.Label(
            lbl_row,
            text=f"{icon}  {label_text}",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        field_row = tk.Frame(parent, bg=self.CARD_BG)
        field_row.pack(fill="x", pady=(0, 12))

        var = tk.StringVar()
        entry = ttk.Entry(
            field_row,
            textvariable=var,
            style="Green.TEntry",
            show="•" if is_password else "",
        )
        entry.pack(side="left", fill="x", expand=True)

        if placeholder:
            state = {"has_placeholder": True}
            var.set(placeholder)
            entry.configure(foreground="#7A8F84")

            def on_focus_in(_e) -> None:
                if state["has_placeholder"]:
                    state["has_placeholder"] = False
                    var.set("")
                    entry.configure(foreground=self.TEXT_DARK)
                    if is_password:
                        entry.configure(show="•")

            def on_focus_out(_e) -> None:
                if not var.get().strip():
                    state["has_placeholder"] = True
                    entry.configure(foreground="#7A8F84")
                    if is_password:
                        entry.configure(show="")
                    var.set(placeholder)

            entry.bind("<FocusIn>", on_focus_in, add="+")
            entry.bind("<FocusOut>", on_focus_out, add="+")
            entry._placeholder_state = state  # type: ignore[attr-defined]
            entry._placeholder_text = placeholder  # type: ignore[attr-defined]

        toggle_btn: tk.Button | None = None
        if is_password:
            state_shown = {"shown": False}

            def toggle_visibility() -> None:
                state_shown["shown"] = not state_shown["shown"]
                ph_state = getattr(entry, "_placeholder_state", None)
                if ph_state and ph_state.get("has_placeholder"):
                    entry.configure(show="")
                else:
                    entry.configure(show="" if state_shown["shown"] else "•")
                if toggle_btn:
                    toggle_btn.configure(
                        text="Hide" if state_shown["shown"] else "Show"
                    )

            toggle_btn = tk.Button(
                field_row,
                text="Show",
                command=toggle_visibility,
                bg=self.SURFACE_SOFT,
                fg=self.DARK_GREEN,
                activebackground=self.MINT_TINT,
                activeforeground=self.DARK_GREEN,
                relief="flat",
                bd=0,
                padx=12,
                pady=8,
                cursor="hand2",
                font=("Segoe UI", 9, "bold"),
                highlightbackground="#C3E0D1",
                highlightthickness=1,
            )
            toggle_btn.pack(side="left", padx=(8, 0))

        return var, entry, toggle_btn

    @staticmethod
    def _clean_value(var: tk.StringVar, entry: ttk.Entry) -> str:
        ph_state = getattr(entry, "_placeholder_state", None)
        if ph_state and ph_state.get("has_placeholder"):
            return ""
        return var.get().strip()

    # ------------------------------------------------------------------
    # 2. MAIN / WELCOME SCREEN
    # ------------------------------------------------------------------
    def show_welcome_screen(self) -> None:
        self._clear_workspace()
        card = self._create_card(self.workspace, max_width=470, pad_x=36, pad_y=32)

        pill = tk.Canvas(card, width=136, height=26, bg=self.CARD_BG, highlightthickness=0)
        pill.pack(anchor="center", pady=(0, 10))
        self._draw_pill(pill, 2, 2, 134, 24, 12, self.MINT_TINT, "#A3CFBB")
        pill.create_text(
            68, 13, text="WELCOME PORTAL", fill=self.DARK_GREEN, font=("Segoe UI", 8, "bold")
        )

        tk.Label(
            card,
            text="Green & White Auth Portal",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 20, "bold"),
        ).pack()

        tk.Label(
            card,
            text="Sign in to your account, register a new profile,\nor recover access securely.",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 10),
            justify="center",
        ).pack(pady=(6, 22))

        menu_items = [
            (
                "1.  Login to Account",
                self.show_login_page,
                self.PRIMARY_GREEN,
                self.PRIMARY_HOVER,
                self.TEXT_LIGHT,
                self.PRIMARY_GREEN,
            ),
            (
                "2.  Create New Account (Sign Up)",
                self.show_signup_page,
                self.CARD_BG,
                self.SURFACE_SOFT,
                self.DARK_GREEN,
                self.PRIMARY_GREEN,
            ),
            (
                "3.  Forgot Password",
                self.show_forgot_password_page,
                self.CARD_BG,
                self.SURFACE_SOFT,
                self.DARK_GREEN,
                "#86C5A8",
            ),
            (
                "4.  Exit Application",
                self._exit_application,
                "#F8FAF9",
                "#F8D7DA",
                "#52665B",
                "#CBD5E1",
            ),
        ]

        for label, action, bg, hover, fg, border in menu_items:
            btn = RoundedButton(
                card,
                text=label,
                command=action,
                bg_color=bg,
                hover_color=hover,
                fg_color=fg,
                hover_fg_color="#842029" if "Exit" in label else fg,
                border_color=border,
                font=("Segoe UI", 10, "bold"),
                height=44,
                radius=10,
                width=390,
                parent_bg=self.CARD_BG,
            )
            btn.pack(pady=6)

        tk.Label(
            card,
            text="Protected with salted PBKDF2-HMAC-SHA256 & SQLite",
            bg=self.CARD_BG,
            fg="#6C8276",
            font=("Segoe UI", 9),
        ).pack(pady=(16, 0))

    # ------------------------------------------------------------------
    # 3. LOGIN PAGE
    # ------------------------------------------------------------------
    def show_login_page(self) -> None:
        self._clear_workspace()
        card = self._create_card(self.workspace, max_width=460, pad_x=36, pad_y=28)

        top_nav = tk.Frame(card, bg=self.CARD_BG)
        top_nav.pack(fill="x", pady=(0, 8))
        back_lbl = tk.Label(
            top_nav,
            text="← Back to Main Menu",
            bg=self.CARD_BG,
            fg=self.PRIMARY_GREEN,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        back_lbl.pack(side="left")
        back_lbl.bind("<Button-1>", lambda _e: self.show_welcome_screen())

        tk.Label(
            card,
            text="Welcome Back",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 19, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Enter your username and password to access your dashboard.",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 14))

        banner, banner_lbl = self._create_status_banner(card)

        user_var, user_entry, _ = self._add_labeled_entry(
            card,
            label_text="Username",
            placeholder="Enter your username",
            is_password=False,
            icon="👤",
        )
        pass_var, pass_entry, _ = self._add_labeled_entry(
            card,
            label_text="Password",
            placeholder="Enter your password",
            is_password=True,
            icon="🔒",
        )

        forgot_row = tk.Frame(card, bg=self.CARD_BG)
        forgot_row.pack(fill="x", pady=(0, 14))
        forgot_link = tk.Label(
            forgot_row,
            text="Forgot Password?",
            bg=self.CARD_BG,
            fg=self.PRIMARY_GREEN,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        forgot_link.pack(side="right")
        forgot_link.bind("<Button-1>", lambda _e: self.show_forgot_password_page())

        def submit_login(_event=None) -> None:
            username = self._clean_value(user_var, user_entry)
            password = self._clean_value(pass_var, pass_entry)
            self._handle_login(username, password, banner, banner_lbl)

        pass_entry.bind("<Return>", submit_login)

        login_btn = RoundedButton(
            card,
            text="Login",
            command=submit_login,
            bg_color=self.PRIMARY_GREEN,
            hover_color=self.PRIMARY_HOVER,
            fg_color=self.TEXT_LIGHT,
            font=("Segoe UI", 11, "bold"),
            height=44,
            radius=10,
            width=380,
            parent_bg=self.CARD_BG,
        )
        login_btn.pack(pady=(2, 14))

        footer_row = tk.Frame(card, bg=self.CARD_BG)
        footer_row.pack()
        tk.Label(
            footer_row,
            text="Don't have an account? ",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(side="left")

        signup_link = tk.Label(
            footer_row,
            text="Create New Account",
            bg=self.CARD_BG,
            fg=self.DARK_GREEN,
            font=("Segoe UI", 9, "bold", "underline"),
            cursor="hand2",
        )
        signup_link.pack(side="left")
        signup_link.bind("<Button-1>", lambda _e: self.show_signup_page())

    def _handle_login(
        self,
        username: str,
        password: str,
        banner: tk.Frame,
        banner_lbl: tk.Label,
    ) -> None:
        if not username or not password:
            self._set_banner(
                banner,
                banner_lbl,
                "Please enter both your username and password.",
                kind="error",
            )
            return

        try:
            user = self.db.get_user_by_username(username)
            if not user or not self.security.verify_password(password, user["password_hash"]):
                self._set_banner(
                    banner,
                    banner_lbl,
                    "Invalid username or password. Please check your credentials and try again.",
                    kind="error",
                )
                return

            self.db.update_last_login(user["id"])
            refreshed = self.db.get_user_by_username(username)
            self.current_user = dict(refreshed) if refreshed else dict(user)

            self._set_banner(
                banner,
                banner_lbl,
                f"Login successful! Opening dashboard for @{self.current_user['username']}...",
                kind="success",
            )
            self.root.after(450, self.show_dashboard_window)
        except Exception as exc:
            self._set_banner(
                banner,
                banner_lbl,
                f"An unexpected error occurred during login: {exc}",
                kind="error",
            )

    # ------------------------------------------------------------------
    # 4. SIGN-UP PAGE
    # ------------------------------------------------------------------
    def show_signup_page(self) -> None:
        self._clear_workspace()

        canvas_holder = tk.Frame(self.workspace, bg=self.BG_CANVAS)
        canvas_holder.pack(fill="both", expand=True)

        scroll_canvas = tk.Canvas(
            canvas_holder,
            bg=self.BG_CANVAS,
            highlightthickness=0,
            bd=0,
        )
        scrollbar = ttk.Scrollbar(
            canvas_holder, orient="vertical", command=scroll_canvas.yview
        )
        scroll_canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        scroll_canvas.pack(side="left", fill="both", expand=True)

        inner_container = tk.Frame(scroll_canvas, bg=self.BG_CANVAS)
        win_id = scroll_canvas.create_window((0, 0), window=inner_container, anchor="n")

        def on_canvas_configure(event) -> None:
            if not scroll_canvas.winfo_exists():
                return
            scroll_canvas.itemconfig(win_id, width=event.width)
            scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))

        def on_inner_configure(_event) -> None:
            if scroll_canvas.winfo_exists():
                scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))

        def on_mousewheel(event) -> None:
            if scroll_canvas.winfo_exists():
                scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        scroll_canvas.bind("<Configure>", on_canvas_configure)
        inner_container.bind("<Configure>", on_inner_configure)
        scroll_canvas.bind_all("<MouseWheel>", on_mousewheel)

        card_border = tk.Frame(
            inner_container,
            bg=self.BORDER_LIGHT,
            highlightbackground=self.BORDER_LIGHT,
            highlightthickness=1,
        )
        card_border.pack(pady=6, padx=12)

        card = tk.Frame(card_border, bg=self.CARD_BG, padx=36, pady=24)
        card.pack(fill="both", expand=True)

        def sync_card_width(_event=None) -> None:
            if not scroll_canvas.winfo_exists() or not card.winfo_exists():
                return
            avail = max(320, scroll_canvas.winfo_width() - 48)
            card.configure(width=min(470, avail))

        scroll_canvas.bind("<Configure>", sync_card_width, add="+")

        top_nav = tk.Frame(card, bg=self.CARD_BG)
        top_nav.pack(fill="x", pady=(0, 6))
        back_lbl = tk.Label(
            top_nav,
            text="← Back to Main Menu",
            bg=self.CARD_BG,
            fg=self.PRIMARY_GREEN,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        back_lbl.pack(side="left")
        back_lbl.bind("<Button-1>", lambda _e: self.show_welcome_screen())

        tk.Label(
            card,
            text="Create Account",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Register a new profile. Passwords are hashed before saving.",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 12))

        banner, banner_lbl = self._create_status_banner(card)

        name_var, name_entry, _ = self._add_labeled_entry(
            card, "Full Name", "e.g. Nadia Rahman", is_password=False, icon="🪪"
        )
        user_var, user_entry, _ = self._add_labeled_entry(
            card,
            "Username",
            "3–24 chars (letters, numbers, _ . -)",
            is_password=False,
            icon="👤",
        )
        email_var, email_entry, _ = self._add_labeled_entry(
            card,
            "Email Address",
            "name@example.com",
            is_password=False,
            icon="✉️",
        )
        pass_var, pass_entry, _ = self._add_labeled_entry(
            card,
            "Password",
            "At least 6 characters",
            is_password=True,
            icon="🔒",
        )
        confirm_var, confirm_entry, _ = self._add_labeled_entry(
            card,
            "Confirm Password",
            "Re-enter your password",
            is_password=True,
            icon="✅",
        )

        def submit_signup(_event=None) -> None:
            full_name = self._clean_value(name_var, name_entry)
            username = self._clean_value(user_var, user_entry)
            email = self._clean_value(email_var, email_entry)
            password = self._clean_value(pass_var, pass_entry)
            confirm = self._clean_value(confirm_var, confirm_entry)
            self._handle_signup(
                full_name, username, email, password, confirm, banner, banner_lbl
            )

        confirm_entry.bind("<Return>", submit_signup)

        reg_btn = RoundedButton(
            card,
            text="Register",
            command=submit_signup,
            bg_color=self.PRIMARY_GREEN,
            hover_color=self.PRIMARY_HOVER,
            fg_color=self.TEXT_LIGHT,
            font=("Segoe UI", 11, "bold"),
            height=42,
            radius=10,
            width=380,
            parent_bg=self.CARD_BG,
        )
        reg_btn.pack(pady=(6, 8))

        back_login_btn = RoundedButton(
            card,
            text="Back to Login",
            command=self.show_login_page,
            bg_color=self.CARD_BG,
            hover_color=self.SURFACE_SOFT,
            fg_color=self.DARK_GREEN,
            border_color="#A3CFBB",
            font=("Segoe UI", 10, "bold"),
            height=38,
            radius=10,
            width=380,
            parent_bg=self.CARD_BG,
        )
        back_login_btn.pack()

    def _handle_signup(
        self,
        full_name: str,
        username: str,
        email: str,
        password: str,
        confirm_password: str,
        banner: tk.Frame,
        banner_lbl: tk.Label,
    ) -> None:
        if not all([full_name, username, email, password, confirm_password]):
            self._set_banner(
                banner, banner_lbl, "All fields are required. Please fill out every field.", kind="error"
            )
            return

        if len(full_name) < 2:
            self._set_banner(
                banner, banner_lbl, "Full name must be at least 2 characters long.", kind="error"
            )
            return

        if not self.security.is_valid_username(username):
            self._set_banner(
                banner,
                banner_lbl,
                "Username must be 3–24 characters using letters, numbers, underscores, dots, or hyphens.",
                kind="error",
            )
            return

        if not self.security.is_valid_email(email):
            self._set_banner(
                banner, banner_lbl, "Please enter a valid email address (e.g., user@domain.com).", kind="error"
            )
            return

        if len(password) < 6:
            self._set_banner(
                banner, banner_lbl, "Password must be at least 6 characters long.", kind="error"
            )
            return

        if password != confirm_password:
            self._set_banner(
                banner, banner_lbl, "Password and Confirm Password do not match.", kind="error"
            )
            return

        try:
            if self.db.username_exists(username):
                self._set_banner(
                    banner, banner_lbl, f"The username '{username}' is already taken.", kind="error"
                )
                return

            if self.db.email_exists(email):
                self._set_banner(
                    banner, banner_lbl, f"An account with email '{email}' already exists.", kind="error"
                )
                return

            hashed_pw = self.security.hash_password(password)
            ok, msg = self.db.create_user(full_name, username, email, hashed_pw)
            if not ok:
                self._set_banner(banner, banner_lbl, msg, kind="error")
                return

            self._set_banner(
                banner,
                banner_lbl,
                f"Account created for '{username}'! You can now log in.",
                kind="success",
            )
            messagebox.showinfo(
                "Registration Successful",
                f"Welcome, {full_name}!\nYour account (@{username}) has been registered securely.",
            )
            self.show_login_page()
        except Exception as exc:
            self._set_banner(
                banner, banner_lbl, f"Registration failed due to an error: {exc}", kind="error"
            )

    # ------------------------------------------------------------------
    # 5. FORGOT PASSWORD PAGE
    # ------------------------------------------------------------------
    def show_forgot_password_page(self) -> None:
        self._clear_workspace()
        card = self._create_card(self.workspace, max_width=470, pad_x=36, pad_y=26)

        top_nav = tk.Frame(card, bg=self.CARD_BG)
        top_nav.pack(fill="x", pady=(0, 6))
        back_lbl = tk.Label(
            top_nav,
            text="← Back to Main Menu",
            bg=self.CARD_BG,
            fg=self.PRIMARY_GREEN,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        back_lbl.pack(side="left")
        back_lbl.bind("<Button-1>", lambda _e: self.show_welcome_screen())

        tk.Label(
            card,
            text="Reset Forgotten Password",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Verify your username and registered email, then set a new password.",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 12))

        banner, banner_lbl = self._create_status_banner(card)

        user_var, user_entry, _ = self._add_labeled_entry(
            card, "Registered Username", "Enter your username", is_password=False, icon="👤"
        )
        email_var, email_entry, _ = self._add_labeled_entry(
            card, "Registered Email Address", "name@example.com", is_password=False, icon="✉️"
        )
        new_pass_var, new_pass_entry, _ = self._add_labeled_entry(
            card, "New Password", "At least 6 characters", is_password=True, icon="🔑"
        )
        confirm_pass_var, confirm_pass_entry, _ = self._add_labeled_entry(
            card, "Confirm New Password", "Re-enter new password", is_password=True, icon="✅"
        )

        def submit_reset(_event=None) -> None:
            username = self._clean_value(user_var, user_entry)
            email = self._clean_value(email_var, email_entry)
            new_pw = self._clean_value(new_pass_var, new_pass_entry)
            confirm_pw = self._clean_value(confirm_pass_var, confirm_pass_entry)
            self._handle_forgot_password(
                username, email, new_pw, confirm_pw, banner, banner_lbl
            )

        confirm_pass_entry.bind("<Return>", submit_reset)

        reset_btn = RoundedButton(
            card,
            text="Verify & Reset Password",
            command=submit_reset,
            bg_color=self.PRIMARY_GREEN,
            hover_color=self.PRIMARY_HOVER,
            fg_color=self.TEXT_LIGHT,
            font=("Segoe UI", 10, "bold"),
            height=42,
            radius=10,
            width=385,
            parent_bg=self.CARD_BG,
        )
        reset_btn.pack(pady=(6, 10))

        link_row = tk.Frame(card, bg=self.CARD_BG)
        link_row.pack()
        login_link = tk.Label(
            link_row,
            text="Return to Login",
            bg=self.CARD_BG,
            fg=self.DARK_GREEN,
            font=("Segoe UI", 9, "bold", "underline"),
            cursor="hand2",
        )
        login_link.pack()
        login_link.bind("<Button-1>", lambda _e: self.show_login_page())

    def _handle_forgot_password(
        self,
        username: str,
        email: str,
        new_password: str,
        confirm_password: str,
        banner: tk.Frame,
        banner_lbl: tk.Label,
    ) -> None:
        if not all([username, email, new_password, confirm_password]):
            self._set_banner(
                banner,
                banner_lbl,
                "Please fill in your username, registered email, and both new password fields.",
                kind="error",
            )
            return

        if not self.security.is_valid_email(email):
            self._set_banner(
                banner, banner_lbl, "Please enter a valid registered email address.", kind="error"
            )
            return

        if len(new_password) < 6:
            self._set_banner(
                banner, banner_lbl, "New password must be at least 6 characters long.", kind="error"
            )
            return

        if new_password != confirm_password:
            self._set_banner(
                banner, banner_lbl, "New password and confirmation do not match.", kind="error"
            )
            return

        try:
            account = self.db.get_user_by_username_and_email(username, email)
            if not account:
                self._set_banner(
                    banner,
                    banner_lbl,
                    "No matching account found for that username and email address.",
                    kind="error",
                )
                return

            new_hash = self.security.hash_password(new_password)
            ok, msg = self.db.update_password(account["id"], new_hash)
            if not ok:
                self._set_banner(banner, banner_lbl, msg, kind="error")
                return

            self._set_banner(
                banner,
                banner_lbl,
                f"Password reset successfully for @{account['username']}!",
                kind="success",
            )
            messagebox.showinfo(
                "Password Reset Complete",
                f"Your password for @{account['username']} has been updated.\nYou can now sign in with your new password.",
            )
            self.show_login_page()
        except Exception as exc:
            self._set_banner(
                banner, banner_lbl, f"Error resetting password: {exc}", kind="error"
            )

    # ------------------------------------------------------------------
    # 6. USER DASHBOARD & CHANGE PASSWORD
    # ------------------------------------------------------------------
    def show_dashboard_window(self) -> None:
        if not self.current_user:
            self.show_login_page()
            return

        self._clear_workspace()

        dash_outer = tk.Frame(self.workspace, bg=self.BG_CANVAS)
        dash_outer.pack(fill="both", expand=True)

        hero = tk.Frame(
            dash_outer,
            bg=self.CARD_BG,
            highlightbackground=self.BORDER_LIGHT,
            highlightthickness=1,
            padx=28,
            pady=20,
        )
        hero.pack(fill="x", pady=(0, 14))

        hero_left = tk.Frame(hero, bg=self.CARD_BG)
        hero_left.pack(side="left", fill="x", expand=True)

        tk.Label(
            hero_left,
            text=f"Welcome back, {self.current_user['username']}!",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        tk.Label(
            hero_left,
            text=f"Signed in as {self.current_user['full_name']} • Active Session",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        hero_right = tk.Frame(hero, bg=self.CARD_BG)
        hero_right.pack(side="right")

        change_pw_btn = RoundedButton(
            hero_right,
            text="Change Password",
            command=self._open_change_password_dialog,
            bg_color=self.SURFACE_SOFT,
            hover_color=self.MINT_TINT,
            fg_color=self.DARK_GREEN,
            border_color=self.PRIMARY_GREEN,
            font=("Segoe UI", 10, "bold"),
            height=38,
            radius=9,
            width=155,
            parent_bg=self.CARD_BG,
        )
        change_pw_btn.pack(side="left", padx=(0, 10))

        logout_btn = RoundedButton(
            hero_right,
            text="Logout",
            command=self.logout,
            bg_color=self.PRIMARY_GREEN,
            hover_color="#842029",
            fg_color=self.TEXT_LIGHT,
            font=("Segoe UI", 10, "bold"),
            height=38,
            radius=9,
            width=110,
            parent_bg=self.CARD_BG,
        )
        logout_btn.pack(side="left")

        grid_frame = tk.Frame(dash_outer, bg=self.BG_CANVAS)
        grid_frame.pack(fill="both", expand=True)
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=1)

        profile_card = tk.Frame(
            grid_frame,
            bg=self.CARD_BG,
            highlightbackground=self.BORDER_LIGHT,
            highlightthickness=1,
            padx=24,
            pady=20,
        )
        profile_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)

        tk.Label(
            profile_card,
            text="👤  User Profile Information",
            bg=self.CARD_BG,
            fg=self.DARK_GREEN,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        profile_rows = [
            ("Full Name", self.current_user["full_name"]),
            ("Username", f"@{self.current_user['username']}"),
            ("Registered Email", self.current_user["email"]),
        ]
        for k, v in profile_rows:
            row = tk.Frame(profile_card, bg=self.SURFACE_SOFT, padx=12, pady=9)
            row.pack(fill="x", pady=4)
            tk.Label(
                row,
                text=k,
                bg=self.SURFACE_SOFT,
                fg=self.TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left")
            tk.Label(
                row,
                text=str(v),
                bg=self.SURFACE_SOFT,
                fg=self.TEXT_DARK,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="right")

        acct_card = tk.Frame(
            grid_frame,
            bg=self.CARD_BG,
            highlightbackground=self.BORDER_LIGHT,
            highlightthickness=1,
            padx=24,
            pady=20,
        )
        acct_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)

        tk.Label(
            acct_card,
            text="🛡️  Account & Security Details",
            bg=self.CARD_BG,
            fg=self.DARK_GREEN,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        acct_rows = [
            ("User ID", f"#{self.current_user['id']}"),
            ("Account Status", "Verified & Active"),
            ("Member Since", self.current_user["created_at"]),
            ("Last Login", self.current_user.get("last_login") or "Current Session"),
        ]
        for k, v in acct_rows:
            row = tk.Frame(acct_card, bg=self.SURFACE_SOFT, padx=12, pady=8)
            row.pack(fill="x", pady=3)
            tk.Label(
                row,
                text=k,
                bg=self.SURFACE_SOFT,
                fg=self.TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left")
            tk.Label(
                row,
                text=str(v),
                bg=self.SURFACE_SOFT,
                fg=self.PRIMARY_GREEN if k == "Account Status" else self.TEXT_DARK,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="right")

    def _open_change_password_dialog(self) -> None:
        if not self.current_user:
            return

        modal = tk.Toplevel(self.root)
        modal.title("Change Password")
        modal.geometry("420x440")
        modal.resizable(False, False)
        modal.configure(bg=self.CARD_BG)
        modal.transient(self.root)
        modal.grab_set()

        self.root.update_idletasks()
        mx = self.root.winfo_x() + (self.root.winfo_width() - 420) // 2
        my = self.root.winfo_y() + (self.root.winfo_height() - 440) // 2
        modal.geometry(f"420x440+{max(mx, 0)}+{max(my, 0)}")

        body = tk.Frame(modal, bg=self.CARD_BG, padx=26, pady=22)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text="Change Password",
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")

        tk.Label(
            body,
            text=f"Updating password for @{self.current_user['username']}",
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 12))

        banner, banner_lbl = self._create_status_banner(body)

        cur_var, cur_entry, _ = self._add_labeled_entry(
            body, "Current Password", "Enter current password", is_password=True, icon="🔒"
        )
        new_var, new_entry, _ = self._add_labeled_entry(
            body, "New Password", "At least 6 characters", is_password=True, icon="🔑"
        )
        conf_var, conf_entry, _ = self._add_labeled_entry(
            body, "Confirm New Password", "Re-enter new password", is_password=True, icon="✅"
        )

        def save_new_password() -> None:
            cur_pw = self._clean_value(cur_var, cur_entry)
            new_pw = self._clean_value(new_var, new_entry)
            conf_pw = self._clean_value(conf_var, conf_entry)

            if not all([cur_pw, new_pw, conf_pw]):
                self._set_banner(banner, banner_lbl, "All password fields are required.", kind="error")
                return

            fresh_user = self.db.get_user_by_username(self.current_user["username"])
            if not fresh_user or not self.security.verify_password(
                cur_pw, fresh_user["password_hash"]
            ):
                self._set_banner(banner, banner_lbl, "Current password is incorrect.", kind="error")
                return

            if len(new_pw) < 6:
                self._set_banner(
                    banner, banner_lbl, "New password must be at least 6 characters.", kind="error"
                )
                return

            if new_pw != conf_pw:
                self._set_banner(
                    banner, banner_lbl, "New password and confirmation do not match.", kind="error"
                )
                return

            ok, msg = self.db.update_password(
                fresh_user["id"], self.security.hash_password(new_pw)
            )
            if not ok:
                self._set_banner(banner, banner_lbl, msg, kind="error")
                return

            messagebox.showinfo("Password Changed", "Your password has been updated successfully.")
            modal.destroy()

        btn_row = tk.Frame(body, bg=self.CARD_BG)
        btn_row.pack(fill="x", pady=(6, 0))

        RoundedButton(
            btn_row,
            text="Save Password",
            command=save_new_password,
            bg_color=self.PRIMARY_GREEN,
            hover_color=self.PRIMARY_HOVER,
            fg_color=self.TEXT_LIGHT,
            font=("Segoe UI", 10, "bold"),
            height=38,
            radius=9,
            width=175,
            parent_bg=self.CARD_BG,
        ).pack(side="left")

        RoundedButton(
            btn_row,
            text="Cancel",
            command=modal.destroy,
            bg_color=self.CARD_BG,
            hover_color=self.SURFACE_SOFT,
            fg_color=self.TEXT_MUTED,
            border_color="#CBD5E1",
            font=("Segoe UI", 10, "bold"),
            height=38,
            radius=9,
            width=155,
            parent_bg=self.CARD_BG,
        ).pack(side="right")

    def logout(self) -> None:
        self.current_user = None
        self.show_login_page()

    def _exit_application(self) -> None:
        if messagebox.askyesno("Exit Application", "Are you sure you want to exit VerdantID?"):
            self.root.destroy()


def main() -> None:
    root = tk.Tk()
    AuthManagementApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
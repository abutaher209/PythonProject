#!/usr/bin/env python3
"""
Advanced Library Management System
Built with Python Tkinter & SQLite3

Features:
- Modern, responsive UI (supports window resize & maximize)
- Separate Login Portal, Public/User Library Dashboard, and Admin Dashboard
- Secure PBKDF2-HMAC-SHA256 Admin Authentication & Logout
- Full Book CRUD (Add, Edit, Delete, Duplicate Book ID prevention)
- Optional Book Cover Image upload & live thumbnail preview
- Multi-mode Book Search (All, Book Name, Author Name, Book ID)
- Read Online in default web browser with URL validation
- Admin-only Book Download with live progress bar & Google Drive share link support
"""

import hashlib
import hmac
import os
import re
import shutil
import sqlite3
import threading
import tkinter as tk
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


# ==============================================================================
# CONFIGURATION & THEME CONSTANTS
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "library_system.db")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "Downloaded_Books")
COVERS_DIR = os.path.join(BASE_DIR, "book_covers")

APP_TITLE = "OpenLibrary — Advanced Library Management System"

COLORS = {
    "sidebar_bg": "#0F172A",       # Deep Slate Navy
    "sidebar_hover": "#1E293B",    # Slate Hover
    "sidebar_active": "#2563EB",   # Vibrant Royal Blue
    "sidebar_text": "#F8FAFC",     # Off-White
    "sidebar_muted": "#94A3B8",    # Muted Slate
    "bg_main": "#F1F5F9",          # Cool Light Gray Canvas
    "card_bg": "#FFFFFF",          # Pure White Card
    "border": "#CBD5E1",           # Subtle Slate Border
    "text_primary": "#0F172A",     # Dark Slate Text
    "text_secondary": "#475569",   # Secondary Text
    "primary": "#2563EB",          # Primary Blue
    "primary_hover": "#1D4ED8",
    "success": "#059669",          # Emerald Green (Read Online / Add)
    "success_hover": "#047857",
    "info": "#0284C7",             # Sky Blue (Download)
    "info_hover": "#0369A1",
    "warning": "#D97706",          # Amber (Edit / Update)
    "warning_hover": "#B45309",
    "danger": "#DC2626",           # Crimson Red (Delete / Logout)
    "danger_hover": "#B91C1C",
    "neutral": "#475569",          # Neutral Slate Button
    "neutral_hover": "#334155",
    "row_even": "#FFFFFF",
    "row_odd": "#F8FAFC",
    "row_select": "#DBEAFE",
}

FONTS = {
    "brand": ("Segoe UI", 16, "bold"),
    "title": ("Segoe UI", 18, "bold"),
    "subtitle": ("Segoe UI", 11),
    "heading": ("Segoe UI", 13, "bold"),
    "subheading": ("Segoe UI", 10, "bold"),
    "body": ("Segoe UI", 10),
    "body_bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "stat_num": ("Segoe UI", 22, "bold"),
}


# ==============================================================================
# SECURITY & URL HELPERS
# ==============================================================================
def hash_password(password: str, salt_hex: str = None) -> tuple[str, str]:
    """Hash a password securely using PBKDF2-HMAC-SHA256 with a random salt."""
    if salt_hex is None:
        salt_bytes = os.urandom(16)
        salt_hex = salt_bytes.hex()
    else:
        salt_bytes = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 120_000)
    return dk.hex(), salt_hex


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    computed_hash, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(computed_hash, stored_hash)


def is_valid_url(url: str) -> bool:
    """Check if a string is a valid HTTP/HTTPS URL."""
    if not url:
        return False
    parsed = urllib.parse.urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def resolve_download_url(url: str) -> tuple[str, bool]:
    """
    Convert Google Drive / Google Docs share links into direct download URLs.
    Returns (resolved_url, is_google_drive).
    """
    url = url.strip()
    if "drive.google.com" in url:
        # Pattern 1: /file/d/<ID>/...
        m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", url)
        if not m:
            # Pattern 2: ?id=<ID> or &id=<ID>
            m = re.search(r"[?&]id=([a-zA-Z0-9_-]+)", url)
        if m:
            file_id = m.group(1)
            return f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t", True

    if "docs.google.com" in url:
        m = re.search(r"/(document|spreadsheets|presentation)/d/([a-zA-Z0-9_-]+)", url)
        if m:
            doc_type, file_id = m.group(1), m.group(2)
            fmt = "xlsx" if doc_type == "spreadsheets" else "pdf"
            return f"https://docs.google.com/{doc_type}/d/{file_id}/export?format={fmt}", True

    return url, False


def sanitize_filename(name: str) -> str:
    """Sanitize a string so it is safe to use as a filename on Windows/macOS/Linux."""
    cleaned = re.sub(r'[\\/*?:"<>|]+', "_", name).strip()
    return cleaned or "downloaded_book"


def infer_extension(content_type: str, fallback_url: str) -> str:
    """Infer file extension from HTTP Content-Type header or URL path."""
    ct = (content_type or "").lower()
    mapping = {
        "application/pdf": ".pdf",
        "application/epub+zip": ".epub",
        "text/plain": ".txt",
        "text/html": ".html",
        "application/zip": ".zip",
        "application/msword": ".doc",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    }
    for mime, ext in mapping.items():
        if mime in ct:
            return ext

    path = urllib.parse.urlparse(fallback_url).path
    _, ext = os.path.splitext(path)
    if ext and len(ext) <= 6:
        return ext
    return ".pdf"


# ==============================================================================
# DATABASE MANAGER (SQLite3)
# ==============================================================================
class DatabaseManager:
    """Handles all SQLite persistence for Admins, Books, and App Metadata."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        os.makedirs(COVERS_DIR, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    book_id TEXT PRIMARY KEY,
                    book_name TEXT NOT NULL,
                    author_name TEXT NOT NULL,
                    cover_image TEXT DEFAULT '',
                    read_url TEXT DEFAULT '',
                    download_url TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS app_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            # Seed default admin if none exists
            cur.execute("SELECT COUNT(*) FROM admins")
            if cur.fetchone()[0] == 0:
                pw_hash, salt = hash_password("admin123")
                cur.execute(
                    """
                    INSERT INTO admins (username, password_hash, salt, full_name, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    ("admin", pw_hash, salt, "Chief Librarian (Admin)", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )

            # Seed initial sample books ONLY on first database initialization
            cur.execute("SELECT value FROM app_meta WHERE key = 'initial_seed_done'")
            if cur.fetchone() is None:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                sample_books = [
                    (
                        "BK-101",
                        "Think Python: How to Think Like a Computer Scientist",
                        "Allen B. Downey",
                        "",
                        "https://greenteapress.com/thinkpython2/html/index.html",
                        "https://greenteapress.com/thinkpython2/thinkpython2.pdf",
                        now,
                        now,
                    ),
                    (
                        "BK-102",
                        "Automate the Boring Stuff with Python",
                        "Al Sweigart",
                        "",
                        "https://automatetheboringstuff.com/",
                        "https://www.gutenberg.org/cache/epub/1342/pg1342.txt",
                        now,
                        now,
                    ),
                    (
                        "BK-103",
                        "Pride and Prejudice",
                        "Jane Austen",
                        "",
                        "https://www.gutenberg.org/ebooks/1342",
                        "https://www.gutenberg.org/cache/epub/1342/pg1342.txt",
                        now,
                        now,
                    ),
                    (
                        "BK-104",
                        "A Byte of Python",
                        "Swaroop C H",
                        "",
                        "https://python.swaroopch.com/",
                        "https://www.gutenberg.org/cache/epub/84/pg84.txt",
                        now,
                        now,
                    ),
                    (
                        "BK-105",
                        "Introduction to Algorithms (Reference Guide)",
                        "Thomas H. Cormen",
                        "",
                        "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/",
                        "",
                        now,
                        now,
                    ),
                ]
                cur.executemany(
                    """
                    INSERT OR IGNORE INTO books
                    (book_id, book_name, author_name, cover_image, read_url, download_url, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    sample_books,
                )
                cur.execute(
                    "INSERT INTO app_meta (key, value) VALUES ('initial_seed_done', '1')"
                )
            conn.commit()

    # ---- Admin Operations ----
    def authenticate_admin(self, username: str, password: str) -> dict | None:
        username = username.strip()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM admins WHERE username = ?", (username,))
            row = cur.fetchone()
            if row and verify_password(password, row["password_hash"], row["salt"]):
                return dict(row)
        return None

    def update_admin_password(self, username: str, new_password: str) -> bool:
        pw_hash, salt = hash_password(new_password)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE admins SET password_hash = ?, salt = ? WHERE username = ?",
                (pw_hash, salt, username),
            )
            conn.commit()
            return cur.rowcount > 0

    # ---- Book Operations ----
    def get_all_books(self) -> list[dict]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM books ORDER BY book_id ASC")
            return [dict(r) for r in cur.fetchall()]

    def get_book_by_id(self, book_id: str) -> dict | None:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM books WHERE book_id = ?", (book_id.strip(),))
            row = cur.fetchone()
            return dict(row) if row else None

    def search_books(self, query: str, mode: str = "All") -> list[dict]:
        q = f"%{query.strip()}%"
        with self._connect() as conn:
            cur = conn.cursor()
            if mode == "Book Name":
                cur.execute(
                    "SELECT * FROM books WHERE book_name LIKE ? ORDER BY book_id ASC",
                    (q,),
                )
            elif mode == "Author Name":
                cur.execute(
                    "SELECT * FROM books WHERE author_name LIKE ? ORDER BY book_id ASC",
                    (q,),
                )
            elif mode == "Book ID":
                cur.execute(
                    "SELECT * FROM books WHERE book_id LIKE ? ORDER BY book_id ASC",
                    (q,),
                )
            else:
                cur.execute(
                    """
                    SELECT * FROM books
                    WHERE book_id LIKE ? OR book_name LIKE ? OR author_name LIKE ?
                    ORDER BY book_id ASC
                    """,
                    (q, q, q),
                )
            return [dict(r) for r in cur.fetchall()]

    def add_book(
        self,
        book_id: str,
        book_name: str,
        author_name: str,
        cover_image: str = "",
        read_url: str = "",
        download_url: str = "",
    ) -> tuple[bool, str]:
        book_id = book_id.strip()
        book_name = book_name.strip()
        author_name = author_name.strip()
        cover_image = cover_image.strip()
        read_url = read_url.strip()
        download_url = download_url.strip()

        if not book_id or not book_name or not author_name:
            return False, "Book ID, Book Name, and Author Name are required."

        if self.get_book_by_id(book_id) is not None:
            return False, f"Duplicate Book ID '{book_id}'! Please enter a unique Book ID."

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO books
                    (book_id, book_name, author_name, cover_image, read_url, download_url, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (book_id, book_name, author_name, cover_image, read_url, download_url, now, now),
                )
                conn.commit()
            return True, f"Book '{book_name}' (ID: {book_id}) added successfully!"
        except sqlite3.IntegrityError:
            return False, f"Duplicate Book ID '{book_id}'! Book ID must be unique."
        except Exception as exc:
            return False, f"Database error: {exc}"

    def update_book(
        self,
        original_book_id: str,
        new_book_id: str,
        book_name: str,
        author_name: str,
        cover_image: str = "",
        read_url: str = "",
        download_url: str = "",
    ) -> tuple[bool, str]:
        original_book_id = original_book_id.strip()
        new_book_id = new_book_id.strip()
        book_name = book_name.strip()
        author_name = author_name.strip()
        cover_image = cover_image.strip()
        read_url = read_url.strip()
        download_url = download_url.strip()

        if not new_book_id or not book_name or not author_name:
            return False, "Book ID, Book Name, and Author Name are required."

        if self.get_book_by_id(original_book_id) is None:
            return False, f"Original book '{original_book_id}' not found."

        if new_book_id != original_book_id and self.get_book_by_id(new_book_id) is not None:
            return False, f"Duplicate Book ID '{new_book_id}'! Another book already uses this ID."

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    UPDATE books
                    SET book_id = ?, book_name = ?, author_name = ?,
                        cover_image = ?, read_url = ?, download_url = ?, updated_at = ?
                    WHERE book_id = ?
                    """,
                    (
                        new_book_id,
                        book_name,
                        author_name,
                        cover_image,
                        read_url,
                        download_url,
                        now,
                        original_book_id,
                    ),
                )
                conn.commit()
            return True, f"Book '{book_name}' updated successfully!"
        except sqlite3.IntegrityError:
            return False, f"Duplicate Book ID '{new_book_id}'!"
        except Exception as exc:
            return False, f"Database error: {exc}"

    def delete_book(self, book_id: str) -> tuple[bool, str]:
        book_id = book_id.strip()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM books WHERE book_id = ?", (book_id,))
            conn.commit()
            if cur.rowcount > 0:
                return True, f"Book '{book_id}' deleted successfully."
            return False, f"Book '{book_id}' was not found."

    def get_stats(self) -> dict:
        books = self.get_all_books()
        total = len(books)
        readable = sum(1 for b in books if b.get("read_url", "").strip())
        downloadable = sum(1 for b in books if b.get("download_url", "").strip())
        downloaded_count = 0
        if os.path.isdir(DOWNLOAD_DIR):
            downloaded_count = len(
                [f for f in os.listdir(DOWNLOAD_DIR) if os.path.isfile(os.path.join(DOWNLOAD_DIR, f))]
            )
        return {
            "total": total,
            "readable": readable,
            "downloadable": downloadable,
            "downloaded": downloaded_count,
        }


# ==============================================================================
# UI COMPONENTS: STYLED BUTTON & DOWNLOAD PROGRESS DIALOG
# ==============================================================================
class FlatButton(tk.Button):
    """Modern flat button with automatic hover feedback."""

    def __init__(self, master, bg_color, hover_color, fg_color="#FFFFFF", **kwargs):
        super().__init__(
            master,
            bg=bg_color,
            fg=fg_color,
            activebackground=hover_color,
            activeforeground=fg_color,
            relief="flat",
            bd=0,
            cursor="hand2",
            **kwargs,
        )
        self._bg = bg_color
        self._hover = hover_color
        self.bind("<Enter>", lambda e: self.configure(bg=self._hover) if self["state"] != "disabled" else None)
        self.bind("<Leave>", lambda e: self.configure(bg=self._bg) if self["state"] != "disabled" else None)


class DownloadProgressDialog(tk.Toplevel):
    """Modal progress dialog for downloading books with real-time progress bar."""

    def __init__(self, parent, book: dict):
        super().__init__(parent)
        self.book = book
        self.title("Downloading Book")
        self.geometry("480x230")
        self.resizable(False, False)
        self.configure(bg=COLORS["card_bg"])
        self.transient(parent)
        self.grab_set()

        # Center over parent
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() // 2) - 240
        py = parent.winfo_rooty() + (parent.winfo_height() // 2) - 115
        self.geometry(f"+{max(px, 50)}+{max(py, 50)}")

        self._cancelled = False
        self._saved_path = None

        container = tk.Frame(self, bg=COLORS["card_bg"], padx=24, pady=20)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text="Downloading Book File",
            font=FONTS["heading"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w")

        tk.Label(
            container,
            text=f"{book['book_name']} ({book['book_id']})",
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["primary"],
            wraplength=430,
            justify="left",
        ).pack(anchor="w", pady=(4, 12))

        self.status_var = tk.StringVar(value="Connecting to server...")
        tk.Label(
            container,
            textvariable=self.status_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
        ).pack(anchor="w", pady=(0, 6))

        self.progress = ttk.Progressbar(container, mode="determinate", length=430, maximum=100)
        self.progress.pack(fill="x", pady=(0, 6))

        self.detail_var = tk.StringVar(value="0%")
        tk.Label(
            container,
            textvariable=self.detail_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
        ).pack(anchor="e")

        btn_row = tk.Frame(container, bg=COLORS["card_bg"])
        btn_row.pack(fill="x", pady=(12, 0))

        self.action_btn = FlatButton(
            btn_row,
            bg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text="Cancel",
            font=FONTS["body_bold"],
            padx=16,
            pady=6,
            command=self._on_cancel_or_close,
        )
        self.action_btn.pack(side="right")

        self.open_folder_btn = FlatButton(
            btn_row,
            bg_color=COLORS["success"],
            hover_color=COLORS["success_hover"],
            text="Open Folder",
            font=FONTS["body_bold"],
            padx=16,
            pady=6,
            command=self._open_download_folder,
        )

        self.protocol("WM_DELETE_WINDOW", self._on_cancel_or_close)
        threading.Thread(target=self._download_worker, daemon=True).start()

    def _on_cancel_or_close(self):
        self._cancelled = True
        self.destroy()

    def _open_download_folder(self):
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(DOWNLOAD_DIR)
            elif os.uname().sysname == "Darwin":
                os.system(f'open "{DOWNLOAD_DIR}"')
            else:
                os.system(f'xdg-open "{DOWNLOAD_DIR}"')
        except Exception as exc:
            messagebox.showinfo("Download Location", f"Saved in:\n{DOWNLOAD_DIR}\n({exc})", parent=self)

    def _download_worker(self):
        raw_url = self.book.get("download_url", "").strip()
        resolved_url, is_gdrive = resolve_download_url(raw_url)

        try:
            os.makedirs(DOWNLOAD_DIR, exist_ok=True)
            req = urllib.request.Request(
                resolved_url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
                    )
                },
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                content_type = response.headers.get("Content-Type", "")
                content_disp = response.headers.get("Content-Disposition", "")
                total_size_hdr = response.headers.get("Content-Length")
                total_size = int(total_size_hdr) if total_size_hdr and total_size_hdr.isdigit() else 0

                # Handle Google Drive virus-scan HTML confirmation page if returned
                if is_gdrive and "text/html" in content_type.lower() and not content_disp:
                    html_body = response.read().decode("utf-8", errors="ignore")
                    confirm_match = re.search(r'name="confirm"\s+value="([^"]+)"', html_body)
                    uuid_match = re.search(r'name="uuid"\s+value="([^"]+)"', html_body)
                    id_match = re.search(r'name="id"\s+value="([^"]+)"', html_body)
                    if id_match:
                        params = {"id": id_match.group(1), "export": "download"}
                        if confirm_match:
                            params["confirm"] = confirm_match.group(1)
                        if uuid_match:
                            params["uuid"] = uuid_match.group(1)
                        confirm_url = "https://drive.usercontent.google.com/download?" + urllib.parse.urlencode(params)
                        req2 = urllib.request.Request(confirm_url, headers={"User-Agent": "Mozilla/5.0"})
                        response = urllib.request.urlopen(req2, timeout=30)
                        content_type = response.headers.get("Content-Type", "")
                        content_disp = response.headers.get("Content-Disposition", "")
                        total_size_hdr = response.headers.get("Content-Length")
                        total_size = int(total_size_hdr) if total_size_hdr and total_size_hdr.isdigit() else 0

                # Determine target filename
                filename = None
                if content_disp:
                    fn_star = re.search(r"filename\*=UTF-8''([^;]+)", content_disp, re.IGNORECASE)
                    fn_plain = re.search(r'filename="?([^";]+)"?', content_disp, re.IGNORECASE)
                    if fn_star:
                        filename = urllib.parse.unquote(fn_star.group(1))
                    elif fn_plain:
                        filename = fn_plain.group(1)

                if not filename:
                    ext = infer_extension(content_type, resolved_url)
                    filename = f"{sanitize_filename(self.book['book_id'])}_{sanitize_filename(self.book['book_name'])}{ext}"
                else:
                    filename = sanitize_filename(filename)

                target_path = os.path.join(DOWNLOAD_DIR, filename)
                # Avoid overwriting different file unintentionally by numbering if needed
                base_name, ext = os.path.splitext(target_path)
                counter = 1
                while os.path.exists(target_path):
                    target_path = f"{base_name}_{counter}{ext}"
                    counter += 1

                if total_size == 0:
                    self.after(0, lambda: self.progress.configure(mode="indeterminate"))
                    self.after(0, lambda: self.progress.start(12))

                self.after(0, lambda: self.status_var.set(f"Saving to: {os.path.basename(target_path)}"))

                downloaded = 0
                chunk_size = 8192
                with open(target_path, "wb") as out_file:
                    while True:
                        if self._cancelled:
                            out_file.close()
                            if os.path.exists(target_path):
                                os.remove(target_path)
                            return
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        out_file.write(chunk)
                        downloaded += len(chunk)

                        if total_size > 0:
                            pct = min(100.0, (downloaded / total_size) * 100.0)
                            mb_done = downloaded / (1024 * 1024)
                            mb_total = total_size / (1024 * 1024)
                            self.after(
                                0,
                                lambda p=pct, d=mb_done, t=mb_total: self._update_progress(
                                    p, f"{p:.1f}%  ({d:.2f} MB / {t:.2f} MB)"
                                ),
                            )
                        else:
                            kb_done = downloaded / 1024
                            self.after(0, lambda k=kb_done: self.detail_var.set(f"Downloaded: {k:.1f} KB"))

                self._saved_path = target_path
                self.after(0, lambda: self._on_complete(target_path))

        except Exception as exc:
            if not self._cancelled:
                self.after(0, lambda e=str(exc): self._on_error(e))

    def _update_progress(self, pct: float, detail: str):
        if self.winfo_exists():
            self.progress["value"] = pct
            self.detail_var.set(detail)

    def _on_complete(self, saved_path: str):
        if not self.winfo_exists():
            return
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.status_var.set("Download completed successfully!")
        self.detail_var.set(f"Saved: {os.path.basename(saved_path)}")
        self.action_btn.configure(text="Close", bg=COLORS["primary"], activebackground=COLORS["primary_hover"])
        self.action_btn._bg = COLORS["primary"]
        self.action_btn._hover = COLORS["primary_hover"]
        self.open_folder_btn.pack(side="right", padx=(0, 8))
        messagebox.showinfo(
            "Download Successful",
            f"Book downloaded successfully!\n\nSaved to:\n{saved_path}",
            parent=self,
        )

    def _on_error(self, error_msg: str):
        if not self.winfo_exists():
            return
        self.progress.stop()
        self.status_var.set("Download failed.")
        self.detail_var.set("Error occurred during download.")
        self.action_btn.configure(text="Close")
        messagebox.showerror(
            "Download Failed",
            f"Could not download the book.\n\nReason: {error_msg}\n\n"
            "Please check the Download URL or your internet connection.",
            parent=self,
        )


# ==============================================================================
# SCREEN 1: SEPARATE LOGIN & PORTAL SCREEN
# ==============================================================================
class LoginScreen(tk.Frame):
    """
    Dedicated Login & Entry Screen:
    - Left Panel: Public Library Reader Access (General User Mode)
    - Right Panel: Admin Login Form (Username & Password)
    """

    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg_main"])
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        wrapper = tk.Frame(self, bg=COLORS["bg_main"])
        wrapper.grid(row=0, column=0, sticky="nsew", padx=40, pady=40)
        wrapper.grid_rowconfigure(0, weight=1)
        wrapper.grid_columnconfigure(0, weight=1)
        wrapper.grid_columnconfigure(1, weight=1)

        # ---- Left Hero Card: Library Reader Access ----
        left_card = tk.Frame(wrapper, bg=COLORS["sidebar_bg"], padx=40, pady=40)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        tk.Label(
            left_card,
            text="OpenLibrary",
            font=("Segoe UI", 12, "bold"),
            bg=COLORS["sidebar_bg"],
            fg="#38BDF8",
        ).pack(anchor="w")

        tk.Label(
            left_card,
            text="Digital Library\nManagement System",
            font=("Segoe UI", 26, "bold"),
            bg=COLORS["sidebar_bg"],
            fg=COLORS["sidebar_text"],
            justify="left",
        ).pack(anchor="w", pady=(12, 16))

        tk.Label(
            left_card,
            text=(
                "Explore our curated digital catalog, search books instantly by "
                "Title, Author, or Book ID, and read books online directly in your browser."
            ),
            font=FONTS["subtitle"],
            bg=COLORS["sidebar_bg"],
            fg=COLORS["sidebar_muted"],
            wraplength=400,
            justify="left",
        ).pack(anchor="w", pady=(0, 28))

        features = [
            "Search catalog by Book Name, Author, or ID",
            "Read books online directly in your browser",
            "Admin-controlled book management & downloads",
            "Persistent SQLite storage with cover previews",
        ]
        for feat in features:
            row = tk.Frame(left_card, bg=COLORS["sidebar_bg"])
            row.pack(anchor="w", pady=4)
            tk.Label(row, text="✓", font=FONTS["body_bold"], bg=COLORS["sidebar_bg"], fg="#34D399").pack(side="left")
            tk.Label(
                row, text=f"  {feat}", font=FONTS["body"], bg=COLORS["sidebar_bg"], fg=COLORS["sidebar_text"]
            ).pack(side="left")

        FlatButton(
            left_card,
            bg_color=COLORS["success"],
            hover_color=COLORS["success_hover"],
            text="Open Library Dashboard (Reader Mode)  →",
            font=("Segoe UI", 11, "bold"),
            padx=22,
            pady=12,
            command=self.app.open_library_dashboard,
        ).pack(anchor="w", pady=(34, 0))

        # ---- Right Card: Admin Login Interface ----
        right_card = tk.Frame(
            wrapper,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=40,
            pady=40,
        )
        right_card.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

        tk.Label(
            right_card,
            text="Admin Login",
            font=("Segoe UI", 22, "bold"),
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w")

        tk.Label(
            right_card,
            text="Sign in with your administrator credentials to manage books and download files.",
            font=FONTS["body"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
            wraplength=380,
            justify="left",
        ).pack(anchor="w", pady=(6, 24))

        tk.Label(
            right_card,
            text="Admin Username",
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w", pady=(0, 6))

        self.username_var = tk.StringVar()
        self.username_entry = tk.Entry(
            right_card,
            textvariable=self.username_var,
            font=("Segoe UI", 11),
            bg="#F8FAFC",
            fg=COLORS["text_primary"],
            relief="solid",
            bd=1,
        )
        self.username_entry.pack(fill="x", ipady=8, pady=(0, 16))

        tk.Label(
            right_card,
            text="Password",
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w", pady=(0, 6))

        self.password_var = tk.StringVar()
        self.password_entry = tk.Entry(
            right_card,
            textvariable=self.password_var,
            font=("Segoe UI", 11),
            show="•",
            bg="#F8FAFC",
            fg=COLORS["text_primary"],
            relief="solid",
            bd=1,
        )
        self.password_entry.pack(fill="x", ipady=8, pady=(0, 10))

        self.show_pw_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            right_card,
            text="Show Password",
            variable=self.show_pw_var,
            command=self._toggle_password,
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
            activebackground=COLORS["card_bg"],
            font=FONTS["small"],
        ).pack(anchor="w", pady=(0, 18))

        self.error_var = tk.StringVar(value="")
        self.error_label = tk.Label(
            right_card,
            textvariable=self.error_var,
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["danger"],
            wraplength=380,
            justify="left",
        )
        self.error_label.pack(anchor="w", pady=(0, 10))

        FlatButton(
            right_card,
            bg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text="Login to Admin Dashboard",
            font=("Segoe UI", 11, "bold"),
            padx=20,
            pady=12,
            command=self._attempt_login,
        ).pack(fill="x")

        # Helpful default credential hint box
        hint_box = tk.Frame(right_card, bg="#EFF6FF", padx=14, pady=10)
        hint_box.pack(fill="x", pady=(22, 0))
        tk.Label(
            hint_box,
            text="Default Admin Credentials:   Username: admin   |   Password: admin123",
            font=FONTS["small"],
            bg="#EFF6FF",
            fg="#1E40AF",
        ).pack(anchor="w")

        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus_set())
        self.password_entry.bind("<Return>", lambda e: self._attempt_login())

    def _toggle_password(self):
        self.password_entry.configure(show="" if self.show_pw_var.get() else "•")

    def reset_form(self):
        self.username_var.set("")
        self.password_var.set("")
        self.error_var.set("")
        self.username_entry.focus_set()

    def _attempt_login(self):
        username = self.username_var.get().strip()
        password = self.password_var.get()

        if not username or not password:
            self.error_var.set("Please enter both Username and Password.")
            messagebox.showwarning("Missing Credentials", "Please enter both Username and Password.", parent=self)
            return

        admin = self.app.db.authenticate_admin(username, password)
        if admin:
            self.error_var.set("")
            self.password_var.set("")
            self.app.login_success(admin)
        else:
            self.error_var.set("Invalid Username or Password! Please try again.")
            messagebox.showerror(
                "Login Failed",
                "Incorrect Username or Password!\nPlease check your credentials and try again.",
                parent=self,
            )


# ==============================================================================
# SCREEN 2: LIBRARY DASHBOARD (USER & ADMIN READ/DOWNLOAD WINDOW)
# ==============================================================================
class LibraryDashboard(tk.Frame):
    """
    Main Library Window:
    - Always-visible Sidebar for navigation (Library Catalog, Admin Dashboard / Admin Login, Logout)
    - Multi-mode Search Bar (All, Book Name, Author Name, Book ID)
    - Responsive Book Table with direct Read Online & Download columns + Book Cover Preview Card
    - Always-visible Action Buttons (Read Online & Download Book) so no button is ever hidden
    """

    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg_main"])
        self.app = app
        self._cover_photo = None
        self._build_ui()

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ---- Sidebar ----
        sidebar = tk.Frame(self, bg=COLORS["sidebar_bg"], width=240)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        tk.Label(
            sidebar,
            text="OpenLibrary",
            font=FONTS["brand"],
            bg=COLORS["sidebar_bg"],
            fg="#38BDF8",
        ).pack(anchor="w", padx=22, pady=(24, 4))

        self.role_badge_var = tk.StringVar(value="Mode: Public Reader")
        self.role_badge = tk.Label(
            sidebar,
            textvariable=self.role_badge_var,
            font=FONTS["small"],
            bg="#1E293B",
            fg="#E2E8F0",
            padx=10,
            pady=4,
        )
        self.role_badge.pack(anchor="w", padx=22, pady=(4, 24))

        FlatButton(
            sidebar,
            bg_color=COLORS["sidebar_active"],
            hover_color=COLORS["primary_hover"],
            text="  Library Catalog",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self.refresh_books,
        ).pack(fill="x", padx=14, pady=4)

        self.admin_nav_btn = FlatButton(
            sidebar,
            bg_color=COLORS["sidebar_hover"],
            hover_color=COLORS["primary"],
            text="  Admin Login",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self._handle_admin_nav,
        )
        self.admin_nav_btn.pack(fill="x", padx=14, pady=4)

        self.logout_btn = FlatButton(
            sidebar,
            bg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text="  Admin Logout",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self.app.logout_admin,
        )

        # Bottom Login Portal link
        FlatButton(
            sidebar,
            bg_color=COLORS["neutral"],
            hover_color=COLORS["neutral_hover"],
            text="← Back to Login Screen",
            font=FONTS["small"],
            padx=12,
            pady=8,
            command=self.app.show_login_screen,
        ).pack(side="bottom", fill="x", padx=14, pady=18)

        # ---- Main Content Area ----
        main = tk.Frame(self, bg=COLORS["bg_main"])
        main.grid(row=0, column=1, sticky="nsew", padx=22, pady=18)
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)

        # 1. Header Bar
        header = tk.Frame(main, bg=COLORS["bg_main"])
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Library Book Catalog",
            font=FONTS["title"],
            bg=COLORS["bg_main"],
            fg=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        self.count_var = tk.StringVar(value="Showing 0 books")
        tk.Label(
            header,
            textvariable=self.count_var,
            font=FONTS["body_bold"],
            bg=COLORS["bg_main"],
            fg=COLORS["primary"],
        ).grid(row=0, column=1, sticky="e")

        # 2. Search Bar Card
        search_card = tk.Frame(
            main,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        search_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        search_card.grid_columnconfigure(2, weight=1)

        tk.Label(
            search_card,
            text="Search By:",
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).grid(row=0, column=0, padx=(0, 8))

        self.search_mode_var = tk.StringVar(value="All")
        self.search_mode_combo = ttk.Combobox(
            search_card,
            textvariable=self.search_mode_var,
            values=["All", "Book Name", "Author Name", "Book ID"],
            state="readonly",
            width=15,
            font=FONTS["body"],
        )
        self.search_mode_combo.grid(row=0, column=1, padx=(0, 10))
        self.search_mode_combo.bind("<<ComboboxSelected>>", lambda e: self._perform_search())

        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            search_card,
            textvariable=self.search_var,
            font=FONTS["body"],
            bg="#F8FAFC",
            fg=COLORS["text_primary"],
            relief="solid",
            bd=1,
        )
        self.search_entry.grid(row=0, column=2, sticky="ew", ipady=5, padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda e: self._perform_search())
        self.search_entry.bind("<Return>", lambda e: self._perform_search())

        FlatButton(
            search_card,
            bg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text="Search",
            font=FONTS["body_bold"],
            padx=16,
            pady=5,
            command=self._perform_search,
        ).grid(row=0, column=3, padx=(0, 6))

        FlatButton(
            search_card,
            bg_color=COLORS["neutral"],
            hover_color=COLORS["neutral_hover"],
            text="Reset",
            font=FONTS["body_bold"],
            padx=14,
            pady=5,
            command=self._reset_search,
        ).grid(row=0, column=4)

        # 3. Middle Workspace: Book Table (Left) + Selected Book Preview Card (Right)
        workspace = tk.Frame(main, bg=COLORS["bg_main"])
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.grid_rowconfigure(0, weight=1)
        workspace.grid_columnconfigure(0, weight=3)
        workspace.grid_columnconfigure(1, weight=1)

        # Table Container
        table_card = tk.Frame(
            workspace,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        table_card.grid_rowconfigure(0, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        columns = ("book_id", "book_name", "author_name", "read_action", "download_action")
        self.tree = ttk.Treeview(table_card, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("book_id", text="Book ID")
        self.tree.heading("book_name", text="Book Name")
        self.tree.heading("author_name", text="Author Name")
        self.tree.heading("read_action", text="Read Online")
        self.tree.heading("download_action", text="Download Book")

        self.tree.column("book_id", width=95, minwidth=80, anchor="center")
        self.tree.column("book_name", width=260, minwidth=160, anchor="w")
        self.tree.column("author_name", width=180, minwidth=120, anchor="w")
        self.tree.column("read_action", width=120, minwidth=105, anchor="center")
        self.tree.column("download_action", width=130, minwidth=110, anchor="center")

        y_scroll = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])

        self.tree.bind("<<TreeviewSelect>>", self._on_book_select)
        self.tree.bind("<ButtonRelease-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", lambda e: self.read_selected_book())

        # Right Details & Cover Preview Card
        detail_card = tk.Frame(
            workspace,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=16,
            width=270,
        )
        detail_card.grid(row=0, column=1, sticky="nsew")
        detail_card.grid_propagate(False)

        tk.Label(
            detail_card,
            text="Selected Book Details",
            font=FONTS["heading"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w", pady=(0, 10))

        # Cover Frame
        self.cover_box = tk.Frame(
            detail_card,
            bg="#E2E8F0",
            width=150,
            height=195,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        self.cover_box.pack(pady=(0, 12))
        self.cover_box.pack_propagate(False)

        self.cover_label = tk.Label(
            self.cover_box,
            text="No Cover\nPreview",
            font=FONTS["small"],
            bg="#E2E8F0",
            fg=COLORS["text_secondary"],
            justify="center",
        )
        self.cover_label.pack(fill="both", expand=True)

        self.detail_id_var = tk.StringVar(value="Book ID: —")
        self.detail_title_var = tk.StringVar(value="Select a book from the list")
        self.detail_author_var = tk.StringVar(value="Author: —")
        self.detail_read_var = tk.StringVar(value="Read URL: —")
        self.detail_dl_var = tk.StringVar(value="Download URL: —")

        tk.Label(
            detail_card,
            textvariable=self.detail_id_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["primary"],
        ).pack(anchor="w")

        tk.Label(
            detail_card,
            textvariable=self.detail_title_var,
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
            wraplength=235,
            justify="left",
        ).pack(anchor="w", pady=(2, 4))

        tk.Label(
            detail_card,
            textvariable=self.detail_author_var,
            font=FONTS["body"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
            wraplength=235,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        tk.Label(
            detail_card,
            textvariable=self.detail_read_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["success"],
            wraplength=235,
            justify="left",
        ).pack(anchor="w", pady=2)

        tk.Label(
            detail_card,
            textvariable=self.detail_dl_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["info"],
            wraplength=235,
            justify="left",
        ).pack(anchor="w", pady=2)

        # 4. Always-Visible Bottom Action Toolbar (Never Hidden!)
        action_bar = tk.Frame(
            main,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        action_bar.grid(row=3, column=0, sticky="ew", pady=(12, 0))

        tk.Label(
            action_bar,
            text="Book Actions:",
            font=FONTS["body_bold"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(side="left", padx=(0, 14))

        self.read_btn = FlatButton(
            action_bar,
            bg_color=COLORS["success"],
            hover_color=COLORS["success_hover"],
            text="Read Online (Browser)",
            font=("Segoe UI", 10, "bold"),
            padx=20,
            pady=9,
            command=self.read_selected_book,
        )
        self.read_btn.pack(side="left", padx=(0, 12))

        self.download_btn = FlatButton(
            action_bar,
            bg_color=COLORS["info"],
            hover_color=COLORS["info_hover"],
            text="Download Book (Admin Only)",
            font=("Segoe UI", 10, "bold"),
            padx=20,
            pady=9,
            command=self.download_selected_book,
        )
        self.download_btn.pack(side="left", padx=(0, 12))

        self.dl_perm_hint_var = tk.StringVar(value="Note: Login as Admin to download books.")
        tk.Label(
            action_bar,
            textvariable=self.dl_perm_hint_var,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
        ).pack(side="right")

    def on_show(self):
        """Sync UI state with current Admin session and reload books."""
        if self.app.is_admin_logged_in():
            admin_name = self.app.current_admin.get("full_name", "Admin")
            self.role_badge_var.set(f"Admin: {admin_name}")
            self.role_badge.configure(bg="#065F46", fg="#ECFDF5")
            self.admin_nav_btn.configure(text="  Admin Dashboard")
            self.logout_btn.pack(fill="x", padx=14, pady=4)
            self.dl_perm_hint_var.set("Admin Active: Downloads enabled.")
        else:
            self.role_badge_var.set("Mode: Public Reader")
            self.role_badge.configure(bg="#1E293B", fg="#E2E8F0")
            self.admin_nav_btn.configure(text="  Admin Login")
            self.logout_btn.pack_forget()
            self.dl_perm_hint_var.set("Note: Login as Admin to download books.")

        self.refresh_books()

    def _handle_admin_nav(self):
        if self.app.is_admin_logged_in():
            self.app.show_admin_dashboard()
        else:
            self.app.show_login_screen()

    def refresh_books(self):
        self._perform_search()

    def _reset_search(self):
        self.search_var.set("")
        self.search_mode_var.set("All")
        self._perform_search()

    def _perform_search(self):
        query = self.search_var.get()
        mode = self.search_mode_var.get()
        books = self.app.db.search_books(query, mode) if query.strip() else self.app.db.get_all_books()

        for item in self.tree.get_children():
            self.tree.delete(item)

        for idx, b in enumerate(books):
            tag = "even" if idx % 2 == 0 else "odd"
            read_lbl = "[ Read Online ]" if b.get("read_url", "").strip() else "[ No URL ]"
            dl_lbl = "[ Download ]" if b.get("download_url", "").strip() else "[ No File ]"
            self.tree.insert(
                "",
                "end",
                iid=b["book_id"],
                values=(b["book_id"], b["book_name"], b["author_name"], read_lbl, dl_lbl),
                tags=(tag,),
            )

        self.count_var.set(f"Showing {len(books)} book(s)")

        if books:
            first_id = books[0]["book_id"]
            self.tree.selection_set(first_id)
            self._update_detail_panel(books[0])
        else:
            self._clear_detail_panel()

    def _get_selected_book(self) -> dict | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return self.app.db.get_book_by_id(sel[0])

    def _on_book_select(self, event=None):
        book = self._get_selected_book()
        if book:
            self._update_detail_panel(book)

    def _on_tree_click(self, event):
        """Allow clicking directly on the 'Read Online' or 'Download Book' column of any row."""
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return
        col = self.tree.identify_column(event.x)
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        self.tree.selection_set(row_id)
        book = self.app.db.get_book_by_id(row_id)
        if not book:
            return
        if col == "#4":  # read_action column
            self.read_book(book)
        elif col == "#5":  # download_action column
            self.download_book(book)

    def _clear_detail_panel(self):
        self.detail_id_var.set("Book ID: —")
        self.detail_title_var.set("No book selected")
        self.detail_author_var.set("Author: —")
        self.detail_read_var.set("Read Online: —")
        self.detail_dl_var.set("Download: —")
        self._cover_photo = None
        self.cover_label.configure(image="", text="No Cover\nPreview")

    def _update_detail_panel(self, book: dict):
        self.detail_id_var.set(f"Book ID: {book['book_id']}")
        self.detail_title_var.set(book["book_name"])
        self.detail_author_var.set(f"Author: {book['author_name']}")
        has_read = bool(book.get("read_url", "").strip())
        has_dl = bool(book.get("download_url", "").strip())
        self.detail_read_var.set("Read Online: Available" if has_read else "Read Online: Not Provided")
        self.detail_dl_var.set("Download: Available (Admin)" if has_dl else "Download: Not Provided")

        cover_path = book.get("cover_image", "").strip()
        if cover_path and os.path.isfile(cover_path):
            self._load_cover_thumbnail(cover_path, 148, 193)
        else:
            self._cover_photo = None
            self.cover_label.configure(image="", text="No Cover\nImage")

    def _load_cover_thumbnail(self, path: str, width: int, height: int):
        try:
            if PIL_AVAILABLE:
                img = Image.open(path)
                img.thumbnail((width, height), Image.Resampling.LANCZOS)
                self._cover_photo = ImageTk.PhotoImage(img)
                self.cover_label.configure(image=self._cover_photo, text="")
            else:
                photo = tk.PhotoImage(file=path)
                self._cover_photo = photo
                self.cover_label.configure(image=self._cover_photo, text="")
        except Exception:
            self._cover_photo = None
            self.cover_label.configure(image="", text="Cover Preview\nUnavailable")

    def read_selected_book(self):
        book = self._get_selected_book()
        if not book:
            messagebox.showwarning("No Book Selected", "Please select a book from the table first.", parent=self)
            return
        self.read_book(book)

    def read_book(self, book: dict):
        read_url = book.get("read_url", "").strip()
        if not read_url:
            messagebox.showerror(
                "Read URL Missing",
                f"No Read Online URL is configured for '{book['book_name']}'.\n\n"
                "An Admin can add a Read URL from the Admin Dashboard.",
                parent=self,
            )
            return
        if not is_valid_url(read_url):
            messagebox.showerror(
                "Invalid Read URL",
                f"The Read URL for '{book['book_name']}' is invalid:\n{read_url}",
                parent=self,
            )
            return
        webbrowser.open_new_tab(read_url)

    def download_selected_book(self):
        book = self._get_selected_book()
        if not book:
            messagebox.showwarning("No Book Selected", "Please select a book from the table first.", parent=self)
            return
        self.download_book(book)

    def download_book(self, book: dict):
        # Strictly enforce Admin-only downloads
        if not self.app.is_admin_logged_in():
            go_login = messagebox.askyesno(
                "Admin Access Required",
                "Only a logged-in Admin can download books.\n"
                "General users can read books online in the browser.\n\n"
                "Would you like to go to the Admin Login screen now?",
                parent=self,
            )
            if go_login:
                self.app.show_login_screen()
            return

        download_url = book.get("download_url", "").strip()
        if not download_url:
            messagebox.showerror(
                "Download URL Missing",
                f"No Download URL is available for '{book['book_name']}'.\n\n"
                "Please edit this book in the Admin Dashboard to add a Download URL.",
                parent=self,
            )
            return

        if not is_valid_url(download_url):
            messagebox.showerror(
                "Invalid Download URL",
                f"The Download URL for '{book['book_name']}' is invalid:\n{download_url}",
                parent=self,
            )
            return

        DownloadProgressDialog(self, book)


# ==============================================================================
# SCREEN 3: ADMIN PROFILE & MANAGEMENT DASHBOARD
# ==============================================================================
class AdminDashboard(tk.Frame):
    """
    Dedicated Admin Dashboard:
    - Admin Profile & KPI Stats (Total Books, Online Readable, Downloadable, Downloaded Files)
    - Book Management Form (Book ID, Book Name, Author Name, Book Cover Image, Read URL, Download URL)
    - Add New Book, Edit/Update Book, Delete Book (with Duplicate Book ID validation)
    - Search & Manage Books Table
    - Switch to Library View (with Admin download rights) & Admin Logout
    """

    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg_main"])
        self.app = app
        self._editing_original_id = None
        self._form_cover_photo = None
        self._build_ui()

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ---- Left Admin Sidebar ----
        sidebar = tk.Frame(self, bg=COLORS["sidebar_bg"], width=245)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        tk.Label(
            sidebar,
            text="OpenLibrary ADMIN",
            font=FONTS["brand"],
            bg=COLORS["sidebar_bg"],
            fg="#38BDF8",
        ).pack(anchor="w", padx=22, pady=(24, 4))

        # Admin Profile Card inside Sidebar
        profile_box = tk.Frame(sidebar, bg="#1E293B", padx=14, pady=12)
        profile_box.pack(fill="x", padx=14, pady=(8, 20))

        self.admin_name_var = tk.StringVar(value="Chief Librarian")
        self.admin_user_var = tk.StringVar(value="@admin")

        tk.Label(
            profile_box,
            text="ADMIN PROFILE",
            font=("Segoe UI", 8, "bold"),
            bg="#1E293B",
            fg="#38BDF8",
        ).pack(anchor="w")

        tk.Label(
            profile_box,
            textvariable=self.admin_name_var,
            font=FONTS["body_bold"],
            bg="#1E293B",
            fg=COLORS["sidebar_text"],
        ).pack(anchor="w", pady=(4, 0))

        tk.Label(
            profile_box,
            textvariable=self.admin_user_var,
            font=FONTS["small"],
            bg="#1E293B",
            fg=COLORS["sidebar_muted"],
        ).pack(anchor="w")

        FlatButton(
            sidebar,
            bg_color=COLORS["sidebar_active"],
            hover_color=COLORS["primary_hover"],
            text="  Manage Books",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self.refresh_all,
        ).pack(fill="x", padx=14, pady=4)

        FlatButton(
            sidebar,
            bg_color=COLORS["sidebar_hover"],
            hover_color=COLORS["success"],
            text="  Library View (Read/Download)",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self.app.open_library_dashboard,
        ).pack(fill="x", padx=14, pady=4)

        FlatButton(
            sidebar,
            bg_color=COLORS["sidebar_hover"],
            hover_color=COLORS["info"],
            text="  Open Downloaded_Books",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self._open_downloads_folder,
        ).pack(fill="x", padx=14, pady=4)

        FlatButton(
            sidebar,
            bg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text="  Logout",
            font=FONTS["body_bold"],
            anchor="w",
            padx=18,
            pady=11,
            command=self.app.logout_admin,
        ).pack(side="bottom", fill="x", padx=14, pady=18)

        # ---- Right Main Admin Workspace ----
        main = tk.Frame(self, bg=COLORS["bg_main"])
        main.grid(row=0, column=1, sticky="nsew", padx=22, pady=18)
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)

        # 1. Header
        header = tk.Frame(main, bg=COLORS["bg_main"])
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Admin Dashboard — Book Management",
            font=FONTS["title"],
            bg=COLORS["bg_main"],
            fg=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        # 2. KPI Stats Row
        stats_row = tk.Frame(main, bg=COLORS["bg_main"])
        stats_row.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for c in range(4):
            stats_row.grid_columnconfigure(c, weight=1)

        self.stat_total_var = tk.StringVar(value="0")
        self.stat_read_var = tk.StringVar(value="0")
        self.stat_dl_var = tk.StringVar(value="0")
        self.stat_saved_var = tk.StringVar(value="0")

        self._create_stat_card(stats_row, 0, "Total Books", self.stat_total_var, COLORS["primary"])
        self._create_stat_card(stats_row, 1, "Read Online Ready", self.stat_read_var, COLORS["success"])
        self._create_stat_card(stats_row, 2, "Downloadable Books", self.stat_dl_var, COLORS["info"])
        self._create_stat_card(stats_row, 3, "Downloaded Files", self.stat_saved_var, COLORS["warning"])

        # 3. Split Area: Left Form Card + Right Manage Books Table
        content = tk.Frame(main, bg=COLORS["bg_main"])
        content.grid(row=2, column=0, sticky="nsew")
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=2)
        content.grid_columnconfigure(1, weight=3)

        # ---- Left Form Card: Add / Edit Book ----
        form_card = tk.Frame(
            content,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=16,
        )
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        form_card.grid_columnconfigure(0, weight=1)

        self.form_title_var = tk.StringVar(value="Add New Book")
        tk.Label(
            form_card,
            textvariable=self.form_title_var,
            font=FONTS["heading"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        self.book_id_var = tk.StringVar()
        self.book_name_var = tk.StringVar()
        self.author_name_var = tk.StringVar()
        self.cover_image_var = tk.StringVar()
        self.read_url_var = tk.StringVar()
        self.download_url_var = tk.StringVar()

        fields = [
            ("Book ID * (Unique)", self.book_id_var),
            ("Book Name *", self.book_name_var),
            ("Author Name *", self.author_name_var),
            ("Read URL (Browser Link)", self.read_url_var),
            ("Download URL (Direct / Google Drive)", self.download_url_var),
        ]

        row_idx = 1
        for label_text, var in fields:
            tk.Label(
                form_card,
                text=label_text,
                font=FONTS["small"],
                bg=COLORS["card_bg"],
                fg=COLORS["text_secondary"],
            ).grid(row=row_idx, column=0, sticky="w", pady=(4, 2))
            row_idx += 1

            entry = tk.Entry(
                form_card,
                textvariable=var,
                font=FONTS["body"],
                bg="#F8FAFC",
                fg=COLORS["text_primary"],
                relief="solid",
                bd=1,
            )
            entry.grid(row=row_idx, column=0, sticky="ew", ipady=4, pady=(0, 4))
            row_idx += 1

        # Book Cover Image Picker Row
        tk.Label(
            form_card,
            text="Book Cover Image (Optional)",
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
        ).grid(row=row_idx, column=0, sticky="w", pady=(4, 2))
        row_idx += 1

        cover_row = tk.Frame(form_card, bg=COLORS["card_bg"])
        cover_row.grid(row=row_idx, column=0, sticky="ew", pady=(0, 6))
        cover_row.grid_columnconfigure(0, weight=1)

        tk.Entry(
            cover_row,
            textvariable=self.cover_image_var,
            font=FONTS["small"],
            bg="#F8FAFC",
            fg=COLORS["text_primary"],
            relief="solid",
            bd=1,
        ).grid(row=0, column=0, sticky="ew", ipady=4, padx=(0, 6))

        FlatButton(
            cover_row,
            bg_color=COLORS["neutral"],
            hover_color=COLORS["neutral_hover"],
            text="Browse",
            font=FONTS["small"],
            padx=10,
            pady=4,
            command=self._browse_cover_image,
        ).grid(row=0, column=1, padx=(0, 4))

        FlatButton(
            cover_row,
            bg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text="X",
            font=FONTS["small"],
            padx=8,
            pady=4,
            command=self._clear_cover_image,
        ).grid(row=0, column=2)
        row_idx += 1

        # Small Cover Preview Box inside Form
        self.form_cover_preview = tk.Label(
            form_card,
            text="No cover selected",
            font=FONTS["small"],
            bg="#F1F5F9",
            fg=COLORS["text_secondary"],
            height=3,
        )
        self.form_cover_preview.grid(row=row_idx, column=0, sticky="ew", pady=(2, 10))
        row_idx += 1

        # CRUD Action Buttons (Always visible!)
        btn_grid = tk.Frame(form_card, bg=COLORS["card_bg"])
        btn_grid.grid(row=row_idx, column=0, sticky="ew", pady=(4, 0))
        btn_grid.grid_columnconfigure(0, weight=1)
        btn_grid.grid_columnconfigure(1, weight=1)

        FlatButton(
            btn_grid,
            bg_color=COLORS["success"],
            hover_color=COLORS["success_hover"],
            text="+ Add New Book",
            font=FONTS["body_bold"],
            pady=8,
            command=self._add_book,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))

        FlatButton(
            btn_grid,
            bg_color=COLORS["warning"],
            hover_color=COLORS["warning_hover"],
            text="Update Book",
            font=FONTS["body_bold"],
            pady=8,
            command=self._update_book,
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))

        FlatButton(
            btn_grid,
            bg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text="Delete Selected",
            font=FONTS["body_bold"],
            pady=8,
            command=self._delete_book,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 4))

        FlatButton(
            btn_grid,
            bg_color=COLORS["neutral"],
            hover_color=COLORS["neutral_hover"],
            text="Clear Form",
            font=FONTS["body_bold"],
            pady=8,
            command=self._clear_form,
        ).grid(row=1, column=1, sticky="ew", padx=(4, 0))

        # ---- Right Table Card: Manage Existing Books ----
        manage_card = tk.Frame(
            content,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        manage_card.grid(row=0, column=1, sticky="nsew")
        manage_card.grid_rowconfigure(1, weight=1)
        manage_card.grid_columnconfigure(0, weight=1)

        # Search bar inside Admin Manage Books
        top_bar = tk.Frame(manage_card, bg=COLORS["card_bg"])
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(1, weight=1)

        tk.Label(
            top_bar,
            text="Manage Books:",
            font=FONTS["heading"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).grid(row=0, column=0, padx=(0, 10))

        self.admin_search_var = tk.StringVar()
        admin_search_entry = tk.Entry(
            top_bar,
            textvariable=self.admin_search_var,
            font=FONTS["body"],
            bg="#F8FAFC",
            fg=COLORS["text_primary"],
            relief="solid",
            bd=1,
        )
        admin_search_entry.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 8))
        admin_search_entry.bind("<KeyRelease>", lambda e: self._refresh_table())

        FlatButton(
            top_bar,
            bg_color=COLORS["info"],
            hover_color=COLORS["info_hover"],
            text="Download Selected",
            font=FONTS["small"],
            padx=10,
            pady=5,
            command=self._download_selected_admin,
        ).grid(row=0, column=2)

        # Table Frame
        tbl_wrap = tk.Frame(manage_card, bg=COLORS["card_bg"])
        tbl_wrap.grid(row=1, column=0, sticky="nsew")
        tbl_wrap.grid_rowconfigure(0, weight=1)
        tbl_wrap.grid_columnconfigure(0, weight=1)

        cols = ("book_id", "book_name", "author_name", "has_read", "has_dl")
        self.tree = ttk.Treeview(tbl_wrap, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("book_id", text="Book ID")
        self.tree.heading("book_name", text="Book Name")
        self.tree.heading("author_name", text="Author Name")
        self.tree.heading("has_read", text="Read URL")
        self.tree.heading("has_dl", text="Download URL")

        self.tree.column("book_id", width=85, minwidth=70, anchor="center")
        self.tree.column("book_name", width=210, minwidth=130, anchor="w")
        self.tree.column("author_name", width=150, minwidth=100, anchor="w")
        self.tree.column("has_read", width=85, minwidth=75, anchor="center")
        self.tree.column("has_dl", width=95, minwidth=80, anchor="center")

        ysb = ttk.Scrollbar(tbl_wrap, orient="vertical", command=self.tree.yview)
        xsb = ttk.Scrollbar(tbl_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])
        self.tree.bind("<<TreeviewSelect>>", self._on_table_select)

    def _create_stat_card(self, parent, col: int, title: str, var: tk.StringVar, accent: str):
        pad_left = 0 if col == 0 else 8
        pad_right = 0 if col == 3 else 8
        card = tk.Frame(
            parent,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        card.grid(row=0, column=col, sticky="ew", padx=(pad_left, pad_right))

        bar = tk.Frame(card, bg=accent, height=4)
        bar.pack(fill="x", pady=(0, 8))

        tk.Label(
            card,
            textvariable=var,
            font=FONTS["stat_num"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_primary"],
        ).pack(anchor="w")

        tk.Label(
            card,
            text=title,
            font=FONTS["small"],
            bg=COLORS["card_bg"],
            fg=COLORS["text_secondary"],
        ).pack(anchor="w")

    def on_show(self):
        if self.app.current_admin:
            self.admin_name_var.set(self.app.current_admin.get("full_name", "Administrator"))
            self.admin_user_var.set(f"@{self.app.current_admin.get('username', 'admin')}")
        self.refresh_all()

    def refresh_all(self):
        stats = self.app.db.get_stats()
        self.stat_total_var.set(str(stats["total"]))
        self.stat_read_var.set(str(stats["readable"]))
        self.stat_dl_var.set(str(stats["downloadable"]))
        self.stat_saved_var.set(str(stats["downloaded"]))
        self._refresh_table()

    def _refresh_table(self):
        q = self.admin_search_var.get().strip()
        books = self.app.db.search_books(q, "All") if q else self.app.db.get_all_books()

        for item in self.tree.get_children():
            self.tree.delete(item)

        for idx, b in enumerate(books):
            tag = "even" if idx % 2 == 0 else "odd"
            r_status = "Yes" if b.get("read_url", "").strip() else "No"
            d_status = "Yes" if b.get("download_url", "").strip() else "No"
            self.tree.insert(
                "",
                "end",
                iid=b["book_id"],
                values=(b["book_id"], b["book_name"], b["author_name"], r_status, d_status),
                tags=(tag,),
            )

    def _on_table_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        book = self.app.db.get_book_by_id(sel[0])
        if not book:
            return
        self._editing_original_id = book["book_id"]
        self.form_title_var.set(f"Edit Book: {book['book_id']}")
        self.book_id_var.set(book["book_id"])
        self.book_name_var.set(book["book_name"])
        self.author_name_var.set(book["author_name"])
        self.cover_image_var.set(book.get("cover_image", ""))
        self.read_url_var.set(book.get("read_url", ""))
        self.download_url_var.set(book.get("download_url", ""))
        self._update_form_cover_preview(book.get("cover_image", ""))

    def _browse_cover_image(self):
        path = filedialog.askopenfilename(
            title="Select Book Cover Image",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                ("All Files", "*.*"),
            ],
            parent=self,
        )
        if path:
            self.cover_image_var.set(path)
            self._update_form_cover_preview(path)

    def _clear_cover_image(self):
        self.cover_image_var.set("")
        self._form_cover_photo = None
        self.form_cover_preview.configure(image="", text="No cover selected", height=3)

    def _update_form_cover_preview(self, path: str):
        path = (path or "").strip()
        if not path or not os.path.isfile(path):
            self._form_cover_photo = None
            self.form_cover_preview.configure(image="", text="No cover selected", height=3)
            return
        try:
            if PIL_AVAILABLE:
                img = Image.open(path)
                img.thumbnail((60, 75), Image.Resampling.LANCZOS)
                self._form_cover_photo = ImageTk.PhotoImage(img)
                self.form_cover_preview.configure(image=self._form_cover_photo, text="", height=75)
            else:
                self._form_cover_photo = None
                self.form_cover_preview.configure(
                    image="", text=f"Selected: {os.path.basename(path)}", height=2
                )
        except Exception:
            self._form_cover_photo = None
            self.form_cover_preview.configure(image="", text="Invalid image file", height=2)

    def _persist_cover_file(self, source_path: str, book_id: str) -> str:
        """Copy selected cover image into local book_covers directory for persistence."""
        source_path = (source_path or "").strip()
        if not source_path:
            return ""
        if not os.path.isfile(source_path):
            return source_path
        # If already inside COVERS_DIR, keep it
        if os.path.abspath(os.path.dirname(source_path)) == os.path.abspath(COVERS_DIR):
            return source_path
        os.makedirs(COVERS_DIR, exist_ok=True)
        _, ext = os.path.splitext(source_path)
        dest_path = os.path.join(COVERS_DIR, f"{sanitize_filename(book_id)}{ext.lower()}")
        try:
            shutil.copy2(source_path, dest_path)
            return dest_path
        except Exception:
            return source_path

    def _validate_urls(self, read_url: str, download_url: str) -> bool:
        if read_url.strip() and not is_valid_url(read_url):
            messagebox.showerror(
                "Invalid Read URL",
                "Read URL must start with http:// or https://",
                parent=self,
            )
            return False
        if download_url.strip() and not is_valid_url(download_url):
            messagebox.showerror(
                "Invalid Download URL",
                "Download URL must start with http:// or https://",
                parent=self,
            )
            return False
        return True

    def _add_book(self):
        book_id = self.book_id_var.get().strip()
        book_name = self.book_name_var.get().strip()
        author_name = self.author_name_var.get().strip()
        read_url = self.read_url_var.get().strip()
        download_url = self.download_url_var.get().strip()

        if not self._validate_urls(read_url, download_url):
            return

        cover_path = self._persist_cover_file(self.cover_image_var.get(), book_id)
        ok, msg = self.app.db.add_book(
            book_id=book_id,
            book_name=book_name,
            author_name=author_name,
            cover_image=cover_path,
            read_url=read_url,
            download_url=download_url,
        )
        if ok:
            messagebox.showinfo("Book Added", msg, parent=self)
            self._clear_form()
            self.refresh_all()
        else:
            messagebox.showerror("Cannot Add Book", msg, parent=self)

    def _update_book(self):
        if not self._editing_original_id:
            messagebox.showwarning(
                "No Book Selected",
                "Please select an existing book from the table on the right to edit/update.",
                parent=self,
            )
            return

        new_book_id = self.book_id_var.get().strip()
        book_name = self.book_name_var.get().strip()
        author_name = self.author_name_var.get().strip()
        read_url = self.read_url_var.get().strip()
        download_url = self.download_url_var.get().strip()

        if not self._validate_urls(read_url, download_url):
            return

        cover_path = self._persist_cover_file(self.cover_image_var.get(), new_book_id)
        ok, msg = self.app.db.update_book(
            original_book_id=self._editing_original_id,
            new_book_id=new_book_id,
            book_name=book_name,
            author_name=author_name,
            cover_image=cover_path,
            read_url=read_url,
            download_url=download_url,
        )
        if ok:
            messagebox.showinfo("Book Updated", msg, parent=self)
            self._clear_form()
            self.refresh_all()
        else:
            messagebox.showerror("Cannot Update Book", msg, parent=self)

    def _delete_book(self):
        sel = self.tree.selection()
        target_id = sel[0] if sel else self._editing_original_id
        if not target_id:
            messagebox.showwarning(
                "No Book Selected",
                "Please select a book from the table to delete.",
                parent=self,
            )
            return

        book = self.app.db.get_book_by_id(target_id)
        title = book["book_name"] if book else target_id
        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to permanently delete:\n\n'{title}' (ID: {target_id})?",
            parent=self,
        )
        if not confirm:
            return

        ok, msg = self.app.db.delete_book(target_id)
        if ok:
            messagebox.showinfo("Book Deleted", msg, parent=self)
            self._clear_form()
            self.refresh_all()
        else:
            messagebox.showerror("Delete Failed", msg, parent=self)

    def _clear_form(self):
        self._editing_original_id = None
        self.form_title_var.set("Add New Book")
        self.book_id_var.set("")
        self.book_name_var.set("")
        self.author_name_var.set("")
        self.read_url_var.set("")
        self.download_url_var.set("")
        self._clear_cover_image()
        for item in self.tree.selection():
            self.tree.selection_remove(item)

    def _download_selected_admin(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Book Selected", "Please select a book from the table first.", parent=self)
            return
        book = self.app.db.get_book_by_id(sel[0])
        if not book:
            return
        if not book.get("download_url", "").strip():
            messagebox.showerror(
                "Download URL Missing",
                f"No Download URL is set for '{book['book_name']}'.",
                parent=self,
            )
            return
        dlg = DownloadProgressDialog(self, book)
        self.wait_window(dlg)
        self.refresh_all()

    def _open_downloads_folder(self):
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(DOWNLOAD_DIR)
            elif os.uname().sysname == "Darwin":
                os.system(f'open "{DOWNLOAD_DIR}"')
            else:
                os.system(f'xdg-open "{DOWNLOAD_DIR}"')
        except Exception as exc:
            messagebox.showinfo("Download Folder", f"Folder path:\n{DOWNLOAD_DIR}\n({exc})", parent=self)


# ==============================================================================
# MAIN APPLICATION CONTROLLER
# ==============================================================================
class LibraryManagementApp(tk.Tk):
    """Main Tkinter window managing screen transitions and session state."""

    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1220x740")
        self.minsize(1060, 650)
        self.configure(bg=COLORS["bg_main"])

        self.db = DatabaseManager(DB_PATH)
        self.current_admin: dict | None = None

        self._configure_ttk_styles()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.login_screen = LoginScreen(self, self)
        self.library_dashboard = LibraryDashboard(self, self)
        self.admin_dashboard = AdminDashboard(self, self)

        for frame in (self.login_screen, self.library_dashboard, self.admin_dashboard):
            frame.grid(row=0, column=0, sticky="nsew")

        # Start on the separate Login & Portal Screen
        self.show_login_screen()

    def _configure_ttk_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Treeview",
            background=COLORS["card_bg"],
            foreground=COLORS["text_primary"],
            fieldbackground=COLORS["card_bg"],
            rowheight=32,
            font=FONTS["body"],
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#E2E8F0",
            foreground=COLORS["text_primary"],
            font=FONTS["body_bold"],
            relief="flat",
            padding=(8, 8),
        )
        style.map(
            "Treeview",
            background=[("selected", COLORS["row_select"])],
            foreground=[("selected", COLORS["text_primary"])],
        )
        style.configure(
            "TProgressbar",
            troughcolor="#E2E8F0",
            background=COLORS["primary"],
            thickness=18,
        )

    def is_admin_logged_in(self) -> bool:
        return self.current_admin is not None

    def show_login_screen(self):
        self.login_screen.reset_form()
        self.login_screen.tkraise()

    def login_success(self, admin_data: dict):
        self.current_admin = admin_data
        self.show_admin_dashboard()

    def logout_admin(self):
        if messagebox.askyesno("Logout", "Are you sure you want to logout from Admin session?", parent=self):
            self.current_admin = None
            self.show_login_screen()

    def open_library_dashboard(self):
        self.library_dashboard.on_show()
        self.library_dashboard.tkraise()

    def show_admin_dashboard(self):
        if not self.is_admin_logged_in():
            self.show_login_screen()
            return
        self.admin_dashboard.on_show()
        self.admin_dashboard.tkraise()


if __name__ == "__main__":
    app = LibraryManagementApp()
    app.mainloop()

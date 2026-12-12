import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import hashlib
import secrets
from decimal import Decimal, InvalidOperation
import urllib.request
from pathlib import Path

# ============================================================
# SMART ATM BANKING SYSTEM
# Wallet and bank logos are downloaded into assets/logos
# when the application starts. If a logo cannot be downloaded,
# the provider remains selectable with a text fallback.
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets" / "logos"
ASSET_DIR.mkdir(parents=True, exist_ok=True)
DB_NAME = str(BASE_DIR / "atm_database.db")

PROVIDERS = {
    "Easypaisa": "easypaisa.png",
    "JazzCash": "jazzcash.png",
    "SadaPay": "sadapay.png",
    "NayaPay": "nayapay.png",
    "Zindigi": "zindigi.png",
    "UPaisa": "upaisa.png",
    "HBL Konnect": "hbl_konnect.png",
    "Other Wallet": None,
    "HBL": "hbl.png",
    "UBL": "ubl.png",
    "Meezan Bank": "meezan.png",
    "Bank of Khyber": "bok.png",
    "Allied Bank (ABL)": "allied.png",
    "MCB Bank": "mcb.png",
    "Bank Alfalah": "alfalah.png",
    "Askari Bank": "askari.png",
    "Faysal Bank": "faysal.png",
    "National Bank of Pakistan (NBP)": "nbp.png",
    "Standard Chartered": "standard_chartered.png",
    "Bank Al Habib": "bank_al_habib.png",
    "JS Bank": "js_bank.png",
    "Bank of Punjab": "bop.png",
    "Other Bank": None,
}

# Public image URLs. These are optional downloads, not payment APIs.
LOGO_URLS = {
    "easypaisa.png": "https://dpay.com.pk/banks/easypaisa.png",
    "jazzcash.png": "https://dpay.com.pk/banks/jazzcash.png",
    "sadapay.png": "https://dpay.com.pk/banks/sadapay.png",
    "nayapay.png": "https://dpay.com.pk/banks/nayapay.png",
    "meezan.png": "https://dpay.com.pk/banks/meezan.png",
    "hbl.png": "https://dpay.com.pk/banks/hbl.png",
    "ubl.png": "https://dpay.com.pk/banks/ubl.png",
    "mcb.png": "https://dpay.com.pk/banks/mcb.png",
    "allied.png": "https://dpay.com.pk/banks/allied.png",
    "alfalah.png": "https://dpay.com.pk/banks/alfalah.png",
    "nbp.png": "https://dpay.com.pk/banks/nbp.png",
    "askari.png": "https://dpay.com.pk/banks/askari.png",
    "faysal.png": "https://dpay.com.pk/banks/faysal.png",
    "bank_al_habib.png": "https://dpay.com.pk/banks/bahl.png",
    "js_bank.png": "https://dpay.com.pk/banks/js.png",
    "bop.png": "https://dpay.com.pk/banks/bop.png",
    "bok.png": "https://dpay.com.pk/banks/bok.png",
}

def download_logos():
    """Download missing logo files. Failed URLs are safely skipped."""
    for filename, url in LOGO_URLS.items():
        destination = ASSET_DIR / filename
        if destination.exists() and destination.stat().st_size > 0:
            continue
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                data = response.read()
            # Basic check: avoid saving HTML error pages as image files.
            if data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8"):
                destination.write_bytes(data)
        except Exception:
            pass

# ================= DATABASE =================

def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def create_database():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                pin_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                balance INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                transaction_type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                date TEXT NOT NULL,
                wallet_name TEXT,
                wallet_account TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(transactions)").fetchall()
        }
        if "wallet_name" not in columns:
            conn.execute("ALTER TABLE transactions ADD COLUMN wallet_name TEXT")
        if "wallet_account" not in columns:
            conn.execute("ALTER TABLE transactions ADD COLUMN wallet_account TEXT")

# ================= SECURITY / MONEY =================

def hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode(), salt.encode(), 200000
    ).hex()

def money(amount):
    return f"Rs. {amount / 100:,.2f}"

def get_amount(value):
    try:
        amount = Decimal(value.strip())
        if not amount.is_finite() or amount <= 0:
            return None
        if amount.as_tuple().exponent < -2:
            return None
        paisa = amount * 100
        if paisa != paisa.to_integral_value():
            return None
        return int(paisa)
    except (InvalidOperation, ValueError):
        return None

def get_balance(user_id):
    with connect_db() as conn:
        row = conn.execute(
            "SELECT balance FROM users WHERE id=?", (user_id,)
        ).fetchone()
    return row["balance"] if row else 0

# ================= APP WINDOW / THEME =================

root = tk.Tk()
root.title("Smart ATM Banking System")
root.geometry("1150x750")
root.minsize(950, 650)
root.configure(bg="#F3F6FA")

BG = "#F3F6FA"
NAVY = "#142B4A"
BLUE = "#2563EB"
WHITE = "#FFFFFF"
TEXT = "#263445"
MUTED = "#718096"
GREEN = "#159957"
RED = "#DC3545"

current_user = None
logo_images = {}

def load_logo_images():
    """Load available PNG logos and retain references to prevent image cleanup."""
    for provider, filename in PROVIDERS.items():
        if not filename:
            continue
        path = ASSET_DIR / filename
        if path.exists():
            try:
                image = tk.PhotoImage(file=str(path))
                # Downsize large PNGs for a neat menu icon.
                factor = max(1, (max(image.width(), image.height()) + 47) // 48)
                if factor > 1:
                    image = image.subsample(factor, factor)
                logo_images[provider] = image
            except tk.TclError:
                pass

sidebar = tk.Frame(root, bg=NAVY, width=240)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

main_area = tk.Frame(root, bg=BG)
main_area.pack(side="right", fill="both", expand=True)

# ================= UI HELPERS =================

def clear_main():
    for widget in main_area.winfo_children():
        widget.destroy()

def make_label(parent, text, size=12, color=TEXT, bold=False):
    return tk.Label(
        parent, text=text,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        bg=parent["bg"], fg=color
    )

def make_entry(parent, show=None):
    return tk.Entry(
        parent, font=("Segoe UI", 12),
        bd=1, relief="solid", show=show
    )

def make_button(parent, text, command, color=BLUE):
    return tk.Button(
        parent, text=text, command=command,
        font=("Segoe UI", 11, "bold"),
        bg=color, fg=WHITE, activebackground=color,
        activeforeground=WHITE, relief="flat",
        cursor="hand2", padx=12, pady=11
    )

def topbar(title):
    bar = tk.Frame(main_area, bg=WHITE, height=75)
    bar.pack(fill="x")
    bar.pack_propagate(False)
    make_label(bar, title, 19, NAVY, True).pack(
        side="left", padx=30, pady=20
    )
    if current_user:
        make_label(
            bar, "Welcome, " + current_user["full_name"], 10, MUTED
        ).pack(side="right", padx=25)

def show_card(parent, title, value, color=BLUE):
    card = tk.Frame(parent, bg=WHITE, padx=25, pady=22)
    card.pack(side="left", fill="both", expand=True, padx=8)
    make_label(card, title, 11, MUTED, True).pack(anchor="w")
    make_label(card, value, 21, color, True).pack(anchor="w", pady=12)

# ================= PROVIDER PICKER WITH LOGOS =================

def provider_picker(parent, initial="Easypaisa"):
    """A button opens a scrollable list containing actual logo images + names."""
    selected = tk.StringVar(value=initial)
    holder = tk.Frame(parent, bg=WHITE)

    display = tk.Frame(
        holder, bg=WHITE, highlightbackground="#CBD5E1",
        highlightthickness=1
    )
    display.pack(fill="x")

    logo_label = tk.Label(display, bg=WHITE, width=48, height=42)
    logo_label.pack(side="left", padx=(8, 2), pady=3)

    name_label = tk.Label(
        display, text=initial, bg=WHITE, fg=TEXT,
        font=("Segoe UI", 11), anchor="w"
    )
    name_label.pack(side="left", fill="x", expand=True, pady=8)

    arrow = tk.Label(
        display, text="▼", bg=WHITE, fg=MUTED,
        font=("Segoe UI", 10)
    )
    arrow.pack(side="right", padx=12)

    def update_display():
        name = selected.get()
        name_label.config(text=name)
        image = logo_images.get(name)
        if image:
            logo_label.config(image=image, text="")
            logo_label.image = image
        else:
            logo_label.config(image="", text=name[:2].upper(), fg=NAVY,
                              font=("Segoe UI", 10, "bold"), bg="#E8EEF7")
            logo_label.image = None

    def choose_provider(name, popup):
        selected.set(name)
        update_display()
        popup.destroy()

    def open_picker(event=None):
        popup = tk.Toplevel(root)
        popup.title("Select Wallet or Bank")
        popup.configure(bg=WHITE)
        popup.transient(root)
        popup.geometry("390x520")
        popup.resizable(False, True)

        make_label(popup, "Choose a Wallet or Bank", 15, NAVY, True).pack(
            anchor="w", padx=15, pady=12
        )

        outer = tk.Frame(popup, bg=WHITE)
        outer.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        canvas = tk.Canvas(outer, bg=WHITE, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical",
                                  command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=WHITE)

        list_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas_window = canvas.create_window(
            (0, 0), window=list_frame, anchor="nw"
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfigure(canvas_window, width=e.width)
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for name in PROVIDERS:
            row = tk.Frame(
                list_frame, bg=WHITE,
                highlightbackground="#E2E8F0", highlightthickness=1
            )
            row.pack(fill="x", pady=3)

            image = logo_images.get(name)
            if image:
                logo = tk.Label(row, image=image, bg=WHITE, width=52)
                logo.image = image
            else:
                logo = tk.Label(
                    row, text=name[:2].upper(), bg="#E8EEF7", fg=NAVY,
                    font=("Segoe UI", 10, "bold"), width=5, height=2
                )
            logo.pack(side="left", padx=8, pady=5)

            button = tk.Button(
                row, text=name, anchor="w",
                command=lambda n=name: choose_provider(n, popup),
                bg=WHITE, fg=TEXT, activebackground="#EFF6FF",
                relief="flat", font=("Segoe UI", 10),
                cursor="hand2"
            )
            button.pack(side="left", fill="x", expand=True, ipady=8)

            row.bind("<Button-1>", lambda e, n=name: choose_provider(n, popup))
            logo.bind("<Button-1>", lambda e, n=name: choose_provider(n, popup))

        popup.grab_set()

    display.bind("<Button-1>", open_picker)
    logo_label.bind("<Button-1>", open_picker)
    name_label.bind("<Button-1>", open_picker)
    arrow.bind("<Button-1>", open_picker)
    update_display()

    return holder, selected

# ================= SIDEBAR =================

def build_sidebar():
    for widget in sidebar.winfo_children():
        widget.destroy()

    tk.Label(
        sidebar, text="SMART ATM",
        font=("Segoe UI", 20, "bold"),
        bg=NAVY, fg=WHITE
    ).pack(pady=35)

    if current_user:
        menu_items = [
            ("Dashboard", dashboard_home),
            ("Deposit Money", lambda: money_screen("Deposit")),
            ("Withdraw Money", lambda: money_screen("Withdraw")),
            ("Transaction History", transaction_history),
            ("My Profile", profile_screen),
            ("Change PIN", change_pin_screen),
            ("Logout", logout)
        ]
        for title, command in menu_items:
            tk.Button(
                sidebar, text=title, command=command,
                font=("Segoe UI", 11), bg=NAVY, fg=WHITE,
                activebackground=BLUE, activeforeground=WHITE,
                relief="flat", anchor="w", padx=25, pady=13,
                cursor="hand2"
            ).pack(fill="x", padx=8, pady=3)

# ================= REGISTRATION =================

def register_screen():
    clear_main()
    frame = tk.Frame(main_area, bg=BG)
    frame.pack(expand=True)
    card = tk.Frame(frame, bg=WHITE, padx=45, pady=35)
    card.pack()

    make_label(card, "Create Your ATM Account", 21, NAVY, True).pack(
        pady=(0, 25)
    )

    make_label(card, "Full Name", 11).pack(anchor="w")
    name_entry = make_entry(card)
    name_entry.pack(fill="x", pady=8)

    make_label(card, "Username", 11).pack(anchor="w")
    username_entry = make_entry(card)
    username_entry.pack(fill="x", pady=8)

    make_label(card, "Create 4-Digit PIN", 11).pack(anchor="w")
    pin_entry = make_entry(card, show="*")
    pin_entry.pack(fill="x", pady=8)

    make_label(card, "Confirm PIN", 11).pack(anchor="w")
    confirm_entry = make_entry(card, show="*")
    confirm_entry.pack(fill="x", pady=8)

    def register():
        name = name_entry.get().strip()
        username = username_entry.get().strip()
        pin = pin_entry.get().strip()
        confirm = confirm_entry.get().strip()

        if not all([name, username, pin, confirm]):
            messagebox.showwarning("Missing Information",
                                   "Please fill in all fields.")
            return
        if not pin.isdigit() or len(pin) != 4:
            messagebox.showerror("Invalid PIN",
                                 "PIN must contain exactly 4 digits.")
            return
        if pin != confirm:
            messagebox.showerror("PIN Error", "PINs do not match.")
            return

        salt = secrets.token_hex(16)
        pin_hash = hash_pin(pin, salt)
        try:
            with connect_db() as conn:
                conn.execute("""
                    INSERT INTO users
                    (full_name, username, pin_hash, salt, balance)
                    VALUES (?, ?, ?, ?, 0)
                """, (name, username, pin_hash, salt))
            messagebox.showinfo("Success", "Account created successfully!")
            login_screen()
        except sqlite3.IntegrityError:
            messagebox.showerror("Username Exists",
                                 "This username is already registered.")

    make_button(card, "CREATE ACCOUNT", register, GREEN).pack(
        fill="x", pady=15
    )
    make_button(card, "Back to Login", login_screen, NAVY).pack(fill="x")

# ================= LOGIN =================

def login_screen():
    global current_user
    current_user = None
    build_sidebar()
    clear_main()

    frame = tk.Frame(main_area, bg=BG)
    frame.pack(expand=True)
    card = tk.Frame(frame, bg=WHITE, padx=50, pady=40)
    card.pack()

    make_label(card, "SMART ATM LOGIN", 23, NAVY, True).pack(
        pady=(0, 25)
    )
    make_label(card, "Username", 11).pack(anchor="w")
    username_entry = make_entry(card)
    username_entry.pack(fill="x", pady=10)

    make_label(card, "4-Digit PIN", 11).pack(anchor="w")
    pin_entry = make_entry(card, show="*")
    pin_entry.pack(fill="x", pady=10)

    def login():
        global current_user
        username = username_entry.get().strip()
        pin = pin_entry.get().strip()
        if not username or not pin:
            messagebox.showwarning("Missing Information",
                                   "Enter your username and PIN.")
            return
        with connect_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username=?", (username,)
            ).fetchone()
        if user and hash_pin(pin, user["salt"]) == user["pin_hash"]:
            current_user = dict(user)
            build_sidebar()
            dashboard_home()
        else:
            messagebox.showerror("Login Failed",
                                 "Incorrect username or PIN.")

    make_button(card, "LOGIN", login, BLUE).pack(fill="x", pady=15)
    make_button(card, "Create New Account", register_screen, GREEN).pack(
        fill="x"
    )

# ================= DASHBOARD =================

def dashboard_home():
    if not current_user:
        login_screen()
        return
    clear_main()
    topbar("Dashboard")

    content = tk.Frame(main_area, bg=BG, padx=25, pady=30)
    content.pack(fill="both", expand=True)

    make_label(content, "Welcome to Your Smart ATM", 22, NAVY, True).pack(
        anchor="w", pady=(0, 25)
    )
    cards = tk.Frame(content, bg=BG)
    cards.pack(fill="x")
    show_card(cards, "Available Balance",
              money(get_balance(current_user["id"])), GREEN)

    with connect_db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS total FROM transactions WHERE user_id=?",
            (current_user["id"],)
        ).fetchone()["total"]
    show_card(cards, "Total Transactions", str(total), BLUE)

    make_label(content, "Quick Actions", 17, NAVY, True).pack(
        anchor="w", pady=(35, 15)
    )
    actions = tk.Frame(content, bg=BG)
    actions.pack(fill="x")
    make_button(actions, "DEPOSIT MONEY",
                lambda: money_screen("Deposit"), GREEN).pack(
        side="left", expand=True, fill="x", padx=6
    )
    make_button(actions, "WITHDRAW MONEY",
                lambda: money_screen("Withdraw"), RED).pack(
        side="left", expand=True, fill="x", padx=6
    )
    make_button(content, "VIEW TRANSACTION HISTORY",
                transaction_history, NAVY).pack(fill="x", pady=15)

# ================= DEPOSIT / WITHDRAW =================

def money_screen(operation):
    if not current_user:
        return
    clear_main()
    topbar(operation + " Money")

    content = tk.Frame(main_area, bg=BG, padx=30, pady=30)
    content.pack(fill="both", expand=True)
    card = tk.Frame(content, bg=WHITE, padx=35, pady=30)
    card.pack(fill="x")

    make_label(card, operation + " Funds", 21, NAVY, True).pack(
        anchor="w", pady=(0, 12)
    )
    make_label(
        card, "Current Balance: " + money(get_balance(current_user["id"])),
        12, MUTED
    ).pack(anchor="w", pady=(0, 20))

    make_label(card, "Select Wallet or Bank", 11, TEXT, True).pack(
        anchor="w"
    )
    picker, provider_var = provider_picker(card)
    picker.pack(fill="x", pady=9)

    make_label(card, "Wallet Mobile / Bank Account Number",
               11, TEXT, True).pack(anchor="w")
    account_entry = make_entry(card)
    account_entry.pack(fill="x", pady=9)

    make_label(card, "Amount (Rs.)", 11, TEXT, True).pack(anchor="w")
    amount_entry = make_entry(card)
    amount_entry.pack(fill="x", pady=9)

    def process():
        amount = get_amount(amount_entry.get())
        provider = provider_var.get()
        account = account_entry.get().strip()

        if amount is None:
            messagebox.showerror(
                "Invalid Amount",
                "Enter a positive amount with up to 2 decimal places."
            )
            return
        if not account:
            messagebox.showwarning(
                "Missing Account", "Please enter your account number."
            )
            return
        if not account.isdigit():
            messagebox.showerror(
                "Invalid Account", "Account number must contain digits only."
            )
            return

        mobile_providers = ["Easypaisa", "JazzCash", "Zindigi", "UPaisa",
                            "HBL Konnect"]
        if provider in mobile_providers:
            if len(account) != 11 or not account.startswith("03"):
                messagebox.showerror(
                    "Invalid Mobile Number",
                    "Enter an 11-digit mobile number starting with 03."
                )
                return
        elif not 8 <= len(account) <= 24:
            messagebox.showerror(
                "Invalid Account Number",
                "Enter an account number between 8 and 24 digits."
            )
            return

        confirm = messagebox.askyesno(
            "Confirm Transaction",
            f"Operation: {operation}\n"
            f"Provider: {provider}\n"
            f"Account: {account}\n"
            f"Amount: {money(amount)}\n\n"
            "Do you want to continue?"
        )
        if not confirm:
            return

        try:
            with connect_db() as conn:
                conn.execute("BEGIN IMMEDIATE")
                user = conn.execute(
                    "SELECT balance FROM users WHERE id=?",
                    (current_user["id"],)
                ).fetchone()
                if user is None:
                    raise ValueError("Account not found.")

                old_balance = user["balance"]
                if operation == "Withdraw":
                    if amount > old_balance:
                        raise ValueError("Insufficient account balance.")
                    new_balance = old_balance - amount
                else:
                    new_balance = old_balance + amount

                conn.execute(
                    "UPDATE users SET balance=? WHERE id=?",
                    (new_balance, current_user["id"])
                )
                conn.execute("""
                    INSERT INTO transactions
                    (user_id, transaction_type, amount, date,
                     wallet_name, wallet_account)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, ?)
                """, (current_user["id"], operation, amount,
                      provider, account))

            messagebox.showinfo(
                "Transaction Successful",
                f"{operation} recorded successfully!\n\n"
                f"Provider: {provider}\n"
                f"Account: {account}\n"
                f"Amount: {money(amount)}\n"
                f"New Balance: {money(new_balance)}"
            )
            dashboard_home()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Transaction Failed", str(error))

    make_button(card, operation.upper(), process,
                GREEN if operation == "Deposit" else RED).pack(
        fill="x", pady=17
    )
    make_button(card, "BACK TO DASHBOARD",
                dashboard_home, NAVY).pack(fill="x")

# ================= TRANSACTION HISTORY =================

def transaction_history():
    if not current_user:
        return
    clear_main()
    topbar("Transaction History")

    content = tk.Frame(main_area, bg=BG, padx=25, pady=25)
    content.pack(fill="both", expand=True)
    make_label(content, "Your Recent Transactions", 20, NAVY, True).pack(
        anchor="w", pady=(0, 20)
    )

    table_frame = tk.Frame(content, bg=WHITE)
    table_frame.pack(fill="both", expand=True)
    columns = ("ID", "Type", "Amount", "Provider", "Account", "Date")
    tree = ttk.Treeview(table_frame, columns=columns, show="headings")
    for col in columns:
        tree.heading(col, text=col)
        tree.column(col, width=125, anchor="center")
    tree.pack(fill="both", expand=True)

    with connect_db() as conn:
        records = conn.execute("""
            SELECT id, transaction_type, amount,
                   wallet_name, wallet_account, date
            FROM transactions
            WHERE user_id=?
            ORDER BY id DESC
        """, (current_user["id"],)).fetchall()

    for record in records:
        tree.insert("", "end", values=(
            record["id"], record["transaction_type"],
            money(record["amount"]), record["wallet_name"] or "-",
            record["wallet_account"] or "-", record["date"]
        ))

    if not records:
        make_label(content, "No transactions found.", 12, MUTED).pack(
            pady=15
        )

# ================= PROFILE =================

def profile_screen():
    if not current_user:
        return
    clear_main()
    topbar("My Profile")

    content = tk.Frame(main_area, bg=BG, padx=30, pady=30)
    content.pack(fill="both", expand=True)
    card = tk.Frame(content, bg=WHITE, padx=35, pady=35)
    card.pack(fill="x")

    with connect_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE id=?", (current_user["id"],)
        ).fetchone()

    make_label(card, "Account Information", 21, NAVY, True).pack(
        anchor="w", pady=(0, 25)
    )
    details = [
        ("Full Name", user["full_name"]),
        ("Username", user["username"]),
        ("Account ID", str(user["id"])),
        ("Available Balance", money(user["balance"]))
    ]
    for label, value in details:
        make_label(card, label, 11, MUTED, True).pack(
            anchor="w", pady=(10, 2)
        )
        make_label(card, value, 14, TEXT).pack(anchor="w", pady=(0, 5))

# ================= CHANGE PIN =================

def change_pin_screen():
    if not current_user:
        return
    clear_main()
    topbar("Change PIN")

    content = tk.Frame(main_area, bg=BG)
    content.pack(expand=True)
    card = tk.Frame(content, bg=WHITE, padx=40, pady=35)
    card.pack()

    make_label(card, "Update Your ATM PIN", 21, NAVY, True).pack(
        pady=(0, 20)
    )
    make_label(card, "Current PIN", 11).pack(anchor="w")
    old_pin = make_entry(card, show="*")
    old_pin.pack(fill="x", pady=8)

    make_label(card, "New 4-Digit PIN", 11).pack(anchor="w")
    new_pin = make_entry(card, show="*")
    new_pin.pack(fill="x", pady=8)

    make_label(card, "Confirm New PIN", 11).pack(anchor="w")
    confirm_pin = make_entry(card, show="*")
    confirm_pin.pack(fill="x", pady=8)

    def update_pin():
        old_value = old_pin.get().strip()
        new_value = new_pin.get().strip()
        confirm_value = confirm_pin.get().strip()

        with connect_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE id=?", (current_user["id"],)
            ).fetchone()
            if hash_pin(old_value, user["salt"]) != user["pin_hash"]:
                messagebox.showerror("Incorrect PIN",
                                     "Your current PIN is incorrect.")
                return
            if not new_value.isdigit() or len(new_value) != 4:
                messagebox.showerror("Invalid PIN",
                                     "New PIN must contain exactly 4 digits.")
                return
            if new_value != confirm_value:
                messagebox.showerror("PIN Mismatch",
                                     "New PINs do not match.")
                return

            salt = secrets.token_hex(16)
            new_hash = hash_pin(new_value, salt)
            conn.execute(
                "UPDATE users SET pin_hash=?, salt=? WHERE id=?",
                (new_hash, salt, current_user["id"])
            )

        messagebox.showinfo("Success",
                            "Your PIN has been changed successfully.")
        dashboard_home()

    make_button(card, "UPDATE PIN", update_pin, GREEN).pack(
        fill="x", pady=15
    )

# ================= LOGOUT =================

def logout():
    global current_user
    if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
        current_user = None
        build_sidebar()
        login_screen()

# ================= START =================

create_database()
download_logos()
load_logo_images()
build_sidebar()
login_screen()
root.mainloop()

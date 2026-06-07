import sqlite3
import hashlib
import secrets
import re
from datetime import datetime

DB_FILE = 'attendance_history.db'
ALLOWED_DOMAIN = 'forehedge.org'
ADMIN_EMAILS = ['hr@forehedge.org']

def hash_password(password: str, salt: str = None):
    if not salt:
        salt = secrets.token_hex(16)
    hashed = hashlib.sha256((password + salt).encode()).hexdigest()
    return hashed, salt

def init_auth_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        full_name TEXT NOT NULL,
        employee_id TEXT,
        role TEXT DEFAULT 'employee',
        is_approved INTEGER DEFAULT 0,
        created_at TEXT,
        last_login TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_number TEXT UNIQUE NOT NULL,
        employee_email TEXT NOT NULL,
        employee_name TEXT NOT NULL,
        employee_id TEXT,
        category TEXT NOT NULL,
        subject TEXT NOT NULL,
        message TEXT NOT NULL,
        status TEXT DEFAULT 'Open',
        priority TEXT DEFAULT 'Normal',
        created_at TEXT,
        updated_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS ticket_replies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER NOT NULL,
        sender_email TEXT NOT NULL,
        sender_name TEXT NOT NULL,
        sender_role TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        token TEXT NOT NULL,
        created_at TEXT,
        used INTEGER DEFAULT 0
    )''')
    conn.commit()

    # Seed HR admin if not exists
    c.execute("SELECT id FROM users WHERE email = 'hr@forehedge.org'")
    if not c.fetchone():
        pwd_hash, salt = hash_password('Admin@123')
        c.execute("""INSERT INTO users (email, password_hash, salt, full_name, role, is_approved, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?)""",
                  ('hr@forehedge.org', pwd_hash, salt, 'HR Admin', 'admin', 1,
                   datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    conn.close()

def register_user(email, password, full_name, employee_id=''):
    email = email.strip().lower()
    if not email.endswith(f'@{ALLOWED_DOMAIN}'):
        return False, f"Only @{ALLOWED_DOMAIN} email addresses are allowed."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number."

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE email = ?", (email,))
    if c.fetchone():
        conn.close()
        return False, "This email is already registered."

    pwd_hash, salt = hash_password(password)
    role = 'admin' if email in ADMIN_EMAILS else 'employee'
    is_approved = 1 if email in ADMIN_EMAILS else 0
    c.execute("""INSERT INTO users (email, password_hash, salt, full_name, employee_id, role, is_approved, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
              (email, pwd_hash, salt, full_name, employee_id, role, is_approved,
               datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()
    if role == 'admin':
        return True, "Admin account created. You can log in now."
    return True, "Registration submitted! HR will approve your account shortly."

def login_user(email, password):
    email = email.strip().lower()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = c.fetchone()
    conn.close()
    if not row:
        return False, "No account found with this email.", None
    cols = ['id', 'email', 'password_hash', 'salt', 'full_name', 'employee_id', 'role', 'is_approved', 'created_at', 'last_login']
    user = dict(zip(cols, row))
    pwd_hash, _ = hash_password(password, user['salt'])
    if pwd_hash != user['password_hash']:
        return False, "Incorrect password.", None
    if not user['is_approved']:
        return False, "Your account is pending HR approval. Please wait.", None
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE users SET last_login = ? WHERE email = ?",
              (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), email))
    conn.commit()
    conn.close()
    return True, "Login successful!", user

def get_all_users():
    conn = sqlite3.connect(DB_FILE)
    import pandas as pd
    df = pd.read_sql("SELECT id, email, full_name, employee_id, role, is_approved, created_at, last_login FROM users", conn)
    conn.close()
    return df

def approve_user(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE users SET is_approved = 1 WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

def reject_user(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE id = ? AND role != 'admin'", (user_id,))
    conn.commit()
    conn.close()

def promote_to_admin(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE users SET role = 'admin' WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

def generate_ticket_number():
    now = datetime.now()
    rand = secrets.token_hex(3).upper()
    return f"FHT-{now.strftime('%Y%m%d')}-{rand}"

def create_ticket(employee_email, employee_name, employee_id, category, subject, message, priority='Normal'):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    ticket_number = generate_ticket_number()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    c.execute("""INSERT INTO tickets (ticket_number, employee_email, employee_name, employee_id,
                 category, subject, message, status, priority, created_at, updated_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, 'Open', ?, ?, ?)""",
              (ticket_number, employee_email, employee_name, employee_id,
               category, subject, message, priority, now, now))
    ticket_id = c.lastrowid
    conn.commit()
    conn.close()
    return ticket_id, ticket_number

def get_tickets(employee_email=None, status_filter=None):
    import pandas as pd
    conn = sqlite3.connect(DB_FILE)
    query = "SELECT * FROM tickets"
    params = []
    conditions = []
    if employee_email:
        conditions.append("employee_email = ?")
        params.append(employee_email)
    if status_filter and status_filter != 'All':
        conditions.append("status = ?")
        params.append(status_filter)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY created_at DESC"
    df = pd.read_sql(query, conn, params=params)
    conn.close()
    return df

def get_ticket_by_id(ticket_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
    row = c.fetchone()
    conn.close()
    if row:
        cols = ['id', 'ticket_number', 'employee_email', 'employee_name', 'employee_id',
                'category', 'subject', 'message', 'status', 'priority', 'created_at', 'updated_at']
        return dict(zip(cols, row))
    return None

def add_ticket_reply(ticket_id, sender_email, sender_name, sender_role, message):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    c.execute("""INSERT INTO ticket_replies (ticket_id, sender_email, sender_name, sender_role, message, created_at)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              (ticket_id, sender_email, sender_name, sender_role, message, now))
    c.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now, ticket_id))
    conn.commit()
    conn.close()

def get_ticket_replies(ticket_id):
    import pandas as pd
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql("SELECT * FROM ticket_replies WHERE ticket_id = ? ORDER BY created_at ASC",
                     conn, params=(ticket_id,))
    conn.close()
    return df

def update_ticket_status(ticket_id, new_status):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    c.execute("UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?", (new_status, now, ticket_id))
    conn.commit()
    conn.close()

def get_ticket_stats():
    conn = sqlite3.connect(DB_FILE)
    import pandas as pd
    df = pd.read_sql("SELECT status, COUNT(*) as count FROM tickets GROUP BY status", conn)
    conn.close()
    return df

def change_password(email, old_password, new_password):
    success, msg, user = login_user(email, old_password)
    if not success:
        return False, "Current password is incorrect."
    if len(new_password) < 8:
        return False, "New password must be at least 8 characters."
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    pwd_hash, salt = hash_password(new_password)
    c.execute("UPDATE users SET password_hash = ?, salt = ? WHERE email = ?", (pwd_hash, salt, email))
    conn.commit()
    conn.close()
    return True, "Password changed successfully!"

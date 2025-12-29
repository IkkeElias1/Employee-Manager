import sqlite3
import os
from datetime import datetime

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'employees.db')

def get_connection():
    """Get database connection with row factory."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Initialize the employee database with required tables."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Employees table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employees (
            employee_number TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            pin_hash TEXT NOT NULL,
            permissions TEXT NOT NULL DEFAULT 'cashier',
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Employee sessions/clock-in tracking
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employee_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_number TEXT NOT NULL,
            clock_in TEXT NOT NULL,
            clock_out TEXT,
            register_id TEXT,
            FOREIGN KEY (employee_number) REFERENCES employees(employee_number)
        )
    ''')
    
    # Manual price change audit log
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS price_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_number TEXT NOT NULL,
            ean TEXT NOT NULL,
            original_price REAL NOT NULL,
            manual_price REAL NOT NULL,
            reason TEXT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_number) REFERENCES employees(employee_number)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Employee database initialized.")

def create_default_admin():
    """Create a default admin user if no employees exist."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM employees")
    count = cursor.fetchone()[0]
    
    if count == 0:
        from werkzeug.security import generate_password_hash
        # Default admin: employee number 0001, PIN: 1234
        cursor.execute('''
            INSERT INTO employees (employee_number, name, pin_hash, permissions)
            VALUES (?, ?, ?, ?)
        ''', ('0001', 'Admin', generate_password_hash('1234'), 'admin'))
        conn.commit()
        print("Default admin created: Employee #0001, PIN: 1234")
    
    conn.close()

if __name__ == '__main__':
    init_database()
    create_default_admin()

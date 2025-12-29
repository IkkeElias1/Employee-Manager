from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import database

app = Flask(__name__)
CORS(app)

# Initialize database on startup
database.init_database()
database.create_default_admin()

# Auth

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Authenticate employee with employee number and PIN."""
    data = request.get_json()
    employee_number = data.get('employee_number')
    pin = data.get('pin')
    register_id = data.get('register_id', 'unknown')
    
    if not employee_number or not pin:
        return jsonify({'error': 'Employee number and PIN required'}), 400
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT employee_number, name, pin_hash, permissions, active
        FROM employees WHERE employee_number = ?
    ''', (employee_number,))
    
    employee = cursor.fetchone()
    
    if not employee:
        conn.close()
        return jsonify({'error': 'Invalid credentials'}), 401
    
    if not employee['active']:
        conn.close()
        return jsonify({'error': 'Account deactivated'}), 403
    
    if not check_password_hash(employee['pin_hash'], pin):
        conn.close()
        return jsonify({'error': 'Invalid credentials'}), 401
    
    # Create session (clock in)
    cursor.execute('''
        INSERT INTO employee_sessions (employee_number, clock_in, register_id)
        VALUES (?, ?, ?)
    ''', (employee_number, datetime.now().isoformat(), register_id))
    
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'session_id': session_id,
        'employee': {
            'employee_number': employee['employee_number'],
            'name': employee['name'],
            'permissions': employee['permissions']
        }
    })

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """Clock out employee."""
    data = request.get_json()
    session_id = data.get('session_id')
    
    if not session_id:
        return jsonify({'error': 'Session ID required'}), 400
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE employee_sessions SET clock_out = ? WHERE id = ?
    ''', (datetime.now().isoformat(), session_id))
    
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Clocked out successfully'})

@app.route('/api/auth/verify', methods=['POST'])
def verify_session():
    """Verify if a session is still valid."""
    data = request.get_json()
    session_id = data.get('session_id')
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT es.*, e.name, e.permissions
        FROM employee_sessions es
        JOIN employees e ON es.employee_number = e.employee_number
        WHERE es.id = ? AND es.clock_out IS NULL
    ''', (session_id,))
    
    session = cursor.fetchone()
    conn.close()
    
    if session:
        return jsonify({
            'valid': True,
            'employee': {
                'employee_number': session['employee_number'],
                'name': session['name'],
                'permissions': session['permissions']
            }
        })
    
    return jsonify({'valid': False}), 401

# Employee Management

@app.route('/api/employees', methods=['GET'])
def get_employees():
    """Get all employees."""
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT employee_number, name, permissions, active, created_at
        FROM employees ORDER BY employee_number
    ''')
    
    employees = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(employees)

@app.route('/api/employees/<employee_number>', methods=['GET'])
def get_employee(employee_number):
    """Get a specific employee."""
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT employee_number, name, permissions, active, created_at
        FROM employees WHERE employee_number = ?
    ''', (employee_number,))
    
    employee = cursor.fetchone()
    conn.close()
    
    if employee:
        return jsonify(dict(employee))
    return jsonify({'error': 'Employee not found'}), 404

@app.route('/api/employees', methods=['POST'])
def create_employee():
    """Create a new employee."""
    data = request.get_json()
    
    required = ['employee_number', 'name', 'pin']
    if not all(k in data for k in required):
        return jsonify({'error': 'Missing required fields'}), 400
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO employees (employee_number, name, pin_hash, permissions)
            VALUES (?, ?, ?, ?)
        ''', (
            data['employee_number'],
            data['name'],
            generate_password_hash(data['pin']),
            data.get('permissions', 'cashier')
        ))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'employee_number': data['employee_number']}), 201
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Employee number already exists'}), 409

@app.route('/api/employees/<employee_number>', methods=['PUT'])
def update_employee(employee_number):
    """Update an employee."""
    data = request.get_json()
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    updates = []
    params = []
    
    if 'name' in data:
        updates.append('name = ?')
        params.append(data['name'])
    
    if 'permissions' in data:
        updates.append('permissions = ?')
        params.append(data['permissions'])
    
    if 'active' in data:
        updates.append('active = ?')
        params.append(1 if data['active'] else 0)
    
    if 'pin' in data:
        updates.append('pin_hash = ?')
        params.append(generate_password_hash(data['pin']))
    
    if not updates:
        conn.close()
        return jsonify({'error': 'No fields to update'}), 400
    
    params.append(employee_number)
    
    cursor.execute(f'''
        UPDATE employees SET {', '.join(updates)} WHERE employee_number = ?
    ''', params)
    
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/api/employees/<employee_number>', methods=['DELETE'])
def delete_employee(employee_number):
    """Deactivate an employee (soft delete)."""
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE employees SET active = 0 WHERE employee_number = ?
    ''', (employee_number,))
    
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

# Audit Log

@app.route('/api/audit/price-changes', methods=['GET'])
def get_price_changes():
    """Get manual price change audit log."""
    employee_number = request.args.get('employee_number')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    query = '''
        SELECT pal.*, e.name as employee_name
        FROM price_audit_log pal
        JOIN employees e ON pal.employee_number = e.employee_number
        WHERE 1=1
    '''
    params = []
    
    if employee_number:
        query += ' AND pal.employee_number = ?'
        params.append(employee_number)
    
    if start_date:
        query += ' AND pal.timestamp >= ?'
        params.append(start_date)
    
    if end_date:
        query += ' AND pal.timestamp <= ?'
        params.append(end_date)
    
    query += ' ORDER BY pal.timestamp DESC LIMIT 500'
    
    cursor.execute(query, params)
    logs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(logs)

@app.route('/api/audit/price-changes', methods=['POST'])
def log_price_change():
    """Log a manual price change."""
    data = request.get_json()
    
    required = ['employee_number', 'ean', 'original_price', 'manual_price']
    if not all(k in data for k in required):
        return jsonify({'error': 'Missing required fields'}), 400
    
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO price_audit_log (employee_number, ean, original_price, manual_price, reason)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        data['employee_number'],
        data['ean'],
        data['original_price'],
        data['manual_price'],
        data.get('reason', '')
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'success': True}), 201

# Employee Sessions/Stats

@app.route('/api/employees/<employee_number>/sessions', methods=['GET'])
def get_employee_sessions(employee_number):
    """Get work sessions for an employee."""
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM employee_sessions
        WHERE employee_number = ?
        ORDER BY clock_in DESC LIMIT 100
    ''', (employee_number,))
    
    sessions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(sessions)

@app.route('/api/employees/<employee_number>/stats', methods=['GET'])
def get_employee_stats(employee_number):
    """Get statistics for an employee."""
    conn = database.get_connection()
    cursor = conn.cursor()
    
    # Get total sessions
    cursor.execute('''
        SELECT COUNT(*) as total_sessions FROM employee_sessions
        WHERE employee_number = ?
    ''', (employee_number,))
    total_sessions = cursor.fetchone()['total_sessions']
    
    # Get manual price changes count
    cursor.execute('''
        SELECT COUNT(*) as price_changes FROM price_audit_log
        WHERE employee_number = ?
    ''', (employee_number,))
    price_changes = cursor.fetchone()['price_changes']
    
    conn.close()
    
    return jsonify({
        'employee_number': employee_number,
        'total_sessions': total_sessions,
        'manual_price_changes': price_changes
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)

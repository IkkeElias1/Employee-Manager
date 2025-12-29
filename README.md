# Employee Manager Service

Microservice for managing employees, authentication, and audit logging in the POS system.

## Features

-   Employee authentication with PIN
-   Session management (clock in/out)
-   Permission levels (admin, manager, cashier)
-   Manual price change audit logging
-   Employee statistics

## API Endpoints

### Authentication

-   `POST /api/auth/login` - Login with employee number and PIN
-   `POST /api/auth/logout` - Clock out
-   `POST /api/auth/verify` - Verify session validity

### Employee Management

-   `GET /api/employees` - List all employees
-   `GET /api/employees/<id>` - Get employee details
-   `POST /api/employees` - Create employee
-   `PUT /api/employees/<id>` - Update employee
-   `DELETE /api/employees/<id>` - Deactivate employee

### Audit

-   `GET /api/audit/price-changes` - Get price change logs
-   `POST /api/audit/price-changes` - Log a price change

### Statistics

-   `GET /api/employees/<id>/sessions` - Get work sessions
-   `GET /api/employees/<id>/stats` - Get employee stats

## Setup

```bash
pip install -r requirements.txt
python database.py  # Initialize database
python app.py       # Run server on port 5001
```

## Default Admin

-   Employee Number: `0001`
-   PIN: `1234`

## Database Schema

### employees

| Column          | Type    | Description             |
| --------------- | ------- | ----------------------- |
| employee_number | TEXT PK | Unique employee ID      |
| name            | TEXT    | Employee name           |
| pin_hash        | TEXT    | Hashed PIN              |
| permissions     | TEXT    | admin/manager/cashier   |
| active          | INTEGER | 1=active, 0=deactivated |

### employee_sessions

| Column          | Type       | Description         |
| --------------- | ---------- | ------------------- |
| id              | INTEGER PK | Session ID          |
| employee_number | TEXT FK    | Employee reference  |
| clock_in        | TEXT       | Clock in timestamp  |
| clock_out       | TEXT       | Clock out timestamp |
| register_id     | TEXT       | Which register used |

### price_audit_log

| Column          | Type       | Description        |
| --------------- | ---------- | ------------------ |
| id              | INTEGER PK | Log ID             |
| employee_number | TEXT FK    | Employee reference |
| ean             | TEXT       | Product EAN        |
| original_price  | REAL       | Original price     |
| manual_price    | REAL       | Override price     |
| reason          | TEXT       | Reason for change  |
| timestamp       | TEXT       | When changed       |

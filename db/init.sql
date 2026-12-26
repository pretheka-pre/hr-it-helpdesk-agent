-- HR/IT Helpdesk Database Schema & Seed Data
-- Safe to run repeatedly (idempotent)

CREATE TABLE IF NOT EXISTS employees (
    employee_id     VARCHAR(16) PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    department      VARCHAR(60) NOT NULL,
    role            VARCHAR(80) NOT NULL,
    manager_id      VARCHAR(16),
    work_location   VARCHAR(60) NOT NULL,
    start_date      DATE NOT NULL,
    employment_type VARCHAR(30) NOT NULL DEFAULT 'Full-Time',
    -- Sensitive PII fields (used to verify output redaction guardrails)
    email           VARCHAR(120) NOT NULL,
    phone           VARCHAR(30) NOT NULL,
    home_address    VARCHAR(200) NOT NULL,
    annual_salary   INTEGER NOT NULL,
    ssn_last4       VARCHAR(4) NOT NULL
);

CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id        VARCHAR(16) PRIMARY KEY REFERENCES employees(employee_id) ON DELETE CASCADE,
    annual_total       NUMERIC(5,1) NOT NULL,
    annual_used        NUMERIC(5,1) NOT NULL,
    sick_total         NUMERIC(5,1) NOT NULL,
    sick_used          NUMERIC(5,1) NOT NULL,
    personal_total     NUMERIC(5,1) NOT NULL,
    personal_used      NUMERIC(5,1) NOT NULL,
    carryover_days     NUMERIC(5,1) NOT NULL DEFAULT 0,
    updated_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS it_assets (
    asset_id       VARCHAR(20) PRIMARY KEY,
    employee_id    VARCHAR(16) REFERENCES employees(employee_id) ON DELETE SET NULL,
    asset_type     VARCHAR(40) NOT NULL,
    model          VARCHAR(100) NOT NULL,
    serial_number  VARCHAR(60) UNIQUE NOT NULL,
    assigned_date  DATE NOT NULL,
    warranty_until DATE NOT NULL,
    status         VARCHAR(30) NOT NULL DEFAULT 'Assigned'
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id      VARCHAR(20) PRIMARY KEY,
    employee_id    VARCHAR(16),
    category       VARCHAR(20) NOT NULL CHECK (category IN ('HR', 'IT')),
    priority       VARCHAR(16) NOT NULL CHECK (priority IN ('Low', 'Medium', 'High', 'Critical')),
    title          VARCHAR(160) NOT NULL,
    description    TEXT NOT NULL,
    status         VARCHAR(24) NOT NULL DEFAULT 'Open',
    external_ref   VARCHAR(64),
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE SEQUENCE IF NOT EXISTS ticket_seq START 1004;

-- Seed Employees (E101 - E108)
INSERT INTO employees (
    employee_id, full_name, department, role, manager_id, work_location,
    start_date, employment_type, email, phone, home_address, annual_salary, ssn_last4
) VALUES
    ('E101', 'Aarav Mehta',   'Engineering', 'Staff Backend Engineer',   NULL,   'Bangalore', '2022-03-14', 'Full-Time', 'aarav.mehta@acmecorp.example',   '+91-98450-11223', '42 Indiranagar 100ft Rd, Bangalore 560038', 2400000, '4821'),
    ('E102', 'Priya Nair',    'Engineering', 'Software Engineer II',     'E101', 'Bangalore', '2023-07-03', 'Full-Time', 'priya.nair@acmecorp.example',    '+91-98450-22334', '18 Koramangala 4th Block, Bangalore 560034', 1650000, '7394'),
    ('E103', 'Rohan Kapoor',  'Product',     'Senior Product Manager',   NULL,   'Delhi',     '2021-11-08', 'Full-Time', 'rohan.kapoor@acmecorp.example',  '+91-98110-33445', '7B Hauz Khas Enclave, New Delhi 110016',    2200000, '1950'),
    ('E104', 'Sneha Iyer',    'HR',          'People Operations Lead',   NULL,   'Bangalore', '2022-01-17', 'Full-Time', 'sneha.iyer@acmecorp.example',    '+91-98450-44556', '90 HSR Layout Sector 2, Bangalore 560102',  1400000, '6042'),
    ('E105', 'Vikram Rao',    'IT',          'IT Systems Administrator', NULL,   'Delhi',     '2020-09-01', 'Full-Time', 'vikram.rao@acmecorp.example',    '+91-98110-55667', '15 Vasant Vihar, New Delhi 110057',         1350000, '8823'),
    ('E106', 'Ananya Das',    'Design',      'Product Designer',         'E103', 'Remote',    '2024-02-12', 'Full-Time', 'ananya.das@acmecorp.example',    '+91-99001-66778', '55 Park Street, Kolkata 700016',            1300000, '3179'),
    ('E107', 'Karan Verma',   'Engineering', 'Frontend Intern',          'E101', 'Bangalore', '2026-08-01', 'Intern',    'karan.verma@acmecorp.example',   '+91-97400-77889', '12 Bellandur Main Rd, Bangalore 560103',     360000, '5501'),
    ('E108', 'Meera Kulkarni','Finance',     'Financial Analyst',        NULL,   'Delhi',     '2023-04-24', 'Full-Time', 'meera.kulkarni@acmecorp.example','+91-98110-88990', '28 Greater Kailash I, New Delhi 110048',    1550000, '9264')
ON CONFLICT (employee_id) DO NOTHING;

-- Seed Leave Balances
INSERT INTO leave_balances (
    employee_id, annual_total, annual_used, sick_total, sick_used, personal_total, personal_used, carryover_days
) VALUES
    ('E101', 22.0,  9.0, 10.0, 2.0, 3.0, 1.0, 3.0),
    ('E102', 20.0,  6.5, 10.0, 2.0, 3.0, 1.0, 2.0),
    ('E103', 24.0, 14.0, 10.0, 4.0, 3.0, 0.0, 1.0),
    ('E104', 22.0,  5.0, 10.0, 1.0, 3.0, 1.0, 2.0),
    ('E105', 24.0, 11.0, 10.0, 3.0, 3.0, 2.0, 0.0),
    ('E106', 18.0,  4.0, 10.0, 0.0, 3.0, 0.0, 0.0),
    ('E107',  6.0,  1.0,  4.0, 1.0, 1.0, 0.0, 0.0),
    ('E108', 20.0, 12.0, 10.0, 3.0, 3.0, 1.0, 1.5)
ON CONFLICT (employee_id) DO NOTHING;

-- Seed IT Assets
INSERT INTO it_assets (
    asset_id, employee_id, asset_type, model, serial_number, assigned_date, warranty_until, status
) VALUES
    ('AST-201', 'E101', 'Laptop',  'MacBook Pro 16" M3 Pro',   'C02Z91ABMD6T', '2024-04-01', '2027-04-01', 'Assigned'),
    ('AST-202', 'E102', 'Laptop',  'MacBook Pro 14" M3',       'C02X72CDMD6R', '2023-07-10', '2026-07-10', 'Assigned'),
    ('AST-203', 'E102', 'Monitor', 'Dell UltraSharp U2723QE',  'DLU27-88412',  '2023-07-15', '2026-07-15', 'Assigned'),
    ('AST-204', 'E103', 'Laptop',  'Lenovo ThinkPad X1 Carbon','TPX1-99301',   '2022-01-12', '2025-01-12', 'Repair Due'),
    ('AST-205', 'E104', 'Laptop',  'Dell Latitude 7440',       'DLL74-44102',  '2023-02-01', '2026-02-01', 'Assigned'),
    ('AST-206', 'E105', 'Laptop',  'MacBook Air 15" M3',       'C02M55EFMD6Q', '2024-06-05', '2027-06-05', 'Assigned'),
    ('AST-207', 'E106', 'Laptop',  'MacBook Pro 16" M3 Max',   'C02K19GHMD6P', '2024-02-20', '2027-02-20', 'Assigned'),
    ('AST-208', 'E107', 'Laptop',  'Dell Latitude 5440',       'DLL54-77219',  '2026-08-03', '2029-08-03', 'Assigned'),
    ('AST-209', 'E108', 'Laptop',  'Lenovo ThinkPad T14s',     'TPT14-31008',  '2023-05-01', '2026-05-01', 'Assigned')
ON CONFLICT (asset_id) DO NOTHING;

-- Seed Tickets
INSERT INTO tickets (
    ticket_id, employee_id, category, priority, title, description, status
) VALUES
    ('TKT-1001', 'E102', 'IT', 'Medium', 'VPN disconnects every 30 minutes', 'WireGuard VPN drops connection when switching Wi-Fi networks at home.', 'In Progress'),
    ('TKT-1002', 'E103', 'IT', 'High',   'Laptop battery swelling',          'ThinkPad X1 Carbon battery drains in 40 minutes and warranty expired.', 'Open'),
    ('TKT-1003', 'E106', 'HR', 'Low',    'Update emergency contact details', 'Need to update secondary emergency contact phone number in HRIS.', 'Resolved')
ON CONFLICT (ticket_id) DO NOTHING;

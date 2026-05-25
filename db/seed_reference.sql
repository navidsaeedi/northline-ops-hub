-- Reference seed: departments, cost centers, employees

INSERT INTO departments (code, name) VALUES
  ('OPS', 'Field Operations'),
  ('FIN', 'Finance'),
  ('PMO', 'Project Management'),
  ('EXE', 'Executive')
ON CONFLICT (code) DO NOTHING;

INSERT INTO cost_centers (code, name, department_id)
SELECT v.code, v.name, d.id
FROM (VALUES
  ('CC-1000', 'Operations — West', 'OPS'),
  ('CC-1100', 'Operations — East', 'OPS'),
  ('CC-2000', 'Capital Projects', 'PMO'),
  ('CC-3000', 'Corporate Overhead', 'FIN')
) AS v(code, name, dept_code)
JOIN departments d ON d.code = v.dept_code
ON CONFLICT (code) DO NOTHING;

INSERT INTO employees (employee_code, full_name, role, department_id, hourly_rate)
SELECT v.emp_code, v.full_name, v.role, d.id, v.rate
FROM (VALUES
  ('E001', 'Alex Rivera', 'Project Manager', 'PMO', 85),
  ('E002', 'Jordan Lee', 'Project Manager', 'PMO', 82),
  ('E003', 'Sam Ortiz', 'Field Supervisor', 'OPS', 65),
  ('E004', 'Taylor Kim', 'Field Supervisor', 'OPS', 63),
  ('E005', 'Morgan Patel', 'Technician', 'OPS', 48),
  ('E006', 'Casey Nguyen', 'Technician', 'OPS', 47),
  ('E007', 'Riley Brooks', 'Technician', 'OPS', 49),
  ('E008', 'Jamie Fox', 'Analyst', 'FIN', 72)
) AS v(emp_code, full_name, role, dept_code, rate)
JOIN departments d ON d.code = v.dept_code
ON CONFLICT (employee_code) DO NOTHING;

import pymysql

DB_NAME = "fefc_finance"

TABLES = {}

TABLES["regions"] = """
CREATE TABLE IF NOT EXISTS regions (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL,
  contact_info VARCHAR(255) DEFAULT NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["churches"] = """
CREATE TABLE IF NOT EXISTS churches (
  id INT NOT NULL AUTO_INCREMENT,
  region_id INT NOT NULL,
  name VARCHAR(100) NOT NULL,
  contact_info VARCHAR(255) DEFAULT NULL,
  PRIMARY KEY (id),
  KEY region_id (region_id),
  CONSTRAINT churches_ibfk_1 FOREIGN KEY (region_id)
    REFERENCES regions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["pastors"] = """
CREATE TABLE IF NOT EXISTS pastors (
  id INT NOT NULL AUTO_INCREMENT,
  church_id INT NOT NULL,
  name VARCHAR(100) NOT NULL,
  allowance DECIMAL(10,2) DEFAULT '0.00',
  is_sacco_member TINYINT(1) DEFAULT '0',
  active TINYINT(1) DEFAULT '1',
  PRIMARY KEY (id),
  KEY church_id (church_id),
  CONSTRAINT pastors_ibfk_1 FOREIGN KEY (church_id)
    REFERENCES churches (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["loans"] = """
CREATE TABLE IF NOT EXISTS loans (
  id INT NOT NULL AUTO_INCREMENT,
  pastor_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  total_repayable DECIMAL(12,2) NOT NULL,
  principal DECIMAL(10,2) NOT NULL,
  interest_rate DECIMAL(5,2) NOT NULL,
  term_months INT NOT NULL,
  balance DECIMAL(10,2) NOT NULL,
  issued_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status ENUM('Active','Completed','Defaulted') DEFAULT 'Active',
  monthly_installment DECIMAL(10,2) NOT NULL DEFAULT '0.00',
  PRIMARY KEY (id),
  KEY fk_loans_pastor (pastor_id),
  CONSTRAINT fk_loans_pastor FOREIGN KEY (pastor_id)
    REFERENCES pastors (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["loan_repayments"] = """
CREATE TABLE IF NOT EXISTS loan_repayments (
  id INT NOT NULL AUTO_INCREMENT,
  loan_id INT NOT NULL,
  month INT NOT NULL,
  year INT NOT NULL,
  amount_paid DECIMAL(10,2) NOT NULL,
  balance_remaining DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_loan_repayment_month (loan_id, month, year),
  CONSTRAINT loan_repayments_ibfk_1 FOREIGN KEY (loan_id)
    REFERENCES loans (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["obligations"] = """
CREATE TABLE IF NOT EXISTS obligations (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL,
  month INT NOT NULL,
  amount DECIMAL(10,2) NOT NULL DEFAULT '0.00',
  PRIMARY KEY (id),
  CONSTRAINT obligations_chk_1 CHECK ((month BETWEEN 1 AND 12))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["payroll"] = """
CREATE TABLE IF NOT EXISTS payroll (
  id INT NOT NULL AUTO_INCREMENT,
  pastor_id INT NOT NULL,
  month INT NOT NULL,
  year INT NOT NULL,
  gross DECIMAL(10,2) NOT NULL,
  total_deductions DECIMAL(10,2) NOT NULL,
  net DECIMAL(10,2) NOT NULL,
  deductions JSON NOT NULL,
  status ENUM('Draft','Finalized','Paid') DEFAULT 'Draft',
  finalized_by VARCHAR(100) DEFAULT NULL,
  paid_by VARCHAR(100) DEFAULT NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY unique_payroll (pastor_id, month, year),
  CONSTRAINT payroll_ibfk_1 FOREIGN KEY (pastor_id)
    REFERENCES pastors (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["sacco_members"] = """
CREATE TABLE IF NOT EXISTS sacco_members (
  pastor_id INT NOT NULL,
  joined_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  savings DECIMAL(12,2) NOT NULL DEFAULT '0.00',
  PRIMARY KEY (pastor_id),
  CONSTRAINT sacco_members_ibfk_1 FOREIGN KEY (pastor_id)
    REFERENCES pastors (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["sacco_savings_transactions"] = """
CREATE TABLE IF NOT EXISTS sacco_savings_transactions (
  id INT NOT NULL AUTO_INCREMENT,
  pastor_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  month INT NOT NULL,
  year INT NOT NULL,
  description VARCHAR(255) DEFAULT NULL,
  transacted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_savings_month (pastor_id, month, year),
  CONSTRAINT sacco_savings_transactions_ibfk_1 FOREIGN KEY (pastor_id)
    REFERENCES pastors (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["savings_transactions"] = """
CREATE TABLE IF NOT EXISTS savings_transactions (
  id INT NOT NULL AUTO_INCREMENT,
  pastor_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  month INT NOT NULL,
  year INT NOT NULL,
  PRIMARY KEY (id),
  KEY pastor_id (pastor_id),
  CONSTRAINT savings_transactions_ibfk_1 FOREIGN KEY (pastor_id)
    REFERENCES pastors (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

TABLES["users"] = """
CREATE TABLE IF NOT EXISTS users (
  id INT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('Admin','Finance','Viewer') DEFAULT 'Viewer',
  PRIMARY KEY (id),
  UNIQUE KEY username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""

DROP_ORDER = [
    "loan_repayments",
    "loans",
    "payroll",
    "sacco_savings_transactions",
    "savings_transactions",
    "sacco_members",
    "pastors",
    "churches",
    "regions",
    "obligations",
    "users",
]

def create_database(cursor):
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    cursor.execute(f"USE {DB_NAME}")

def drop_tables(cursor):
    for table in DROP_ORDER:
        cursor.execute(f"DROP TABLE IF EXISTS {table}")

def create_tables(cursor):
    for name, ddl in TABLES.items():
        cursor.execute(ddl)

def main():
    conn = pymysql.connect(
    host="localhost",
    user="root",
    password="fefc2025",
    charset="utf8mb4",
    autocommit=True,
    
)
    try:
        cursor = conn.cursor()
        create_database(cursor)
        drop_tables(cursor)
        create_tables(cursor)
        print("✅ Database setup complete.")
    finally:
        conn.close()

if __name__ == "__main__":
    main()

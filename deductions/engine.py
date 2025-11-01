from decimal import Decimal
from db.connection import get_connection
import json
import pymysql
import datetime



def issue_loan(pastor_id, amount, installment, interest_rate, term_months):
    conn = get_connection()
    if not conn:
        return False
    try:
        total_interest = amount * (interest_rate / 100) * (term_months / 12)
        total_repayable = amount + total_interest

        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO loans (
                    pastor_id, amount, principal, monthly_installment, balance,
                    total_repayable, interest_rate, term_months, issued_at, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), 'active')
            """, (
                pastor_id, amount, amount, installment, total_repayable,
                total_repayable, interest_rate, term_months
            ))
        conn.commit()
        return True
    except Exception as e:
        print("Error issuing loan:", e)
        return False
    finally:
        conn.close()





def record_sacco_saving(pastor_id: int, amount: Decimal, month: int, year: int):
    """Record monthly sacco saving (skip if already exists) and update running balance."""
    conn = get_connection()
    if not conn:
        return False
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            # check if already exists
            cursor.execute("""
                SELECT id FROM sacco_savings_transactions
                WHERE pastor_id = %s
                  AND month = %s
                  AND year = %s
                  AND description = 'Monthly Savings'
            """, (pastor_id, month, year))
            if cursor.fetchone():
                return False  # already exists

            # insert new savings record
            cursor.execute("""
                INSERT INTO sacco_savings_transactions
                  (pastor_id, amount, month, year, description, transacted_at)
                VALUES (%s, %s, %s, %s, 'Monthly Savings', NOW())
            """, (pastor_id, amount, month, year))

            # update total savings balance in sacco_members
            cursor.execute("""
                UPDATE sacco_members
                SET savings = savings + %s
                WHERE pastor_id = %s
            """, (amount, pastor_id))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Savings insert error: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def record_loan_repayment(loan_id: int, amount: Decimal, month: int, year: int, new_balance: Decimal):
    """Record monthly loan repayment (skip if already exists)."""
    conn = get_connection()
    if not conn:
        return False
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute("""
                SELECT id FROM loan_repayments
                WHERE loan_id = %s AND month = %s AND year = %s
            """, (loan_id, month, year))
            if cursor.fetchone():
                return False

            cursor.execute("""
                INSERT INTO loan_repayments (loan_id, month, year, amount_paid, balance_remaining)
                VALUES (%s, %s, %s, %s, %s)
            """, (loan_id, month, year, amount, new_balance))

            cursor.execute("""
                UPDATE loans
                SET balance = %s,
                    status = CASE WHEN %s = 0 THEN 'CLEARED' ELSE status END
                WHERE id = %s
            """, (new_balance, new_balance, loan_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Loan repayment error: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()





def fetch_loans():
    conn = get_connection()
    if not conn:
        return []
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            query = """
                SELECT l.id, l.pastor_id, p.name AS pastor_name,
                       l.principal, l.amount, l.balance,
                       l.monthly_installment, l.status, l.issued_at
                FROM loans l
                JOIN pastors p ON l.pastor_id = p.id
                WHERE l.status = 'Active'
            """
            cursor.execute(query)
            return cursor.fetchall()
    finally:
        conn.close()


def fetch_obligations():
    """
    Fetch church obligations that apply for deductions.
    Example: Union fees, regional conferences, youth conference, etc.
    """
    conn = get_connection()
    if not conn:
        return []

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    id,
                    name,
                    month,
                    amount
                FROM obligations
                ORDER BY month ASC
            """)
            return cursor.fetchall()
    finally:
        conn.close()



def calculate_deductions(pastor, month, loans, church_pastor_counts):
    """
    Calculate deductions for a pastor for the given month.
    - Includes static deductions
    - SACCO savings + loans
    - Conditional deductions (per church, split among pastors)
    """

    deductions = {}

    allowance = Decimal(pastor["allowance"])  # Ensure Decimal
    deductions["tithe"] = allowance * Decimal("0.10")

    # 🔹 Static deductions
    deductions["bishops_office"] = Decimal("1000.00")
    deductions["annual_conf_accommodation"] = Decimal("200.00")
    deductions["baraza_council"] = Decimal("200.00")
    deductions["welfare"] = Decimal("100.00")

    # 🔹 SACCO
    if pastor["is_sacco_member"]:
        deductions["sacco_savings"] = Decimal("1000.00")

    # Loans
    for loan in loans:
        if loan["pastor_id"] == pastor["pastor_id"]:
            deductions[f"loan_{loan['id']}"] = loan["monthly_installment"]

    # 🔹 Conditional deductions (by month, per church, split across pastors)
    church_id = pastor["church_id"]
    num_pastors = church_pastor_counts.get(church_id, 1)  # avoid div by 0

    if month == 4:  # April - Youth Conference
        deductions["youth_conference"] = Decimal("2000.00") / num_pastors
    elif month == 6:  # June - Men’s Conference
        deductions["mens_conference"] = Decimal("2000.00") / num_pastors
    elif month == 8:  # August - Women’s Conference
        deductions["womens_conference"] = Decimal("2000.00") / num_pastors
    elif month == 10 or month == 11:  # Oct & Nov - Annual Conference
        deductions["annual_conference"] = Decimal("3000.00") / num_pastors

    # 🔹 Total deductions
    total = sum(deductions.values())
    net = allowance - total

    return {
        "deductions": deductions,
        "total": total,
        "gross": allowance,
        "net": net,
    }





def run_monthly_deductions(month: int, year: int):
    """
    Core payroll + SACCO deductions engine.
    Returns a list of deduction summaries for each pastor.

    - SACCO savings + loan repayments are handled.
    - Obligations are only deducted if the church has NOT fully paid.
    - Uses church_payments table as the authoritative record of payments.
    - Obligations with split=1 are split across Oct/Nov.
    """
    conn = get_connection()
    if not conn:
        return []

    pastor_deductions = []

    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            # 1️⃣ Get all active pastors with church and region info
            cursor.execute("""
                SELECT p.id AS pastor_id, p.name, p.allowance, p.is_sacco_member,
                       c.id AS church_id, c.name AS church,
                       r.name AS region
                FROM pastors p
                JOIN churches c ON p.church_id = c.id
                JOIN regions r ON c.region_id = r.id
                WHERE p.active = 1
            """)
            pastors = cursor.fetchall()

            # 2️⃣ Get active loans
            cursor.execute("""
                SELECT id, pastor_id, balance, monthly_installment
                FROM loans
                WHERE status = 'Active'
            """)
            loans = cursor.fetchall()
            loans_by_pastor = {}
            for loan in loans:
                loans_by_pastor.setdefault(loan["pastor_id"], []).append(loan)

            # 3️⃣ Get obligations for this month
            cursor.execute("""
                SELECT id, name, month, amount, split
                FROM obligations
                WHERE month = %s
            """, (month,))
            obligations = cursor.fetchall()

            # 4️⃣ Count active pastors per church (for fair obligation splits)
            cursor.execute("""
                SELECT church_id, COUNT(*) AS cnt
                FROM pastors
                WHERE active = 1
                GROUP BY church_id
            """)
            church_pastor_counts = {row["church_id"]: row["cnt"] for row in cursor.fetchall()}

            # 5️⃣ Get already paid obligations (from church_payments only)
            paid_map = set()
            cursor.execute("""
                SELECT DISTINCT church_id, obligation_id
                FROM church_payments
                WHERE year = %s
            """, (year,))
            for row in cursor.fetchall():
                paid_map.add((row["church_id"], row["obligation_id"]))

        # ===================================================
        # 💰 PROCESS DEDUCTIONS PER PASTOR
        # ===================================================
        for p in pastors:
            pid = p["pastor_id"]
            allowance = Decimal(p["allowance"])
            remaining = allowance
            deductions = {}

            # 🔹 TITHE (10%)
            tithe = allowance * Decimal("0.10")
            deductions["tithe"] = str(tithe)
            remaining -= tithe

            # 🔹 FIXED DEDUCTIONS
            fixed = {
                "bishop_office": Decimal("1000.00"),
                "welfare": Decimal("100.00"),
                "baraza_council": Decimal("200.00"),
                "annual_conf_accommodation": Decimal("200.00"),
            }
            for label, amt in fixed.items():
                deductions[label] = str(amt)
                remaining -= amt

            # 🔹 SACCO SAVINGS
            sacco_info = {"amount": "0.00", "new_balance": None}
            if p["is_sacco_member"]:
                saving_amount = Decimal("1000.00")
                if remaining >= saving_amount:
                    remaining -= saving_amount
                    sacco = saving_amount
                    if record_sacco_saving(pid, sacco, month, year):
                        with get_connection().cursor(pymysql.cursors.DictCursor) as c2:
                            c2.execute("SELECT savings FROM sacco_members WHERE pastor_id = %s", (pid,))
                            row = c2.fetchone()
                            if row:
                                sacco_info["new_balance"] = str(row["savings"])
                    sacco_info["amount"] = str(sacco)
            deductions["sacco_savings"] = sacco_info

            # 🔹 LOAN REPAYMENTS
            loan_breakdown = []
            if pid in loans_by_pastor:
                for loan in loans_by_pastor[pid]:
                    installment = Decimal(loan["monthly_installment"])
                    if remaining >= installment and loan["balance"] > 0:
                        new_balance = Decimal(loan["balance"]) - installment
                        if new_balance < 0:
                            installment += new_balance  # adjust last payment
                            new_balance = Decimal("0.00")
                        remaining -= installment
                        loan_breakdown.append({
                            "loan_id": loan["id"],
                            "installment": str(installment),
                            "new_balance": str(new_balance)
                        })
                        record_loan_repayment(loan["id"], installment, month, year, new_balance)
            deductions["loans"] = loan_breakdown

            # 🔹 OBLIGATIONS (only if not fully paid)
            for ob in obligations:
                ob_id = ob["id"]
                church_id = p["church_id"]

                with get_connection().cursor(pymysql.cursors.DictCursor) as c2:
                    c2.execute("""
                        SELECT COALESCE(SUM(amount_paid),0) AS total_paid
                        FROM church_payments
                        WHERE church_id=%s AND obligation_id=%s AND year=%s
                    """, (church_id, ob_id, year))
                    row = c2.fetchone()
                    total_paid = Decimal(row["total_paid"]) if row else Decimal("0.00")

                ob_amount = Decimal(ob["amount"])
                balance = ob_amount - total_paid

                if balance > 0:  # still outstanding
                    num_pastors = church_pastor_counts.get(church_id, 1)
                    if ob.get("split"):
                        share = (balance / 2) / num_pastors
                    else:
                        share = balance / num_pastors
                    deductions[ob["name"]] = str(share)
                    remaining -= share

            # 🧾 Compile result
            total_deductions = allowance - remaining
            pastor_deductions.append({
                "pastor_id": pid,
                "pastor_name": p["name"],
                "church": p["church"],
                "region": p["region"],
                "gross": str(allowance),
                "total_deductions": str(total_deductions),
                "net": str(remaining),
                "deductions": deductions
            })

        return pastor_deductions

    finally:
        conn.close()

def generate_payroll(month: int, year: int):
    """
    Generate payroll for all pastors for the given month/year.
    Will overwrite 'Draft' entries if re-run.
    """
    conn = get_connection()
    if not conn:
        return

    try:
        deductions_list = run_monthly_deductions(month, year)

        with conn.cursor() as cursor:
            for entry in deductions_list:
                cursor.execute("""
                    INSERT INTO payroll (
                        pastor_id, month, year,
                        gross, total_deductions, net,
                        deductions, status
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,'Draft')
                    ON DUPLICATE KEY UPDATE
                        gross = VALUES(gross),
                        total_deductions = VALUES(total_deductions),
                        net = VALUES(net),
                        deductions = VALUES(deductions),
                        status = 'Draft',
                        updated_at = CURRENT_TIMESTAMP
                """, (
                    entry["pastor_id"], month, year,
                    entry["gross"], entry["total_deductions"], entry["net"],
                    json.dumps(entry["deductions"], indent=2)  # ✅ structured JSON
                ))

        conn.commit()
        print(f"✅ Payroll generated for {month}/{year}")

    finally:
        conn.close()
        
        
        

def finalize_payroll(month: int, year: int):
    """
    Lock payroll rows for a given month/year so they can't be overwritten.
    """
    conn = get_connection()
    if not conn:
        return False

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE payroll
                SET status = 'Finalized'
                WHERE month = %s AND year = %s AND status = 'Draft'
            """, (month, year))
        conn.commit()
        return True
    finally:
        conn.close()


def mark_payroll_paid(month: int, year: int):
    """
    Mark payroll rows as Paid after processing.
    """
    conn = get_connection()
    if not conn:
        return False

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE payroll
                SET status = 'Paid'
                WHERE month = %s AND year = %s AND status = 'Finalized'
            """, (month, year))
        conn.commit()
        return True
    finally:
        conn.close()
        
        
        
        
def rollback_payroll(month: int, year: int, pastor_id: int = None):
    """
    Rollback payroll entries for a given month/year.
    - If pastor_id is provided → rollback only that pastor.
    - Otherwise → rollback all pastors.
    - Only rows with Finalized/ Paid will be reset to Draft.
    """
    conn = get_connection()
    if not conn:
        return 0

    rolled_back = 0

    try:
        with conn.cursor() as cursor:
            if pastor_id:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Draft'
                    WHERE pastor_id = %s AND month = %s AND year = %s
                      AND status IN ('Finalized', 'Paid')
                """, (pastor_id, month, year))
                rolled_back = cursor.rowcount
            else:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Draft'
                    WHERE month = %s AND year = %s
                      AND status IN ('Finalized', 'Paid')
                """, (month, year))
                rolled_back = cursor.rowcount

        conn.commit()
    finally:
        conn.close()

    return rolled_back


def finalize_payroll(month: int, year: int, pastor_id: int = None, user: str = "system"):
    """
    Finalize payroll for a given month/year.
    - If pastor_id is provided → finalize only that pastor.
    - Otherwise → finalize all pastors in Draft state.
    - Saves the user who finalized.
    """
    conn = get_connection()
    if not conn:
        return 0

    finalized = 0
    try:
        with conn.cursor() as cursor:
            if pastor_id:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Finalized', finalized_by = %s
                    WHERE pastor_id = %s AND month = %s AND year = %s
                      AND status = 'Draft'
                """, (user, pastor_id, month, year))
                finalized = cursor.rowcount
            else:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Finalized', finalized_by = %s
                    WHERE month = %s AND year = %s
                      AND status = 'Draft'
                """, (user, month, year))
                finalized = cursor.rowcount
        conn.commit()
    finally:
        conn.close()
    return finalized


def mark_payroll_paid(month: int, year: int, pastor_id: int = None, user: str = "system"):
    """
    Mark payroll as Paid for a given month/year.
    Saves the user who marked it as paid.
    """
    conn = get_connection()
    if not conn:
        return 0

    marked = 0
    try:
        with conn.cursor() as cursor:
            if pastor_id:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Paid', paid_by = %s
                    WHERE pastor_id = %s AND month = %s AND year = %s
                      AND status = 'Finalized'
                """, (user, pastor_id, month, year))
                marked = cursor.rowcount
            else:
                cursor.execute("""
                    UPDATE payroll
                    SET status = 'Paid', paid_by = %s
                    WHERE month = %s AND year = %s
                      AND status = 'Finalized'
                """, (user, month, year))
                marked = cursor.rowcount
        conn.commit()
    finally:
        conn.close()
    return marked



def view_payroll(month: int, year: int):
    """
    View payroll records for a given month/year.
    Returns list of rows with pastor info, gross, deductions, net, status,
    and audit details (finalized_by, paid_by, updated_at).
    """
    conn = get_connection()
    if not conn:
        return []

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    pr.id,
                    pr.pastor_id,
                    p.name AS pastor_name,
                    c.name AS church,
                    r.name AS region,
                    pr.gross,
                    pr.total_deductions,
                    pr.net,
                    pr.deductions,
                    pr.status,
                    pr.created_at,
                    pr.updated_at,
                    pr.finalized_by,
                    pr.paid_by
                FROM payroll pr
                JOIN pastors p ON pr.pastor_id = p.id
                JOIN churches c ON p.church_id = c.id
                JOIN regions r ON c.region_id = r.id
                WHERE pr.month = %s AND pr.year = %s
                ORDER BY r.name, c.name, p.name
            """, (month, year))
            return cursor.fetchall()
    finally:
        conn.close()
        
        

def generate_deduction_report(month: int, year: int):
    """
    Generate aggregated deduction report for a given month/year.
    Returns a dict with totals per deduction type + grand totals.
    """
    conn = get_connection()
    if not conn:
        return {}

    report = {
        "month": month,
        "year": year,
        "deduction_totals": {},
        "grand_totals": {"gross": Decimal("0.00"), "deductions": Decimal("0.00"), "net": Decimal("0.00")}
    }

    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute("""
                SELECT gross, total_deductions, net, deductions
                FROM payroll
                WHERE month = %s AND year = %s
            """, (month, year))

            rows = cursor.fetchall()
            for row in rows:
                gross = Decimal(row["gross"])
                total_deductions = Decimal(row["total_deductions"])
                net = Decimal(row["net"])
                deductions = json.loads(row["deductions"])

                # accumulate grand totals
                report["grand_totals"]["gross"] += gross
                report["grand_totals"]["deductions"] += total_deductions
                report["grand_totals"]["net"] += net

                # accumulate deduction breakdown
                for key, value in deductions.items():
                    # handle nested dicts (like sacco_savings or loans list)
                    if isinstance(value, dict):
                        amt = Decimal(value.get("amount", "0.00"))
                    elif isinstance(value, list):
                        amt = sum(Decimal(item.get("installment", "0.00")) for item in value)
                    else:
                        amt = Decimal(value)

                    report["deduction_totals"].setdefault(key, Decimal("0.00"))
                    report["deduction_totals"][key] += amt

        # convert Decimals → strings for JSON/export safety
        report["grand_totals"] = {k: str(v) for k, v in report["grand_totals"].items()}
        report["deduction_totals"] = {k: str(v) for k, v in report["deduction_totals"].items()}
        return report

    finally:
        conn.close()

        
        
        
        

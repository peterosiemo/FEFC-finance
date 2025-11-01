# db/sacco_summary_engine.py
import pymysql
from db.connection import get_connection

def get_sacco_summary():
    """Compute SACCO summary values from all key tables."""
    conn = get_connection()
    if not conn:
        print("❌ Database connection failed in sacco_summary_engine")
        return {
            "total_savings": 0,
            "interest_earned": 0,
            "other_income": 0,
            "expenditures": 0,
            "outstanding_loans": 0,
            "total_value": 0,
            "money_at_hand": 0
        }

    try:
        cursor = conn.cursor(pymysql.cursors.DictCursor)

        # --- 1️⃣ Total Savings (includes manual adjustments automatically) ---
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total_savings
            FROM sacco_savings_transactions
        """)
        total_savings = cursor.fetchone()["total_savings"]

        # --- 2️⃣ Interest Earned (only from fully paid loans) ---
        cursor.execute("""
            SELECT COALESCE(SUM(interest_amount), 0) AS interest_earned
            FROM loan_repayments
            WHERE is_fully_paid = 1
        """)
        interest_earned = cursor.fetchone()["interest_earned"]

        # --- 3️⃣ Other Income (donations, grants, etc.) ---
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS other_income
            FROM sacco_other_income
        """)
        other_income = cursor.fetchone()["other_income"]

        # --- 4️⃣ Expenditures ---
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total_expenditures
            FROM sacco_expenditures
        """)
        expenditures = cursor.fetchone()["total_expenditures"]

        # --- 5️⃣ Outstanding Loans (active loans only) ---
        cursor.execute("""
            SELECT COALESCE(SUM(balance), 0) AS outstanding_loans
            FROM loans
            WHERE status = 'Active'
        """)
        outstanding_loans = cursor.fetchone()["outstanding_loans"]

        # --- 6️⃣ Total SACCO Value ---
        # Only includes real inflows — NOT the loan balances themselves.
        total_value = total_savings + interest_earned + other_income - expenditures

        # --- 7️⃣ Money at Hand ---
        money_at_hand = total_value - outstanding_loans

        # --- 8️⃣ Return Computed Summary ---
        summary = {
            "total_savings": total_savings,
            "interest_earned": interest_earned,
            "other_income": other_income,
            "expenditures": expenditures,
            "outstanding_loans": outstanding_loans,
            "total_value": total_value,
            "money_at_hand": money_at_hand,
        }

        return summary

    except Exception as e:
        print(f"❌ Error computing SACCO summary: {e}")
        import traceback
        traceback.print_exc()
        return {
            "total_savings": 0,
            "interest_earned": 0,
            "other_income": 0,
            "expenditures": 0,
            "outstanding_loans": 0,
            "total_value": 0,
            "money_at_hand": 0
        }
    finally:
        conn.close()

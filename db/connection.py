import pymysql

def get_connection():
    try:
        conn = pymysql.connect(
            host="localhost",
            user="root",
            password="fefc2025",   # adjust if needed
            database="fefc_finance",
            cursorclass=pymysql.cursors.DictCursor
        )
        print("✅ Connected with PyMySQL")
        return conn
    except Exception as e:
        import traceback
        print("❌ DB connection failed")
        traceback.print_exc()
        return None

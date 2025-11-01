from db.connection import get_connection
import pymysql.cursors


def fetch_pastors():
    conn = get_connection()
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute("""
        SELECT p.id, p.name, p.allowance, p.is_sacco_member, c.name as church
        FROM pastors p
        JOIN churches c ON p.church_id = c.id
    """)
    data = cursor.fetchall()
    conn.close()
    return data

def add_pastor(name, allowance, is_sacco_member, church_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO pastors (name, allowance, is_sacco_member, church_id)
        VALUES (%s, %s, %s, %s)
    """, (name, allowance, is_sacco_member, church_id))
    conn.commit()
    conn.close()

def update_pastor(pastor_id, name, allowance, is_sacco_member, church_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE pastors 
        SET name=%s, allowance=%s, is_sacco_member=%s, church_id=%s
        WHERE id=%s
    """, (name, allowance, is_sacco_member, church_id, pastor_id))
    conn.commit()
    conn.close()

def delete_pastor(pastor_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM pastors WHERE id=%s", (pastor_id,))
    conn.commit()
    conn.close()



# ---------- REGIONS ----------
def fetch_regions():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM regions")
    data = cursor.fetchall()
    conn.close()
    return data

def add_region(name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO regions (name) VALUES (%s)", (name,))
    conn.commit()
    conn.close()

def update_region(region_id, name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE regions SET name=%s WHERE id=%s", (name, region_id))
    conn.commit()
    conn.close()

def delete_region(region_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM regions WHERE id=%s", (region_id,))
    conn.commit()
    conn.close()


# ---------- CHURCHES ----------
def fetch_churches():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT ch.id, ch.name, r.name as region
        FROM churches ch
        JOIN regions r ON ch.region_id = r.id
    """)
    data = cursor.fetchall()
    conn.close()
    return data

def add_church(name, region_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO churches (name, region_id) VALUES (%s, %s)", (name, region_id))
    conn.commit()
    conn.close()

def update_church(church_id, name, region_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE churches SET name=%s, region_id=%s WHERE id=%s", (name, region_id, church_id))
    conn.commit()
    conn.close()

def delete_church(church_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM churches WHERE id=%s", (church_id,))
    conn.commit()
    conn.close()
"""MySQL connection helpers for the airline dashboard."""
import os
import pymysql


def get_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "flight_dashboard"),
        password=os.getenv("DB_PASSWORD", ""),      # YOUR DB PASSWORD
        database=os.getenv("DB_NAME", ""),  # DATABASE RESPECTIVE TO PROJECT
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=10,
        read_timeout=120,
        write_timeout=120,
    )


def query(sql, params=None):
    """Run a SELECT query and return rows as dictionaries."""
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
    finally:
        connection.close()


from db import get_db_connection

try:
    connection = get_db_connection()

    with connection.cursor() as cursor:
        cursor.execute("SELECT VERSION() AS mysql_version")
        result = cursor.fetchone()

    print("MySQL connection successful!")
    print("MySQL Version:", result["mysql_version"])

    connection.close()

except Exception as error:
    print("Database connection failed:", error)

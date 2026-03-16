import os
import pymysql
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_NAME = os.getenv('DB_NAME', 'skillonex_db')

def init_db():
    print("Connecting to MySQL server...")
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        
        with open('database.sql', 'r') as f:
            sql_script = f.read()
            
        print("Executing schema script...")
        for statement in sql_script.split(';'):
            if statement.strip():
                cursor.execute(statement)
                
        conn.commit()
        print("Database schema created successfully.")
        conn.close()
        
        print(f"Connecting to database {DB_NAME}...")
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            cursorclass=pymysql.cursors.DictCursor
        )
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM users WHERE email = %s", ('admin@skillonex.com',))
        if not cursor.fetchone():
            print("Creating default admin user...")
            hashed_pwd = generate_password_hash('Admin@123')
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
            ''', ('Administrator', 'admin@skillonex.com', hashed_pwd, 'admin'))
            conn.commit()
            print("Admin created: email 'admin@skillonex.com', password 'Admin@123'")
        else:
            print("Admin user already exists.")
            
        cursor.close()
        conn.close()
        print("Database initialization complete!")
        
    except pymysql.Error as err:
        print(f"Error: {err}")
            
if __name__ == "__main__":
    init_db()

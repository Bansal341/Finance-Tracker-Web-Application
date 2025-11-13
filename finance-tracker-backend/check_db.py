import sqlite3

conn = sqlite3.connect('expenses.db')
cursor = conn.cursor()

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
print("Tables:", tables)

# Check contents
cursor.execute("SELECT * FROM expenses")
rows = cursor.fetchall()
print("Rows:", rows)

conn.close()

import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "super_secret_key_123"

# ---------- DATABASE CONNECTION ----------
def get_db_connection():
    conn = sqlite3.connect('finance_tracker.db')
    conn.row_factory = sqlite3.Row
    return conn


# ---------- INITIALIZE DATABASE ----------
def init_db():
    conn = get_db_connection()
    c = conn.cursor()

    # Users
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )''')

    # Expenses
    c.execute('''CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        date TEXT NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        user_id INTEGER,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')

    # Income
    c.execute('''CREATE TABLE IF NOT EXISTS income (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        date TEXT NOT NULL,
        amount REAL NOT NULL,
        user_id INTEGER,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')

    conn.commit()
    conn.close()

init_db()


# ---------- LOGIN REQUIRED DECORATOR ----------
from functools import wraps
from flask import session, redirect, url_for, flash

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function



# ---------- HOME ----------
@app.route('/')
def home():
    # If user is logged in, go to dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    # Otherwise go to login
    return redirect(url_for('login'))



# ---------- AUTH ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        conn = get_db_connection()
        try:
            conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            flash("Registration successful! Please login.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Username already exists!", "danger")
        finally:
            conn.close()
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user:
            stored_password = user['password']
            
            # ✅ Handle both hashed and plain-text (old users)
            if check_password_hash(stored_password, password) or stored_password == password:
                session.clear()
                session['user_id'] = user['id']
                session['username'] = user['username']
                flash("Login successful!", "success")
                return redirect(url_for('dashboard'))
            else:
                flash("Incorrect password!", "danger")
        else:
            flash("User not found!", "danger")

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for('login'))


# ---------- DASHBOARD ----------
@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    total_expense = conn.execute(
        "SELECT SUM(amount) FROM expenses WHERE user_id=?", 
        (session['user_id'],)
    ).fetchone()[0] or 0

    total_income = conn.execute(
        "SELECT SUM(amount) FROM income WHERE user_id=?", 
        (session['user_id'],)
    ).fetchone()[0] or 0

    balance = total_income - total_expense

    # recent data for display
    recent_expenses = conn.execute(
        "SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC LIMIT 5", 
        (session['user_id'],)
    ).fetchall()

    recent_incomes = conn.execute(
        "SELECT * FROM income WHERE user_id=? ORDER BY date DESC LIMIT 5", 
        (session['user_id'],)
    ).fetchall()

    conn.close()

    return render_template(
        'dashboard.html',
        income_total=total_income,
        expense_total=total_expense,
        balance=balance,
        recent_expenses=recent_expenses,
        recent_incomes=recent_incomes
    )

    


# ---------- EXPENSE ROUTES ----------
@app.route('/add_expense', methods=['GET', 'POST'])
@login_required
def add_expense():
    if request.method == 'POST':
        name = request.form['name']
        date = request.form['date']
        category = request.form['category']
        amount = float(request.form['amount'])
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO expenses (name, date, category, amount, user_id) VALUES (?, ?, ?, ?, ?)",
            (name, date, category, amount, session['user_id'])
        )
        conn.commit()
        conn.close()
        flash("Expense added successfully!", "success")
        return redirect(url_for('view_expenses'))
    return render_template('add_expense.html')


@app.route('/view_expenses')
@login_required
def view_expenses():
    conn = get_db_connection()
    expenses = conn.execute("SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC", (session['user_id'],)).fetchall()
    conn.close()
    return render_template('view_expenses.html', expenses=expenses)


@app.route('/edit_expense/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_expense(id):
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Fetch existing expense
    c.execute("SELECT * FROM expenses WHERE id = ? AND user_id = ?", (id, session['user_id']))
    expense = c.fetchone()

    if not expense:
        conn.close()
        flash("Expense not found or unauthorized.", "danger")
        return redirect(url_for('view_expenses'))

    if request.method == 'POST':
        name = request.form.get('name')
        date = request.form.get('date')
        category = request.form.get('category')
        amount = request.form.get('amount')

        if not all([name, date, category, amount]):
            flash("All fields are required!", "warning")
            return redirect(url_for('edit_expense', id=id))

        # Update expense record
        c.execute("""
            UPDATE expenses
            SET name = ?, date = ?, category = ?, amount = ?
            WHERE id = ? AND user_id = ?
        """, (name, date, category, amount, id, session['user_id']))

        conn.commit()
        conn.close()

        flash("Expense updated successfully!", "success")
        return redirect(url_for('view_expenses'))

    conn.close()
    return render_template('edit_expense.html', expense=expense)


@app.route('/delete_expense/<int:id>')
@login_required
def delete_expense(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM expenses WHERE id=? AND user_id=?", (id, session['user_id']))
    conn.commit()
    conn.close()
    flash("Expense deleted!", "info")
    return redirect(url_for('view_expenses'))


# ---------- INCOME ROUTES ----------
@app.route('/add_income', methods=['GET', 'POST'])
@login_required
def add_income():
    if request.method == 'POST':
        source = request.form['source']
        date = request.form['date']
        amount = float(request.form['amount'])
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO income (source, date, amount, user_id) VALUES (?, ?, ?, ?)",
            (source, date, amount, session['user_id'])
        )
        conn.commit()
        conn.close()
        flash("Income added successfully!", "success")
        return redirect(url_for('view_income'))
    return render_template('add_income.html')


@app.route('/view_income')
@login_required
def view_income():
    conn = get_db_connection()
    incomes = conn.execute("SELECT * FROM income WHERE user_id=? ORDER BY date DESC", (session['user_id'],)).fetchall()
    conn.close()
    return render_template('view_income.html', incomes=incomes)


# ---------- CHARTS ----------
@app.route('/charts')
@login_required
def charts():
    conn = get_db_connection()
    data = conn.execute(
        'SELECT category, SUM(amount) as total FROM expenses WHERE user_id=? GROUP BY category',
        (session['user_id'],)
    ).fetchall()
    conn.close()
    categories = [row['category'] for row in data]
    amounts = [row['total'] for row in data]
    return render_template('charts.html', categories=categories, amounts=amounts)


@app.route('/monthly_chart')
@login_required
def monthly_chart():
    conn = get_db_connection()
    data = conn.execute(
        'SELECT strftime("%Y-%m", date) AS month, SUM(amount) as total FROM expenses WHERE user_id=? GROUP BY month',
        (session['user_id'],)
    ).fetchall()
    conn.close()
    months = [row['month'] for row in data]
    totals = [row['total'] for row in data]
    return render_template('monthly_chart.html', months=months, totals=totals)


# ---------- RUN APP ----------
if __name__ == '__main__':
    app.run(debug=True)

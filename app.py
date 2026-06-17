from flask import Flask,render_template,redirect,url_for,session,g,request,flash
from forms import RegistrationForm,LoginForm,AddExpenseForm
from database import get_db,close_db
from werkzeug.security import generate_password_hash,check_password_hash
from flask_session import Session
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.teardown_appcontext(close_db)
app.config["SECRET_KEY"] = "my_secret_key"
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

@app.before_request
def load_logged_in_user():
    g.user = session.get("user_id",None)

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("Please log in to access that page","error")
            return redirect(url_for("login",next = request.url))
        return view(*args, **kwargs)
    return wrapped_view

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    expenses = db.execute("""SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC""",(g.user,)).fetchall()
    total_spent = db.execute("""SELECT SUM(amount) AS total_spent FROM expenses WHERE user_id = ?""",(g.user,)).fetchone()
    number_of_expenses = db.execute("""SELECT COUNT(*) AS expense_count FROM expenses WHERE user_id = ?""",(g.user,)).fetchone()
    average_expense = db.execute("""SELECT AVG(amount) AS average_value FROM expenses WHERE user_id = ?""",(g.user,)).fetchone()
    spending_by_category = db.execute("""SELECT category,SUM(amount) AS total_spent FROM expenses WHERE user_id = ? GROUP BY category""",(g.user,)).fetchall()
    return render_template("dashboard.html",
                           expenses=expenses,
                           total_spent=total_spent,
                           number_of_expenses=number_of_expenses,
                           average_expense=average_expense,
                           spending_by_category=spending_by_category)

@app.route("/register",methods=["GET","POST"])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        user = form.user.data
        password = form.password.data
        db = get_db()
        conflict = db.execute("""SELECT * FROM users WHERE username = ?""",(user,)).fetchone()

        if conflict is not None:
            form.user.errors.append("Username conflicts with another")
        else:
            db.execute("""INSERT INTO users(username,password) VALUES (?, ?)""",(user,generate_password_hash(password)))
            db.commit()
            flash("Registration successful! Please log in","success")
            return redirect(url_for("login"))
    return render_template("register.html",form=form)

@app.route("/login",methods=["GET","POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = form.user.data
        password = form.password.data
        db = get_db()
        matching_user = db.execute("""SELECT * FROM users WHERE username = ?""",(user,)).fetchone()
        if matching_user is None:
            form.user.errors.append("Unknown user id")
        elif not check_password_hash(matching_user["password"],password):
            form.password.errors.append("Incorrect password")
        else:
            session.clear()
            session["user_id"] = matching_user["id"]
            flash("Logged in successfully!","success")
            next_page = request.args.get("next")
            if not next_page:
                next_page = url_for("home")
            return redirect(next_page)
    return render_template("login.html",form=form)

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out","success")
    return redirect(url_for("home"))

@app.route("/add_expense",methods=["GET","POST"])
@login_required
def add_expense():
    form = AddExpenseForm()
    if form.validate_on_submit():
        amount = form.amount.data
        description = form.description.data
        date = form.date.data
        category = form.category.data

        db = get_db()
        db.execute("""INSERT INTO expenses(amount, description, category, date, user_id) 
                   VALUES(?, ?, ?, ?, ?)""",(amount,description,category,date,g.user))
        db.commit()
        flash("Expense added!","success")
        return redirect(url_for("dashboard"))
    return render_template("add_expense.html",form=form)


@app.route("/delete_expense/<int:expense_id>")
@login_required
def delete_expense(expense_id):
    db = get_db()
    db.execute("""DELETE FROM expenses WHERE id = ? AND user_id = ?""",(expense_id,g.user))
    db.commit()
    flash("Expense deleted!","success")
    return redirect(url_for("dashboard"))

@app.route("/edit_expense/<int:expense_id>",methods = ["GET","POST"])
@login_required
def edit_expense(expense_id):
    db = get_db()
    expense = db.execute("""SELECT * FROM expenses WHERE id = ? and user_id = ?""",(expense_id,g.user)).fetchone()
    if expense is None:
        flash("Expense either doesn't exist or is owned by another user","error")
        return redirect(url_for("dashboard"))

    form = AddExpenseForm()
    if form.validate_on_submit():
        amount = form.amount.data
        description = form.description.data
        date = form.date.data
        category = form.category.data
        db.execute("""UPDATE expenses SET amount = ?, description = ?, date = ?, category = ?
                    WHERE id = ? and user_id = ?""",(amount,description,date,category,expense_id,g.user))
        db.commit()
        flash("Expense updated!","success")
        return redirect(url_for("dashboard"))

    if request.method == "GET":
        form.amount.data = expense["amount"]
        form.description.data = expense["description"]
        form.category.data = expense["category"]
        form.date.data = datetime.strptime(expense["date"], "%Y-%m-%d").date()
    return render_template("edit_expense.html",form=form)

    
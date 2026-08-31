from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import datetime

app = Flask(__name__)

DATABASE = "mbogapp.db"


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()

    # =========================
    # STOCK TABLE
    # =========================

    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            buying_price REAL NOT NULL,
            selling_price REAL NOT NULL,
            date_added TEXT NOT NULL
        )
    """)

    # =========================
    # SALES TABLE
    # =========================

    conn.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stock_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            selling_price REAL NOT NULL,
            buying_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            profit REAL NOT NULL,
            payment_method TEXT NOT NULL,
            date_sold TEXT NOT NULL,
            customer_name TEXT,
            customer_phone TEXT,
            FOREIGN KEY (stock_id) REFERENCES stock (id)
        )
    """)

    # =========================
    # EXPENSES TABLE
    # =========================

    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            date_expense TEXT NOT NULL
        )
    """)

    # =========================
    # DEBTS TABLE
    # =========================

    conn.execute("""
        CREATE TABLE IF NOT EXISTS debts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT,
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            amount_paid REAL NOT NULL DEFAULT 0,
            balance REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            date_created TEXT NOT NULL
        )
    """)

    # =========================
    # PAYMENTS TABLE
    # =========================

    conn.execute("""
        CREATE TABLE IF NOT EXISTS debt_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debt_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            date_paid TEXT NOT NULL,
            FOREIGN KEY (debt_id) REFERENCES debts (id)
        )
    """)

    # Add customer columns to old sales table if needed
    columns = conn.execute("""
        PRAGMA table_info(sales)
    """).fetchall()

    column_names = [column["name"] for column in columns]

    if "customer_name" not in column_names:

        conn.execute("""
            ALTER TABLE sales
            ADD COLUMN customer_name TEXT
        """)

    if "customer_phone" not in column_names:

        conn.execute("""
            ALTER TABLE sales
            ADD COLUMN customer_phone TEXT
        """)

    conn.commit()
    conn.close()


# ==================================================
# DASHBOARD
# ==================================================

@app.route("/")
def dashboard():

    conn = get_db_connection()

    # ==================================================
    # TODAY'S SALES
    # ==================================================

    today_sales = conn.execute("""
        SELECT COALESCE(SUM(total_amount), 0)
        FROM sales
        WHERE DATE(date_sold) = DATE('now')
    """).fetchone()[0]


    # ==================================================
    # TODAY'S PROFIT
    # ==================================================

    today_profit = conn.execute("""
        SELECT COALESCE(SUM(profit), 0)
        FROM sales
        WHERE DATE(date_sold) = DATE('now')
    """).fetchone()[0]


    # ==================================================
    # STOCK VALUE
    # ==================================================

    stock_value = conn.execute("""
        SELECT COALESCE(
            SUM(quantity * buying_price),
            0
        )
        FROM stock
    """).fetchone()[0]


    # ==================================================
    # CUSTOMER DEBT
    # ==================================================

    total_debt = conn.execute("""
        SELECT COALESCE(SUM(balance), 0)
        FROM debts
        WHERE status != 'Paid'
    """).fetchone()[0]


    # ==================================================
    # LOW STOCK
    # ==================================================

    low_stock = conn.execute("""
        SELECT *
        FROM stock
        WHERE quantity <= 5
        ORDER BY quantity ASC
    """).fetchall()


    conn.close()


    # ==================================================
    # DASHBOARD
    # ==================================================

    return render_template(
        "index.html",

        today_sales=today_sales,

        today_profit=today_profit,

        stock_value=stock_value,

        total_debt=total_debt,

        low_stock=low_stock
    )
# ==================================================
# STOCK
# ==================================================

# ==================================================
# STOCK
# ==================================================

@app.route("/stock")
def stock():

    conn = get_db_connection()

    # Get filter values
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    # Base query
    query = """
        SELECT *
        FROM stock
        WHERE 1=1
    """

    parameters = []

    # Search by product name
    if search:

        query += """
            AND product_name LIKE ?
        """

        parameters.append(f"%{search}%")

    # Filter by category
    if category:

        query += """
            AND category = ?
        """

        parameters.append(category)

    # Latest products first
    query += """
        ORDER BY id DESC
    """

    products = conn.execute(
        query,
        parameters
    ).fetchall()

    # ------------------------------------------
    # STOCK TOTALS
    # ------------------------------------------

    total_stock_value = sum(
        product["quantity"] * product["buying_price"]
        for product in products
    )

    potential_revenue = sum(
        product["quantity"] * product["selling_price"]
        for product in products
    )

    potential_profit = potential_revenue - total_stock_value

    conn.close()

    return render_template(
        "stock.html",

        products=products,

        total_stock_value=total_stock_value,

        potential_revenue=potential_revenue,

        potential_profit=potential_profit,

        search=search,

        category=category
    )


@app.route("/add-stock", methods=["GET", "POST"])
def add_stock():

    if request.method == "POST":

        product_name = request.form["product_name"]
        category = request.form["category"]
        quantity = float(request.form["quantity"])
        unit = request.form["unit"]
        buying_price = float(request.form["buying_price"])
        selling_price = float(request.form["selling_price"])

        date_added = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO stock
            (
                product_name,
                category,
                quantity,
                unit,
                buying_price,
                selling_price,
                date_added
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            product_name,
            category,
            quantity,
            unit,
            buying_price,
            selling_price,
            date_added
        ))

        conn.commit()
        conn.close()

        return redirect("/stock")

    return render_template("add_stock.html")



# ==================================================
# EDIT STOCK
# ==================================================

@app.route("/edit-stock/<int:stock_id>", methods=["GET", "POST"])
def edit_stock(stock_id):

    conn = get_db_connection()

    stock = conn.execute("""
        SELECT *
        FROM stock
        WHERE id = ?
    """, (stock_id,)).fetchone()

    if stock is None:

        conn.close()

        return "Stock item not found"

    if request.method == "POST":

        product_name = request.form["product_name"]

        category = request.form["category"]

        quantity = float(
            request.form["quantity"]
        )

        unit = request.form["unit"]

        buying_price = float(
            request.form["buying_price"]
        )

        selling_price = float(
            request.form["selling_price"]
        )

        conn.execute("""
            UPDATE stock

            SET product_name = ?,
                category = ?,
                quantity = ?,
                unit = ?,
                buying_price = ?,
                selling_price = ?

            WHERE id = ?
        """, (
            product_name,
            category,
            quantity,
            unit,
            buying_price,
            selling_price,
            stock_id
        ))

        conn.commit()

        conn.close()

        return redirect("/stock")

    conn.close()

    return render_template(
        "edit_stock.html",
        stock=stock
    )


# ==================================================
# DELETE STOCK
# ==================================================

@app.route("/delete-stock/<int:stock_id>", methods=["POST"])
def delete_stock(stock_id):

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM stock
        WHERE id = ?
    """, (stock_id,))

    conn.commit()

    conn.close()

    return redirect("/stock")
# ==================================================
# SALES
# ==================================================

@app.route("/record-sale", methods=["GET", "POST"])
def record_sale():

    conn = get_db_connection()

    products = conn.execute("""
        SELECT *
        FROM stock
        WHERE quantity > 0
        ORDER BY product_name
    """).fetchall()

    if request.method == "POST":

        stock_id = int(request.form["stock_id"])

        quantity_sold = float(
            request.form["quantity"]
        )

        payment_method = request.form["payment_method"]

        customer_name = request.form.get(
            "customer_name", ""
        ).strip()

        customer_phone = request.form.get(
            "customer_phone", ""
        ).strip()

        product = conn.execute("""
            SELECT *
            FROM stock
            WHERE id = ?
        """, (stock_id,)).fetchone()

        if product is None:

            conn.close()

            return "Product not found"

        if quantity_sold <= 0:

            conn.close()

            return "Quantity must be greater than zero"

        if quantity_sold > product["quantity"]:

            conn.close()

            return "Not enough stock available"

        if payment_method == "Credit" and not customer_name:

            conn.close()

            return "Customer name is required for credit sales"

        buying_price = product["buying_price"]

        selling_price = product["selling_price"]

        total_amount = quantity_sold * selling_price

        profit = quantity_sold * (
            selling_price - buying_price
        )

        date_sold = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        # Save sale

        conn.execute("""
            INSERT INTO sales
            (
                stock_id,
                product_name,
                quantity,
                selling_price,
                buying_price,
                total_amount,
                profit,
                payment_method,
                date_sold,
                customer_name,
                customer_phone
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            stock_id,
            product["product_name"],
            quantity_sold,
            selling_price,
            buying_price,
            total_amount,
            profit,
            payment_method,
            date_sold,
            customer_name if payment_method == "Credit" else None,
            customer_phone if payment_method == "Credit" else None
        ))

        # Reduce stock

        conn.execute("""
            UPDATE stock
            SET quantity = quantity - ?
            WHERE id = ?
        """, (
            quantity_sold,
            stock_id
        ))

        # Create debt automatically for credit sale

        if payment_method == "Credit":

            description = (
                f"{product['product_name']} "
                f"({quantity_sold} {product['unit']})"
            )

            conn.execute("""
                INSERT INTO debts
                (
                    customer_name,
                    phone,
                    description,
                    amount,
                    amount_paid,
                    balance,
                    status,
                    date_created
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                customer_name,
                customer_phone,
                description,
                total_amount,
                0,
                total_amount,
                "Pending",
                date_sold
            ))

        conn.commit()

        conn.close()

        return redirect("/sales")

    conn.close()

    return render_template(
        "record_sale.html",
        products=products
    )


# ==================================================
# SALES
# ==================================================

@app.route("/sales")
def sales():

    conn = get_db_connection()

    # Get filter values from URL
    search = request.args.get("search", "").strip()
    payment_method = request.args.get(
        "payment_method", ""
    ).strip()
    sale_date = request.args.get(
        "sale_date", ""
    ).strip()

    # Start query
    query = """
        SELECT *
        FROM sales
        WHERE 1=1
    """

    parameters = []

    # Search product or customer
    if search:

        query += """
            AND (
                product_name LIKE ?
                OR customer_name LIKE ?
            )
        """

        search_value = f"%{search}%"

        parameters.append(search_value)
        parameters.append(search_value)

    # Payment method filter
    if payment_method:

        query += """
            AND payment_method = ?
        """

        parameters.append(payment_method)

    # Date filter
    if sale_date:

        query += """
            AND DATE(date_sold) = ?
        """

        parameters.append(sale_date)

    # Latest sales first
    query += """
        ORDER BY id DESC
    """

    sales = conn.execute(
        query,
        parameters
    ).fetchall()

    # ------------------------------------------
    # FILTERED TOTALS
    # ------------------------------------------

    total_sales = sum(
        sale["total_amount"]
        for sale in sales
    )

    total_profit = sum(
        sale["profit"]
        for sale in sales
    )

    total_transactions = len(sales)

    conn.close()

    return render_template(
        "sales.html",

        sales=sales,

        total_sales=total_sales,

        total_profit=total_profit,

        total_transactions=total_transactions,

        search=search,

        payment_method=payment_method,

        sale_date=sale_date
    )
    


# ==================================================
# EXPENSES
# ==================================================

@app.route("/expenses")
def expenses():

    conn = get_db_connection()

    expenses = conn.execute("""
        SELECT *
        FROM expenses
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "expenses.html",
        expenses=expenses
    )


@app.route("/add-expense", methods=["GET", "POST"])
def add_expense():

    if request.method == "POST":

        description = request.form["description"]

        category = request.form["category"]

        amount = float(request.form["amount"])

        date_expense = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO expenses
            (
                description,
                category,
                amount,
                date_expense
            )
            VALUES (?, ?, ?, ?)
        """, (
            description,
            category,
            amount,
            date_expense
        ))

        conn.commit()

        conn.close()

        return redirect("/expenses")

    return render_template("add_expense.html")


# ==================================================
# DEBTS
# ==================================================

@app.route("/debts")
def debts():

    conn = get_db_connection()

    # Get filter values
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    # Base query
    query = """
        SELECT *
        FROM debts
        WHERE 1=1
    """

    parameters = []

    # Search by customer name, phone or description
    if search:

        query += """
            AND (
                customer_name LIKE ?
                OR phone LIKE ?
                OR description LIKE ?
            )
        """

        search_value = f"%{search}%"

        parameters.append(search_value)
        parameters.append(search_value)
        parameters.append(search_value)

    # Filter by status
    if status:

        query += """
            AND status = ?
        """

        parameters.append(status)

    # Latest debts first
    query += """
        ORDER BY id DESC
    """

    debts = conn.execute(
        query,
        parameters
    ).fetchall()

    # ------------------------------------------
    # FILTERED TOTALS
    # ------------------------------------------

    total_debt = sum(
        debt["amount"]
        for debt in debts
    )

    total_paid = sum(
        debt["amount_paid"]
        for debt in debts
    )

    total_balance = sum(
        debt["balance"]
        for debt in debts
    )

    pending_count = sum(
        1
        for debt in debts
        if debt["status"] != "Paid"
    )

    conn.close()

    return render_template(
        "debts.html",

        debts=debts,

        total_debt=total_debt,

        total_paid=total_paid,

        total_balance=total_balance,

        pending_count=pending_count,

        search=search,

        status=status
    )


@app.route("/add-debt", methods=["GET", "POST"])
def add_debt():

    if request.method == "POST":

        customer_name = request.form["customer_name"]

        phone = request.form["phone"]

        description = request.form["description"]

        amount = float(request.form["amount"])

        date_created = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO debts
            (
                customer_name,
                phone,
                description,
                amount,
                amount_paid,
                balance,
                status,
                date_created
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            customer_name,
            phone,
            description,
            amount,
            0,
            amount,
            "Pending",
            date_created
        ))

        conn.commit()

        conn.close()

        return redirect("/debts")

    return render_template("add_debt.html")


# ==================================================
# MAKE DEBT PAYMENT
# ==================================================

@app.route("/pay-debt/<int:debt_id>", methods=["POST"])
def pay_debt(debt_id):

    payment_amount = float(
        request.form["payment_amount"]
    )

    if payment_amount <= 0:

        return "Payment must be greater than zero"

    conn = get_db_connection()

    debt = conn.execute("""
        SELECT *
        FROM debts
        WHERE id = ?
    """, (debt_id,)).fetchone()

    if debt is None:

        conn.close()

        return "Debt not found"

    if payment_amount > debt["balance"]:

        conn.close()

        return "Payment cannot be greater than the outstanding balance"

    new_amount_paid = (
        debt["amount_paid"] +
        payment_amount
    )

    new_balance = (
        debt["amount"] -
        new_amount_paid
    )

    if new_balance <= 0:

        new_balance = 0

        status = "Paid"

    else:

        status = "Pending"

    # Update debt

    conn.execute("""
        UPDATE debts

        SET amount_paid = ?,
            balance = ?,
            status = ?

        WHERE id = ?
    """, (
        new_amount_paid,
        new_balance,
        status,
        debt_id
    ))

    # Save payment history

    date_paid = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute("""
        INSERT INTO debt_payments
        (
            debt_id,
            amount,
            date_paid
        )
        VALUES (?, ?, ?)
    """, (
        debt_id,
        payment_amount,
        date_paid
    ))

    conn.commit()

    conn.close()

    return redirect("/debts")

# ==================================================
# REPORTS & ANALYTICS
# ==================================================

@app.route("/reports")
def reports():

    conn = get_db_connection()

    # ------------------------------------------
    # TOTAL SALES
    # ------------------------------------------

    total_sales = conn.execute("""
        SELECT COALESCE(SUM(total_amount), 0)
        FROM sales
    """).fetchone()[0]


    # ------------------------------------------
    # TOTAL PROFIT
    # ------------------------------------------

    total_profit = conn.execute("""
        SELECT COALESCE(SUM(profit), 0)
        FROM sales
    """).fetchone()[0]


    # ------------------------------------------
    # TOTAL EXPENSES
    # ------------------------------------------

    total_expenses = conn.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
    """).fetchone()[0]


    # ------------------------------------------
    # NET PROFIT
    # ------------------------------------------

    net_profit = total_profit - total_expenses


    # ------------------------------------------
    # OUTSTANDING DEBT
    # ------------------------------------------

    outstanding_debt = conn.execute("""
        SELECT COALESCE(SUM(balance), 0)
        FROM debts
        WHERE status != 'Paid'
    """).fetchone()[0]


    # ------------------------------------------
    # CURRENT STOCK VALUE
    # ------------------------------------------

    stock_value = conn.execute("""
        SELECT COALESCE(
            SUM(quantity * buying_price),
            0
        )
        FROM stock
    """).fetchone()[0]


    # ------------------------------------------
    # TOTAL NUMBER OF SALES
    # ------------------------------------------

    total_transactions = conn.execute("""
        SELECT COUNT(*)
        FROM sales
    """).fetchone()[0]


    # ------------------------------------------
    # BEST SELLING PRODUCTS
    # ------------------------------------------

    top_products = conn.execute("""
        SELECT
            product_name,
            SUM(quantity) AS quantity_sold,
            SUM(total_amount) AS revenue,
            SUM(profit) AS profit
        FROM sales
        GROUP BY product_name
        ORDER BY quantity_sold DESC
        LIMIT 10
    """).fetchall()


    # ------------------------------------------
    # EXPENSE BREAKDOWN
    # ------------------------------------------

    expense_breakdown = conn.execute("""
        SELECT
            category,
            SUM(amount) AS total
        FROM expenses
        GROUP BY category
        ORDER BY total DESC
    """).fetchall()


    # ------------------------------------------
    # DAILY SALES
    # ------------------------------------------

    daily_sales = conn.execute("""
        SELECT
            DATE(date_sold) AS sale_date,
            SUM(total_amount) AS total
        FROM sales
        GROUP BY DATE(date_sold)
        ORDER BY sale_date DESC
        LIMIT 7
    """).fetchall()


    conn.close()


    return render_template(
        "reports.html",

        total_sales=total_sales,

        total_profit=total_profit,

        total_expenses=total_expenses,

        net_profit=net_profit,

        outstanding_debt=outstanding_debt,

        stock_value=stock_value,

        total_transactions=total_transactions,

        top_products=top_products,

        expense_breakdown=expense_breakdown,

        daily_sales=daily_sales
    )
# ==================================================

if __name__ == "__main__":

    init_db()

    app.run(debug=True)
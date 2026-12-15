

import os
import boto3
import pymysql
from functools import lru_cache
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash
from db import get_db_connection

load_dotenv()

app = Flask(__name__)


@lru_cache(maxsize=1)
def get_flask_secret_key():
    local_secret = os.getenv("FLASK_SECRET_KEY")

    if local_secret:
        return local_secret

    ssm = boto3.client("ssm", region_name="ap-southeast-2")

    response = ssm.get_parameter(
        Name="/cloud-inventory/prod/FLASK_SECRET_KEY",
        WithDecryption=True
    )

    return response["Parameter"]["Value"]


app.secret_key = get_flask_secret_key()



# =========================
# Dashboard
# =========================
@app.route("/")
def dashboard():
    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Fetch all products
            cursor.execute(
                "SELECT * FROM products ORDER BY id ASC"
            )
            products = cursor.fetchall()

            # Fetch orders with product names
            cursor.execute("""
                SELECT
                    orders.id,
                    products.name AS product_name,
                    orders.quantity,
                    orders.total_amount,
                    orders.status,
                    orders.created_at
                FROM orders
                JOIN products ON orders.product_id = products.id
                ORDER BY orders.id ASC
            """)
            orders = cursor.fetchall()

            # Dashboard statistics
            cursor.execute("""
                SELECT
                    COUNT(*) AS total_products,
                    COALESCE(SUM(stock), 0) AS total_stock,
                    COALESCE(
                        SUM(CASE WHEN stock < 5 THEN 1 ELSE 0 END),
                        0
                    ) AS low_stock
                FROM products
            """)
            stats = cursor.fetchone()

        return render_template(
            "index.html",
            products=products,
            orders=orders,
            total_products=stats["total_products"],
            total_stock=stats["total_stock"],
            low_stock=stats["low_stock"]
        )

    finally:
        connection.close()


# =========================
# Add Product
# =========================
@app.route("/add-product", methods=["POST"])
def add_product():

    name = request.form.get("name", "").strip()

    try:
        price = float(request.form.get("price", 0))
        stock = int(request.form.get("stock", 0))

    except (ValueError, TypeError):
        flash("Please enter valid price and stock values.", "error")
        return redirect(url_for("dashboard"))

    if not name or price <= 0 or stock < 0:
        flash(
            "Enter a valid name, positive price and non-negative stock.",
            "error"
        )
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Check duplicate product
            cursor.execute(
                "SELECT id FROM products WHERE LOWER(name) = LOWER(%s)",
                (name,)
            )

            if cursor.fetchone():
                flash("This product already exists.", "error")
                return redirect(url_for("dashboard"))

            # Insert new product
            cursor.execute("""
                INSERT INTO products (name, price, stock)
                VALUES (%s, %s, %s)
            """, (name, price, stock))

        connection.commit()
        flash("Product added successfully!", "success")

    except pymysql.err.IntegrityError:
        connection.rollback()
        flash("This product already exists.", "error")

    except Exception as error:
        connection.rollback()
        print("Add product error:", error)
        flash("Unable to add product. Please try again.", "error")

    finally:
        connection.close()

    return redirect(url_for("dashboard"))


# =========================
# Create Order
# =========================
@app.route("/create-order", methods=["POST"])
def create_order():

    product_id = request.form.get("product_id", type=int)

    try:
        quantity = int(request.form.get("quantity", 0))

    except (ValueError, TypeError):
        flash("Please enter a valid quantity.", "error")
        return redirect(url_for("dashboard"))

    if not product_id or quantity <= 0:
        flash(
            "Please select a product and enter a valid quantity.",
            "error"
        )
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Lock product row during order processing
            cursor.execute(
                "SELECT * FROM products WHERE id = %s FOR UPDATE",
                (product_id,)
            )
            product = cursor.fetchone()

            if product is None:
                connection.rollback()
                flash("Product not found.", "error")
                return redirect(url_for("dashboard"))

            # Check available stock
            if quantity > product["stock"]:
                connection.rollback()
                flash(
                    f"Insufficient stock! Only {product['stock']} units available.",
                    "error"
                )
                return redirect(url_for("dashboard"))

            # Calculate total amount
            total_amount = product["price"] * quantity

            # Deduct stock
            cursor.execute("""
                UPDATE products
                SET stock = stock - %s
                WHERE id = %s
            """, (quantity, product_id))

            # Insert order
            cursor.execute("""
                INSERT INTO orders
                (product_id, quantity, total_amount, status)
                VALUES (%s, %s, %s, %s)
            """, (product_id, quantity, total_amount, "Confirmed"))

            order_id = cursor.lastrowid

        connection.commit()
        flash(
            f"Order #{order_id} created successfully!",
            "success"
        )

    except Exception as error:
        connection.rollback()
        print("Create order error:", error)
        flash("Unable to create order. Please try again.", "error")

    finally:
        connection.close()

    return redirect(url_for("dashboard"))


# =========================
# Run Application
# =========================
if __name__ == "__main__":
    app.run(debug=True)

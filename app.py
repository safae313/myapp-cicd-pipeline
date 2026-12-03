import sqlite3
import os
import logging
import time
from flask import Flask, render_template, redirect, url_for, request

app = Flask(__name__)

# Configuration locale (valeurs fictives)
DB_PASSWORD = "supersecret123"
DATABASE = "shop.db"
PORT = 5000

# Panier en mémoire du processus
cart = {}

# Logs locaux
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            total REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL
        )
    """)
    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        products = [
            ("Clavier mécanique", "Clavier compact pour le bureau.", 59.99),
            ("Souris sans fil", "Souris ergonomique sans fil.", 24.50),
            ("Casque audio", "Casque confortable pour écouter de la musique.", 79.00),
            ("Écran 24 pouces", "Écran Full HD pour votre espace de travail.", 149.99),
            ("Webcam HD", "Webcam pour les appels vidéo.", 39.90),
            ("Support laptop", "Support réglable pour ordinateur portable.", 29.90),
        ]
        conn.executemany(
            "INSERT INTO products (name, description, price) VALUES (?, ?, ?)",
            products
        )
    conn.commit()
    conn.close()

@app.route("/")
def index():
    conn = get_db()
    products = conn.execute("SELECT * FROM products ORDER BY id").fetchall()
    conn.close()
    return render_template("index.html", products=products, cart=cart)

@app.route("/cart")
def view_cart():
    conn = get_db()
    items = []
    total = 0
    for product_id, quantity in cart.items():
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product:
            subtotal = product["price"] * quantity
            total += subtotal
            items.append({"product": product, "quantity": quantity, "subtotal": subtotal})
    conn.close()
    return render_template("cart.html", items=items, total=total)

@app.route("/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    conn = get_db()
    product = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()
    if product:
        cart[product_id] = cart.get(product_id, 0) + 1
        logging.info("Product %s added to cart", product_id)
    return redirect(url_for("index"))

@app.route("/remove/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart.pop(product_id, None)
    return redirect(url_for("view_cart"))

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    conn = get_db()
    items = []
    total = 0
    for product_id, quantity in cart.items():
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product:
            subtotal = product["price"] * quantity
            total += subtotal
            items.append({"product": product, "quantity": quantity, "subtotal": subtotal})

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        if not name or not email or not items:
            conn.close()
            return render_template("checkout.html", items=items, total=total, error="Veuillez renseigner les champs et vérifier votre panier.")
        cursor = conn.execute(
            "INSERT INTO orders (customer_name, customer_email, total) VALUES (?, ?, ?)",
            (name, email, total)
        )
        order_id = cursor.lastrowid
        for item in items:
            conn.execute(
                "INSERT INTO order_items (order_id, product_name, quantity, price) VALUES (?, ?, ?, ?)",
                (order_id, item["product"]["name"], item["quantity"], item["product"]["price"])
            )
        conn.commit()
        conn.close()

        # Simulation d'un envoi d'email directement dans la requête
        logging.info("Sending confirmation email to %s for order %s", email, order_id)
        time.sleep(2)
        logging.info("Confirmation email sent (simulated)")

        cart.clear()
        return render_template("success.html", order_id=order_id, name=name)

    conn.close()
    return render_template("checkout.html", items=items, total=total)

if __name__ == "__main__":
    import os
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)

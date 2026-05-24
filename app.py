# =============================================
# DADA KUNDA CHAHA — Complete Flask App
# Features:
#   - User auth (login/signup/logout)
#   - Cart (session + database)
#   - Orders with history
#   - Search history
#   - Live ratings (stored per user)
#   - Admin panel (add/edit/delete items)
#   - Razorpay payment integration
#   - Full database with all tables
# Run: python app.py
# Open: http://localhost:5000
# =============================================

from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, jsonify)
import sqlite3, os, json
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'dada-kunda-chaha-2025-secret'

# ── Database path
DB_PATH = os.path.join(os.path.dirname(__file__), 'database', 'database.db')

# ── Razorpay keys
# REPLACE: Add your actual Razorpay keys from https://razorpay.com
RAZORPAY_KEY_ID     = 'rzp_test_YourKeyHere'      # REPLACE with your key
RAZORPAY_KEY_SECRET = 'YourSecretHere'             # REPLACE with your secret

# ─────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    c = conn.cursor()

    # Users
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        name     TEXT NOT NULL,
        email    TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0,
        created  TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Items (menu)
    c.execute('''CREATE TABLE IF NOT EXISTS items (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        description TEXT,
        price       REAL NOT NULL,
        discount    INTEGER DEFAULT 0,
        category    TEXT DEFAULT 'all',
        image       TEXT DEFAULT 'tea1.jpg',
        available   INTEGER DEFAULT 1
    )''')

    # Cart
    c.execute('''CREATE TABLE IF NOT EXISTS cart (
        id      INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        item_id INTEGER,
        name    TEXT NOT NULL,
        price   REAL NOT NULL,
        qty     INTEGER DEFAULT 1,
        image   TEXT DEFAULT 'tea1.jpg'
    )''')

    # Orders
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id        INTEGER NOT NULL,
        total_price    REAL NOT NULL,
        address        TEXT,
        payment_method TEXT DEFAULT 'cod',
        payment_status TEXT DEFAULT 'pending',
        razorpay_id    TEXT,
        order_status   TEXT DEFAULT 'placed',
        order_date     TEXT NOT NULL
    )''')

    # Order items
    c.execute('''CREATE TABLE IF NOT EXISTS order_items (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        name     TEXT NOT NULL,
        price    REAL NOT NULL,
        qty      INTEGER NOT NULL,
        image    TEXT DEFAULT 'tea1.jpg'
    )''')

    # Ratings (live — per user per item)
    c.execute('''CREATE TABLE IF NOT EXISTS ratings (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    INTEGER NOT NULL,
        item_name  TEXT NOT NULL,
        rating     INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
        review     TEXT,
        rated_on   TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, item_name)
    )''')

    # Search history
    c.execute('''CREATE TABLE IF NOT EXISTS search_history (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER,
        search_term TEXT NOT NULL,
        searched_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Login history
    c.execute('''CREATE TABLE IF NOT EXISTS login_history (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    INTEGER NOT NULL,
        login_at   TEXT DEFAULT CURRENT_TIMESTAMP,
        ip_address TEXT
    )''')

    conn.commit()

    # Insert default menu items if none exist
    count = conn.execute('SELECT COUNT(*) FROM items').fetchone()[0]
    if count == 0:
        items = [
            ('Dada Special Masala Chai', 'Secret 7-spice blend, simmered 30 mins. Our bestseller.', 20, 20, 'masala special', 'tea1.jpg'),
            ('Cutting Chai',             'Mumbai-style half-glass strong chai. Bold and aromatic.',  10,  0, 'cutting',        'tea2.jpg'),
            ('Adrak Wali Chai',          'Fresh ginger infused milk tea. Monsoon favourite.',         18, 10, 'special',        'tea3.jpg'),
            ('Elaichi Milk Chai',        'Creamy full-milk tea with fragrant cardamom.',              22,  0, 'milk',           'tea4.jpg'),
            ('Tulsi Green Tea',          'Immunity-boosting holy basil green tea.',                   25,  0, 'herbal',         'tea1.jpg'),
            ('Cold Lemon Chai',          'Chilled black tea with lemon and mint. Summer special.',    30,  0, 'cold',           'tea2.jpg'),
            ('Kadak Masala Chai',        'Strong, spiced, extra-boiled. Bold and rich.',              22,  0, 'masala',         'tea3.jpg'),
            ('Kesar Doodh Chai',         'Royal saffron-infused milk tea. Premium.',                  35, 15, 'milk special',   'tea4.jpg'),
        ]
        for it in items:
            c.execute('INSERT INTO items (name,description,price,discount,category,image) VALUES (?,?,?,?,?,?)', it)
        conn.commit()

    conn.close()


# ─────────────────────────────────────────────
# CONTEXT PROCESSOR
# ─────────────────────────────────────────────
@app.context_processor
def inject_globals():
    count = 0
    if session.get('user_id'):
        try:
            conn = get_db()
            r = conn.execute('SELECT SUM(qty) as t FROM cart WHERE user_id=?',
                             (session['user_id'],)).fetchone()
            conn.close()
            count = r['t'] or 0
        except:
            pass
    return dict(cart_count=count)


# ─────────────────────────────────────────────
# HELPER — get average rating for an item
# ─────────────────────────────────────────────
def get_item_rating(item_name):
    try:
        conn = get_db()
        r = conn.execute(
            'SELECT AVG(rating) as avg, COUNT(*) as cnt FROM ratings WHERE item_name=?',
            (item_name,)
        ).fetchone()
        conn.close()
        avg = round(r['avg'], 1) if r['avg'] else 0
        return avg, r['cnt']
    except:
        return 0, 0


# ─────────────────────────────────────────────
# PUBLIC ROUTES
# ─────────────────────────────────────────────

@app.route('/')
def index():
    conn = get_db()
    items = conn.execute(
        'SELECT * FROM items WHERE available=1 ORDER BY id'
    ).fetchall()
    conn.close()
    # Attach live ratings to each item
    items_with_ratings = []
    for item in items:
        avg, cnt = get_item_rating(item['name'])
        items_with_ratings.append({
            'id':          item['id'],
            'name':        item['name'],
            'description': item['description'],
            'price':       item['price'],
            'discount':    item['discount'],
            'category':    item['category'],
            'image':       item['image'],
            'rating_avg':  avg,
            'rating_cnt':  cnt,
        })
    return render_template('index.html', items=items_with_ratings)


@app.route('/categories')
def categories():
    conn = get_db()
    items = conn.execute('SELECT * FROM items WHERE available=1').fetchall()
    conn.close()
    items_list = []
    for item in items:
        avg, cnt = get_item_rating(item['name'])
        d = dict(item); d['rating_avg'] = avg; d['rating_cnt'] = cnt; items_list.append(d)
    return render_template('categories.html', items=items_list)


@app.route('/branch')
def branch():
    return render_template('branch.html')


@app.route('/franchise', methods=['GET', 'POST'])
def franchise():
    if request.method == 'POST':
        flash('Thank you! We will contact you within 48 hours. 🍵', 'success')
        return redirect(url_for('franchise'))
    return render_template('franchise.html')


@app.route('/investors')
def investors():
    return redirect(url_for('franchise'))


@app.route('/order')
def order():
    conn = get_db()
    items = conn.execute('SELECT * FROM items WHERE available=1').fetchall()
    conn.close()
    items_list = []
    for item in items:
        avg, cnt = get_item_rating(item['name'])
        d = dict(item); d['rating_avg'] = avg; d['rating_cnt'] = cnt; items_list.append(d)
    return render_template('order.html', items=items_list)


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        flash('Message sent! We will reply within 24 hours. 🍵', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html')


# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name     = request.form.get('name', '').strip()
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if not name or not email or not password:
            flash('Please fill all fields.', 'error')
            return redirect(url_for('signup'))
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return redirect(url_for('signup'))
        conn = get_db()
        if conn.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone():
            conn.close()
            flash('Email already registered. Please login.', 'error')
            return redirect(url_for('login'))
        conn.execute('INSERT INTO users (name,email,password) VALUES (?,?,?)',
                     (name, email, generate_password_hash(password)))
        conn.commit()
        conn.close()
        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        if user and check_password_hash(user['password'], password):
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            session['is_admin']  = bool(user['is_admin'])
            # Log login
            conn.execute('INSERT INTO login_history (user_id, ip_address) VALUES (?,?)',
                         (user['id'], request.remote_addr))
            conn.commit()
            conn.close()
            flash(f"Welcome back, {user['name']}! 🍵", 'success')
            return redirect(url_for('index'))
        conn.close()
        flash('Wrong email or password.', 'error')
        return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))


# ─────────────────────────────────────────────
# SEARCH (saves history)
# ─────────────────────────────────────────────

@app.route('/search')
def search():
    q = request.args.get('q', '').strip()
    if q:
        conn = get_db()
        # Save search history
        conn.execute('INSERT INTO search_history (user_id, search_term) VALUES (?,?)',
                     (session.get('user_id'), q))
        items = conn.execute(
            "SELECT * FROM items WHERE available=1 AND (name LIKE ? OR category LIKE ? OR description LIKE ?)",
            (f'%{q}%', f'%{q}%', f'%{q}%')
        ).fetchall()
        conn.commit()
        conn.close()
        items_list = []
        for item in items:
            avg, cnt = get_item_rating(item['name'])
            d = dict(item); d['rating_avg'] = avg; d['rating_cnt'] = cnt; items_list.append(d)
        return jsonify({'results': items_list, 'query': q})
    return jsonify({'results': [], 'query': q})


# ─────────────────────────────────────────────
# CART
# ─────────────────────────────────────────────

@app.route('/cart')
def cart():
    if not session.get('user_id'):
        flash('Please login to view cart.', 'error')
        return redirect(url_for('login'))
    conn = get_db()
    cart_items = [dict(r) for r in conn.execute(
        'SELECT * FROM cart WHERE user_id=?', (session['user_id'],)
    ).fetchall()]
    conn.close()
    total = sum(i['price'] * i['qty'] for i in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)


@app.route('/cart_count')
def cart_count():
    count = 0
    if session.get('user_id'):
        try:
            conn = get_db()
            r = conn.execute('SELECT SUM(qty) as t FROM cart WHERE user_id=?',
                             (session['user_id'],)).fetchone()
            conn.close()
            count = r['t'] or 0
        except:
            pass
    return jsonify({'count': count})


@app.route('/add_to_cart_ajax', methods=['POST'])
def add_to_cart_ajax():
    if not session.get('user_id'):
        return jsonify({'status': 'login'})
    data  = request.get_json()
    name  = data.get('name', '')
    price = float(data.get('price', 0))
    image = data.get('image', 'tea1.jpg')
    uid   = session['user_id']
    conn  = get_db()
    ex = conn.execute('SELECT id FROM cart WHERE user_id=? AND name=?', (uid, name)).fetchone()
    if ex:
        conn.execute('UPDATE cart SET qty=qty+1 WHERE id=?', (ex['id'],))
    else:
        conn.execute('INSERT INTO cart (user_id,name,price,qty,image) VALUES (?,?,?,1,?)',
                     (uid, name, price, image))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})


@app.route('/update_cart/<int:item_id>/<action>')
def update_cart(item_id, action):
    if not session.get('user_id'):
        return redirect(url_for('login'))
    conn = get_db()
    row  = conn.execute('SELECT * FROM cart WHERE id=? AND user_id=?',
                        (item_id, session['user_id'])).fetchone()
    if row:
        if action == 'plus':
            conn.execute('UPDATE cart SET qty=qty+1 WHERE id=?', (item_id,))
        elif action == 'minus':
            if row['qty'] > 1:
                conn.execute('UPDATE cart SET qty=qty-1 WHERE id=?', (item_id,))
            else:
                conn.execute('DELETE FROM cart WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('cart'))


@app.route('/remove_from_cart/<int:item_id>')
def remove_from_cart(item_id):
    if not session.get('user_id'):
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute('DELETE FROM cart WHERE id=? AND user_id=?',
                 (item_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('cart'))


# ─────────────────────────────────────────────
# PAYMENT — Razorpay
# ─────────────────────────────────────────────

@app.route('/payment', methods=['GET', 'POST'])
def payment():
    if not session.get('user_id'):
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    uid = session['user_id']

    if request.method == 'POST':
        address = request.form.get('address', '').strip()
        method  = request.form.get('payment_method', 'cod')

        conn = get_db()
        cart_items = conn.execute('SELECT * FROM cart WHERE user_id=?', (uid,)).fetchall()

        if not cart_items:
            conn.close()
            flash('Your cart is empty.', 'error')
            return redirect(url_for('order'))

        total  = sum(i['price'] * i['qty'] for i in cart_items)
        now    = datetime.now().strftime('%Y-%m-%d %H:%M')

        if method == 'razorpay':
            # Create Razorpay order
            # Store pending order first
            cur = conn.execute(
                'INSERT INTO orders (user_id,total_price,address,payment_method,payment_status,order_date) VALUES (?,?,?,?,?,?)',
                (uid, total, address, 'razorpay', 'pending', now)
            )
            order_id = cur.lastrowid
            for item in cart_items:
                conn.execute(
                    'INSERT INTO order_items (order_id,name,price,qty,image) VALUES (?,?,?,?,?)',
                    (order_id, item['name'], item['price'], item['qty'], item['image'])
                )
            conn.commit()
            conn.close()

            # Pass to payment page for Razorpay JS
            return render_template('payment.html',
                total=total,
                order_id=order_id,
                razorpay_key=RAZORPAY_KEY_ID,
                address=address,
                method=method)

        else:
            # COD or UPI manual
            cur = conn.execute(
                'INSERT INTO orders (user_id,total_price,address,payment_method,payment_status,order_date) VALUES (?,?,?,?,?,?)',
                (uid, total, address, method, 'paid' if method == 'upi' else 'cod', now)
            )
            order_id = cur.lastrowid
            for item in cart_items:
                conn.execute(
                    'INSERT INTO order_items (order_id,name,price,qty,image) VALUES (?,?,?,?,?)',
                    (order_id, item['name'], item['price'], item['qty'], item['image'])
                )
            conn.execute('DELETE FROM cart WHERE user_id=?', (uid,))
            conn.commit()
            conn.close()
            flash('Order placed successfully! Your chai is on the way 🍵', 'success')
            return redirect(url_for('order_history'))

    # GET — show payment page
    conn  = get_db()
    cart_items = conn.execute('SELECT * FROM cart WHERE user_id=?', (uid,)).fetchall()
    conn.close()
    total = sum(i['price'] * i['qty'] for i in cart_items)
    return render_template('payment.html',
        total=total, order_id=None,
        razorpay_key=RAZORPAY_KEY_ID,
        address='', method='')


@app.route('/razorpay_verify', methods=['POST'])
def razorpay_verify():
    """Called by Razorpay JS after successful payment."""
    data     = request.get_json()
    order_id = data.get('order_id')
    rzp_id   = data.get('razorpay_payment_id', '')

    if order_id and rzp_id:
        conn = get_db()
        conn.execute(
            'UPDATE orders SET payment_status=?, razorpay_id=?, order_status=? WHERE id=?',
            ('paid', rzp_id, 'confirmed', order_id)
        )
        # Clear cart
        uid = session.get('user_id')
        if uid:
            conn.execute('DELETE FROM cart WHERE user_id=?', (uid,))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok'})
    return jsonify({'status': 'error'})


# ─────────────────────────────────────────────
# ORDER HISTORY
# ─────────────────────────────────────────────

@app.route('/order_history')
def order_history():
    if not session.get('user_id'):
        flash('Please login to view orders.', 'error')
        return redirect(url_for('login'))
    uid  = session['user_id']
    conn = get_db()
    orders_raw = conn.execute(
        'SELECT * FROM orders WHERE user_id=? ORDER BY id DESC', (uid,)
    ).fetchall()
    orders = []
    for o in orders_raw:
        items = conn.execute(
            'SELECT * FROM order_items WHERE order_id=?', (o['id'],)
        ).fetchall()
        orders.append({
            'id':             o['id'],
            'total_price':    o['total_price'],
            'order_date':     o['order_date'],
            'payment_method': o['payment_method'],
            'payment_status': o['payment_status'],
            'order_status':   o['order_status'],
            'items':          [dict(i) for i in items],
        })
    conn.close()
    return render_template('order_history.html', orders=orders)


# ─────────────────────────────────────────────
# RATINGS — Live rating system
# ─────────────────────────────────────────────

@app.route('/rate_item', methods=['POST'])
def rate_item():
    """User submits a rating for an item."""
    if not session.get('user_id'):
        return jsonify({'status': 'login'})
    data      = request.get_json()
    item_name = data.get('item_name', '')
    rating    = int(data.get('rating', 0))
    review    = data.get('review', '')
    if not item_name or rating < 1 or rating > 5:
        return jsonify({'status': 'error', 'msg': 'Invalid rating'})
    conn = get_db()
    # Upsert — one rating per user per item
    existing = conn.execute(
        'SELECT id FROM ratings WHERE user_id=? AND item_name=?',
        (session['user_id'], item_name)
    ).fetchone()
    if existing:
        conn.execute('UPDATE ratings SET rating=?, review=?, rated_on=CURRENT_TIMESTAMP WHERE id=?',
                     (rating, review, existing['id']))
    else:
        conn.execute('INSERT INTO ratings (user_id, item_name, rating, review) VALUES (?,?,?,?)',
                     (session['user_id'], item_name, rating, review))
    conn.commit()
    # Return updated average
    r = conn.execute(
        'SELECT AVG(rating) as avg, COUNT(*) as cnt FROM ratings WHERE item_name=?',
        (item_name,)
    ).fetchone()
    conn.close()
    return jsonify({
        'status': 'ok',
        'avg':    round(r['avg'], 1),
        'count':  r['cnt']
    })


@app.route('/get_ratings/<item_name>')
def get_ratings(item_name):
    """Get live rating for an item."""
    avg, cnt = get_item_rating(item_name)
    user_rating = 0
    if session.get('user_id'):
        conn = get_db()
        r = conn.execute('SELECT rating FROM ratings WHERE user_id=? AND item_name=?',
                         (session['user_id'], item_name)).fetchone()
        conn.close()
        user_rating = r['rating'] if r else 0
    return jsonify({'avg': avg, 'count': cnt, 'user_rating': user_rating})


# ─────────────────────────────────────────────
# ADMIN — Protected routes
# ─────────────────────────────────────────────

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id') or not session.get('is_admin'):
            flash('Admin access required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


@app.route('/admin')
@admin_required
def admin_dashboard():
    conn   = get_db()
    items  = conn.execute('SELECT * FROM items ORDER BY id').fetchall()
    orders = conn.execute(
        'SELECT o.*, u.name as uname, u.email FROM orders o JOIN users u ON o.user_id=u.id ORDER BY o.id DESC LIMIT 50'
    ).fetchall()
    users  = conn.execute('SELECT * FROM users ORDER BY id DESC').fetchall()
    total_revenue = conn.execute(
        "SELECT SUM(total_price) as t FROM orders WHERE payment_status IN ('paid','cod')"
    ).fetchone()['t'] or 0
    total_orders  = conn.execute('SELECT COUNT(*) as c FROM orders').fetchone()['c']
    total_users   = conn.execute('SELECT COUNT(*) as c FROM users').fetchone()['c']
    conn.close()
    return render_template('admin/admin_dashboard.html',
        items=items, orders=orders, users=users,
        total_revenue=total_revenue,
        total_orders=total_orders,
        total_users=total_users)


@app.route('/admin/add_item', methods=['GET', 'POST'])
@admin_required
def admin_add_item():
    if request.method == 'POST':
        name  = request.form.get('name', '').strip()
        desc  = request.form.get('description', '').strip()
        price = float(request.form.get('price', 0))
        disc  = int(request.form.get('discount', 0))
        cat   = request.form.get('category', 'all')
        image = request.form.get('image', 'tea1.jpg').strip()
        if not name or price <= 0:
            flash('Name and price are required.', 'error')
            return redirect(url_for('admin_add_item'))
        conn = get_db()
        conn.execute(
            'INSERT INTO items (name,description,price,discount,category,image) VALUES (?,?,?,?,?,?)',
            (name, desc, price, disc, cat, image)
        )
        conn.commit()
        conn.close()
        flash(f'Item "{name}" added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/add_item.html')


@app.route('/admin/edit_item/<int:item_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_item(item_id):
    conn = get_db()
    item = conn.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
    if not item:
        conn.close()
        flash('Item not found.', 'error')
        return redirect(url_for('admin_dashboard'))
    if request.method == 'POST':
        name  = request.form.get('name', '').strip()
        desc  = request.form.get('description', '').strip()
        price = float(request.form.get('price', 0))
        disc  = int(request.form.get('discount', 0))
        cat   = request.form.get('category', 'all')
        image = request.form.get('image', 'tea1.jpg').strip()
        avail = 1 if request.form.get('available') else 0
        conn.execute(
            'UPDATE items SET name=?,description=?,price=?,discount=?,category=?,image=?,available=? WHERE id=?',
            (name, desc, price, disc, cat, image, avail, item_id)
        )
        conn.commit()
        conn.close()
        flash(f'Item "{name}" updated!', 'success')
        return redirect(url_for('admin_dashboard'))
    conn.close()
    return render_template('admin/add_item.html', item=dict(item))


@app.route('/admin/delete_item/<int:item_id>')
@admin_required
def admin_delete_item(item_id):
    conn = get_db()
    conn.execute('DELETE FROM items WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    flash('Item deleted.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/toggle_item/<int:item_id>')
@admin_required
def admin_toggle_item(item_id):
    conn  = get_db()
    item  = conn.execute('SELECT available FROM items WHERE id=?', (item_id,)).fetchone()
    if item:
        conn.execute('UPDATE items SET available=? WHERE id=?',
                     (0 if item['available'] else 1, item_id))
        conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/orders')
@admin_required
def admin_orders():
    conn   = get_db()
    orders = conn.execute(
        'SELECT o.*, u.name as uname, u.email FROM orders o JOIN users u ON o.user_id=u.id ORDER BY o.id DESC'
    ).fetchall()
    orders_data = []
    for o in orders:
        items = conn.execute('SELECT * FROM order_items WHERE order_id=?', (o['id'],)).fetchall()
        od = dict(o); od['items'] = [dict(i) for i in items]; orders_data.append(od)
    conn.close()
    return render_template('admin/orders.html', orders=orders_data)


@app.route('/admin/update_order_status/<int:order_id>/<status>')
@admin_required
def admin_update_order_status(order_id, status):
    allowed = ['placed', 'confirmed', 'preparing', 'out_for_delivery', 'delivered', 'cancelled']
    if status in allowed:
        conn = get_db()
        conn.execute('UPDATE orders SET order_status=? WHERE id=?', (status, order_id))
        conn.commit()
        conn.close()
    return redirect(url_for('admin_orders'))


# ─────────────────────────────────────────────
# CREATE ADMIN USER
# ─────────────────────────────────────────────

@app.route('/create_admin_secret')
def create_admin():
    """
    Visit this URL once to create admin account.
    REMOVE or DISABLE this route after first use!
    URL: http://localhost:5000/create_admin_secret
    """
    conn = get_db()
    existing = conn.execute("SELECT id FROM users WHERE email='admin@dadakunda.com'").fetchone()
    if not existing:
        conn.execute(
            'INSERT INTO users (name,email,password,is_admin) VALUES (?,?,?,1)',
            ('Admin', 'admin@dadakunda.com', generate_password_hash('admin123'))
        )
        conn.commit()
        conn.close()
        return '''
        <h2 style="font-family:sans-serif;color:#3B1F0E;">✅ Admin Created!</h2>
        <p style="font-family:sans-serif;">
            Email: <b>admin@dadakunda.com</b><br>
            Password: <b>admin123</b><br><br>
            <b style="color:red;">⚠️ IMPORTANT: Change this password after login!</b><br><br>
            <a href="/login" style="color:#E8730A;">Go to Login →</a>
        </p>'''
    conn.close()
    return '<p style="font-family:sans-serif;">Admin already exists. <a href="/login">Login →</a></p>'


# ─────────────────────────────────────────────
# START
# ─────────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    print()
    print('=' * 50)
    print('  दादा कुंदा चहा is running!')
    print('  Open: http://localhost:5000')
    print()
    print('  Admin Setup (first time only):')
    print('  http://localhost:5000/create_admin_secret')
    print()
    print('  Admin Login: admin@dadakunda.com')
    print('  Admin Pass:  admin123')
    print('=' * 50)
    print()
    app.run(debug=True)

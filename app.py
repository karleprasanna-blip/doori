import os
from app import app
import shutil
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')
STATIC_DIR = os.path.join(BASE_DIR, 'static')

# Vercel's project filesystem is read-only; /tmp is writable during a serverless invocation
IS_VERCEL = bool(os.environ.get('VERCEL'))
RUNTIME_DIR = '/tmp/doori_data' if IS_VERCEL else BASE_DIR
UPLOAD_FOLDER = '/tmp/doori_uploads' if IS_VERCEL else os.path.join(STATIC_DIR, 'uploads')
DB_PATH = os.path.join(RUNTIME_DIR, 'doori.db')

os.makedirs(RUNTIME_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Copy existing bundled doori.db into writable /tmp on first Vercel cold start
BUNDLED_DB = os.path.join(BASE_DIR, 'doori.db')
if IS_VERCEL and os.path.exists(BUNDLED_DB) and not os.path.exists(DB_PATH):
    shutil.copy2(BUNDLED_DB, DB_PATH)

app = Flask(__name__, template_folder=TEMPLATES_DIR, static_folder=STATIC_DIR)
app.secret_key = os.environ.get('SECRET_KEY', 'doori_super_secret_key')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS photos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    filename TEXT NOT NULL,
                    opt1_label TEXT DEFAULT 'Like',
                    opt2_label TEXT DEFAULT 'Love',
                    opt3_label TEXT DEFAULT 'Dislike',
                    opt1_count INTEGER DEFAULT 0,
                    opt2_count INTEGER DEFAULT 0,
                    opt3_count INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS suggestions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT,
                    suggestion_text TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    message TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    photo_id INTEGER NOT NULL,
                    item_title TEXT NOT NULL,
                    notes TEXT,
                    status TEXT DEFAULT 'Pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()


init_db()


@app.route('/')
def index():
    conn = get_db()
    photos = conn.execute('SELECT * FROM photos ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('index.html', photos=photos, user=session.get('user'))


# Serves uploaded images from UPLOAD_FOLDER (/tmp/doori_uploads on Vercel)
@app.route('/uploads/<path:filename>')
@app.route('/static/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username')
        password = request.form.get('password')
        conn = get_db()
        c = conn.cursor()

        if action == 'register':
            try:
                c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
                conn.commit()
                flash('Registration successful! Please log in.', 'success')
            except sqlite3.IntegrityError:
                flash('Username already exists!', 'error')
        elif action == 'login':
            c.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password))
            user = c.fetchone()
            if user:
                session['user'] = username
                return redirect(url_for('index'))
            else:
                flash('Invalid User credentials!', 'error')
        conn.close()
    return render_template('user_login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == 'admin' and password == 'admin123':
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid Admin Credentials!', 'error')
    return render_template('admin_login.html')


@app.route('/admin_dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if not session.get('admin'):
        return redirect(url_for('admin_login'))

    conn = get_db()

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        opt1 = request.form.get('opt1') or 'Agree'
        opt2 = request.form.get('opt2') or 'Neutral'
        opt3 = request.form.get('opt3') or 'Disagree'
        file = request.files.get('photo')

        if file and file.filename != '':
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            conn.execute('''INSERT INTO photos (title, description, filename, opt1_label, opt2_label, opt3_label)
                            VALUES (?, ?, ?, ?, ?, ?)''', (title, description, filename, opt1, opt2, opt3))
            conn.commit()
            flash('Dataset item uploaded successfully!', 'success')

    photos = conn.execute('SELECT * FROM photos ORDER BY id DESC').fetchall()
    orders = conn.execute('SELECT * FROM orders ORDER BY id DESC').fetchall()
    suggestions = conn.execute('SELECT * FROM suggestions ORDER BY id DESC').fetchall()
    contacts = conn.execute('SELECT * FROM contacts ORDER BY id DESC').fetchall()
    conn.close()

    return render_template(
        'admin_dashboard.html',
        photos=photos,
        orders=orders,
        suggestions=suggestions,
        contacts=contacts
    )


@app.route('/vote/<int:photo_id>/<int:option>', methods=['POST'])
def vote(photo_id, option):
    if not session.get('user'):
        flash('Please log in as a User to submit your opinion!', 'error')
        return redirect(url_for('user_login'))

    conn = get_db()
    if option == 1:
        conn.execute('UPDATE photos SET opt1_count = opt1_count + 1 WHERE id = ?', (photo_id,))
    elif option == 2:
        conn.execute('UPDATE photos SET opt2_count = opt2_count + 1 WHERE id = ?', (photo_id,))
    elif option == 3:
        conn.execute('UPDATE photos SET opt3_count = opt3_count + 1 WHERE id = ?', (photo_id,))
    conn.commit()
    conn.close()
    flash('Thank you for your opinion!', 'success')
    return redirect(url_for('index'))


@app.route('/order_item/<int:photo_id>', methods=['POST'])
def order_item(photo_id):
    if not session.get('user'):
        flash('Please log in as a User to place an order request!', 'error')
        return redirect(url_for('user_login'))

    username = session.get('user')
    notes = request.form.get('notes', '').strip()

    conn = get_db()
    photo = conn.execute('SELECT * FROM photos WHERE id = ?', (photo_id,)).fetchone()
    if photo:
        conn.execute(
            'INSERT INTO orders (username, photo_id, item_title, notes) VALUES (?, ?, ?, ?)',
            (username, photo_id, photo['title'], notes)
        )
        conn.commit()
        flash(f'Order request for "{photo["title"]}" sent to Admin!', 'success')
    else:
        flash('Selected item was not found.', 'error')
    conn.close()
    return redirect(url_for('index'))


@app.route('/submit_suggestion', methods=['POST'])
def submit_suggestion():
    username = session.get('user', 'Anonymous')
    suggestion_text = request.form.get('suggestion')
    if suggestion_text:
        conn = get_db()
        conn.execute('INSERT INTO suggestions (username, suggestion_text) VALUES (?, ?)', (username, suggestion_text))
        conn.commit()
        conn.close()
        flash('Your suggestion has been sent to the Admin!', 'success')
    return redirect(url_for('index'))


@app.route('/contact_us', methods=['POST'])
def contact_us():
    name = request.form.get('name')
    email = request.form.get('email')
    message = request.form.get('message')
    if name and email and message:
        conn = get_db()
        conn.execute('INSERT INTO contacts (name, email, message) VALUES (?, ?, ?)', (name, email, message))
        conn.commit()
        conn.close()
        flash('Message sent! We will contact you soon.', 'success')
    return redirect(url_for('index'))


# Diagnostic catch-all: shows exact path received if a 404 still happens on Vercel
@app.errorhandler(404)
def page_not_found(e):
    return (
        f"404 Not Found | Path requested: {request.path} | "
        f"Templates found: {os.path.exists(TEMPLATES_DIR)} | "
        f"Files in BASE_DIR: {os.listdir(BASE_DIR)}",
        404
    )


if __name__ == '__main__':
    app.run(debug=True)

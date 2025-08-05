from flask import Flask, render_template, request, redirect, session, url_for, send_from_directory
import os
import sqlite3
import json
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'secret-key'
UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure folders exist
for folder in ['uploads/images', 'uploads/audio', 'uploads/video', 'uploads/text']:
    os.makedirs(folder, exist_ok=True)

# Initialize DB
def init_db():
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE,
                        following TEXT
                    )''')
        c.execute('''CREATE TABLE IF NOT EXISTS content (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        type TEXT,
                        path TEXT,
                        caption TEXT,
                        likes INTEGER DEFAULT 0,
                        saved_by TEXT
                    )''')
init_db()

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        if username:
            with sqlite3.connect('data/database.db') as conn:
                c = conn.cursor()
                c.execute('SELECT * FROM users WHERE username = ?', (username,))
                if not c.fetchone():
                    c.execute('INSERT INTO users (username, following) VALUES (?, ?)', (username, json.dumps([])))
                session['username'] = username
                return redirect(url_for('home'))
    return render_template('login.html')

@app.route('/home')
def home():
    if 'username' not in session:
        return redirect('/')
    return render_template('home.html', username=session['username'])

@app.route('/create', methods=['GET', 'POST'])
def create():
    if 'username' not in session:
        return redirect('/')

    if request.method == 'POST':
        content_type = request.form['type']
        caption = request.form['caption']
        file = request.files['file']
        if file:
            filename = secure_filename(file.filename)
            relative_path = os.path.join(content_type, filename)
            full_path = os.path.join(app.config['UPLOAD_FOLDER'], relative_path)
            file.save(full_path)

            with sqlite3.connect('data/database.db') as conn:
                c = conn.cursor()
                c.execute('INSERT INTO content (username, type, path, caption, saved_by) VALUES (?, ?, ?, ?, ?)',
                          (session['username'], content_type, relative_path, caption, json.dumps([])))
            return redirect('/visit')

    return render_template('create.html')

@app.route('/visit')
def visit():
    if 'username' not in session:
        return redirect('/')
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('SELECT * FROM content ORDER BY id DESC')
        posts = c.fetchall()
    return render_template('visit.html', posts=posts)

@app.route('/search', methods=['GET', 'POST'])
def search():
    results = []
    if 'username' not in session:
        return redirect('/')
    if request.method == 'POST':
        query = request.form['search']
        with sqlite3.connect('data/database.db') as conn:
            c = conn.cursor()
            c.execute("SELECT username FROM users WHERE username LIKE ? AND username != ?", (f"%{query}%", session['username']))
            results = c.fetchall()
    return render_template('search.html', results=results)

@app.route('/profile/<user>')
def profile(user):
    if 'username' not in session:
        return redirect('/')
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('SELECT * FROM content WHERE username = ?', (user,))
        posts = c.fetchall()
        c.execute('SELECT * FROM content')
        all_content = c.fetchall()
    saved = [p for p in all_content if session['username'] in json.loads(p[6]) and p[1] == user]
    return render_template('profile.html', username=user, posts=posts, saved=saved)

@app.route('/like/<int:content_id>')
def like(content_id):
    if 'username' not in session:
        return redirect('/')
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('UPDATE content SET likes = likes + 1 WHERE id = ?', (content_id,))
    return redirect('/visit')

@app.route('/save/<int:content_id>')
def save(content_id):
    if 'username' not in session:
        return redirect('/')
    user = session['username']
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('SELECT saved_by FROM content WHERE id = ?', (content_id,))
        saved_by = json.loads(c.fetchone()[0])
        if user not in saved_by:
            saved_by.append(user)
            c.execute('UPDATE content SET saved_by = ? WHERE id = ?', (json.dumps(saved_by), content_id))
    return redirect('/visit')

@app.route('/follow/<user>')
def follow(user):
    if 'username' not in session:
        return redirect('/')
    current_user = session['username']
    with sqlite3.connect('data/database.db') as conn:
        c = conn.cursor()
        c.execute('SELECT following FROM users WHERE username = ?', (current_user,))
        following = json.loads(c.fetchone()[0])
        if user not in following:
            following.append(user)
            c.execute('UPDATE users SET following = ? WHERE username = ?', (json.dumps(following), current_user))
    return redirect(f'/profile/{user}')

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)

if __name__ == '__main__':
    app.run(debug=True)

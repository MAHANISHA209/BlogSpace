
from flask import Flask, render_template, request, redirect, url_for, session, flash
import psycopg2
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "blogspace_secret_key")

# Enable demo mode only on Render
DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"

# Sample demo data
DEMO_POSTS = [
    (
        1,
        "Welcome to BlogSpace",
        "Welcome to BlogSpace! This is a sample blog post. "
        "Users can create, read, edit and share their thoughts "
        "through this blogging platform.",
        "BlogSpace Admin"
    )
]

DEMO_COMMENTS = [
    ("This is a wonderful blog platform!", "Demo User"),
    ("Nice work!", "Guest")
]


def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        database="blogspace_db",
        user="postgres",
        password=os.environ["DB_PASSWORD"],
        port="5432"
    )


@app.route('/')
def home():
    return redirect(url_for('login'))


# User Registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':

        if DEMO_MODE:
            flash("Registration is disabled in demo mode.")
            return redirect(url_for('login'))

        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cur = conn.cursor()

        try:
            cur.execute(
                "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                (username, email, password)
            )
            conn.commit()
            flash("Registration successful! Please login.")
            return redirect(url_for('login'))

        except psycopg2.IntegrityError:
            conn.rollback()
            flash("Email already exists!")

        finally:
            cur.close()
            conn.close()

    return render_template('register.html')


# User Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':

        if DEMO_MODE:
            session['user_id'] = 1
            session['username'] = "Demo User"
            return redirect(url_for('dashboard'))

        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()
        cur = conn.cursor()

        try:
            cur.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )
            user = cur.fetchone()

        finally:
            cur.close()
            conn.close()

        if user and check_password_hash(user[3], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            return redirect(url_for('dashboard'))

        flash("Invalid email or password!")

    return render_template('login.html')


# User Dashboard
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if DEMO_MODE:
        return render_template(
            'dashboard.html',
            username=session['username'],
            posts=DEMO_POSTS
        )

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT post_id, title, content
        FROM posts
        ORDER BY created_at DESC
    """)

    posts = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'dashboard.html',
        username=session['username'],
        posts=posts
    )


# Create Blog Post
@app.route('/create_post', methods=['GET', 'POST'])
def create_post():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':

        if DEMO_MODE:
            flash("Creating posts is disabled in demo mode.")
            return redirect(url_for('dashboard'))

        title = request.form['title']
        content = request.form['content']

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            "INSERT INTO posts (user_id, title, content) VALUES (%s, %s, %s)",
            (session['user_id'], title, content)
        )

        conn.commit()
        cur.close()
        conn.close()

        flash("Blog published successfully!")
        return redirect(url_for('dashboard'))

    return render_template('create_post.html')


# Edit Blog Post
@app.route('/edit_post/<int:post_id>', methods=['GET', 'POST'])
def edit_post(post_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if DEMO_MODE:
        post = next(
            (p[:3] for p in DEMO_POSTS if p[0] == post_id),
            None
        )

        if post is None:
            flash("Post not found!")
            return redirect(url_for('dashboard'))

        if request.method == 'POST':
            flash("Editing is disabled in demo mode.")
            return redirect(url_for('dashboard'))

        return render_template('edit_post.html', post=post)

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """SELECT post_id, title, content
           FROM posts
           WHERE post_id = %s AND user_id = %s""",
        (post_id, session['user_id'])
    )

    post = cur.fetchone()

    if post is None:
        cur.close()
        conn.close()
        flash("Post not found!")
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']

        cur.execute(
            """UPDATE posts
               SET title = %s, content = %s
               WHERE post_id = %s AND user_id = %s""",
            (title, content, post_id, session['user_id'])
        )

        conn.commit()
        cur.close()
        conn.close()

        flash("Blog updated successfully!")
        return redirect(url_for('dashboard'))

    cur.close()
    conn.close()

    return render_template('edit_post.html', post=post)


# Delete Blog Post
@app.route('/delete_post/<int:post_id>', methods=['POST'])
def delete_post(post_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if DEMO_MODE:
        flash("Deleting posts is disabled in demo mode.")
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        "DELETE FROM posts WHERE post_id = %s AND user_id = %s",
        (post_id, session['user_id'])
    )

    conn.commit()

    if cur.rowcount > 0:
        flash("Blog deleted successfully!")
    else:
        flash("Post not found!")

    cur.close()
    conn.close()

    return redirect(url_for('dashboard'))


# View Blog Post and Comments
@app.route('/post/<int:post_id>', methods=['GET', 'POST'])
def view_post(post_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if DEMO_MODE:
        post = next(
            (p for p in DEMO_POSTS if p[0] == post_id),
            None
        )

        if post is None:
            flash("Blog post not found!")
            return redirect(url_for('dashboard'))

        if request.method == 'POST':
            flash("Adding comments is disabled in demo mode.")
            return redirect(url_for('view_post', post_id=post_id))

        return render_template(
            'view_post.html',
            post=post,
            comments=DEMO_COMMENTS
        )

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT posts.post_id, posts.title, posts.content, users.username
        FROM posts
        JOIN users ON posts.user_id = users.user_id
        WHERE posts.post_id = %s
    """, (post_id,))

    post = cur.fetchone()

    if post is None:
        cur.close()
        conn.close()
        flash("Blog post not found!")
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        comment = request.form['comment'].strip()

        if comment:
            cur.execute("""
                INSERT INTO comments (post_id, user_id, comment)
                VALUES (%s, %s, %s)
            """, (post_id, session['user_id'], comment))

            conn.commit()

        cur.close()
        conn.close()

        return redirect(url_for('view_post', post_id=post_id))

    cur.execute("""
        SELECT comments.comment, users.username
        FROM comments
        JOIN users ON comments.user_id = users.user_id
        WHERE comments.post_id = %s
        ORDER BY comments.created_at ASC
    """)

    comments = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'view_post.html',
        post=post,
        comments=comments
    )


# User Logout
@app.route('/logout')
def logout():
    session.clear()
    flash("You have logged out successfully!")
    return redirect(url_for('login'))


if __name__ == '__main__':
    app.run(debug=True)

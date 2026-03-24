from flask import Flask, request, render_template, redirect, url_for, session, send_file
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from io import BytesIO
from functools import wraps


app =Flask(__name__)
app.secret_key = "change-this-secret-key"

# for log_required function
def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("hello"))
        return view_func(*args, **kwargs)

    return wrapped_view


#  for register.
@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    message = None

    if request.method == 'POST':
        email = request.form.get('gmail')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not email or not password or not confirm_password:
            error = "All fields are required"
        elif password != confirm_password:
            error = "Passwords do not match"
        else:
            try:
                conn = sqlite3.connect("files.db")
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                    (email, generate_password_hash(password)),
                )
                conn.commit()
                conn.close()
                message = "Registration successful. You can now log in."
            except sqlite3.IntegrityError:
                error = "A user with this email already exists"

    return render_template('register.html', error=error, message=message)




# for login
@app.route('/', methods=['GET', 'POST'])
def hello():
    error = None
    if request.method == 'POST':
        email = request.form.get('gmail')
        password = request.form.get('password')


        # for data base connection

        conn = sqlite3.connect("files.db")
        cursor = conn.cursor()
        cursor.execute("SELECT id, password_hash FROM users WHERE email = ?", (email,))
        row = cursor.fetchone()
        conn.close()

        if row and check_password_hash(row[1], password):
            session['user_id'] = row[0]
            session['email'] = email
            return redirect(url_for('upload'))
        else:
            error = "Invalid email or password"

    return render_template('login.html', error=error)






def init_db():
    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()


#  creating a db tabe of files
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS files(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            filedata BLOB
        )
        """
    )

    # Ensure files table has user_id column for per-user files
    cursor.execute("PRAGMA table_info(files)")
    columns = [row[1] for row in cursor.fetchall()]
    if "user_id" not in columns:
        cursor.execute("ALTER TABLE files ADD COLUMN user_id INTEGER")


# creating the users table 
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE,
            password_hash TEXT
        )
        """
    )

    conn.commit()
    conn.close()


init_db()


# fopr uploading file 


@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    error = None

    if request.method == 'POST':
        file = request.files.get('file')

        if not file or file.filename == '':
            error = "No file selected"
        else:
            filename = file.filename
            filedata = file.read()

            conn = sqlite3.connect("files.db")
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO files (filename, filedata, user_id) VALUES (?, ?, ?)",
                (filename, filedata, session["user_id"]),
            )
            conn.commit()
            conn.close()

            return redirect(url_for('upload'))


    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, filename FROM files WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    )
    files = cursor.fetchall()
    conn.close()

    return render_template('demo.html', files=files, error=error)




# for downloading the file.
@app.route('/download/<int:file_id>')
@login_required
def download(file_id):
    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT filename, filedata FROM files WHERE id = ? AND user_id = ?",
        (file_id, session["user_id"]),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        return "File not found", 404

    filename, filedata = row
    return send_file(
        BytesIO(filedata),
        as_attachment=True,
        download_name=filename
    )

# for sharing the file
@app.route('/share/<int:file_id>', methods=['POST'])
@login_required
def share(file_id):
    

    receiver_email = request.form.get("receiver_email")

    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()

    # check receiver exists
    cursor.execute("SELECT id FROM users WHERE email = ?", (receiver_email,))
    receiver = cursor.fetchone()

    if not receiver:
        conn.close()
        return "User not found"

    receiver_id = receiver[0]

    # get file data from sender
    cursor.execute(
        "SELECT filename, filedata FROM files WHERE id=? AND user_id=?",
        (file_id, session["user_id"])
    )
    file = cursor.fetchone()

    if not file:
        conn.close()
        return "File not found"

    filename, filedata = file

    # insert file for receiver
    cursor.execute(
        "INSERT INTO files (filename, filedata, user_id) VALUES (?, ?, ?)",
        (filename, filedata, receiver_id)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('upload'))





#  for deleting the file 
@app.route('/delete/<int:file_id>', methods=['POST'])
@login_required
def delete(file_id):
    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM files WHERE id = ? AND user_id = ?",
        (file_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for('upload'))

# for deleting the user 
@app.route('/deleteUser/<int:user_id>', methods=['POST'])
@login_required
def deleteUser(user_id):

    if session["user_id"] != user_id:
        return "Unauthorized", 403

    conn = sqlite3.connect("files.db")
    cursor = conn.cursor()

    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    
    conn.commit()
    conn.close()

    return redirect(url_for('hello'))



# for logout  
@app.route('/logout')
def logout():
    session.clear()
    return render_template('logout.html')



if __name__ == '__main__':
    app.run(port=5050,debug=True)
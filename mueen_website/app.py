from flask import Flask, render_template, request, redirect, url_for, session, flash, g, has_app_context
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
import os
import sqlite3

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY') or os.urandom(32)

DB_PATH = os.getenv('DB_PATH', str(Path(__file__).resolve().parent / 'instance' / 'mueen.sqlite3'))

def db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA busy_timeout = 10000')
    if has_app_context():
        if not hasattr(g, '_database_connections'):
            g._database_connections = []
        g._database_connections.append(conn)
    return conn

@app.teardown_appcontext
def close_database_connections(_error=None):
    for conn in g.pop('_database_connections', []):
        conn.close()

def init_db():
    schema_path = Path(__file__).resolve().with_name('schema.sql')
    conn = db()
    try:
        conn.executescript(schema_path.read_text(encoding='utf-8'))
    finally:
        conn.close()

init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    return {'id': session.get('user_id'), 'name': session.get('name'), 'role': session.get('role')}

@app.route('/')
def index():
    return redirect(url_for('dashboard') if session.get('user_id') else url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if not name or len(name) > 120 or not email or len(email) > 190 or not 8 <= len(password) <= 256:
            flash('Enter your name, a valid email, and a password of at least 8 characters.', 'error')
            return render_template('register.html')
        conn = None
        try:
            conn = db(); cur = conn.cursor()
            cur.execute('INSERT INTO users (full_name,email,password_hash,role) VALUES (?,?,?,?)',
                        (name, email, generate_password_hash(password), 'Student'))
            conn.commit(); cur.close(); conn.close(); conn = None
            flash('Account created. You can now log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError as error:
            if 'users.email' in str(error):
                flash('An account with that email already exists.', 'error')
            else:
                app.logger.exception('Account data did not satisfy database constraints')
                flash('Could not create account. Please check the entered information.', 'error')
        except sqlite3.Error:
            app.logger.exception('Could not create user account')
            flash('Could not create account because of a database error. Please try again.', 'error')
        finally:
            if conn is not None:
                conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        conn = None
        try:
            conn = db(); cur = conn.cursor()
            cur.execute('SELECT * FROM users WHERE email=? AND status="Active"', (email,))
            user = cur.fetchone(); cur.close(); conn.close(); conn = None
            if user and check_password_hash(user['password_hash'], password):
                session.update(user_id=user['user_id'], name=user['full_name'], role=user['role'])
                return redirect(url_for('dashboard'))
            flash('Email or password is incorrect.', 'error')
        except sqlite3.Error:
            app.logger.exception('Database error while signing in')
            flash('Could not sign in because of a database error. Please try again.', 'error')
        finally:
            if conn is not None:
                conn.close()
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = db(); cur = conn.cursor()
    cur.execute('''SELECT w.*, u.full_name AS owner_name FROM workspaces w
                   JOIN workspace_members wm ON wm.workspace_id=w.workspace_id
                   JOIN users u ON u.user_id=w.owner_id
                   WHERE wm.user_id=? ORDER BY w.created_at DESC''', (session['user_id'],))
    workspaces = cur.fetchall()
    cur.execute('''SELECT t.*, w.title AS workspace_title FROM tasks t
                   JOIN workspaces w ON w.workspace_id=t.workspace_id
                   JOIN workspace_members wm ON wm.workspace_id=w.workspace_id
                   WHERE wm.user_id=? ORDER BY (t.due_date IS NULL), t.due_date LIMIT 8''', (session['user_id'],))
    tasks = cur.fetchall()
    cur.execute('SELECT COUNT(*) AS n FROM tasks t JOIN workspace_members wm ON wm.workspace_id=t.workspace_id WHERE wm.user_id=? AND t.status<>"Done"', (session['user_id'],))
    active_count = cur.fetchone()['n']
    cur.execute('SELECT COUNT(*) AS n FROM tasks t JOIN workspace_members wm ON wm.workspace_id=t.workspace_id WHERE wm.user_id=? AND t.status="Done"', (session['user_id'],))
    done_count = cur.fetchone()['n']
    cur.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY sent_at DESC LIMIT 5', (session['user_id'],))
    notifications = cur.fetchall()
    cur.close(); conn.close()
    return render_template('dashboard.html', user=current_user(), workspaces=workspaces, tasks=tasks,
                           active_count=active_count, done_count=done_count, notifications=notifications)

@app.route('/workspaces/create', methods=['POST'])
@login_required
def create_workspace():
    title = request.form.get('title', '').strip(); kind = request.form.get('type', 'Course')
    description = request.form.get('description', '').strip()
    if not title:
        flash('Workspace title is required.', 'error'); return redirect(url_for('dashboard'))
    conn = db(); cur = conn.cursor()
    cur.execute('INSERT INTO workspaces (owner_id,title,type,description) VALUES (?,?,?,?)',
                (session['user_id'], title, kind, description))
    wid = cur.lastrowid
    cur.execute('INSERT INTO workspace_members (workspace_id,user_id,member_role) VALUES (?,?,?)',
                (wid, session['user_id'], 'Leader'))
    conn.commit(); cur.close(); conn.close()
    flash('Workspace created.', 'success'); return redirect(url_for('workspace', workspace_id=wid))

@app.route('/workspace/<int:workspace_id>')
@login_required
def workspace(workspace_id):
    conn = db(); cur = conn.cursor()
    cur.execute('''SELECT w.* FROM workspaces w JOIN workspace_members wm ON wm.workspace_id=w.workspace_id
                   WHERE w.workspace_id=? AND wm.user_id=?''', (workspace_id, session['user_id']))
    ws = cur.fetchone()
    if not ws:
        cur.close(); conn.close(); flash('Workspace not found or access denied.', 'error'); return redirect(url_for('dashboard'))
    cur.execute('''SELECT t.*, u.full_name AS assignee_name FROM tasks t
                   LEFT JOIN users u ON u.user_id=t.assigned_to WHERE t.workspace_id=? ORDER BY t.created_at DESC''', (workspace_id,))
    tasks = cur.fetchall()
    cur.execute('''SELECT u.user_id,u.full_name FROM users u JOIN workspace_members wm ON wm.user_id=u.user_id
                   WHERE wm.workspace_id=?''', (workspace_id,))
    members = cur.fetchall()
    cur.execute('SELECT * FROM resources WHERE workspace_id=? ORDER BY uploaded_at DESC', (workspace_id,)); resources=cur.fetchall()
    cur.execute('SELECT * FROM exam_schedules WHERE workspace_id=? ORDER BY exam_date', (workspace_id,)); exams=cur.fetchall()
    cur.close(); conn.close()
    return render_template('workspace.html', user=current_user(), ws=ws, tasks=tasks, members=members, resources=resources, exams=exams)

@app.route('/workspace/<int:workspace_id>/task', methods=['POST'])
@login_required
def add_task(workspace_id):
    title=request.form.get('title','').strip(); description=request.form.get('description','').strip()
    due=request.form.get('due_date') or None; assignee=request.form.get('assigned_to') or session['user_id']
    priority=request.form.get('priority','Medium')
    conn=db(); cur=conn.cursor()
    cur.execute('SELECT member_id FROM workspace_members WHERE workspace_id=? AND user_id=?', (workspace_id,assignee))
    valid=cur.fetchone()
    if not title or not valid:
        cur.close(); conn.close(); flash('Enter a task title and choose a member of this workspace.', 'error'); return redirect(url_for('workspace',workspace_id=workspace_id))
    cur2=conn.cursor()
    cur2.execute('INSERT INTO tasks (workspace_id,assigned_to,created_by,title,description,status,priority,due_date) VALUES (?,?,?,?,?,"To-Do",?,?)',
                 (workspace_id,assignee,session['user_id'],title,description,priority,due))
    if int(assignee) != int(session['user_id']):
        cur2.execute('INSERT INTO notifications (user_id,message,alert_type) VALUES (?,?,?)', (assignee, f'You were assigned a task: {title}', 'Assignment'))
    conn.commit(); cur2.close(); cur.close(); conn.close()
    flash('Task added to the board.', 'success'); return redirect(url_for('workspace',workspace_id=workspace_id))

@app.route('/task/<int:task_id>/status', methods=['POST'])
@login_required
def update_task(task_id):
    status=request.form.get('status')
    if status not in ('To-Do','In Progress','Done'):
        flash('Invalid task status.', 'error'); return redirect(url_for('dashboard'))
    conn=db(); cur=conn.cursor()
    cur.execute('''SELECT t.workspace_id FROM tasks t JOIN workspace_members wm ON wm.workspace_id=t.workspace_id
                   WHERE t.task_id=? AND wm.user_id=?''', (task_id,session['user_id']))
    row=cur.fetchone()
    if row:
        cur2=conn.cursor(); cur2.execute('UPDATE tasks SET status=? WHERE task_id=?',(status,task_id)); conn.commit(); cur2.close()
    cur.close(); conn.close()
    return redirect(url_for('workspace',workspace_id=row['workspace_id']) if row else url_for('dashboard'))

@app.route('/workspace/<int:workspace_id>/exam', methods=['POST'])
@login_required
def add_exam(workspace_id):
    title=request.form.get('title','').strip(); date=request.form.get('exam_date'); notes=request.form.get('notes','').strip()
    conn=db(); cur=conn.cursor()
    cur.execute('SELECT 1 FROM workspace_members WHERE workspace_id=? AND user_id=?',(workspace_id,session['user_id']))
    if cur.fetchone() and title and date:
        cur.execute('INSERT INTO exam_schedules (workspace_id,exam_title,exam_date,notes) VALUES (?,?,?,?)',(workspace_id,title,date,notes)); conn.commit()
    cur.close(); conn.close(); return redirect(url_for('workspace',workspace_id=workspace_id))

@app.route('/workspace/<int:workspace_id>/resource', methods=['POST'])
@login_required
def add_resource(workspace_id):
    title=request.form.get('title','').strip(); url=request.form.get('url','').strip(); category=request.form.get('category','Lecture')
    if not (url.startswith('https://') or url.startswith('http://')):
        flash('Please enter a valid http or https link.', 'error'); return redirect(url_for('workspace',workspace_id=workspace_id))
    conn=db(); cur=conn.cursor()
    cur.execute('SELECT 1 FROM workspace_members WHERE workspace_id=? AND user_id=?',(workspace_id,session['user_id']))
    if cur.fetchone() and title:
        cur.execute('INSERT INTO resources (workspace_id,uploaded_by,title,resource_type,category,file_or_url) VALUES (?,?,?,"Link",?,?)',(workspace_id,session['user_id'],title,category,url)); conn.commit()
    cur.close(); conn.close(); return redirect(url_for('workspace',workspace_id=workspace_id))

@app.route('/admin')
@login_required
def admin():
    if session.get('role') != 'Administrator':
        flash('Administrator access only.', 'error'); return redirect(url_for('dashboard'))
    conn=db(); cur=conn.cursor()
    cur.execute('SELECT COUNT(*) n FROM users'); users=cur.fetchone()['n']
    cur.execute('SELECT COUNT(*) n FROM workspaces'); workspaces=cur.fetchone()['n']
    cur.execute('SELECT COUNT(*) n FROM tasks'); tasks=cur.fetchone()['n']
    cur.execute('SELECT user_id,full_name,email,role,status FROM users ORDER BY created_at DESC'); user_rows=cur.fetchall()
    cur.close(); conn.close()
    return render_template('admin.html', user=current_user(), users=users, workspaces=workspaces, tasks=tasks, user_rows=user_rows)

if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')

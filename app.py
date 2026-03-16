from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
import pymysql
import pymysql.cursors
from functools import wraps

app = Flask(__name__)
app.config.from_object(Config)

def get_db_connection():
    try:
        conn = pymysql.connect(
            host="mysql-4ad5ee6-papervault.f.aivencloud.com",
            port=26838,
            user="avnadmin",
            password="AVNS_hzexw1Tip5yGZ00vGt4",
            database="defaultdb",
            ssl={'ssl': {}},
            cursorclass=pymysql.cursors.DictCursor
        )
        return conn
    except Exception as e:
        print("Database Error:", e)
        return None

# Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if session.get('role') != 'student':
            flash('Student access strictly required.', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in as an administrator.', 'error')
            return redirect(url_for('admin_login'))
        if session.get('role') != 'admin':
            flash('Access denied! Students cannot access the admin panel.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def landing():
    return render_template('landing.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db_connection()
        
        if conn is None:
            flash("Database connection failed. Please ensure MySQL is running.", "error")
            return redirect(url_for('login'))
            
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user and check_password_hash(user['password_hash'], password):
            if user['role'] != 'student':
                flash('Access reserved for students only.', 'warning')
                return redirect(url_for('admin_login'))
                
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Logged in successfully!', 'success')
            return redirect(url_for('student_dashboard'))
        else:
            flash('Invalid email or password.', 'error')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db_connection()
        
        if conn is None:
            flash("Database connection failed. Please ensure MySQL is running.", "error")
            return redirect(url_for('register'))
            
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            flash('Email already registered.', 'error')
        else:
            hashed_pwd = generate_password_hash(password)
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (%s, %s, %s, 'student')
            ''', (username, email, hashed_pwd))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            cursor.close()
            conn.close()
            return redirect(url_for('login'))
        
        cursor.close()
        conn.close()
            
    return render_template('register.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db_connection()
        
        if conn is None:
            flash("Database connection failed. Please ensure MySQL is running.", "error")
            return redirect(url_for('admin_login'))
            
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user and check_password_hash(user['password_hash'], password):
            if user['role'] != 'admin':
                flash('Access denied. Administrator privileges required.', 'error')
                return redirect(url_for('login'))
                
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Admin authentication successful.', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials or unauthorized.', 'error')
            
    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('landing'))


@app.route('/student/dashboard')
@login_required
def student_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT e.*, 
               (SELECT COUNT(*) FROM questions q WHERE q.exam_id = e.id) as question_count,
               (SELECT id FROM results r WHERE r.exam_id = e.id AND r.student_id = %s) as result_id
        FROM exams e
        WHERE e.is_active = TRUE
    ''', (session['user_id'],))
    exams = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/dashboard.html', exams=exams)

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) as count FROM users WHERE role = "student"')
    students_count = cursor.fetchone()['count']
    
    cursor.execute('SELECT COUNT(*) as count FROM exams WHERE is_active = TRUE')
    exams_count = cursor.fetchone()['count']
    
    cursor.execute('SELECT COUNT(*) as count FROM results')
    results_count = cursor.fetchone()['count']
    
    cursor.close()
    conn.close()
    
    stats = {
        'total_students': students_count,
        'total_exams': exams_count,
        'total_results': results_count
    }
    
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/exams')
@admin_required
def manage_exams():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT e.*, COUNT(q.id) as question_count 
        FROM exams e 
        LEFT JOIN questions q ON e.id = q.exam_id 
        GROUP BY e.id
        ORDER BY e.created_at DESC
    ''')
    exams = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_exams.html', exams=exams)

@app.route('/admin/exams/create', methods=['POST'])
@admin_required
def create_exam():
    title = request.form.get('title')
    description = request.form.get('description')
    duration = request.form.get('duration')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO exams (title, description, duration_minutes, created_by)
        VALUES (%s, %s, %s, %s)
    ''', (title, description, duration, session['user_id']))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Exam created successfully.', 'success')
    return redirect(url_for('manage_exams'))

@app.route('/admin/exams/<int:exam_id>/toggle', methods=['POST'])
@admin_required
def toggle_exam_status(exam_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE exams SET is_active = NOT is_active WHERE id = %s', (exam_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Exam status updated.', 'success')
    return redirect(url_for('manage_exams'))

@app.route('/admin/exams/<int:exam_id>/delete', methods=['POST'])
@admin_required
def delete_exam(exam_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM exams WHERE id = %s', (exam_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Exam deleted permanently.', 'success')
    return redirect(url_for('manage_exams'))

@app.route('/admin/exams/<int:exam_id>/questions')
@admin_required
def manage_questions(exam_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM exams WHERE id = %s', (exam_id,))
    exam = cursor.fetchone()
    
    if not exam:
        flash('Exam not found.', 'error')
        return redirect(url_for('manage_exams'))
        
    cursor.execute('SELECT * FROM questions WHERE exam_id = %s', (exam_id,))
    questions = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('admin/manage_questions.html', exam=exam, questions=questions)

@app.route('/admin/exams/<int:exam_id>/questions/add', methods=['POST'])
@admin_required
def add_question(exam_id):
    question_text = request.form.get('question_text')
    opt_a = request.form.get('opt_a')
    opt_b = request.form.get('opt_b')
    opt_c = request.form.get('opt_c')
    opt_d = request.form.get('opt_d')
    correct_option = request.form.get('correct_option')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO questions (exam_id, question_text, opt_a, opt_b, opt_c, opt_d, correct_option)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    ''', (exam_id, question_text, opt_a, opt_b, opt_c, opt_d, correct_option))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Question added successfully.', 'success')
    return redirect(url_for('manage_questions', exam_id=exam_id))

@app.route('/admin/exams/<int:exam_id>/questions/<int:question_id>/delete', methods=['POST'])
@admin_required
def delete_question(exam_id, question_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM questions WHERE id = %s', (question_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Question deleted.', 'success')
    return redirect(url_for('manage_questions', exam_id=exam_id))

@app.route('/admin/results')
@admin_required
def admin_results():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT r.*, u.username, u.email, e.title as exam_title
        FROM results r
        JOIN users u ON r.student_id = u.id
        JOIN exams e ON r.exam_id = e.id
        ORDER BY r.submitted_at DESC
    ''')
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/results.html', results=results)

@app.route('/student/results')
@login_required
def student_results():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT r.*, e.title as exam_title
        FROM results r
        JOIN exams e ON r.exam_id = e.id
        WHERE r.student_id = %s
        ORDER BY r.submitted_at DESC
    ''', (session['user_id'],))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/results.html', results=results)

@app.route('/student/leaderboard')
@login_required
def student_leaderboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT r.score, r.total_questions, r.submitted_at, u.username, e.title as exam_title
        FROM results r
        JOIN users u ON r.student_id = u.id
        JOIN exams e ON r.exam_id = e.id
        ORDER BY r.score DESC, r.submitted_at ASC
    ''')
    leaderboard_data = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/leaderboard.html', leaderboard=leaderboard_data)

@app.route('/student/exam/<int:exam_id>/instructions')
@login_required
def exam_instructions(exam_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM exams WHERE id = %s AND is_active = TRUE', (exam_id,))
    exam = cursor.fetchone()
    
    if not exam:
        flash('Exam not available.', 'error')
        return redirect(url_for('student_dashboard'))
        
    cursor.execute('SELECT COUNT(*) as cnt FROM questions WHERE exam_id = %s', (exam_id,))
    q_count = cursor.fetchone()['cnt']
    
    cursor.close()
    conn.close()
    
    return render_template('student/exam_instructions.html', exam=exam, question_count=q_count)

@app.route('/student/exam/<int:exam_id>/take', methods=['POST'])
@login_required
def take_exam(exam_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if already taken
    cursor.execute('SELECT id FROM results WHERE student_id = %s AND exam_id = %s', (session['user_id'], exam_id))
    if cursor.fetchone():
        flash('You have already taken this exam.', 'warning')
        return redirect(url_for('student_dashboard'))
        
    cursor.execute('SELECT * FROM exams WHERE id = %s AND is_active = TRUE', (exam_id,))
    exam = cursor.fetchone()
    
    # Randomize questions
    cursor.execute('SELECT * FROM questions WHERE exam_id = %s ORDER BY RAND()', (exam_id,))
    questions = cursor.fetchall()
    
    import random
    for q in questions:
        options = [
            {'key': 'A', 'text': q['opt_a']},
            {'key': 'B', 'text': q['opt_b']},
            {'key': 'C', 'text': q['opt_c']},
            {'key': 'D', 'text': q['opt_d']}
        ]
        random.shuffle(options)
        q['shuffled_options'] = options
    
    cursor.close()
    conn.close()
    
    return render_template('student/exam.html', exam=exam, questions=questions)

@app.route('/student/exam/<int:exam_id>/submit', methods=['POST'])
@login_required
def submit_exam(exam_id):
    reason = request.form.get('reason', 'manual')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify exam exists and not taken
    cursor.execute('SELECT id FROM results WHERE student_id = %s AND exam_id = %s', (session['user_id'], exam_id))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        return redirect(url_for('student_dashboard'))
        
    cursor.execute('SELECT * FROM questions WHERE exam_id = %s', (exam_id,))
    questions = cursor.fetchall()
    
    score = 0
    total_questions = len(questions)
    
    # Calculate Score
    for q in questions:
        field_name = f"q_{q['id']}"
        student_answer = request.form.get(field_name)
        if student_answer == q['correct_option']:
            score += 1
            
    # Save Result
    cursor.execute('''
        INSERT INTO results (student_id, exam_id, score, total_questions, reason)
        VALUES (%s, %s, %s, %s, %s)
    ''', (session['user_id'], exam_id, score, total_questions, reason))
    
    result_id = cursor.lastrowid
    conn.commit()
    
    # Fetch result to show
    cursor.execute('SELECT * FROM exams WHERE id = %s', (exam_id,))
    exam = cursor.fetchone()
    
    cursor.execute('SELECT * FROM results WHERE id = %s', (result_id,))
    result = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    return render_template('student/result.html', exam=exam, result=result)

@app.route('/admin/students')
@admin_required
def manage_students():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, email, created_at FROM users WHERE role = "student" ORDER BY created_at DESC')
    students = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/students.html', students=students)

if __name__ == '__main__':
    app.run(debug=True, port=5000)

# AI Placement & Resume Intelligence System

import os
import json
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.utils import secure_filename
import pdfplumber
import requests

app = Flask(__name__)
app.secret_key = 'ai-placement-secret-key'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['ALLOWED_EXTENSIONS'] = {'pdf'}

OPENROUTER_API_KEY = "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"
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        college TEXT,
        branch TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS resume_analysis (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        filename TEXT NOT NULL,
        ats_score INTEGER NOT NULL,
        skills TEXT,
        education TEXT,
        projects TEXT,
        experience TEXT,
        suggestions TEXT,
        roadmap TEXT,
        interview_questions TEXT,
        analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')
    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def extract_text_from_pdf(filepath):
    text = ""
    try:
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        print(f"PDF Error: {e}")
    return text

def analyze_resume_with_ai(resume_text):
    prompt = f"""You are an expert ATS resume analyzer. Carefully read the resume below and generate a complete analysis.

RESUME TEXT:
{resume_text[:4000]}

---

Based on the resume above, return ONLY a raw JSON object (no markdown, no explanation). Follow these strict rules:

1. "ats_score": Give a real score 0-100 based on:
   - Presence of keywords relevant to the candidate's field
   - Resume formatting and structure quality
   - Quantifiable achievements
   - Skills match for their target role
   - Completeness of sections (education, experience, projects, skills)

2. "skills": Extract ONLY the actual skills mentioned in this resume as an array.

3. "education": Extract the actual education details from this resume.

4. "projects": Extract the actual project names from this resume as an array.

5. "experience": Summarize the actual work experience from this resume.

6. "suggestions": Write 3-5 specific improvement suggestions based on what is MISSING or WEAK in THIS resume.

7. "roadmap": 
   - If ats_score < 80: Create a personalized 4-week roadmap based on the ACTUAL skill gaps and weaknesses found in this resume. Each week must have specific tasks related to what THIS candidate needs to improve.
   - If ats_score >= 80: Set roadmap to {{}}

8. "interview_questions":
   - If ats_score >= 80: Generate 5 technical interview questions based on the ACTUAL skills and projects in this resume.
   - If ats_score < 80: Set interview_questions to []

Return this exact JSON structure:
{{
    "ats_score": <number>,
    "skills": [<actual skills from resume>],
    "education": "<actual education from resume>",
    "projects": [<actual projects from resume>],
    "experience": "<actual experience from resume>",
    "suggestions": "<specific suggestions for this resume>",
    "roadmap": {{
        "week1": {{
            "title": "<specific title based on this candidate's needs>",
            "goal": "<specific goal for this candidate>",
            "tasks": ["<specific task 1>", "<specific task 2>", "<specific task 3>", "<specific task 4>"],
            "skills": "<specific skills this candidate needs to learn>",
            "resources": "<specific resources for these skills>"
        }},
        "week2": {{
            "title": "<specific title>",
            "goal": "<specific goal>",
            "tasks": ["<task 1>", "<task 2>", "<task 3>", "<task 4>"],
            "skills": "<skills>",
            "resources": "<resources>"
        }},
        "week3": {{
            "title": "<specific title>",
            "goal": "<specific goal>",
            "tasks": ["<task 1>", "<task 2>", "<task 3>", "<task 4>"],
            "skills": "<skills>",
            "resources": "<resources>"
        }},
        "week4": {{
            "title": "<specific title>",
            "goal": "<specific goal>",
            "tasks": ["<task 1>", "<task 2>", "<task 3>", "<task 4>"],
            "skills": "<skills>",
            "resources": "<resources>"
        }}
    }},
    "interview_questions": [<5 questions based on this resume's actual content>]
}}"""

    try:
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "openai/gpt-3.5-turbo",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "max_tokens": 2500
        }
        response = requests.post(OPENROUTER_API_URL, headers=headers, json=payload, timeout=60)
        if response.status_code == 200:
            content = response.json()["choices"][0]["message"]["content"].strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                content = content[start:end]
            return json.loads(content)
        else:
            print(f"API Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"API Error: {e}")
        return None

# ── Routes ──────────────────────────────────────────────

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('student_dashboard') if session.get('role') == 'student' else url_for('tpo_dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'student')
        college = request.form.get('college', '')
        branch = request.form.get('branch', '')
        if not all([name, email, password]):
            flash('All fields are required!', 'error')
            return redirect(url_for('register'))
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (name, email, password, role, college, branch) VALUES (?, ?, ?, ?, ?, ?)',
                         (name, email, password, role, college, branch))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already exists!', 'error')
            return redirect(url_for('register'))
        finally:
            conn.close()
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ? AND password = ?', (email, password)).fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            session['name'] = user['name']
            session['role'] = user['role']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('student_dashboard') if user['role'] == 'student' else url_for('tpo_dashboard'))
        flash('Invalid credentials!', 'error')
        return redirect(url_for('login'))
    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('login'))

# ── Student Routes ───────────────────────────────────────

@app.route('/student/dashboard')
def student_dashboard():
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db_connection()
    recent_analysis = conn.execute(
        'SELECT * FROM resume_analysis WHERE user_id = ? ORDER BY analyzed_at DESC LIMIT 1',
        (session['user_id'],)).fetchone()
    total_uploads = conn.execute(
        'SELECT COUNT(*) as count FROM resume_analysis WHERE user_id = ?',
        (session['user_id'],)).fetchone()['count']
    avg_score = conn.execute(
        'SELECT AVG(ats_score) as avg FROM resume_analysis WHERE user_id = ?',
        (session['user_id'],)).fetchone()['avg'] or 0
    conn.close()
    return render_template('student/dashboard.html',
                           recent_analysis=recent_analysis,
                           total_uploads=total_uploads,
                           avg_score=round(avg_score, 1))

@app.route('/student/upload', methods=['GET', 'POST'])
def upload_resume():
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect(url_for('login'))
    if request.method == 'POST':
        if 'resume' not in request.files or request.files['resume'].filename == '':
            flash('No file selected!', 'error')
            return redirect(request.url)
        file = request.files['resume']
        if not allowed_file(file.filename):
            flash('Only PDF files are allowed!', 'error')
            return redirect(request.url)
        filename = secure_filename(f"{session['user_id']}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}")
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        resume_text = extract_text_from_pdf(filepath)
        if not resume_text:
            flash('Could not extract text from PDF. Use a text-based PDF.', 'error')
            return redirect(request.url)
        analysis = analyze_resume_with_ai(resume_text)
        if not analysis:
            flash('AI analysis failed. Check your internet connection and try again.', 'error')
            return redirect(request.url)
        conn = get_db_connection()
        conn.execute('''INSERT INTO resume_analysis
                        (user_id, filename, ats_score, skills, education, projects, experience, suggestions, roadmap, interview_questions)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                     (session['user_id'], filename, analysis.get('ats_score', 0),
                      json.dumps(analysis.get('skills', [])),
                      analysis.get('education', ''),
                      json.dumps(analysis.get('projects', [])),
                      analysis.get('experience', ''),
                      analysis.get('suggestions', ''),
                      json.dumps(analysis.get('roadmap', {})),
                      json.dumps(analysis.get('interview_questions', []))))
        conn.commit()
        analysis_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        conn.close()
        flash('Resume analyzed successfully!', 'success')
        return redirect(url_for('view_analysis', analysis_id=analysis_id))
    return render_template('student/upload.html')

@app.route('/student/analysis/<int:analysis_id>')
def view_analysis(analysis_id):
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db_connection()
    analysis = conn.execute(
        'SELECT * FROM resume_analysis WHERE id = ? AND user_id = ?',
        (analysis_id, session['user_id'])).fetchone()
    conn.close()
    if not analysis:
        flash('Analysis not found!', 'error')
        return redirect(url_for('student_dashboard'))
    data = dict(analysis)
    data['skills'] = json.loads(analysis['skills'] or '[]')
    data['projects'] = json.loads(analysis['projects'] or '[]')
    data['roadmap'] = json.loads(analysis['roadmap'] or '{}')
    data['interview_questions'] = json.loads(analysis['interview_questions'] or '[]')
    return render_template('student/analysis.html', analysis=data)

@app.route('/student/history')
def view_history():
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db_connection()
    history = conn.execute(
        'SELECT * FROM resume_analysis WHERE user_id = ? ORDER BY analyzed_at DESC',
        (session['user_id'],)).fetchall()
    conn.close()
    return render_template('student/history.html', history=history)

# ── TPO Routes ───────────────────────────────────────────

@app.route('/tpo/dashboard')
def tpo_dashboard():
    if 'user_id' not in session or session.get('role') != 'tpo':
        return redirect(url_for('login'))
    conn = get_db_connection()
    total_students = conn.execute('SELECT COUNT(*) as count FROM users WHERE role = "student"').fetchone()['count']
    total_resumes = conn.execute('SELECT COUNT(*) as count FROM resume_analysis').fetchone()['count']
    avg_score = conn.execute('SELECT AVG(ats_score) as avg FROM resume_analysis').fetchone()['avg'] or 0
    score_dist = conn.execute('''
        SELECT CASE
            WHEN ats_score >= 80 THEN 'Excellent'
            WHEN ats_score >= 60 THEN 'Good'
            WHEN ats_score >= 40 THEN 'Average'
            ELSE 'Poor'
        END as category, COUNT(*) as count
        FROM resume_analysis GROUP BY category
    ''').fetchall()
    conn.close()
    return render_template('tpo/dashboard.html',
                           total_students=total_students,
                           total_resumes=total_resumes,
                           avg_score=round(avg_score, 1),
                           score_dist=score_dist)

@app.route('/tpo/students')
def view_students():
    if 'user_id' not in session or session.get('role') != 'tpo':
        return redirect(url_for('login'))
    skill_filter = request.args.get('skill', '').strip()
    branch_filter = request.args.get('branch', '').strip()
    min_score = request.args.get('min_score', 0, type=int)
    conn = get_db_connection()
    query = '''
        SELECT u.id, u.name, u.email, u.branch, u.college,
               ra.ats_score, ra.skills, ra.analyzed_at
        FROM users u
        LEFT JOIN resume_analysis ra ON u.id = ra.user_id
            AND ra.id = (SELECT id FROM resume_analysis WHERE user_id = u.id ORDER BY analyzed_at DESC LIMIT 1)
        WHERE u.role = "student"
    '''
    params = []
    if branch_filter:
        query += ' AND u.branch = ?'
        params.append(branch_filter)
    if min_score > 0:
        query += ' AND ra.ats_score >= ?'
        params.append(min_score)
    query += ' ORDER BY ra.ats_score DESC'
    all_students = conn.execute(query, params).fetchall()
    branches = conn.execute(
        'SELECT DISTINCT branch FROM users WHERE role = "student" AND branch IS NOT NULL AND branch != ""'
    ).fetchall()
    conn.close()
    students_list = []
    for s in all_students:
        s_dict = dict(s)
        try:
            s_dict['skills_list'] = json.loads(s_dict['skills']) if s_dict['skills'] else []
        except:
            s_dict['skills_list'] = []
        if skill_filter:
            if not any(skill_filter.lower() in sk.lower() for sk in s_dict['skills_list']):
                continue
        students_list.append(s_dict)
    return render_template('tpo/students.html',
                           students=students_list,
                           branches=branches,
                           skill_filter=skill_filter,
                           branch_filter=branch_filter,
                           min_score=min_score)

if __name__ == '__main__':
    init_db()
    print("=" * 50)
    print("🚀 AI Placement System Starting...")
    print("=" * 50)
    app.run(debug=True, port=5000)

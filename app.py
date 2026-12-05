# ==============================================================================
# ИМПОРТЫ
# ==============================================================================
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import random
import json
import os
import string

# ==============================================================================
# НАСТРОЙКА
# ==============================================================================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'super_secret_key_for_school_project'

db_url = os.environ.get('DATABASE_URL', 'sqlite:///school_tests.db')
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

@app.template_filter('from_json')
def from_json_filter(s):
    return json.loads(s) if s else {}

# ==============================================================================
# МОДЕЛИ БАЗЫ ДАННЫХ
# ==============================================================================
class SchoolClass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), unique=True, nullable=False)
    join_code = db.Column(db.String(10), unique=True, nullable=False)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'), nullable=True)
    first_name = db.Column(db.String(50), nullable=True)
    last_name = db.Column(db.String(50), nullable=True)

class Test(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'), nullable=True)
    has_timer = db.Column(db.Boolean, default=False)
    time_limit = db.Column(db.Integer, default=0)
    show_answers = db.Column(db.Boolean, default=True)
    attempts_allowed = db.Column(db.Integer, default=0)
    deadline = db.Column(db.DateTime, nullable=True)
    allow_retake_request = db.Column(db.Boolean, default=True)
    
    questions = db.relationship('Question', backref='test', lazy=True, cascade="all, delete-orphan")
    results = db.relationship('Result', backref='test_ref', lazy=True, cascade="all, delete-orphan")
    feedbacks = db.relationship('Feedback', backref='test_ref', lazy=True, cascade="all, delete-orphan")
    school_class = db.relationship('SchoolClass', backref='tests')

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    text = db.Column(db.String(300), nullable=False)
    q_type = db.Column(db.Integer, default=1) # 1: один ответ, 2: текст, 3: развернутый, 4: несколько
    max_points = db.Column(db.Integer, default=0)
    option1 = db.Column(db.String(200), nullable=True)
    option2 = db.Column(db.String(200), nullable=True)
    option3 = db.Column(db.String(200), nullable=True)
    option4 = db.Column(db.String(200), nullable=True)
    option5 = db.Column(db.String(200), nullable=True)
    option6 = db.Column(db.String(200), nullable=True)
    correct_option = db.Column(db.Integer, nullable=True)
    correct_text = db.Column(db.String(200), nullable=True)
    correct_options_multi = db.Column(db.String(200), nullable=True)

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total_auto = db.Column(db.Integer, nullable=False)
    manual_score = db.Column(db.Integer, default=0)
    total_manual = db.Column(db.Integer, default=0)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.Text, default="")
    is_checked = db.Column(db.Boolean, default=False)
    needs_retake = db.Column(db.Boolean, default=False)
    
    student = db.relationship('User', backref='results')

class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('User', backref='feedbacks')

# ==============================================================================
# МАРШРУТЫ
# ==============================================================================
@app.route('/')
def index():
    if 'user_id' in session: return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        else:
            flash('Неправильный логин или пароль', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    step = request.args.get('step', '1')
    code = request.args.get('code', '')
    
    if request.method == 'POST':
        if 'check_code' in request.form:
            input_code = request.form.get('join_code', '').strip().upper()
            school_class = SchoolClass.query.filter_by(join_code=input_code).first()
            if school_class:
                return redirect(url_for('register', step='2', code=input_code))
            else:
                flash('Неверный код класса!', 'error')
                
        elif 'do_register' in request.form:
            username = request.form['username']
            password = request.form['password']
            first_name = request.form.get('first_name', '').strip()
            last_name = request.form.get('last_name', '').strip()
            code = request.form.get('code')
            
            if User.query.filter_by(username=username).first():
                flash('Такой логин уже есть', 'error')
                return redirect(url_for('register', step='2', code=code))
                
            school_class = SchoolClass.query.filter_by(join_code=code).first()
            hashed_pw = generate_password_hash(password)
            new_user = User(username=username, password_hash=hashed_pw, role='student', 
                            class_id=school_class.id if school_class else None,
                            first_name=first_name, last_name=last_name)
            db.session.add(new_user)
            db.session.commit()
            flash('Аккаунт создан! Теперь войди.', 'success')
            return redirect(url_for('login'))
            
    return render_template('register.html', step=step, code=code)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    
    if user.role == 'teacher':
        tests = Test.query.filter_by(author_id=user.id).all()
        classes = SchoolClass.query.all()
        return render_template('dashboard.html', user=user, tests=tests, classes=classes)
    else:
        tests = Test.query.filter_by(class_id=user.class_id).all() if user.class_id else Test.query.filter_by(class_id=None).all()
        test_info = []
        now = datetime.utcnow()
        
        for t in tests:
            attempts_made = Result.query.filter_by(student_id=user.id, test_id=t.id).count()
            is_expired = t.deadline and now > t.deadline
            can_take = (not is_expired) and not (t.attempts_allowed > 0 and attempts_made >= t.attempts_allowed)
            last_result = Result.query.filter_by(student_id=user.id, test_id=t.id).order_by(Result.date.desc()).first()
            can_request_retake = (not can_take and not is_expired and t.allow_retake_request and last_result and not last_result.needs_retake and t.attempts_allowed > 0)
            
            test_info.append({
                "test": t, "can_take": can_take, "attempts_made": attempts_made,
                "last_result_id": last_result.id if last_result else None,
                "is_expired": is_expired, "can_request_retake": can_request_retake,
                "needs_retake": last_result.needs_retake if last_result else False,
                "deadline_str": t.deadline.strftime('%d.%m.%Y %H:%M') if t.deadline else None
            })
        return render_template('dashboard.html', user=user, test_info=test_info)

@app.route('/profile')
def profile():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    results = Result.query.filter_by(student_id=user.id).order_by(Result.date.desc()).all()
    return render_template('profile.html', user=user, results=results, tests_count=0, total_attempts=0, feedbacks_count=0)

@app.route('/create_class', methods=['POST'])
def create_class():
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    class_name = request.form.get('class_name', '').strip()
    
    if class_name and not SchoolClass.query.filter_by(name=class_name).first():
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        db.session.add(SchoolClass(name=class_name, join_code=code))
        db.session.commit()
        flash(f'Класс {class_name} создан! Код: {code}', 'success')
    else:
        flash('Ошибка: класс уже существует.', 'error')
    return redirect(url_for('dashboard'))

@app.route('/create_test', methods=['GET', 'POST'])
def create_test():
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    classes = SchoolClass.query.all()
    
    if request.method == 'POST':
        title = request.form['title']
        class_id = request.form.get('class_id')
        has_timer = 'has_timer' in request.form
        time_limit = int(request.form.get('time_limit', 0))
        show_answers = 'show_answers' in request.form
        attempts_allowed = int(request.form.get('attempts_allowed', 0))
        deadline_str = request.form.get('deadline', '')
        deadline = None
        
        if deadline_str:
            try: deadline = datetime.strptime(deadline_str, '%Y-%m-%dT%H:%M')
            except: pass
            
        new_test = Test(
            title=title, author_id=session['user_id'], 
            class_id=int(class_id) if class_id else None,
            has_timer=has_timer, time_limit=time_limit, show_answers=show_answers,
            attempts_allowed=attempts_allowed, deadline=deadline, 
            allow_retake_request='allow_retake' in request.form
        )
        db.session.add(new_test)
        db.session.commit()
        
        q_texts = request.form.getlist('q_text[]')
        if not any(q.strip() for q in q_texts):
            db.session.delete(new_test)
            db.session.commit()
            flash('Ошибка: добавьте хотя бы один вопрос!', 'error')
            return redirect(url_for('create_test'))

        q_types = request.form.getlist('q_type[]')
        q_max_points = request.form.getlist('q_max_points[]')
        q_correct = request.form.getlist('q_correct[]')
        q_correct_texts = request.form.getlist('q_correct_text[]')
        
        # Собираем все варианты (до 10)
        q_opts = [request.form.getlist(f'q_opt{i}[]') for i in range(1, 11)]

        for i in range(len(q_texts)):
            if q_texts[i].strip():
                q_type = int(q_types[i]) if i < len(q_types) else 1
                max_p = int(q_max_points[i]) if q_type == 3 and i < len(q_max_points) else 0
                correct_t = q_correct_texts[i] if q_type == 2 and i < len(q_correct_texts) else ""
                
                # Безопасно собираем заполненные варианты для текущего вопроса
                opts = []
                for j in range(1, 11):
                    arr = q_opts[j-1]
                    if i < len(arr) and arr[i].strip():
                        opts.append(arr[i])
                
                c_opt = int(q_correct[i]) if q_type == 1 and i < len(q_correct) else 0
                c_multi = ",".join(request.form.getlist(f'q_multi_correct_{i}')) if q_type == 4 else ""
                
                q = Question(
                    test_id=new_test.id, text=q_texts[i], q_type=q_type, max_points=max_p,
                    option1=opts[0] if len(opts) > 0 else "", 
                    option2=opts[1] if len(opts) > 1 else "",
                    option3=opts[2] if len(opts) > 2 else "", 
                    option4=opts[3] if len(opts) > 3 else "",
                    option5=opts[4] if len(opts) > 4 else "", 
                    option6=opts[5] if len(opts) > 5 else "",
                    correct_option=c_opt, correct_text=correct_t, correct_options_multi=c_multi
                )
                db.session.add(q)
        db.session.commit()
        flash('Тест создан!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('create_test.html', classes=classes)

@app.route('/update_test/<int:test_id>', methods=['POST'])
def update_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    if test.author_id != session['user_id']: return redirect(url_for('dashboard'))
    
    test.show_answers = 'show_answers' in request.form
    test.allow_retake_request = 'allow_retake' in request.form
    deadline_str = request.form.get('deadline', '')
    
    if deadline_str:
        try: test.deadline = datetime.strptime(deadline_str, '%Y-%m-%dT%H:%M')
        except: pass
    else:
        test.deadline = None
        
    db.session.commit()
    flash('Настройки обновлены!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/delete_test/<int:test_id>')
def delete_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    if test.author_id == session['user_id']:
        db.session.delete(test)
        db.session.commit()
        flash('Тест удален!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/edit_test/<int:test_id>', methods=['GET', 'POST'])
def edit_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    
    if request.method == 'POST':
        q_text = request.form.get('q_text')
        if q_text:
            q_type = int(request.form.get('q_type', 1))
            max_p = int(request.form.get('q_max_points', 1))
            opts = [request.form.get(f'q_opt{i}', '') for i in range(1, 11)]
            opts = [o for o in opts if o.strip()]
            c_opt = int(request.form.get('q_correct', 1)) if q_type == 1 else 0
            c_multi = ",".join(request.form.getlist('q_multi_correct')) if q_type == 4 else ""
            c_text = request.form.get('q_correct_text', '') if q_type == 2 else ""
            
            db.session.add(Question(
                test_id=test.id, text=q_text, q_type=q_type, max_points=max_p,
                option1=opts[0] if len(opts) > 0 else "", option2=opts[1] if len(opts) > 1 else "",
                option3=opts[2] if len(opts) > 2 else "", option4=opts[3] if len(opts) > 3 else "",
                option5=opts[4] if len(opts) > 4 else "", option6=opts[5] if len(opts) > 5 else "",
                correct_option=c_opt, correct_text=c_text, correct_options_multi=c_multi
            ))
            db.session.commit()
            flash('Вопрос добавлен!', 'success')
        return redirect(url_for('edit_test', test_id=test.id))
        
    return render_template('edit_test.html', test=test)

@app.route('/delete_question/<int:question_id>')
def delete_question(question_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    q = Question.query.get_or_404(question_id)
    test_id = q.test_id
    db.session.delete(q)
    db.session.commit()
    flash('Вопрос удален!', 'success')
    return redirect(url_for('edit_test', test_id=test_id))

@app.route('/test_stats/<int:test_id>')
def test_stats(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    results = Result.query.filter_by(test_id=test.id).order_by(Result.date.desc()).all()
    feedbacks = Feedback.query.filter_by(test_id=test.id).order_by(Feedback.date.desc()).all()
    return render_template('test_stats.html', test=test, results=results, feedbacks=feedbacks)

@app.route('/grade_manual/<int:result_id>', methods=['POST'])
def grade_manual(result_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    result = Result.query.get_or_404(result_id)
    result.manual_score = int(request.form.get('manual_score', 0))
    result.is_checked = True
    db.session.commit()
    flash('Оценка выставлена!', 'success')
    return redirect(url_for('test_stats', test_id=result.test_id))

@app.route('/give_retake/<int:test_id>/<int:student_id>')
def give_retake(test_id, student_id):
    if 'user_id' not in session or session.get('role') != 'teacher': return redirect(url_for('dashboard'))
    test = Test.query.get(test_id)
    if test and test.attempts_allowed > 0:
        test.attempts_allowed += 1
        last_res = Result.query.filter_by(test_id=test_id, student_id=student_id).order_by(Result.date.desc()).first()
        if last_res: last_res.needs_retake = False
        db.session.commit()
        flash('Пересдача выдана!', 'success')
    return redirect(url_for('test_stats', test_id=test_id))

@app.route('/request_retake/<int:result_id>')
def request_retake(result_id):
    if 'user_id' not in session or session.get('role') != 'student': return redirect(url_for('login'))
    result = Result.query.get(result_id)
    if result and result.student_id == session['user_id']:
        result.needs_retake = True
        db.session.commit()
        flash('Запрос отправлен!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/take_test/<int:test_id>', methods=['GET', 'POST'])
def take_test(test_id):
    if 'user_id' not in session or session.get('role') != 'student': return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    
    if test.deadline and datetime.utcnow() > test.deadline:
        flash('Время истекло.', 'error')
        return redirect(url_for('dashboard'))
        
    attempts_made = Result.query.filter_by(student_id=session['user_id'], test_id=test.id).count()
    if test.attempts_allowed > 0 and attempts_made >= test.attempts_allowed:
        flash('Попытки закончились.', 'error')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        if 'feedback' in request.form:
            msg = request.form.get('feedback_text', '').strip()
            if msg:
                db.session.add(Feedback(student_id=session['user_id'], test_id=test.id, message=msg))
                db.session.commit()
                flash('Сообщение отправлено!', 'success')
            return redirect(url_for('take_test', test_id=test.id))

        score = 0
        total_auto = 0
        total_manual = 0
        answers_json = {}
        
        for q in test.questions:
            if q.q_type == 3:
                total_manual += q.max_points
                answers_json[str(q.id)] = request.form.get(f'q_{q.id}', '')
            elif q.q_type == 2:
                total_auto += 1
                user_ans = request.form.get(f'q_{q.id}', '').strip().lower().replace(',', '.')
                correct_ans = q.correct_text.strip().lower().replace(',', '.') if q.correct_text else ""
                answers_json[str(q.id)] = user_ans
                if user_ans == correct_ans: score += 1
            elif q.q_type == 4:
                total_auto += 1
                user_str = ",".join(sorted(request.form.getlist(f'q_{q.id}')))
                correct_str = ",".join(sorted(q.correct_options_multi.split(","))) if q.correct_options_multi else ""
                answers_json[str(q.id)] = user_str
                if user_str == correct_str: score += 1
            else:
                total_auto += 1
                answer = request.form.get(f'q_{q.id}')
                if answer:
                    answers_json[str(q.id)] = int(answer)
                    if int(answer) == q.correct_option: score += 1
                else:
                    answers_json[str(q.id)] = 0
                    
        new_result = Result(
            student_id=session['user_id'], test_id=test.id, score=score,
            total_auto=total_auto, total_manual=total_manual,
            details=json.dumps(answers_json), is_checked=(total_manual == 0)
        )
        db.session.add(new_result)
        db.session.commit()
        return redirect(url_for('test_result', result_id=new_result.id))
        
    questions = list(test.questions)
    random.shuffle(questions)
    return render_template('take_test.html', test=test, questions=questions)

@app.route('/test_result/<int:result_id>')
def test_result(result_id):
    if 'user_id' not in session: return redirect(url_for('login'))
    result = Result.query.get_or_404(result_id)
    test = Test.query.get(result.test_id)
    
    if session['role'] == 'student' and result.student_id != session['user_id']: 
        return redirect(url_for('dashboard'))
        
    detailed_answers = []
    if result.details:
        answers_dict = json.loads(result.details)
        for q in test.questions:
            if q.q_type == 3:
                detailed_answers.append({"question": q, "student_text": answers_dict.get(str(q.id), ""), "is_text": True})
            else:
                detailed_answers.append({"question": q, "student_answer": answers_dict.get(str(q.id), 0), "is_text": False})
                
    return render_template('test_result.html', result=result, test=test, details=detailed_answers)

# ==============================================================================
# ЗАПУСК
# ==============================================================================
with app.app_context():
    db.create_all()
    if not User.query.filter_by(role='teacher').first():
        hashed_pw = generate_password_hash('admin123')
        admin = User(username='teacher', password_hash=hashed_pw, role='teacher')
        db.session.add(admin)
        db.session.commit()
        print("СОЗДАН УЧИТЕЛЬ: teacher / admin123")

if __name__ == '__main__':
    app.run(debug=True)

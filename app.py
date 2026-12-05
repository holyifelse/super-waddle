# ==============================================================================
# ИМПОРТЫ БИБЛИОТЕК
# ==============================================================================
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import random
import json
import os # НОВОЕ

# ==============================================================================
# НАСТРОЙКА ПРИЛОЖЕНИЯ И БАЗЫ ДАННЫХ
# ==============================================================================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'super_secret_key_for_school_project'

# НОВОЕ: Подключение к PostgreSQL (Supabase) через переменную окружения
db_url = os.environ.get('DATABASE_URL', 'sqlite:///school_tests.db')
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# (Остальной код моделей и маршрутов остается без изменений...)
@app.template_filter('from_json')
def from_json_filter(s):
    return json.loads(s) if s else {}

# ==============================================================================
# МОДЕЛИ БАЗЫ ДАННЫХ (ТАБЛИЦЫ)
# ==============================================================================

# --- ТАБЛИЦА КЛАССОВ (10А, 11Б и т.д.) ---
# --- ТАБЛИЦА КЛАССОВ ---
class SchoolClass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), unique=True, nullable=False)
    join_code = db.Column(db.String(10), unique=True, nullable=False) # НОВОЕ: Код приглашения
# --- ТАБЛИЦА ПОЛЬЗОВАТЕЛЕЙ ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False) 
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'), nullable=True)
    # НОВЫЕ ПОЛЯ:
    first_name = db.Column(db.String(50), nullable=True)
    last_name = db.Column(db.String(50), nullable=True)
    avatar = db.Column(db.String(200), default='default.png')

# --- ТАБЛИЦА ТЕСТОВ ---
class Test(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('school_class.id'), nullable=True) # Для какого класса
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

# --- ТАБЛИЦА ВОПРОСОВ ---
class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    text = db.Column(db.String(300), nullable=False)
    q_type = db.Column(db.Integer, default=1) # 1: тест, 2: автопроверка, 3: развернутый, 4: множественный
    max_points = db.Column(db.Integer, default=0)
    option1 = db.Column(db.String(200), nullable=True)
    option2 = db.Column(db.String(200), nullable=True)
    option3 = db.Column(db.String(200), nullable=True)
    option4 = db.Column(db.String(200), nullable=True)
    option5 = db.Column(db.String(200), nullable=True)
    option6 = db.Column(db.String(200), nullable=True)
    correct_option = db.Column(db.Integer, nullable=True)
    correct_text = db.Column(db.String(200), nullable=True)
    correct_options_multi = db.Column(db.String(200), nullable=True) # НОВОЕ: для нескольких правильных

# --- ТАБЛИЦА РЕЗУЛЬТАТОВ ---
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

# --- ТАБЛИЦА ОБРАТНОЙ СВЯЗИ ---
class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    student = db.relationship('User', backref='feedbacks')

# ==============================================================================
# МАРШРУТЫ (СТРАНИЦЫ САЙТА)
# ==============================================================================

# --- СТРАНИЦА ВХОДА ---
@app.route('/')
def index():
    if 'user_id' in session: 
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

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

# --- ЛИЧНЫЙ КАБИНЕТ ---
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    
    if user.role == 'teacher':
        tests = Test.query.filter_by(author_id=user.id).all()
        classes = SchoolClass.query.all()
        return render_template('dashboard.html', user=user, tests=tests, classes=classes)
    else:
        # Ученик видит только тесты СВОЕГО класса
        if user.class_id:
            tests = Test.query.filter_by(class_id=user.class_id).all()
        else:
            tests = Test.query.filter_by(class_id=None).all()
            
        test_info = []
        now = datetime.utcnow()
        for t in tests:
            attempts_made = Result.query.filter_by(student_id=user.id, test_id=t.id).count()
            is_expired = t.deadline and now > t.deadline
            
            can_take = True
            if (t.attempts_allowed > 0 and attempts_made >= t.attempts_allowed) or is_expired:
                can_take = False
                
            last_result = Result.query.filter_by(student_id=user.id, test_id=t.id).order_by(Result.date.desc()).first()
            
            can_request_retake = False
            if not can_take and not is_expired and t.allow_retake_request:
                if last_result and not last_result.needs_retake and t.attempts_allowed > 0:
                    can_request_retake = True

            test_info.append({
                "test": t, "can_take": can_take, "attempts_made": attempts_made,
                "last_result_id": last_result.id if last_result else None,
                "is_expired": is_expired,
                "can_request_retake": can_request_retake,
                "needs_retake": last_result.needs_retake if last_result else False,
                "deadline_str": t.deadline.strftime('%d.%m.%Y %H:%M') if t.deadline else None
            })
        return render_template('dashboard.html', user=user, test_info=test_info)

@app.route('/teacher_journal')
def teacher_journal():
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    
    user = User.query.get(session['user_id'])
    my_classes = SchoolClass.query.all() # Показываем все классы (или только те, где есть тесты учителя)
    
    # Получаем всех учеников и их результаты по тестам этого учителя
    students = User.query.filter(User.role == 'student', User.class_id.isnot(None)).all()
    
    return render_template('journal.html', classes=my_classes, students=students, user=user)

# --- СОЗДАНИЕ КЛАССА (УЧИТЕЛЬ) ---
# --- СОЗДАНИЕ КЛАССА (УЧИТЕЛЬ) ---
@app.route('/create_class', methods=['POST'])
def create_class():
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    class_name = request.form.get('class_name', '').strip()
    
    if class_name and not SchoolClass.query.filter_by(name=class_name).first():
        # Генерируем случайный код из 5 символов (например, 10A-XY7Z)
        import random
        import string
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        
        db.session.add(SchoolClass(name=class_name, join_code=code))
        db.session.commit()
        flash(f'Класс {class_name} создан! Код для учеников: {code}', 'success')
    else:
        flash('Ошибка: класс уже существует или пустое имя.', 'error')
    return redirect(url_for('dashboard'))

# --- ВЫХОД ---
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- ПРОФИЛЬ ---
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        new_username = request.form['username']
        if new_username != user.username:
            if User.query.filter_by(username=new_username).first():
                flash('Это имя уже занято', 'error')
                return redirect(url_for('profile'))
            user.username = new_username
            session['username'] = new_username
        db.session.commit()
        flash('Профиль обновлён!', 'success')
        return redirect(url_for('profile'))
        
    student_results = []
    if user.role == 'student':
        student_results = Result.query.filter_by(student_id=user.id).order_by(Result.date.desc()).all()
        
    tests_count = 0
    total_attempts = 0
    feedbacks_count = 0
    if user.role == 'teacher':
        teacher_tests = Test.query.filter_by(author_id=user.id).all()
        tests_count = len(teacher_tests)
        for t in teacher_tests:
            total_attempts += Result.query.filter_by(test_id=t.id).count()
            feedbacks_count += Feedback.query.filter_by(test_id=t.id).count()
            
    return render_template('profile.html', user=user, results=student_results, 
                           tests_count=tests_count, total_attempts=total_attempts, feedbacks_count=feedbacks_count)

# --- СОЗДАНИЕ ТЕСТА (С ВЫБОРОМ КЛАССА) ---
@app.route('/create_test', methods=['GET', 'POST'])
def create_test():
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
        
    classes = SchoolClass.query.all()
    
    if request.method == 'POST':
        title = request.form['title']
        class_id = request.form.get('class_id')
        has_timer = 'has_timer' in request.form
        time_limit = int(request.form.get('time_limit', 0))
        show_answers = 'show_answers' in request.form
        attempts_allowed = int(request.form.get('attempts_allowed', 0))
        
        # Создаем сам тест
        new_test = Test(
            title=title, author_id=session['user_id'], 
            class_id=int(class_id) if class_id else None,
            has_timer=has_timer, time_limit=time_limit, 
            show_answers=show_answers, attempts_allowed=attempts_allowed
        )
        db.session.add(new_test)
        db.session.commit()
        
        # Получаем списки всех полей из формы
        q_texts = request.form.getlist('q_text[]')
        q_types = request.form.getlist('q_type[]')
        q_max_points = request.form.getlist('q_max_points[]')
        q_opt1 = request.form.getlist('q_opt1[]')
        q_opt2 = request.form.getlist('q_opt2[]')
        q_opt3 = request.form.getlist('q_opt3[]')
        q_opt4 = request.form.getlist('q_opt4[]')
        q_opt5 = request.form.getlist('q_opt5[]')
        q_opt6 = request.form.getlist('q_opt6[]')
        q_correct = request.form.getlist('q_correct[]')
        q_correct_texts = request.form.getlist('q_correct_text[]')

        # Проверка: если ни одного вопроса не заполнено — удаляем тест и выдаем ошибку
        if not any(q.strip() for q in q_texts):
            db.session.delete(new_test)
            db.session.commit()
            flash('Ошибка: Тест должен содержать хотя бы один вопрос!', 'error')
            return redirect(url_for('create_test'))

        # Сохраняем вопросы
        for i in range(len(q_texts)):
            if q_texts[i].strip():
                q_type = int(q_types[i]) if i < len(q_types) else 1
                max_p = int(q_max_points[i]) if q_type == 3 and i < len(q_max_points) else 0
                correct_t = q_correct_texts[i] if q_type == 2 and i < len(q_correct_texts) else ""
                
                # Собираем все варианты в список
                opts = [
                    q_opt1[i] if i < len(q_opt1) else "",
                    q_opt2[i] if i < len(q_opt2) else "",
                    q_opt3[i] if i < len(q_opt3) else "",
                    q_opt4[i] if i < len(q_opt4) else "",
                    q_opt5[i] if i < len(q_opt5) else "",
                    q_opt6[i] if i < len(q_opt6) else ""
                ]
                opts = [o for o in opts if o.strip()] # Оставляем только заполненные
                
                c_opt = 0
                c_multi = ""
                
                if q_type == 1:
                    c_opt = int(q_correct[i]) if i < len(q_correct) else 1
                elif q_type == 4:
                    c_multi = request.form.getlist(f'q_multi_correct_{i}')
                    c_multi = ",".join(c_multi) # Сохраняем как "1,3"

                q = Question(
                    test_id=new_test.id, text=q_texts[i], q_type=q_type, max_points=max_p,
                    option1=opts[0] if len(opts) > 0 else "",
                    option2=opts[1] if len(opts) > 1 else "",
                    option3=opts[2] if len(opts) > 2 else "",
                    option4=opts[3] if len(opts) > 3 else "",
                    option5=opts[4] if len(opts) > 4 else "",
                    option6=opts[5] if len(opts) > 5 else "",
                    correct_option=c_opt,
                    correct_text=correct_t,
                    correct_options_multi=c_multi
                )
                db.session.add(q)
                
        db.session.commit()
        flash('Тест успешно создан!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('create_test.html', classes=classes)

# --- СТРАНИЦА ВХОДА (ЛОГИН) ---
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

# --- ОБНОВЛЕНИЕ НАСТРОЕК ТЕСТА ---
@app.route('/update_test/<int:test_id>', methods=['POST'])
def update_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    if test.author_id != session['user_id']: 
        return redirect(url_for('dashboard'))
    
    test.show_answers = 'show_answers' in request.form
    test.allow_retake_request = 'allow_retake' in request.form
    deadline_str = request.form.get('deadline', '')
    if deadline_str:
        try: test.deadline = datetime.strptime(deadline_str, '%Y-%m-%dT%H:%M')
        except: pass
    else:
        test.deadline = None
    db.session.commit()
    flash('Настройки теста обновлены!', 'success')
    return redirect(url_for('dashboard'))

# --- УДАЛЕНИЕ ТЕСТА (УЧИТЕЛЬ) ---
@app.route('/delete_test/<int:test_id>')
def delete_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    if test.author_id == session['user_id']:
        db.session.delete(test)
        db.session.commit()
        flash('Тест удален!', 'success')
    return redirect(url_for('dashboard'))

# --- УДАЛЕНИЕ ВОПРОСА (УЧИТЕЛЬ) ---
@app.route('/delete_question/<int:question_id>')
def delete_question(question_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    question = Question.query.get_or_404(question_id)
    test = Test.query.get(question.test_id)
    if test and test.author_id == session['user_id']:
        db.session.delete(question)
        db.session.commit()
        flash('Вопрос удален!', 'success')
        return redirect(url_for('edit_test', test_id=test.id))
    return redirect(url_for('dashboard'))

# --- РЕДАКТИРОВАНИЕ ТЕСТА ---
@app.route('/edit_test/<int:test_id>', methods=['GET', 'POST'])
def edit_test(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    if test.author_id != session['user_id']:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        # Добавление нового вопроса к существующему тесту
        q_text = request.form.get('q_text')
        if q_text:
            is_text = 'q_is_text' in request.form
            max_p = int(request.form.get('q_max_points', 1))
            q = Question(
                test_id=test.id, text=q_text, is_text=is_text, max_points=max_p if is_text else 0,
                option1=request.form.get('q_opt1', '') if not is_text else "",
                option2=request.form.get('q_opt2', '') if not is_text else "",
                option3=request.form.get('q_opt3', '') if not is_text else "",
                option4=request.form.get('q_opt4', '') if not is_text else "",
                option5=request.form.get('q_opt5', '') if not is_text else "",
                option6=request.form.get('q_opt6', '') if not is_text else "",
                correct_option=int(request.form.get('q_correct', 1)) if not is_text else 0
            )
            db.session.add(q)
            db.session.commit()
            flash('Вопрос добавлен!', 'success')
            return redirect(url_for('edit_test', test_id=test.id))
            
    return render_template('edit_test.html', test=test)

# --- СТАТИСТИКА ТЕСТА ---
@app.route('/test_stats/<int:test_id>')
def test_stats(test_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    test = Test.query.get_or_404(test_id)
    results = Result.query.filter_by(test_id=test.id).order_by(Result.date.desc()).all()
    feedbacks = Feedback.query.filter_by(test_id=test.id).order_by(Feedback.date.desc()).all()
    return render_template('test_stats.html', test=test, results=results, feedbacks=feedbacks)

# --- ОЦЕНКА РАЗВЁРНУТОГО ОТВЕТА ---
@app.route('/grade_manual/<int:result_id>', methods=['POST'])
def grade_manual(result_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    result = Result.query.get_or_404(result_id)
    manual_score = int(request.form.get('manual_score', 0))
    result.manual_score = manual_score
    result.is_checked = True
    db.session.commit()
    flash('Оценка выставлена!', 'success')
    return redirect(url_for('test_stats', test_id=result.test_id))

# --- ВЫДАЧА ПЕРЕСДАЧИ ---
@app.route('/give_retake/<int:test_id>/<int:student_id>')
def give_retake(test_id, student_id):
    if 'user_id' not in session or session.get('role') != 'teacher': 
        return redirect(url_for('dashboard'))
    test = Test.query.get(test_id)
    if test and test.attempts_allowed > 0:
        test.attempts_allowed += 1
        last_res = Result.query.filter_by(test_id=test_id, student_id=student_id).order_by(Result.date.desc()).first()
        if last_res:
            last_res.needs_retake = False
        db.session.commit()
        flash('Дополнительная попытка выдана!', 'success')
    return redirect(url_for('test_stats', test_id=test_id))

# --- ЗАПРОС ПЕРЕСДАЧИ (УЧЕНИК) ---
@app.route('/request_retake/<int:result_id>')
def request_retake(result_id):
    if 'user_id' not in session or session.get('role') != 'student': 
        return redirect(url_for('login'))
    result = Result.query.get(result_id)
    if result and result.student_id == session['user_id']:
        result.needs_retake = True
        db.session.commit()
        flash('Запрос на пересдачу отправлен учителю!', 'success')
    return redirect(url_for('dashboard'))

# --- ПРОХОЖДЕНИЕ ТЕСТА ---
# --- ПРОХОЖДЕНИЕ ТЕСТА (УЧЕНИК) ---
@app.route('/take_test/<int:test_id>', methods=['GET', 'POST'])
def take_test(test_id):
    if 'user_id' not in session or session.get('role') != 'student': 
        return redirect(url_for('dashboard'))
        
    test = Test.query.get_or_404(test_id)
    
    # Проверка дедлайна
    if test.deadline and datetime.utcnow() > test.deadline:
        flash('Время на прохождение этого теста истекло.', 'error')
        return redirect(url_for('dashboard'))
    
    # Проверка попыток
    attempts_made = Result.query.filter_by(student_id=session['user_id'], test_id=test.id).count()
    if test.attempts_allowed > 0 and attempts_made >= test.attempts_allowed:
        flash('У вас закончились попытки.', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        # Обработка кнопки "Написать учителю"
        if 'feedback' in request.form:
            msg = request.form.get('feedback_text', '').strip()
            if msg:
                db.session.add(Feedback(student_id=session['user_id'], test_id=test.id, message=msg))
                db.session.commit()
                flash('Сообщение отправлено!', 'success')
            return redirect(url_for('take_test', test_id=test.id))

        # Обработка завершения теста
        score = 0
        total_auto = 0
        total_manual = 0
        answers_json = {}
        
        for q in test.questions:
            if q.q_type == 3: # Развернутый ответ
                total_manual += q.max_points
                answers_json[str(q.id)] = request.form.get(f'q_{q.id}', '')
                
            elif q.q_type == 2: # Автопроверка (текст)
                total_auto += 1
                user_ans = request.form.get(f'q_{q.id}', '').strip().lower().replace(',', '.')
                correct_ans = q.correct_text.strip().lower().replace(',', '.') if q.correct_text else ""
                answers_json[str(q.id)] = user_ans
                if user_ans == correct_ans:
                    score += 1
                    
            elif q.q_type == 4: # Множественный выбор (чекбоксы)
                total_auto += 1
                user_answers = request.form.getlist(f'q_{q.id}') # Получаем список выбранных ID
                user_str = ",".join(sorted(user_answers)) # Сортируем, чтобы "1,3" == "3,1"
                
                correct_str = ""
                if q.correct_options_multi:
                    correct_str = ",".join(sorted(q.correct_options_multi.split(",")))
                    
                answers_json[str(q.id)] = user_str
                if user_str == correct_str:
                    score += 1
                    
            else: # q_type == 1 (Один вариант)
                total_auto += 1
                answer = request.form.get(f'q_{q.id}')
                if answer:
                    answers_json[str(q.id)] = int(answer)
                    if int(answer) == q.correct_option:
                        score += 1
                else:
                    answers_json[str(q.id)] = 0
                
        # Сохраняем результат
        new_result = Result(
            student_id=session['user_id'], test_id=test.id, 
            score=score, total_auto=total_auto, total_manual=total_manual,
            details=json.dumps(answers_json),
            is_checked=(total_manual == 0) # Если нет развернутых, сразу считаем проверенным
        )
        db.session.add(new_result)
        db.session.commit()
        
        return redirect(url_for('test_result', result_id=new_result.id))
        
    # Если это GET-запрос, показываем тест
    questions = list(test.questions)
    random.shuffle(questions)
    return render_template('take_test.html', test=test, questions=questions)

# --- РЕЗУЛЬТАТ ТЕСТА ---
@app.route('/test_result/<int:result_id>')
def test_result(result_id):
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    result = Result.query.get_or_404(result_id)
    test = Test.query.get(result.test_id)
    if session['role'] == 'student' and result.student_id != session['user_id']: 
        return redirect(url_for('dashboard'))
    detailed_answers = []
    if result.details:
        answers_dict = json.loads(result.details)
        for q in test.questions:
            if q.is_text:
                detailed_answers.append({"question": q, "student_text": answers_dict.get(str(q.id), ""), "is_text": True})
            else:
                detailed_answers.append({"question": q, "student_answer": answers_dict.get(str(q.id), 0), "is_text": False})
    return render_template('test_result.html', result=result, test=test, details=detailed_answers)

# ==============================================================================
# ЗАПУСК СЕРВЕРА
# ==============================================================================
# ==============================================================================
# ЗАПУСК СЕРВЕРА И СОЗДАНИЕ БАЗЫ
# ==============================================================================
with app.app_context():
    db.create_all()
    if not User.query.filter_by(role='teacher').first():
        hashed_pw = generate_password_hash('admin123')
        admin = User(username='teacher', password_hash=hashed_pw, role='teacher')
        db.session.add(admin)
        db.session.commit()
        print("СОЗДАН АККАУНТ УЧИТЕЛЯ: teacher / admin123")

if __name__ == '__main__':
    app.run(debug=True)

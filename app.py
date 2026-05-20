from flask import Flask, render_template, request, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import re
import bcrypt  # ДОБАВИТЬ!
from functools import wraps  # ДОБАВИТЬ для декоратора

app = Flask(__name__)
app.secret_key = 'my-super-secret-key-2026'

# ========== НАСТРОЙКИ БАЗЫ ДАННЫХ ==========
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# ========== ДЕКОРАТОР ДЛЯ ЗАЩИТЫ МАРШРУТОВ ==========
def login_required(f):
    """Декоратор — требует авторизации"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# ========== МОДЕЛЬ ПОЛЬЗОВАТЕЛЯ (ИСПРАВЛЕННАЯ) ==========
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    user_type = db.Column(db.String(20), default='user')
    
    # НОВЫЕ ПОЛЯ из лабораторной работы
    bio = db.Column(db.Text, nullable=True)  # О себе
    avatar = db.Column(db.String(200), nullable=True)  # Аватар
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ПАРОЛЯМИ (ХЭШИРОВАНИЕ) ==========
    def set_password(self, password):
        """Устанавливает хэш пароля"""
        password_bytes = password.encode('utf-8')
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password_bytes, salt)
        self.password_hash = hashed.decode('utf-8')
    
    def check_password(self, password):
        """Проверяет пароль"""
        password_bytes = password.encode('utf-8')
        stored_hash_bytes = self.password_hash.encode('utf-8')
        return bcrypt.checkpw(password_bytes, stored_hash_bytes)
    
    # ========== НОВЫЕ МЕТОДЫ ИЗ ЛАБОРАТОРНОЙ ==========
    def get_full_info(self):
        """Возвращает словарь с полной информацией о пользователе"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'phone': self.phone or 'Не указан',
            'bio': self.bio or 'Пользователь пока ничего не рассказал о себе',
            'avatar': self.avatar or '/static/default-avatar.png',
            'user_type': self.user_type,
            'created_at': self.created_at.strftime('%d.%m.%Y'),
            'last_login': self.last_login.strftime('%d.%m.%Y %H:%M') if self.last_login else 'Ни разу',
            'is_active': self.is_active
        }
    
    def update_last_login(self):
        """Обновляет время последнего входа"""
        self.last_login = datetime.utcnow()
        db.session.commit()
    
    def update_profile(self, bio=None, avatar=None):
        """Обновляет профиль пользователя"""
        if bio is not None:
            self.bio = bio
        if avatar is not None:
            self.avatar = avatar
        db.session.commit()


# ========== ФУНКЦИИ ВАЛИДАЦИИ ==========
def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if re.match(pattern, email):
        return True, "✅ Email корректный"
    return False, "❌ Неправильный email!"

def validate_phone(phone):
    if not phone:
        return True, "Телефон не указан", None
    phone = phone.strip()
    patterns = [
        r'^\+7-\d{3}-\d{3}-\d{2}-\d{2}$',
        r'^\+7 \d{3} \d{3} \d{2} \d{2}$',
        r'^\+7\d{10}$',
        r'^8-\d{3}-\d{3}-\d{4}$',
        r'^8 \d{3} \d{3} \d{4}$',
        r'^8\d{10}$'
    ]
    for pattern in patterns:
        if re.match(pattern, phone):
            clean = re.sub(r'\D', '', phone)
            if clean.startswith('8'):
                clean = '+7' + clean[1:]
            elif clean.startswith('7'):
                clean = '+' + clean
            return True, "✅ Телефон корректный", clean
    return False, "❌ Неправильный телефон!", None


# ========== МАРШРУТЫ ==========

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('catalog'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if not user:
            return render_template('login.html', error=f"Пользователь '{username}' не найден!")
        
        if not user.check_password(password):
            return render_template('login.html', error="Неверный пароль!")
        
        # Вход успешен
        session['username'] = username
        session['user_id'] = user.id
        user.update_last_login()
        
        return redirect(url_for('catalog'))
    
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone', '')
        user_type = request.form.get('user_type', 'user')
        
        if not username or not email or not password:
            return render_template('register.html', error="Все поля обязательны!")
        
        if len(password) < 4:
            return render_template('register.html', error="Пароль минимум 4 символа!")
        
        email_valid, email_msg = validate_email(email)
        if not email_valid:
            return render_template('register.html', error=email_msg)
        
        if User.query.filter_by(username=username).first():
            return render_template('register.html', error=f"Имя '{username}' уже занято!")
        
        if User.query.filter_by(email=email).first():
            return render_template('register.html', error=f"Email '{email}' уже зарегистрирован!")
        
        # Создаём пользователя (С ХЭШИРОВАНИЕМ!)
        new_user = User(
            username=username,
            email=email,
            phone=phone,
            user_type=user_type
        )
        new_user.set_password(password)  # ← ХЭШИРУЕМ пароль!
        
        try:
            db.session.add(new_user)
            db.session.commit()
            
            session['username'] = username
            session['user_id'] = new_user.id
            
            return redirect(url_for('catalog'))
        
        except Exception as e:
            db.session.rollback()
            return render_template('register.html', error=f"Ошибка: {e}")
    
    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/catalog')
@login_required  # ← ЗАЩИЩАЕМ!
def catalog():
    return render_template('catalog.html', username=session.get('username'))


@app.route('/profile')
@login_required  # ← ЗАЩИЩАЕМ!
def profile():
    user = User.query.get(session['user_id'])
    return render_template('profile.html', user=user.get_full_info())


@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        new_bio = request.form.get('bio')
        new_password = request.form.get('new_password')
        
        # Обновляем bio
        if new_bio is not None:
            user.bio = new_bio
        
        # Обновляем пароль, если указан
        if new_password and len(new_password) >= 4:
            user.set_password(new_password)
        
        db.session.commit()
        return redirect(url_for('profile'))
    
    return render_template('edit_profile.html', user=user)


@app.route('/cart')
@login_required
def cart():
    return render_template('cart.html')


@app.route('/secret')
@login_required
def secret_page():
    return """
    <h1>🔐 Секретная страница</h1>
    <p>Только авторизованные пользователи могут это видеть!</p>
    <a href="/profile">В профиль</a>
    """


# ========== ВОССТАНОВЛЕНИЕ ПАРОЛЯ ==========
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        if not user:
            return render_template('forgot_password.html', error="Пользователь с таким email не найден!")
        
        # Упрощённая версия — показываем форму сброса
        return render_template('forgot_password.html', reset_mode=True, email=email)
    
    return render_template('forgot_password.html')


@app.route('/reset_password', methods=['POST'])
def reset_password():
    email = request.form.get('email')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    
    if new_password != confirm_password:
        return render_template('forgot_password.html', error="Пароли не совпадают!", reset_mode=True, email=email)
    
    if len(new_password) < 4:
        return render_template('forgot_password.html', error="Пароль должен быть не менее 4 символов!", reset_mode=True, email=email)
    
    user = User.query.filter_by(email=email).first()
    if user:
        user.set_password(new_password)
        db.session.commit()
        return render_template('forgot_password.html', message="Пароль успешно изменён! Теперь вы можете войти.")
    
    return render_template('forgot_password.html', error="Ошибка при сбросе пароля!")


# ========== ЗАПУСК ==========
if __name__ == '__main__':
    with app.app_context():
        db.create_all()  # Автоматическое создание таблиц
    app.run(debug=True)
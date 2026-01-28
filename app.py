# app.py
import os
import re
from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
# import stanza
import json
import shutil
from datetime import datetime

from text_extraction import extract_text_from_file
# from pii_removal import remove_pii_from_text
from gemini_utils import (
    configure_gemini,
    split_rules_with_gemini,
    rank_rules_with_gemini,
    generate_official_statement
)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Configure Gemini
GEMINI_API_KEY = "AIzaSyD8YHgiK89iNrQcPYHmr71c9kKaT95wBsE"
configure_gemini(GEMINI_API_KEY)

# Initialize Flask-Login
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Download stanza model
# stanza.download("ar")

# Database Model (User only)
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# File System Helpers
def get_user_base_dir():
    if not current_user.is_authenticated:
        raise RuntimeError("User not authenticated")
    return os.path.join(app.root_path, 'data', f'user_{current_user.id}')

def get_rules_dir():
    return os.path.join(get_user_base_dir(), 'rules')

def get_categories_dir():
    return os.path.join(get_user_base_dir(), 'categories')

def get_processed_dir():
    return os.path.join(get_user_base_dir(), 'processed')

def ensure_user_dirs():
    dirs = [get_rules_dir(), get_categories_dir(), get_processed_dir()]
    for d in dirs:
        os.makedirs(d, exist_ok=True)

def list_visible_files(dir_path):
    try:
        return [f for f in os.listdir(dir_path) 
               if os.path.isfile(os.path.join(dir_path, f))
               and not f.startswith(('.', '_'))]
    except FileNotFoundError:
        return []

def list_subdirs(dir_path):
    try:
        return [d for d in os.listdir(dir_path) 
               if os.path.isdir(os.path.join(dir_path, d))
               and not d.startswith(('.', '_'))]
    except FileNotFoundError:
        return []

def get_rules_json():
    return os.path.join(get_processed_dir(), "rules_articles.json")

def get_category_json(category_name):
    return os.path.join(get_processed_dir(), f"{category_name}.json")

def load_category_data(category_name):
    path = get_category_json(category_name)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_category_data(category_name, data):
    path = get_category_json(category_name)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)

def load_rules_data():
    path = get_rules_json()
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_rules_data(data):
    path = get_rules_json()
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)

ALLOWED_EXTENSIONS = {'pdf', 'docx'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Routes
@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        ensure_user_dirs()
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('كلمات المرور غير متطابقة', 'danger')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('اسم المستخدم موجود مسبقاً', 'danger')
            return redirect(url_for('register'))
        
        new_user = User(username=username, email=email)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('تم تسجيل الحساب بنجاح! الرجاء تسجيل الدخول', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        ensure_user_dirs()
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    ensure_user_dirs()
    return render_template('dashboard.html')

@app.route('/regulations', methods=['GET', 'POST'])
@login_required
def manage_regulations():
    ensure_user_dirs()
    rules_data = load_rules_data()
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('لم يتم اختيار ملف', 'danger')
            return redirect(url_for('manage_regulations'))
        
        file = request.files['file']
        if file.filename == '':
            flash('لم يتم اختيار ملف', 'danger')
            return redirect(url_for('manage_regulations'))
        
        if not allowed_file(file.filename):
            flash('نوع الملف غير مسموح به', 'danger')
            return redirect(url_for('manage_regulations'))
        
        filename = secure_filename(file.filename)
        file_path = os.path.join(get_rules_dir(), filename)
        file.save(file_path)
        
        try:
            extracted_text = extract_text_from_file(file_path)
            if not extracted_text:
                raise ValueError("فشل استخراج النص من الملف")
            
            articles = split_rules_with_gemini(extracted_text)
            if not articles:
                raise ValueError("فشل تقسيم النص إلى مواد")
            
            rules_data[filename] = articles
            save_rules_data(rules_data)
            flash('تمت معالجة اللائحة بنجاح', 'success')
        
        except Exception as e:
            if os.path.exists(file_path):
                os.remove(file_path)
            flash(str(e), 'danger')
    
    rule_files = list_visible_files(get_rules_dir())
    return render_template('regulations.html', 
                         rule_files=rule_files,
                         rules_data=rules_data)

@app.route('/delete_regulation/<filename>')
@login_required
def delete_regulation(filename):
    try:
        # Delete file
        file_path = os.path.join(get_rules_dir(), filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        
        # Remove from processed data
        rules_data = load_rules_data()
        if filename in rules_data:
            del rules_data[filename]
            save_rules_data(rules_data)
        
        flash('تم حذف اللائحة بنجاح', 'success')
    except Exception as e:
        flash(str(e), 'danger')
    
    return redirect(url_for('manage_regulations'))

@app.route('/categories', methods=['GET', 'POST'])
@login_required
def manage_categories():
    ensure_user_dirs()
    
    if request.method == 'POST':
        category_name = request.form['category_name']
        category_dir = os.path.join(get_categories_dir(), category_name)
        
        if os.path.exists(category_dir):
            flash('اسم الفئة موجود مسبقاً', 'danger')
            return redirect(url_for('manage_categories'))
        
        os.makedirs(category_dir)
        flash('تم إنشاء الفئة بنجاح', 'success')
    
    categories = list_subdirs(get_categories_dir())
    return render_template('categories.html', categories=categories)

@app.route('/delete_category/<category_name>')
@login_required
def delete_category(category_name):
    try:
        category_dir = os.path.join(get_categories_dir(), category_name)
        if os.path.exists(category_dir):
            shutil.rmtree(category_dir)
        
        # Delete processed data
        processed_file = get_category_json(category_name)
        if os.path.exists(processed_file):
            os.remove(processed_file)
        
        flash('تم حذف الفئة بنجاح', 'success')
    except Exception as e:
        flash(str(e), 'danger')
    
    return redirect(url_for('manage_categories'))

@app.route('/category_files/<category_name>', methods=['GET', 'POST'])
@login_required
def manage_category_files(category_name):
    ensure_user_dirs()
    category_dir = os.path.join(get_categories_dir(), category_name)
    category_data = load_category_data(category_name)
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('لم يتم اختيار ملف', 'danger')
            return redirect(url_for('manage_category_files', category_name=category_name))
        
        file = request.files['file']
        if file.filename == '':
            flash('لم يتم اختيار ملف', 'danger')
            return redirect(url_for('manage_category_files', category_name=category_name))
        
        if not allowed_file(file.filename):
            flash('نوع الملف غير مسموح به', 'danger')
            return redirect(url_for('manage_category_files', category_name=category_name))
        
        filename = secure_filename(file.filename)
        file_path = os.path.join(category_dir, filename)
        file.save(file_path)
        
        try:
            extracted_text = extract_text_from_file(file_path)
            if not extracted_text:
                raise ValueError("فشل استخراج النص من الملف")
            
            #cleaned_text = remove_pii_from_text(extracted_text)
            category_data[filename] = extracted_text
            save_category_data(category_name, category_data)
            flash('تمت معالجة الملف بنجاح', 'success')
        
        except Exception as e:
            if os.path.exists(file_path):
                os.remove(file_path)
            flash(str(e), 'danger')
    
    files = list_visible_files(category_dir)
    return render_template('category_files.html',
                         category_name=category_name,
                         files=files,
                         category_data=category_data)

@app.route('/delete_category_file/<category_name>/<filename>')
@login_required
def delete_category_file(category_name, filename):
    try:
        file_path = os.path.join(get_categories_dir(), category_name, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        
        category_data = load_category_data(category_name)
        if filename in category_data:
            del category_data[filename]
            save_category_data(category_name, category_data)
        
        flash('تم حذف الملف بنجاح', 'success')
    except Exception as e:
        flash(str(e), 'danger')
    
    return redirect(url_for('manage_category_files', category_name=category_name))

@app.route('/generate_letter', methods=['GET', 'POST'])
@login_required
def generate_letter():
    if request.method == 'POST':
        try:
            # Load form data
            form_data = {
                'date': request.form.get('date', ''),
                'sender': request.form.get('sender', ''),
                'recipient': request.form.get('recipient', ''),
                'institution': request.form.get('institution', ''),
                'goal': request.form.get('goal', ''),
                'category': request.form.get('category', '')
            }

            regulation_file = request.form.get('regulation', '')
            rules_data = load_rules_data()

            if regulation_file and regulation_file in rules_data:
                articles = rules_data[regulation_file]
                ranked_text = rank_rules_with_gemini(articles, form_data['goal'])
                
                # Enhanced parsing logic
                ranked_lines = []
                for line in ranked_text.split('\n'):
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Extract rule text using regex (supports 1) or 1. formats)
                    match = re.match(r'^\d+[\)\.]\s*(.+)$', line)
                    if match:
                        ranked_lines.append(match.group(1).strip())
                    else:
                        ranked_lines.append(line)
                
                session['ranked_lines'] = ranked_lines[:5]  # Only keep top 5
                return render_template('select_rules.html',
                                    ranked_lines=session['ranked_lines'],
                                    form_data=form_data)

            # Continue with generation if no regulation selected
            return _generate_final_letter(form_data, [])

        except Exception as e:
            flash(f'خطأ في معالجة البيانات: {str(e)}', 'danger')
            return redirect(url_for('generate_letter'))

    categories = list_subdirs(get_categories_dir())
    rule_files = list_visible_files(get_rules_dir())
    return render_template('generate_letter.html',
                         categories=categories,
                         rule_files=rule_files,
                         today_date=datetime.now().date())

def _generate_final_letter(form_data, selected_rules):
    try:
        category_text = ""
        if form_data['category']:
            category_data = load_category_data(form_data['category'])
            category_text = "\n".join(category_data.values())

        final_letter = generate_official_statement(
            category_examples=[category_text],
            chosen_rules=selected_rules,
            goal=form_data['goal'],
            date_str=form_data['date'],
            sender=form_data['sender'],
            recipient=form_data['recipient'],
            institution_name=form_data['institution']
        )
        return render_template('letter_result.html', letter=final_letter)
    
    except Exception as e:
        flash(f'خطأ في إنشاء الخطاب: {str(e)}', 'danger')
        return redirect(url_for('generate_letter'))

@app.route('/select_rules', methods=['POST'])
@login_required
def select_rules():
    try:
        selected_indices = [int(i) for i in request.form.getlist('rule_checkbox')]
        selected_rules = [session['ranked_lines'][i] for i in selected_indices]
        return _generate_final_letter(request.form, selected_rules)
    
    except (IndexError, ValueError) as e:
        flash('اختيار غير صالح للمواد الرجاء المحاولة مرة أخرى', 'danger')
        return redirect(url_for('generate_letter'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from functools import wraps
import models
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Context processor to make user available in all templates
@app.context_processor
def inject_user():
    if 'user_id' in session:
        user = models.get_user_by_id(session['user_id'])
        return {'current_user': user}
    return {'current_user': None}

# ============ Public Routes ============

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        # Validation
        if len(name) < 2:
            flash('Name must be at least 2 characters.', 'error')
            return render_template('register.html')
        if '@' not in email or '.' not in email:
            flash('Please enter a valid email.', 'error')
            return render_template('register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('register.html')
        
        user_id = models.create_user(email, password, name)
        if user_id:
            session['user_id'] = user_id
            flash('Welcome to Skill Swap! You have 5 credits to start.', 'success')
            return redirect(url_for('profile'))
        else:
            flash('Email already registered.', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        user = models.get_user_by_email(email)
        if user and models.verify_password(user, password):
            session['user_id'] = user['id']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('index'))

# ============ Dashboard ============

@app.route('/dashboard')
@login_required
def dashboard():
    user = models.get_user_by_id(session['user_id'])
    skills = models.get_user_skills(session['user_id'])
    offers = [s for s in skills if s['type'] == 'offer']
    requests = [s for s in skills if s['type'] == 'request']
    matches = models.find_matches(session['user_id'])
    conversations = models.get_conversations(session['user_id'])
    unread_count = sum(c['unread'] for c in conversations)
    return render_template('dashboard.html', 
                         user=user, 
                         offers=offers, 
                         requests=requests,
                         matches=matches[:5],
                         unread_count=unread_count)

# ============ Profile & Skills ============

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        bio = request.form.get('bio', '').strip()
        
        if len(name) >= 2:
            models.update_user_profile(session['user_id'], name, bio)
            flash('Profile updated!', 'success')
        else:
            flash('Name must be at least 2 characters.', 'error')
    
    user = models.get_user_by_id(session['user_id'])
    skills = models.get_user_skills(session['user_id'])
    offers = [s for s in skills if s['type'] == 'offer']
    requests = [s for s in skills if s['type'] == 'request']
    return render_template('profile.html', user=user, offers=offers, requests=requests)

@app.route('/skill/add', methods=['POST'])
@login_required
def add_skill():
    name = request.form.get('skill_name', '').strip()
    skill_type = request.form.get('skill_type', 'offer')
    description = request.form.get('description', '').strip()
    
    if name:
        models.add_skill(session['user_id'], name, skill_type, description)
        flash(f'Skill "{name}" added!', 'success')
    else:
        flash('Please enter a skill name.', 'error')
    
    return redirect(url_for('profile'))

@app.route('/skill/delete/<int:skill_id>', methods=['POST'])
@login_required
def delete_skill(skill_id):
    models.delete_skill(skill_id, session['user_id'])
    flash('Skill removed.', 'success')
    return redirect(url_for('profile'))

# ============ Matching ============

@app.route('/matches')
@login_required
def matches():
    user_matches = models.find_matches(session['user_id'])
    return render_template('matches.html', matches=user_matches)

# ============ Messaging ============

@app.route('/messages')
@login_required
def messages():
    conversations = models.get_conversations(session['user_id'])
    return render_template('messages.html', conversations=conversations)

@app.route('/messages/<int:user_id>', methods=['GET', 'POST'])
@login_required
def chat(user_id):
    other_user = models.get_user_by_id(user_id)
    if not other_user:
        flash('User not found.', 'error')
        return redirect(url_for('messages'))
    
    if request.method == 'POST':
        content = request.form.get('message', '').strip()
        if content:
            models.send_message(session['user_id'], user_id, content)
    
    chat_messages = models.get_chat_messages(session['user_id'], user_id)
    return render_template('chat.html', other_user=other_user, messages=chat_messages)

# ============ Credits ============

@app.route('/credits')
@login_required
def credits():
    user = models.get_user_by_id(session['user_id'])
    history = models.get_credit_history(session['user_id'])
    return render_template('credits.html', user=user, history=history)

@app.route('/credits/send/<int:to_user_id>', methods=['POST'])
@login_required
def send_credit(to_user_id):
    reason = request.form.get('reason', 'Skill swap')
    
    if models.transfer_credit(session['user_id'], to_user_id, reason):
        flash('Credit sent successfully!', 'success')
    else:
        flash('Not enough credits.', 'error')
    
    return redirect(url_for('chat', user_id=to_user_id))

# ============ Run App ============

if __name__ == '__main__':
    print("🚀 Skill Swap is running!")
    print("📍 Visit: http://127.0.0.1:5000/")
    app.run(debug=True, port=5000)

from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models import User

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            
            if user.is_admin():
                return redirect(url_for('admin.dashboard'))
            elif user.is_teacher():
                return redirect(url_for('teacher.dashboard'))
            else:
                return redirect(url_for('student.dashboard'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('auth/login.html')

@auth.route('/login/api', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if user and user.check_password(password):
        login_user(user)
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'user': {
                'id': user.id,
                'username': user.username,
                'name': user.name,
                'role': user.role,
                'email': user.email
            }
        })
    else:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('您已成功登出', 'info')
    return redirect(url_for('auth.login'))

@auth.route('/logout/api', methods=['POST'])
@login_required
def api_logout():
    logout_user()
    return jsonify({'success': True, 'message': '已登出'})

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        name = request.form.get('name')
        student_id = request.form.get('student_id')
        department = request.form.get('department')
        class_name = request.form.get('class_name')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('auth.register'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(url_for('auth.register'))
        
        if student_id and User.query.filter_by(student_id=student_id).first():
            flash('学号已被注册', 'danger')
            return redirect(url_for('auth.register'))
        
        user = User(
            username=username,
            email=email,
            name=name,
            student_id=student_id,
            department=department,
            class_name=class_name,
            role='student'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html')

@auth.route('/register/api', methods=['POST'])
def api_register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')
    student_id = data.get('student_id')
    department = data.get('department')
    class_name = data.get('class_name')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已存在'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': '邮箱已被注册'}), 400
    
    if student_id and User.query.filter_by(student_id=student_id).first():
        return jsonify({'success': False, 'message': '学号已被注册'}), 400
    
    user = User(
        username=username,
        email=email,
        name=name,
        student_id=student_id,
        department=department,
        class_name=class_name,
        role='student'
    )
    user.set_password(password)
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '注册成功',
        'user': {
            'id': user.id,
            'username': user.username,
            'name': user.name
        }
    }), 201

@auth.route('/profile')
@login_required
def profile():
    return render_template('auth/profile.html', user=current_user)

@auth.route('/profile/update', methods=['POST'])
@login_required
def update_profile():
    user = current_user
    
    user.name = request.form.get('name', user.name)
    user.email = request.form.get('email', user.email)
    user.department = request.form.get('department', user.department)
    user.class_name = request.form.get('class_name', user.class_name)
    
    new_password = request.form.get('new_password')
    if new_password:
        user.set_password(new_password)
    
    db.session.commit()
    flash('个人信息已更新', 'success')
    return redirect(url_for('auth.profile'))

@auth.route('/profile/api', methods=['GET', 'PUT'])
@login_required
def api_profile():
    if request.method == 'GET':
        return jsonify({
            'success': True,
            'user': {
                'id': current_user.id,
                'username': current_user.username,
                'name': current_user.name,
                'email': current_user.email,
                'role': current_user.role,
                'student_id': current_user.student_id,
                'department': current_user.department,
                'class_name': current_user.class_name,
                'created_at': current_user.created_at.isoformat() if current_user.created_at else None,
                'last_login': current_user.last_login.isoformat() if current_user.last_login else None
            }
        })
    
    elif request.method == 'PUT':
        data = request.get_json()
        user = current_user
        
        if 'name' in data:
            user.name = data['name']
        if 'email' in data:
            if data['email'] != user.email and User.query.filter_by(email=data['email']).first():
                return jsonify({'success': False, 'message': '邮箱已被使用'}), 400
            user.email = data['email']
        if 'department' in data:
            user.department = data['department']
        if 'class_name' in data:
            user.class_name = data['class_name']
        
        if 'new_password' in data:
            user.set_password(data['new_password'])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '个人信息已更新'
        })

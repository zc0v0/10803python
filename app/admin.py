from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import User, Course, Exam, CheatingAlert, Grade

admin = Blueprint('admin', __name__)

@admin.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    stats = {
        'total_users': User.query.count(),
        'total_students': User.query.filter_by(role='student').count(),
        'total_teachers': User.query.filter_by(role='teacher').count(),
        'total_courses': Course.query.count(),
        'total_exams': Exam.query.count(),
        'unacknowledged_alerts': CheatingAlert.query.filter_by(
            is_acknowledged=False
        ).count()
    }
    
    recent_users = User.query.order_by(
        User.created_at.desc()
    ).limit(10).all()
    
    recent_alerts = CheatingAlert.query.order_by(
        CheatingAlert.created_at.desc()
    ).limit(10).all()
    
    return render_template(
        'admin/dashboard.html',
        stats=stats,
        recent_users=recent_users,
        recent_alerts=recent_alerts
    )

@admin.route('/users')
@login_required
def users():
    if not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    
    return render_template(
        'admin/users.html',
        users=users
    )

@admin.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.name = request.form.get('name', user.name)
        user.email = request.form.get('email', user.email)
        user.role = request.form.get('role', user.role)
        user.department = request.form.get('department', user.department)
        user.class_name = request.form.get('class_name', user.class_name)
        
        new_password = request.form.get('new_password')
        if new_password:
            user.set_password(new_password)
        
        db.session.commit()
        flash('用户信息已更新', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template(
        'admin/user_form.html',
        user=user
    )

@admin.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    if user_id == current_user.id:
        flash('不能删除自己的账户', 'danger')
        return redirect(url_for('admin.users'))
    
    user = User.query.get_or_404(user_id)
    
    db.session.delete(user)
    db.session.commit()
    
    flash('用户已删除', 'success')
    return redirect(url_for('admin.users'))

@admin.route('/system/status')
@login_required
def system_status():
    if not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    return render_template('admin/system_status.html')

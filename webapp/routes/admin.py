import os
import sys
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from webapp import db
from webapp.models import User, Role, TaskLog

admin = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('需要管理员权限', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


@admin.route('/')
@login_required
@admin_required
def index():
    return render_template('admin/index.html',
                          title='系统管理',
                          active_page='admin')


@admin.route('/users')
@login_required
@admin_required
def users():
    users = User.query.order_by(User.created_at.desc()).all()
    roles = Role.query.all()
    return render_template('admin/users.html',
                          title='用户管理',
                          active_page='admin_users',
                          users=users,
                          roles=roles)


@admin.route('/users/create', methods=['POST'])
@login_required
@admin_required
def create_user():
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    real_name = request.form.get('real_name', '').strip()
    role_id = request.form.get('role_id')
    
    if not username or not password:
        flash('用户名和密码不能为空', 'danger')
        return redirect(url_for('admin.users'))
    
    if User.query.filter_by(username=username).first():
        flash('用户名已存在', 'danger')
        return redirect(url_for('admin.users'))
    
    if email and User.query.filter_by(email=email).first():
        flash('邮箱已被使用', 'danger')
        return redirect(url_for('admin.users'))
    
    user = User(
        username=username,
        email=email,
        real_name=real_name,
        role_id=role_id
    )
    user.set_password(password)
    
    db.session.add(user)
    db.session.commit()
    
    flash(f'用户 {username} 创建成功', 'success')
    return redirect(url_for('admin.users'))


@admin.route('/users/<int:user_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.username == 'admin' and not current_user.username == 'admin':
        flash('无法修改超级管理员', 'danger')
        return redirect(url_for('admin.users'))
    
    email = request.form.get('email', '').strip()
    real_name = request.form.get('real_name', '').strip()
    role_id = request.form.get('role_id')
    is_active = request.form.get('is_active') == 'on'
    new_password = request.form.get('new_password', '')
    
    if email:
        existing = User.query.filter_by(email=email).first()
        if existing and existing.id != user_id:
            flash('邮箱已被其他用户使用', 'danger')
            return redirect(url_for('admin.users'))
        user.email = email
    
    user.real_name = real_name
    user.role_id = role_id
    user.is_active = is_active
    
    if new_password:
        if len(new_password) < 6:
            flash('密码长度至少为6位', 'danger')
            return redirect(url_for('admin.users'))
        user.set_password(new_password)
    
    db.session.commit()
    flash('用户信息更新成功', 'success')
    return redirect(url_for('admin.users'))


@admin.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.username == 'admin':
        flash('无法删除超级管理员', 'danger')
        return redirect(url_for('admin.users'))
    
    username = user.username
    db.session.delete(user)
    db.session.commit()
    
    flash(f'用户 {username} 已删除', 'success')
    return redirect(url_for('admin.users'))


@admin.route('/roles')
@login_required
@admin_required
def roles():
    roles = Role.query.all()
    return render_template('admin/roles.html',
                          title='角色管理',
                          active_page='admin_roles',
                          roles=roles)


@admin.route('/tasks')
@login_required
@admin_required
def tasks():
    task_logs = TaskLog.query.order_by(TaskLog.start_time.desc()).limit(100).all()
    return render_template('admin/tasks.html',
                          title='任务管理',
                          active_page='admin_tasks',
                          task_logs=task_logs)


@admin.route('/tasks/logs')
@login_required
@admin_required
def task_logs_api():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = TaskLog.query.order_by(TaskLog.start_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    logs = []
    for log in pagination.items:
        logs.append({
            'id': log.id,
            'task_name': log.task_name,
            'task_type': log.task_type,
            'status': log.status,
            'start_time': log.start_time.strftime('%Y-%m-%d %H:%M:%S') if log.start_time else None,
            'end_time': log.end_time.strftime('%Y-%m-%d %H:%M:%S') if log.end_time else None,
            'message': log.message,
            'error_message': log.error_message
        })
    
    return jsonify({
        'logs': logs,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@admin.route('/settings')
@login_required
@admin_required
def settings():
    return render_template('admin/settings.html',
                          title='系统设置',
                          active_page='admin_settings')


@admin.route('/data/import', methods=['GET', 'POST'])
@login_required
@admin_required
def data_import():
    if request.method == 'POST':
        try:
            file = request.files.get('file')
            if not file:
                flash('请选择文件', 'danger')
                return redirect(url_for('admin.data_import'))
            
            task_log = TaskLog(
                task_name='数据导入',
                task_type='data_import',
                status='running',
                created_by=current_user.id,
                message=f'开始导入文件: {file.filename}'
            )
            db.session.add(task_log)
            db.session.commit()
            
            import pandas as pd
            
            if file.filename.endswith('.csv'):
                df = pd.read_csv(file)
            elif file.filename.endswith(('.xlsx', '.xls')):
                df = pd.read_excel(file)
            else:
                flash('不支持的文件格式，请上传CSV或Excel文件', 'danger')
                task_log.status = 'failed'
                task_log.error_message = '不支持的文件格式'
                db.session.commit()
                return redirect(url_for('admin.data_import'))
            
            task_log.status = 'completed'
            task_log.end_time = datetime.utcnow()
            task_log.message = f'成功导入 {len(df)} 条记录'
            db.session.commit()
            
            flash(f'数据导入成功，共 {len(df)} 条记录', 'success')
            
        except Exception as e:
            flash(f'数据导入失败: {str(e)}', 'danger')
        
        return redirect(url_for('admin.data_import'))
    
    return render_template('admin/data_import.html',
                          title='数据导入',
                          active_page='admin_data_import')

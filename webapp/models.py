import os
import sys
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from webapp import db, login_manager


class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    permissions = db.Column(db.Integer, default=0)
    
    users = db.relationship('User', backref='role', lazy='dynamic')
    
    PERMISSION_VIEW = 1
    PERMISSION_ANALYZE = 2
    PERMISSION_UPLOAD = 4
    PERMISSION_ADMIN = 8
    
    def __repr__(self):
        return f'<Role {self.name}>'


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    real_name = db.Column(db.String(64))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, permission: int) -> bool:
        if self.role:
            return (self.role.permissions & permission) == permission
        return False
    
    def is_admin(self) -> bool:
        return self.has_permission(Role.PERMISSION_ADMIN)
    
    def __repr__(self):
        return f'<User {self.username}>'


@login_manager.user_loader
def load_user(user_id: str):
    return User.query.get(int(user_id))


class TaskLog(db.Model):
    __tablename__ = 'task_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(128), nullable=False)
    task_type = db.Column(db.String(64))
    status = db.Column(db.String(32), default='pending')
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    message = db.Column(db.Text)
    error_message = db.Column(db.Text)
    
    def __repr__(self):
        return f'<TaskLog {self.task_name} - {self.status}>'


class DataSource(db.Model):
    __tablename__ = 'data_sources'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    source_type = db.Column(db.String(64), nullable=False)
    connection_string = db.Column(db.Text)
    description = db.Column(db.String(512))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_sync = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<DataSource {self.name}>'


def init_default_data():
    admin_role = Role.query.filter_by(name='admin').first()
    if not admin_role:
        admin_role = Role(
            name='admin',
            description='系统管理员，拥有所有权限',
            permissions=Role.PERMISSION_VIEW | Role.PERMISSION_ANALYZE | 
                       Role.PERMISSION_UPLOAD | Role.PERMISSION_ADMIN
        )
        db.session.add(admin_role)
    
    analyst_role = Role.query.filter_by(name='analyst').first()
    if not analyst_role:
        analyst_role = Role(
            name='analyst',
            description='数据分析师，可以查看和分析数据',
            permissions=Role.PERMISSION_VIEW | Role.PERMISSION_ANALYZE
        )
        db.session.add(analyst_role)
    
    viewer_role = Role.query.filter_by(name='viewer').first()
    if not viewer_role:
        viewer_role = Role(
            name='viewer',
            description='数据查看者，仅可查看数据',
            permissions=Role.PERMISSION_VIEW
        )
        db.session.add(viewer_role)
    
    admin_user = User.query.filter_by(username='admin').first()
    if not admin_user:
        admin_user = User(
            username='admin',
            email='admin@snack-sales.com',
            real_name='系统管理员',
            role=admin_role
        )
        admin_user.set_password('admin123')
        db.session.add(admin_user)
    
    db.session.commit()

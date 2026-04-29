import os
import sys
import logging
from typing import Optional, Dict, List, Any, Set
from datetime import datetime
from functools import wraps
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Permission(Enum):
    VIEW = 1
    ANALYZE = 2
    UPLOAD = 4
    ADMIN = 8
    
    @classmethod
    def from_int(cls, value: int) -> Set['Permission']:
        permissions = set()
        for perm in cls:
            if value & perm.value:
                permissions.add(perm)
        return permissions
    
    @classmethod
    def to_int(cls, permissions: Set['Permission']) -> int:
        value = 0
        for perm in permissions:
            value |= perm.value
        return value


class RoleDefinition:
    ROLES = {
        'admin': {
            'name': '系统管理员',
            'description': '拥有系统所有权限',
            'permissions': {Permission.VIEW, Permission.ANALYZE, Permission.UPLOAD, Permission.ADMIN},
            'level': 1
        },
        'analyst': {
            'name': '数据分析师',
            'description': '可以查看和分析数据',
            'permissions': {Permission.VIEW, Permission.ANALYZE},
            'level': 2
        },
        'viewer': {
            'name': '数据查看者',
            'description': '仅可查看数据',
            'permissions': {Permission.VIEW},
            'level': 3
        },
        'guest': {
            'name': '访客',
            'description': '有限访问权限',
            'permissions': set(),
            'level': 4
        }
    }
    
    @classmethod
    def get_role(cls, role_name: str) -> Optional[Dict]:
        return cls.ROLES.get(role_name.lower())
    
    @classmethod
    def get_all_roles(cls) -> Dict[str, Dict]:
        return cls.ROLES.copy()
    
    @classmethod
    def get_permission_value(cls, role_name: str) -> int:
        role = cls.get_role(role_name)
        if role:
            return Permission.to_int(role['permissions'])
        return 0


class PermissionManager:
    def __init__(self, db_session=None):
        self.db_session = db_session
        self._role_cache: Dict[str, int] = {}
        self._initialize_cache()
    
    def _initialize_cache(self):
        """
        初始化权限缓存
        """
        for role_name, role_def in RoleDefinition.ROLES.items():
            self._role_cache[role_name] = Permission.to_int(role_def['permissions'])
    
    def has_permission(self, user_permissions: int, required_permission: Permission) -> bool:
        """
        检查用户是否拥有指定权限
        """
        return (user_permissions & required_permission.value) == required_permission.value
    
    def has_any_permission(self, user_permissions: int, permissions: List[Permission]) -> bool:
        """
        检查用户是否拥有任意一个指定权限
        """
        for perm in permissions:
            if self.has_permission(user_permissions, perm):
                return True
        return False
    
    def has_all_permissions(self, user_permissions: int, permissions: List[Permission]) -> bool:
        """
        检查用户是否拥有所有指定权限
        """
        for perm in permissions:
            if not self.has_permission(user_permissions, perm):
                return False
        return True
    
    def get_user_permissions(self, user_role: str) -> Set[Permission]:
        """
        获取用户的权限集合
        """
        role = RoleDefinition.get_role(user_role)
        if role:
            return role['permissions']
        return set()
    
    def get_user_permission_value(self, user_role: str) -> int:
        """
        获取用户的权限整数值
        """
        if user_role in self._role_cache:
            return self._role_cache[user_role]
        
        role = RoleDefinition.get_role(user_role)
        if role:
            value = Permission.to_int(role['permissions'])
            self._role_cache[user_role] = value
            return value
        return 0
    
    def get_permission_names(self, permissions: int) -> List[str]:
        """
        获取权限名称列表
        """
        permission_set = Permission.from_int(permissions)
        return [perm.name for perm in permission_set]
    
    def can_view(self, user_permissions: int) -> bool:
        """
        检查是否有查看权限
        """
        return self.has_permission(user_permissions, Permission.VIEW)
    
    def can_analyze(self, user_permissions: int) -> bool:
        """
        检查是否有分析权限
        """
        return self.has_permission(user_permissions, Permission.ANALYZE)
    
    def can_upload(self, user_permissions: int) -> bool:
        """
        检查是否有上传权限
        """
        return self.has_permission(user_permissions, Permission.UPLOAD)
    
    def is_admin(self, user_permissions: int) -> bool:
        """
        检查是否是管理员
        """
        return self.has_permission(user_permissions, Permission.ADMIN)
    
    def is_higher_or_equal_level(self, role1: str, role2: str) -> bool:
        """
        检查role1是否比role2级别更高或相等
        级别越小，权限越高 (admin=1, analyst=2, viewer=3, guest=4)
        """
        r1 = RoleDefinition.get_role(role1)
        r2 = RoleDefinition.get_role(role2)
        
        if not r1 or not r2:
            return False
        
        return r1['level'] <= r2['level']
    
    def can_manage_role(self, admin_role: str, target_role: str) -> bool:
        """
        检查管理员是否可以管理目标角色
        只能管理级别低于或等于自己的角色
        """
        return self.is_higher_or_equal_level(admin_role, target_role)
    
    def get_roles_for_assignment(self, admin_role: str) -> List[Dict]:
        """
        获取管理员可以分配的角色列表
        """
        roles = []
        for role_name, role_def in RoleDefinition.ROLES.items():
            if self.can_manage_role(admin_role, role_name):
                roles.append({
                    'name': role_name,
                    'display_name': role_def['name'],
                    'description': role_def['description'],
                    'level': role_def['level']
                })
        
        return sorted(roles, key=lambda x: x['level'])


def permission_required(permission: Permission):
    """
    权限要求装饰器
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask_login import current_user
            from flask import abort
            
            if not current_user.is_authenticated:
                abort(401)
            
            pm = PermissionManager()
            user_permissions = current_user.role.permissions if current_user.role else 0
            
            if not pm.has_permission(user_permissions, permission):
                abort(403)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    """
    管理员要求装饰器
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_login import current_user
        from flask import abort
        
        if not current_user.is_authenticated:
            abort(401)
        
        pm = PermissionManager()
        user_permissions = current_user.role.permissions if current_user.role else 0
        
        if not pm.is_admin(user_permissions):
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function


class AccessLogger:
    def __init__(self, log_file: Optional[str] = None):
        self.log_file = log_file
    
    def log_access(self,
                   user_id: int,
                   username: str,
                   action: str,
                   resource: str,
                   ip_address: str = '',
                   success: bool = True,
                   details: str = ''):
        """
        记录访问日志
        """
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        log_entry = (
            f"[{timestamp}] "
            f"USER: {username}({user_id}) "
            f"ACTION: {action} "
            f"RESOURCE: {resource} "
            f"IP: {ip_address} "
            f"SUCCESS: {success} "
            f"DETAILS: {details}"
        )
        
        logger.info(log_entry)
        
        if self.log_file:
            try:
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(log_entry + '\n')
            except Exception as e:
                logger.error(f"写入访问日志失败: {e}")
    
    def log_login(self, user_id: int, username: str, ip_address: str, success: bool = True):
        """
        记录登录日志
        """
        self.log_access(
            user_id=user_id,
            username=username,
            action='LOGIN',
            resource='SYSTEM',
            ip_address=ip_address,
            success=success
        )
    
    def log_logout(self, user_id: int, username: str, ip_address: str):
        """
        记录登出日志
        """
        self.log_access(
            user_id=user_id,
            username=username,
            action='LOGOUT',
            resource='SYSTEM',
            ip_address=ip_address
        )
    
    def log_data_access(self, user_id: int, username: str, data_type: str, action: str, ip_address: str):
        """
        记录数据访问日志
        """
        self.log_access(
            user_id=user_id,
            username=username,
            action=action,
            resource=f'DATA:{data_type}',
            ip_address=ip_address
        )
    
    def log_admin_action(self, user_id: int, username: str, action: str, target: str, ip_address: str, details: str = ''):
        """
        记录管理员操作日志
        """
        self.log_access(
            user_id=user_id,
            username=username,
            action=f'ADMIN_{action}',
            resource=f'TARGET:{target}',
            ip_address=ip_address,
            details=details
        )

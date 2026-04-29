import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'snack-sales-analytics-secret-key-2024'
    
    HADOOP_NAMENODE_HOST = 'localhost'
    HADOOP_NAMENODE_PORT = 9000
    HDFS_BASE_PATH = '/user/hadoop/snack_sales'
    
    HIVE_HOST = 'localhost'
    HIVE_PORT = 10000
    HIVE_USERNAME = 'hadoop'
    HIVE_PASSWORD = ''
    HIVE_DATABASE = 'snack_sales_db'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///snack_sales.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    
    LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    
    REGIONS = ['华北', '华东', '华南', '西南', '西北', '东北', '华中']
    
    SNACK_CATEGORIES = [
        '膨化食品', '坚果炒货', '糖果巧克力', '饼干糕点',
        '肉干肉脯', '蜜饯果干', '方便食品', '饮料饮品'
    ]
    
    REGION_COORDINATES = {
        '华北': {'lat': 39.9, 'lon': 116.4},
        '华东': {'lat': 31.2, 'lon': 121.5},
        '华南': {'lat': 23.1, 'lon': 113.3},
        '西南': {'lat': 30.6, 'lon': 104.1},
        '西北': {'lat': 34.3, 'lon': 108.9},
        '东北': {'lat': 41.8, 'lon': 123.4},
        '华中': {'lat': 30.6, 'lon': 114.3}
    }

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}

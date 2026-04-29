import os
import sys
from datetime import datetime
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from functools import wraps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.config import Config
from data_storage.hive_query_service import HiveQueryService

api = Blueprint('api', __name__)
config = Config()

_hive_query_service = None

def get_hive_query_service():
    global _hive_query_service
    if _hive_query_service is None:
        _hive_query_service = HiveQueryService(config)
    return _hive_query_service


def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.has_permission(permission):
                return jsonify({'error': '权限不足'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@api.route('/dashboard/stats')
@login_required
def dashboard_stats():
    hive_service = get_hive_query_service()
    stats = hive_service.get_dashboard_stats()
    
    return jsonify(stats)


@api.route('/sales/trend')
@login_required
def sales_trend():
    period = request.args.get('period', 'month')
    hive_service = get_hive_query_service()
    trend_data = hive_service.get_sales_trend(period)
    
    return jsonify(trend_data)


@api.route('/region/sales')
@login_required
def region_sales():
    hive_service = get_hive_query_service()
    region_data = hive_service.get_region_sales()
    
    return jsonify(region_data)


@api.route('/region/category')
@login_required
def region_category():
    region = request.args.get('region')
    hive_service = get_hive_query_service()
    category_data = hive_service.get_region_category_sales(region)
    
    return jsonify(category_data)


@api.route('/user/frequency')
@login_required
def user_frequency():
    hive_service = get_hive_query_service()
    user_data = hive_service.get_user_frequency()
    
    return jsonify(user_data)


@api.route('/product/ranking')
@login_required
def product_ranking():
    top_n = int(request.args.get('top', 10))
    hive_service = get_hive_query_service()
    ranking_data = hive_service.get_product_ranking(top_n)
    
    return jsonify(ranking_data)


@api.route('/forecast/data')
@login_required
def forecast_data():
    hive_service = get_hive_query_service()
    forecast_data_result = hive_service.get_forecast_data()
    
    return jsonify(forecast_data_result)


@api.route('/heatmap/data')
@login_required
def heatmap_data():
    hive_service = get_hive_query_service()
    heatmap_data_result = hive_service.get_heatmap_data()
    
    return jsonify(heatmap_data_result)


@api.route('/realtime/sales')
@login_required
def realtime_sales():
    hive_service = get_hive_query_service()
    realtime_data = hive_service.get_realtime_sales()
    
    return jsonify(realtime_data)

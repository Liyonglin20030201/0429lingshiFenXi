import os
import sys
import json
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from functools import wraps
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.config import Config

api = Blueprint('api', __name__)
config = Config()


def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.has_permission(permission):
                return jsonify({'error': '权限不足'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def generate_mock_sales_data():
    regions = config.REGIONS
    categories = config.SNACK_CATEGORIES
    
    dates = pd.date_range(start='2024-01-01', end='2024-12-31', freq='D')
    
    data = []
    for date in dates:
        for region in regions:
            for category in categories:
                base_volume = np.random.randint(50, 200)
                seasonal_factor = 1 + 0.3 * np.sin(date.month * np.pi / 6)
                regional_factor = {
                    '华东': 1.3,
                    '华南': 1.2,
                    '华北': 1.1,
                    '华中': 1.0,
                    '西南': 0.9,
                    '东北': 0.85,
                    '西北': 0.8
                }.get(region, 1.0)
                
                volume = int(base_volume * seasonal_factor * regional_factor)
                avg_price = np.random.uniform(15, 35)
                sales = volume * avg_price
                
                data.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'year': date.year,
                    'month': date.month,
                    'day': date.day,
                    'region': region,
                    'category': category,
                    'volume': volume,
                    'sales': round(sales, 2),
                    'avg_price': round(avg_price, 2)
                })
    
    return pd.DataFrame(data)


_sales_data_cache = None


def get_sales_data():
    global _sales_data_cache
    if _sales_data_cache is None:
        _sales_data_cache = generate_mock_sales_data()
    return _sales_data_cache


@api.route('/dashboard/stats')
@login_required
def dashboard_stats():
    df = get_sales_data()
    
    total_sales = df['sales'].sum()
    total_orders = df['volume'].sum()
    avg_order_value = df['sales'].sum() / df['volume'].sum() if df['volume'].sum() > 0 else 0
    
    current_month = df[df['month'] == datetime.now().month]
    month_sales = current_month['sales'].sum()
    month_orders = current_month['volume'].sum()
    
    top_regions = df.groupby('region')['sales'].sum().sort_values(ascending=False).head(5)
    top_categories = df.groupby('category')['sales'].sum().sort_values(ascending=False).head(5)
    
    return jsonify({
        'total_sales': round(total_sales, 2),
        'total_orders': int(total_orders),
        'avg_order_value': round(avg_order_value, 2),
        'month_sales': round(month_sales, 2),
        'month_orders': int(month_orders),
        'top_regions': [{'name': k, 'value': round(v, 2)} for k, v in top_regions.items()],
        'top_categories': [{'name': k, 'value': round(v, 2)} for k, v in top_categories.items()]
    })


@api.route('/sales/trend')
@login_required
def sales_trend():
    df = get_sales_data()
    
    period = request.args.get('period', 'month')
    
    if period == 'day':
        daily_sales = df.groupby('date')['sales'].sum().reset_index()
        daily_sales = daily_sales.sort_values('date')
        
        return jsonify({
            'dates': daily_sales['date'].tolist(),
            'sales': [round(x, 2) for x in daily_sales['sales'].tolist()]
        })
    elif period == 'week':
        df['week'] = pd.to_datetime(df['date']).dt.isocalendar().week
        weekly_sales = df.groupby(['year', 'week'])['sales'].sum().reset_index()
        weekly_sales['label'] = weekly_sales.apply(lambda x: f"{x['year']}W{x['week']}", axis=1)
        
        return jsonify({
            'labels': weekly_sales['label'].tolist(),
            'sales': [round(x, 2) for x in weekly_sales['sales'].tolist()]
        })
    else:
        monthly_sales = df.groupby(['year', 'month'])['sales'].sum().reset_index()
        monthly_sales['label'] = monthly_sales.apply(lambda x: f"{x['year']}-{x['month']:02d}", axis=1)
        
        return jsonify({
            'labels': monthly_sales['label'].tolist(),
            'sales': [round(x, 2) for x in monthly_sales['sales'].tolist()]
        })


@api.route('/region/sales')
@login_required
def region_sales():
    df = get_sales_data()
    
    region_sales = df.groupby('region').agg({
        'sales': 'sum',
        'volume': 'sum'
    }).reset_index()
    
    region_sales = region_sales.sort_values('sales', ascending=False)
    
    coordinates = config.REGION_COORDINATES
    
    result = []
    for _, row in region_sales.iterrows():
        coord = coordinates.get(row['region'], {'lat': 30, 'lon': 105})
        result.append({
            'name': row['region'],
            'sales': round(row['sales'], 2),
            'volume': int(row['volume']),
            'lat': coord['lat'],
            'lon': coord['lon']
        })
    
    return jsonify(result)


@api.route('/region/category')
@login_required
def region_category():
    df = get_sales_data()
    
    region = request.args.get('region')
    
    if region:
        df = df[df['region'] == region]
    
    category_sales = df.groupby('category').agg({
        'sales': 'sum',
        'volume': 'sum'
    }).reset_index()
    
    category_sales = category_sales.sort_values('sales', ascending=False)
    
    return jsonify({
        'categories': category_sales['category'].tolist(),
        'sales': [round(x, 2) for x in category_sales['sales'].tolist()],
        'volumes': category_sales['volume'].astype(int).tolist()
    })


@api.route('/user/frequency')
@login_required
def user_frequency():
    mock_data = {
        'frequency_distribution': [
            {'range': '1次', 'count': 1250},
            {'range': '2-5次', 'count': 3200},
            {'range': '6-10次', 'count': 2800},
            {'range': '11-20次', 'count': 1500},
            {'range': '21-50次', 'count': 800},
            {'range': '50次以上', 'count': 250}
        ],
        'user_levels': [
            {'level': '钻石', 'count': 50, 'sales': 1250000},
            {'level': '铂金', 'count': 300, 'sales': 4800000},
            {'level': '黄金', 'count': 1200, 'sales': 12000000},
            {'level': '白银', 'count': 3500, 'sales': 21000000},
            {'level': '普通', 'count': 4950, 'sales': 14850000}
        ],
        'retention_rates': {
            'labels': ['第1月', '第2月', '第3月', '第4月', '第5月', '第6月'],
            'rates': [100, 85, 72, 65, 58, 52]
        }
    }
    
    return jsonify(mock_data)


@api.route('/product/ranking')
@login_required
def product_ranking():
    df = get_sales_data()
    
    top_n = int(request.args.get('top', 10))
    
    category_ranking = df.groupby('category').agg({
        'sales': 'sum',
        'volume': 'sum'
    }).reset_index()
    
    category_ranking = category_ranking.sort_values('sales', ascending=False).head(top_n)
    
    return jsonify({
        'categories': category_ranking['category'].tolist(),
        'sales': [round(x, 2) for x in category_ranking['sales'].tolist()],
        'volumes': category_ranking['volume'].astype(int).tolist()
    })


@api.route('/forecast/data')
@login_required
def forecast_data():
    df = get_sales_data()
    
    monthly_sales = df.groupby(['year', 'month'])['sales'].sum().reset_index()
    monthly_sales['label'] = monthly_sales.apply(lambda x: f"{x['year']}-{x['month']:02d}", axis=1)
    
    actual_sales = monthly_sales['sales'].tolist()
    
    np.random.seed(42)
    forecast_sales = []
    for i, sale in enumerate(actual_sales):
        trend = 1 + (i * 0.01)
        noise = np.random.uniform(0.95, 1.05)
        forecast_sales.append(sale * trend * noise)
    
    future_labels = ['2025-01', '2025-02', '2025-03', '2025-04', '2025-05', '2025-06']
    last_sale = actual_sales[-1]
    future_forecast = []
    for i in range(6):
        seasonal_factor = 1 + 0.15 * np.sin((i + 1) * np.pi / 6)
        future_forecast.append(last_sale * seasonal_factor * (1 + 0.02 * i))
    
    return jsonify({
        'labels': monthly_sales['label'].tolist(),
        'actual_sales': [round(x, 2) for x in actual_sales],
        'forecast_sales': [round(x, 2) for x in forecast_sales],
        'future_labels': future_labels,
        'future_forecast': [round(x, 2) for x in future_forecast]
    })


@api.route('/heatmap/data')
@login_required
def heatmap_data():
    df = get_sales_data()
    
    heatmap_data = []
    coordinates = config.REGION_COORDINATES
    
    region_monthly = df.groupby(['region', 'month']).agg({
        'sales': 'sum',
        'volume': 'sum'
    }).reset_index()
    
    for _, row in region_monthly.iterrows():
        coord = coordinates.get(row['region'], {'lat': 30, 'lon': 105})
        heatmap_data.append({
            'name': row['region'],
            'month': int(row['month']),
            'sales': round(row['sales'], 2),
            'volume': int(row['volume']),
            'lat': coord['lat'],
            'lon': coord['lon']
        })
    
    return jsonify(heatmap_data)


@api.route('/realtime/sales')
@login_required
def realtime_sales():
    now = datetime.now()
    current_hour = now.hour
    
    np.random.seed(current_hour)
    
    hourly_data = []
    for hour in range(24):
        hour_factor = 1
        if 9 <= hour < 12:
            hour_factor = 1.2
        elif 14 <= hour < 18:
            hour_factor = 1.5
        elif 19 <= hour < 22:
            hour_factor = 1.8
        elif hour < 6:
            hour_factor = 0.3
        
        base_sales = np.random.uniform(5000, 15000)
        sales = base_sales * hour_factor
        
        hourly_data.append({
            'hour': f"{hour:02d}:00",
            'sales': round(sales, 2),
            'orders': int(sales / 30)
        })
    
    return jsonify({
        'current_time': now.strftime('%Y-%m-%d %H:%M:%S'),
        'hourly_data': hourly_data,
        'total_today': sum(h['sales'] for h in hourly_data),
        'orders_today': sum(h['orders'] for h in hourly_data)
    })

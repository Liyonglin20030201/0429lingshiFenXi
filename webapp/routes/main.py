import os
import sys
from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

main = Blueprint('main', __name__)


@main.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))


@main.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', 
                          title='销售数据仪表盘',
                          active_page='dashboard')


@main.route('/sales-trend')
@login_required
def sales_trend():
    return render_template('sales_trend.html',
                          title='销售趋势分析',
                          active_page='sales_trend')


@main.route('/region-analysis')
@login_required
def region_analysis():
    return render_template('region_analysis.html',
                          title='区域销售分析',
                          active_page='region_analysis')


@main.route('/user-analysis')
@login_required
def user_analysis():
    return render_template('user_analysis.html',
                          title='用户行为分析',
                          active_page='user_analysis')


@main.route('/product-analysis')
@login_required
def product_analysis():
    return render_template('product_analysis.html',
                          title='产品销售分析',
                          active_page='product_analysis')


@main.route('/forecast')
@login_required
def forecast():
    return render_template('forecast.html',
                          title='销售预测',
                          active_page='forecast')


@main.route('/heatmap')
@login_required
def heatmap():
    return render_template('heatmap.html',
                          title='区域热力图',
                          active_page='heatmap')

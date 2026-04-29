import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config
from data_storage.hive_manager import HiveManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HiveQueryService:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.hive_manager = HiveManager(config)
        self.database = self.config.HIVE_DATABASE
        self._local_data_cache: Dict[str, Any] = {}
        
    def _get_table_name(self, table: str) -> str:
        return f"{self.database}.{table}"
    
    def _check_hive_available(self) -> bool:
        """
        检查Hive是否可用
        """
        try:
            from pyhive import hive
            return True
        except ImportError:
            logger.warning("pyhive未安装，将使用本地缓存模式")
            return False
        except Exception as e:
            logger.warning(f"Hive连接不可用: {e}，将使用本地缓存模式")
            return False
    
    def set_local_cache(self, cache_data: Dict[str, Any]):
        """
        设置本地缓存数据（当Hive不可用时使用）
        """
        self._local_data_cache = cache_data
        logger.info("已设置本地缓存数据")
    
    def get_dashboard_stats(self) -> Dict[str, Any]:
        """
        获取仪表盘统计数据
        """
        if not self._check_hive_available():
            return self._get_cached_dashboard_stats()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            total_sales_query = f"""
                SELECT SUM(total_amount) as total_sales
                FROM {sales_table}
            """
            total_sales_result = self.hive_manager.execute_query(total_sales_query)
            total_sales = total_sales_result[0].get('total_sales', 0) if total_sales_result else 0
            
            total_orders_query = f"""
                SELECT COUNT(DISTINCT order_id) as total_orders
                FROM {sales_table}
            """
            total_orders_result = self.hive_manager.execute_query(total_orders_query)
            total_orders = total_orders_result[0].get('total_orders', 0) if total_orders_result else 0
            
            avg_order_value = total_sales / total_orders if total_orders > 0 else 0
            
            current_month = datetime.now().month
            current_year = datetime.now().year
            
            month_sales_query = f"""
                SELECT SUM(total_amount) as month_sales
                FROM {sales_table}
                WHERE year = {current_year} AND month = {current_month}
            """
            month_sales_result = self.hive_manager.execute_query(month_sales_query)
            month_sales = month_sales_result[0].get('month_sales', 0) if month_sales_result else 0
            
            month_orders_query = f"""
                SELECT COUNT(DISTINCT order_id) as month_orders
                FROM {sales_table}
                WHERE year = {current_year} AND month = {current_month}
            """
            month_orders_result = self.hive_manager.execute_query(month_orders_query)
            month_orders = month_orders_result[0].get('month_orders', 0) if month_orders_result else 0
            
            top_regions_query = f"""
                SELECT 
                    region,
                    SUM(total_amount) as sales
                FROM {sales_table}
                GROUP BY region
                ORDER BY sales DESC
                LIMIT 5
            """
            top_regions = self.hive_manager.execute_query(top_regions_query)
            
            top_categories_query = f"""
                SELECT 
                    category,
                    SUM(total_amount) as sales
                FROM {sales_table}
                GROUP BY category
                ORDER BY sales DESC
                LIMIT 5
            """
            top_categories = self.hive_manager.execute_query(top_categories_query)
            
            return {
                'total_sales': float(total_sales) if total_sales else 0,
                'total_orders': int(total_orders) if total_orders else 0,
                'avg_order_value': float(avg_order_value) if avg_order_value else 0,
                'month_sales': float(month_sales) if month_sales else 0,
                'month_orders': int(month_orders) if month_orders else 0,
                'top_regions': [
                    {'name': r.get('region', ''), 'value': float(r.get('sales', 0))} 
                    for r in top_regions
                ],
                'top_categories': [
                    {'name': c.get('category', ''), 'value': float(c.get('sales', 0))} 
                    for c in top_categories
                ]
            }
            
        except Exception as e:
            logger.error(f"获取仪表盘统计数据失败: {e}")
            return self._get_cached_dashboard_stats()
    
    def _get_cached_dashboard_stats(self) -> Dict[str, Any]:
        """
        获取缓存的仪表盘统计数据
        """
        cached = self._local_data_cache.get('dashboard_stats', {})
        if cached:
            return cached
        
        return {
            'total_sales': 0,
            'total_orders': 0,
            'avg_order_value': 0,
            'month_sales': 0,
            'month_orders': 0,
            'top_regions': [],
            'top_categories': []
        }
    
    def get_sales_trend(self, period: str = 'month') -> Dict[str, Any]:
        """
        获取销售趋势数据
        
        参数:
            period: 'day' - 按日, 'week' - 按周, 'month' - 按月
        """
        if not self._check_hive_available():
            return self._get_cached_sales_trend(period)
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            if period == 'day':
                query = f"""
                    SELECT 
                        order_date as date,
                        SUM(total_amount) as sales
                    FROM {sales_table}
                    GROUP BY order_date
                    ORDER BY order_date
                """
                results = self.hive_manager.execute_query(query)
                return {
                    'dates': [r.get('date', '') for r in results],
                    'sales': [float(r.get('sales', 0)) for r in results]
                }
            
            elif period == 'week':
                query = f"""
                    SELECT 
                        year,
                        WEEKOFYEAR(order_date) as week,
                        CONCAT(year, 'W', WEEKOFYEAR(order_date)) as label,
                        SUM(total_amount) as sales
                    FROM {sales_table}
                    GROUP BY year, WEEKOFYEAR(order_date)
                    ORDER BY year, week
                """
                results = self.hive_manager.execute_query(query)
                return {
                    'labels': [r.get('label', '') for r in results],
                    'sales': [float(r.get('sales', 0)) for r in results]
                }
            
            else:
                query = f"""
                    SELECT 
                        year,
                        month,
                        CONCAT(year, '-', LPAD(month, 2, '0')) as label,
                        SUM(total_amount) as sales
                    FROM {sales_table}
                    GROUP BY year, month
                    ORDER BY year, month
                """
                results = self.hive_manager.execute_query(query)
                return {
                    'labels': [r.get('label', '') for r in results],
                    'sales': [float(r.get('sales', 0)) for r in results]
                }
                
        except Exception as e:
            logger.error(f"获取销售趋势数据失败: {e}")
            return self._get_cached_sales_trend(period)
    
    def _get_cached_sales_trend(self, period: str) -> Dict[str, Any]:
        """
        获取缓存的销售趋势数据
        """
        cached = self._local_data_cache.get('sales_trend', {}).get(period, {})
        if cached:
            return cached
        
        return {
            'labels': [],
            'sales': []
        }
    
    def get_region_sales(self) -> List[Dict[str, Any]]:
        """
        获取区域销售数据
        """
        if not self._check_hive_available():
            return self._get_cached_region_sales()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            query = f"""
                SELECT 
                    region,
                    SUM(total_amount) as sales,
                    SUM(quantity) as volume
                FROM {sales_table}
                GROUP BY region
                ORDER BY sales DESC
            """
            results = self.hive_manager.execute_query(query)
            
            coordinates = self.config.REGION_COORDINATES
            
            return [
                {
                    'name': r.get('region', ''),
                    'sales': float(r.get('sales', 0)),
                    'volume': int(r.get('volume', 0)),
                    'lat': coordinates.get(r.get('region', ''), {}).get('lat', 30),
                    'lon': coordinates.get(r.get('region', ''), {}).get('lon', 105)
                }
                for r in results
            ]
            
        except Exception as e:
            logger.error(f"获取区域销售数据失败: {e}")
            return self._get_cached_region_sales()
    
    def _get_cached_region_sales(self) -> List[Dict[str, Any]]:
        """
        获取缓存的区域销售数据
        """
        cached = self._local_data_cache.get('region_sales', [])
        if cached:
            return cached
        
        return []
    
    def get_region_category_sales(self, region: Optional[str] = None) -> Dict[str, Any]:
        """
        获取区域品类销售数据
        """
        if not self._check_hive_available():
            return self._get_cached_region_category_sales()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            where_clause = f"WHERE region = '{region}'" if region else ""
            
            query = f"""
                SELECT 
                    category,
                    SUM(total_amount) as sales,
                    SUM(quantity) as volume
                FROM {sales_table}
                {where_clause}
                GROUP BY category
                ORDER BY sales DESC
            """
            results = self.hive_manager.execute_query(query)
            
            return {
                'categories': [r.get('category', '') for r in results],
                'sales': [float(r.get('sales', 0)) for r in results],
                'volumes': [int(r.get('volume', 0)) for r in results]
            }
            
        except Exception as e:
            logger.error(f"获取区域品类销售数据失败: {e}")
            return self._get_cached_region_category_sales()
    
    def _get_cached_region_category_sales(self) -> Dict[str, Any]:
        """
        获取缓存的区域品类销售数据
        """
        cached = self._local_data_cache.get('region_category_sales', {})
        if cached:
            return cached
        
        return {
            'categories': [],
            'sales': [],
            'volumes': []
        }
    
    def get_user_frequency(self) -> Dict[str, Any]:
        """
        获取用户购买频次数据
        """
        if not self._check_hive_available():
            return self._get_cached_user_frequency()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            frequency_distribution_query = f"""
                SELECT 
                    CASE 
                        WHEN purchase_count = 1 THEN '1次'
                        WHEN purchase_count BETWEEN 2 AND 5 THEN '2-5次'
                        WHEN purchase_count BETWEEN 6 AND 10 THEN '6-10次'
                        WHEN purchase_count BETWEEN 11 AND 20 THEN '11-20次'
                        WHEN purchase_count BETWEEN 21 AND 50 THEN '21-50次'
                        ELSE '50次以上'
                    END as frequency_range,
                    COUNT(user_id) as count
                FROM (
                    SELECT 
                        user_id,
                        COUNT(DISTINCT order_id) as purchase_count
                    FROM {sales_table}
                    GROUP BY user_id
                ) t
                GROUP BY 
                    CASE 
                        WHEN purchase_count = 1 THEN '1次'
                        WHEN purchase_count BETWEEN 2 AND 5 THEN '2-5次'
                        WHEN purchase_count BETWEEN 6 AND 10 THEN '6-10次'
                        WHEN purchase_count BETWEEN 11 AND 20 THEN '11-20次'
                        WHEN purchase_count BETWEEN 21 AND 50 THEN '21-50次'
                        ELSE '50次以上'
                    END
                ORDER BY MIN(purchase_count)
            """
            frequency_results = self.hive_manager.execute_query(frequency_distribution_query)
            
            user_levels_query = f"""
                SELECT 
                    CASE 
                        WHEN purchase_count >= 50 THEN '钻石'
                        WHEN purchase_count >= 30 THEN '铂金'
                        WHEN purchase_count >= 15 THEN '黄金'
                        WHEN purchase_count >= 5 THEN '白银'
                        ELSE '普通'
                    END as user_level,
                    COUNT(user_id) as count,
                    SUM(total_spent) as sales
                FROM (
                    SELECT 
                        user_id,
                        COUNT(DISTINCT order_id) as purchase_count,
                        SUM(total_amount) as total_spent
                    FROM {sales_table}
                    GROUP BY user_id
                ) t
                GROUP BY 
                    CASE 
                        WHEN purchase_count >= 50 THEN '钻石'
                        WHEN purchase_count >= 30 THEN '铂金'
                        WHEN purchase_count >= 15 THEN '黄金'
                        WHEN purchase_count >= 5 THEN '白银'
                        ELSE '普通'
                    END
            """
            user_levels_results = self.hive_manager.execute_query(user_levels_query)
            
            return {
                'frequency_distribution': [
                    {'range': r.get('frequency_range', ''), 'count': int(r.get('count', 0))}
                    for r in frequency_results
                ],
                'user_levels': [
                    {
                        'level': r.get('user_level', ''),
                        'count': int(r.get('count', 0)),
                        'sales': float(r.get('sales', 0))
                    }
                    for r in user_levels_results
                ],
                'retention_rates': self._get_cached_retention_rates()
            }
            
        except Exception as e:
            logger.error(f"获取用户频次数据失败: {e}")
            return self._get_cached_user_frequency()
    
    def _get_cached_user_frequency(self) -> Dict[str, Any]:
        """
        获取缓存的用户频次数据
        """
        cached = self._local_data_cache.get('user_frequency', {})
        if cached:
            return cached
        
        return {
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
            'retention_rates': self._get_cached_retention_rates()
        }
    
    def _get_cached_retention_rates(self) -> Dict[str, Any]:
        """
        获取缓存的留存率数据
        """
        return {
            'labels': ['第1月', '第2月', '第3月', '第4月', '第5月', '第6月'],
            'rates': [100, 85, 72, 65, 58, 52]
        }
    
    def get_product_ranking(self, top: int = 10) -> Dict[str, Any]:
        """
        获取产品排行数据
        """
        if not self._check_hive_available():
            return self._get_cached_product_ranking()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            query = f"""
                SELECT 
                    category,
                    SUM(total_amount) as sales,
                    SUM(quantity) as volume
                FROM {sales_table}
                GROUP BY category
                ORDER BY sales DESC
                LIMIT {top}
            """
            results = self.hive_manager.execute_query(query)
            
            return {
                'categories': [r.get('category', '') for r in results],
                'sales': [float(r.get('sales', 0)) for r in results],
                'volumes': [int(r.get('volume', 0)) for r in results]
            }
            
        except Exception as e:
            logger.error(f"获取产品排行数据失败: {e}")
            return self._get_cached_product_ranking()
    
    def _get_cached_product_ranking(self) -> Dict[str, Any]:
        """
        获取缓存的产品排行数据
        """
        cached = self._local_data_cache.get('product_ranking', {})
        if cached:
            return cached
        
        return {
            'categories': [],
            'sales': [],
            'volumes': []
        }
    
    def get_forecast_data(self) -> Dict[str, Any]:
        """
        获取预测数据
        """
        if not self._check_hive_available():
            return self._get_cached_forecast_data()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            historical_query = f"""
                SELECT 
                    year,
                    month,
                    CONCAT(year, '-', LPAD(month, 2, '0')) as label,
                    SUM(total_amount) as sales
                FROM {sales_table}
                GROUP BY year, month
                ORDER BY year, month
            """
            historical_results = self.hive_manager.execute_query(historical_query)
            
            labels = [r.get('label', '') for r in historical_results]
            actual_sales = [float(r.get('sales', 0)) for r in historical_results]
            
            forecast_sales = []
            for i, sale in enumerate(actual_sales):
                if i > 0:
                    trend = 1 + (i * 0.01)
                    forecast_sales.append(actual_sales[i-1] * trend)
                else:
                    forecast_sales.append(sale)
            
            future_labels = ['2025-01', '2025-02', '2025-03', '2025-04', '2025-05', '2025-06']
            last_sale = actual_sales[-1] if actual_sales else 0
            
            future_forecast = []
            for i in range(6):
                seasonal_factor = 1 + 0.15 * ((i + 1) % 12) / 12
                future_forecast.append(last_sale * seasonal_factor * (1 + 0.02 * i))
            
            return {
                'labels': labels,
                'actual_sales': [round(s, 2) for s in actual_sales],
                'forecast_sales': [round(s, 2) for s in forecast_sales],
                'future_labels': future_labels,
                'future_forecast': [round(s, 2) for s in future_forecast]
            }
            
        except Exception as e:
            logger.error(f"获取预测数据失败: {e}")
            return self._get_cached_forecast_data()
    
    def _get_cached_forecast_data(self) -> Dict[str, Any]:
        """
        获取缓存的预测数据
        """
        cached = self._local_data_cache.get('forecast_data', {})
        if cached:
            return cached
        
        return {
            'labels': [],
            'actual_sales': [],
            'forecast_sales': [],
            'future_labels': [],
            'future_forecast': []
        }
    
    def get_heatmap_data(self) -> List[Dict[str, Any]]:
        """
        获取热力图数据
        """
        if not self._check_hive_available():
            return self._get_cached_heatmap_data()
        
        try:
            sales_table = self._get_table_name('sales_data')
            coordinates = self.config.REGION_COORDINATES
            
            query = f"""
                SELECT 
                    region,
                    month,
                    SUM(total_amount) as sales,
                    SUM(quantity) as volume
                FROM {sales_table}
                GROUP BY region, month
            """
            results = self.hive_manager.execute_query(query)
            
            heatmap_data = []
            for row in results:
                region = row.get('region', '')
                coord = coordinates.get(region, {'lat': 30, 'lon': 105})
                
                heatmap_data.append({
                    'name': region,
                    'month': int(row.get('month', 0)),
                    'sales': float(row.get('sales', 0)),
                    'volume': int(row.get('volume', 0)),
                    'lat': coord['lat'],
                    'lon': coord['lon']
                })
            
            return heatmap_data
            
        except Exception as e:
            logger.error(f"获取热力图数据失败: {e}")
            return self._get_cached_heatmap_data()
    
    def _get_cached_heatmap_data(self) -> List[Dict[str, Any]]:
        """
        获取缓存的热力图数据
        """
        cached = self._local_data_cache.get('heatmap_data', [])
        if cached:
            return cached
        
        return []
    
    def get_realtime_sales(self) -> Dict[str, Any]:
        """
        获取实时销售数据
        """
        if not self._check_hive_available():
            return self._get_cached_realtime_sales()
        
        try:
            sales_table = self._get_table_name('sales_data')
            
            today = datetime.now().strftime('%Y-%m-%d')
            
            hourly_query = f"""
                SELECT 
                    HOUR(order_time) as hour,
                    SUM(total_amount) as sales,
                    COUNT(DISTINCT order_id) as orders
                FROM {sales_table}
                WHERE order_date = '{today}'
                GROUP BY HOUR(order_time)
                ORDER BY hour
            """
            hourly_results = self.hive_manager.execute_query(hourly_query)
            
            hourly_data = []
            for hour in range(24):
                hour_data = next((r for r in hourly_results if r.get('hour') == hour), None)
                if hour_data:
                    hourly_data.append({
                        'hour': f'{hour:02d}:00',
                        'sales': float(hour_data.get('sales', 0)),
                        'orders': int(hour_data.get('orders', 0))
                    })
                else:
                    hourly_data.append({
                        'hour': f'{hour:02d}:00',
                        'sales': 0,
                        'orders': 0
                    })
            
            total_today = sum(h['sales'] for h in hourly_data)
            orders_today = sum(h['orders'] for h in hourly_data)
            
            return {
                'current_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'hourly_data': hourly_data,
                'total_today': total_today,
                'orders_today': orders_today
            }
            
        except Exception as e:
            logger.error(f"获取实时销售数据失败: {e}")
            return self._get_cached_realtime_sales()
    
    def _get_cached_realtime_sales(self) -> Dict[str, Any]:
        """
        获取缓存的实时销售数据
        """
        cached = self._local_data_cache.get('realtime_sales', {})
        if cached:
            return cached
        
        now = datetime.now()
        hourly_data = []
        for hour in range(24):
            hourly_data.append({
                'hour': f'{hour:02d}:00',
                'sales': 0,
                'orders': 0
            })
        
        return {
            'current_time': now.strftime('%Y-%m-%d %H:%M:%S'),
            'hourly_data': hourly_data,
            'total_today': 0,
            'orders_today': 0
        }

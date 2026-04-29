import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Union

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataCollector:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.data_dir = self.config.DATA_DIR
        os.makedirs(self.data_dir, exist_ok=True)
        
    def generate_sample_sales_data(self, 
                                    start_date: str = '2023-01-01',
                                    end_date: str = '2024-12-31',
                                    num_records: int = 100000,
                                    save_to_file: bool = True) -> pd.DataFrame:
        """
        生成模拟的零食销售数据
        """
        logger.info(f"生成模拟销售数据，从 {start_date} 到 {end_date}")
        
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        date_range = (end - start).days
        
        regions = self.config.REGIONS
        categories = self.config.SNACK_CATEGORIES
        
        data = []
        for _ in range(num_records):
            order_date = start + timedelta(days=np.random.randint(0, date_range))
            region = np.random.choice(regions)
            category = np.random.choice(categories)
            product_name = self._generate_product_name(category)
            user_id = f'U{np.random.randint(1, 10000):06d}'
            quantity = np.random.randint(1, 10)
            unit_price = round(np.random.uniform(5, 50), 2)
            total_amount = round(quantity * unit_price, 2)
            payment_method = np.random.choice(['微信支付', '支付宝', '银行卡', '现金'])
            store_id = f'S{np.random.randint(1, 100):04d}'
            
            data.append({
                'order_id': f'O{datetime.now().strftime("%Y%m%d%H%M%S")}{np.random.randint(1000, 9999)}',
                'order_date': order_date.strftime('%Y-%m-%d'),
                'order_time': f'{np.random.randint(0, 24):02d}:{np.random.randint(0, 60):02d}:{np.random.randint(0, 60):02d}',
                'region': region,
                'category': category,
                'product_name': product_name,
                'user_id': user_id,
                'quantity': quantity,
                'unit_price': unit_price,
                'total_amount': total_amount,
                'payment_method': payment_method,
                'store_id': store_id,
                'year': order_date.year,
                'month': order_date.month,
                'day': order_date.day
            })
        
        df = pd.DataFrame(data)
        
        if save_to_file:
            output_path = os.path.join(self.data_dir, 'sales_data.csv')
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
            logger.info(f"数据已保存到: {output_path}")
        
        return df
    
    def _generate_product_name(self, category: str) -> str:
        """
        根据类别生成产品名称
        """
        product_templates = {
            '膨化食品': ['薯片', '爆米花', '虾条', '锅巴', '玉米片'],
            '坚果炒货': ['开心果', '杏仁', '核桃', '腰果', '夏威夷果'],
            '糖果巧克力': ['巧克力', '硬糖', '软糖', '口香糖', '棒棒糖'],
            '饼干糕点': ['曲奇饼干', '苏打饼干', '夹心饼干', '蛋糕', '面包干'],
            '肉干肉脯': ['牛肉干', '猪肉脯', '鸡肉丝', '鸭脖子', '牛肉粒'],
            '蜜饯果干': ['葡萄干', '芒果干', '草莓干', '山楂片', '枣干'],
            '方便食品': ['方便面', '速食米饭', '螺蛳粉', '酸辣粉', '自热火锅'],
            '饮料饮品': ['碳酸饮料', '果汁', '奶茶', '咖啡', '矿泉水']
        }
        
        products = product_templates.get(category, ['零食'])
        brand = np.random.choice(['乐事', '旺旺', '三只松鼠', '良品铺子', '百草味', '恰恰'])
        return f'{brand}{np.random.choice(products)}'
    
    def read_from_csv(self, file_path: str) -> pd.DataFrame:
        """
        从CSV文件读取数据
        """
        try:
            df = pd.read_csv(file_path, encoding='utf-8-sig')
            logger.info(f"成功读取CSV文件: {file_path}, 共 {len(df)} 条记录")
            return df
        except Exception as e:
            logger.error(f"读取CSV文件失败: {e}")
            raise
    
    def read_from_database(self, connection_string: str, query: str) -> pd.DataFrame:
        """
        从数据库读取数据
        """
        try:
            from sqlalchemy import create_engine
            engine = create_engine(connection_string)
            df = pd.read_sql(query, engine)
            logger.info(f"成功从数据库读取数据, 共 {len(df)} 条记录")
            return df
        except Exception as e:
            logger.error(f"从数据库读取数据失败: {e}")
            raise
    
    def read_from_api(self, api_url: str, headers: Optional[Dict] = None) -> pd.DataFrame:
        """
        从API获取数据
        """
        try:
            import requests
            response = requests.get(api_url, headers=headers or {})
            response.raise_for_status()
            data = response.json()
            df = pd.DataFrame(data)
            logger.info(f"成功从API获取数据, 共 {len(df)} 条记录")
            return df
        except Exception as e:
            logger.error(f"从API获取数据失败: {e}")
            raise
    
    def collect_from_multiple_sources(self, 
                                        csv_files: Optional[List[str]] = None,
                                        database_sources: Optional[List[Dict]] = None,
                                        api_sources: Optional[List[Dict]] = None) -> pd.DataFrame:
        """
        从多个数据源收集数据并合并
        """
        all_data = []
        
        if csv_files:
            for file_path in csv_files:
                df = self.read_from_csv(file_path)
                all_data.append(df)
        
        if database_sources:
            for source in database_sources:
                df = self.read_from_database(
                    source['connection_string'], 
                    source['query']
                )
                all_data.append(df)
        
        if api_sources:
            for source in api_sources:
                df = self.read_from_api(
                    source['url'], 
                    source.get('headers')
                )
                all_data.append(df)
        
        if not all_data:
            logger.warning("没有收集到任何数据")
            return pd.DataFrame()
        
        combined_df = pd.concat(all_data, ignore_index=True)
        logger.info(f"合并所有数据源后共 {len(combined_df)} 条记录")
        
        return combined_df

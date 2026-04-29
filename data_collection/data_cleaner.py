import os
import sys
import logging
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Tuple
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataCleaner:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.data_dir = self.config.DATA_DIR
        
    def clean_sales_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗销售数据的主方法
        """
        logger.info("开始数据清洗...")
        
        initial_count = len(df)
        
        df = self._remove_duplicates(df)
        df = self._handle_missing_values(df)
        df = self._standardize_data_types(df)
        df = self._validate_business_rules(df)
        df = self._add_derived_fields(df)
        df = self._normalize_categories(df)
        
        final_count = len(df)
        removed_count = initial_count - final_count
        
        logger.info(f"数据清洗完成: 初始 {initial_count} 条, 最终 {final_count} 条, 移除 {removed_count} 条")
        
        return df
    
    def _remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        移除重复记录
        """
        if 'order_id' in df.columns:
            duplicates = df.duplicated(subset=['order_id'], keep='first')
            if duplicates.any():
                df = df.drop_duplicates(subset=['order_id'], keep='first')
                logger.info(f"移除重复订单记录: {duplicates.sum()} 条")
        else:
            duplicates = df.duplicated(keep='first')
            if duplicates.any():
                df = df.drop_duplicates(keep='first')
                logger.info(f"移除重复记录: {duplicates.sum()} 条")
        return df
    
    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理缺失值
        """
        critical_columns = ['order_id', 'order_date', 'region', 'category', 
                           'quantity', 'unit_price', 'total_amount']
        
        for col in critical_columns:
            if col in df.columns:
                missing_count = df[col].isna().sum()
                if missing_count > 0:
                    df = df.dropna(subset=[col])
                    logger.info(f"移除 {col} 缺失值记录: {missing_count} 条")
        
        non_critical_columns = ['payment_method', 'store_id', 'user_id']
        for col in non_critical_columns:
            if col in df.columns:
                if df[col].dtype == 'object':
                    df[col] = df[col].fillna('未知')
                else:
                    df[col] = df[col].fillna(0)
        
        return df
    
    def _standardize_data_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        标准化数据类型
        """
        if 'order_date' in df.columns:
            df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')
            invalid_dates = df['order_date'].isna().sum()
            if invalid_dates > 0:
                df = df.dropna(subset=['order_date'])
                logger.info(f"移除无效日期记录: {invalid_dates} 条")
        
        numeric_columns = ['quantity', 'unit_price', 'total_amount', 'year', 'month', 'day']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        string_columns = ['order_id', 'region', 'category', 'product_name', 
                         'user_id', 'payment_method', 'store_id']
        for col in string_columns:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip()
        
        return df
    
    def _validate_business_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        验证业务规则
        """
        if 'quantity' in df.columns:
            invalid_quantity = df[(df['quantity'] <= 0) | (df['quantity'] > 1000)]
            if len(invalid_quantity) > 0:
                df = df[(df['quantity'] > 0) & (df['quantity'] <= 1000)]
                logger.info(f"移除异常数量记录: {len(invalid_quantity)} 条")
        
        if 'unit_price' in df.columns:
            invalid_price = df[(df['unit_price'] <= 0) | (df['unit_price'] > 10000)]
            if len(invalid_price) > 0:
                df = df[(df['unit_price'] > 0) & (df['unit_price'] <= 10000)]
                logger.info(f"移除异常单价记录: {len(invalid_price)} 条")
        
        if 'total_amount' in df.columns and 'quantity' in df.columns and 'unit_price' in df.columns:
            calculated_amount = df['quantity'] * df['unit_price']
            amount_diff = (df['total_amount'] - calculated_amount).abs()
            invalid_amount = df[amount_diff > 0.1]
            if len(invalid_amount) > 0:
                df.loc[amount_diff > 0.1, 'total_amount'] = calculated_amount
                logger.info(f"修正金额不一致记录: {len(invalid_amount)} 条")
        
        if 'order_date' in df.columns:
            min_date = pd.Timestamp('2020-01-01')
            max_date = pd.Timestamp.now()
            invalid_date = df[(df['order_date'] < min_date) | (df['order_date'] > max_date)]
            if len(invalid_date) > 0:
                df = df[(df['order_date'] >= min_date) & (df['order_date'] <= max_date)]
                logger.info(f"移除日期范围外记录: {len(invalid_date)} 条")
        
        return df
    
    def _add_derived_fields(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        添加派生字段
        """
        if 'order_date' in df.columns:
            df['year'] = df['order_date'].dt.year
            df['month'] = df['order_date'].dt.month
            df['day'] = df['order_date'].dt.day
            df['weekday'] = df['order_date'].dt.weekday
            df['quarter'] = df['order_date'].dt.quarter
            df['is_weekend'] = df['weekday'].isin([5, 6]).astype(int)
            
            df['date_str'] = df['order_date'].dt.strftime('%Y-%m-%d')
            df['year_month'] = df['order_date'].dt.strftime('%Y-%m')
        
        if 'quantity' in df.columns and 'unit_price' in df.columns:
            if 'total_amount' not in df.columns:
                df['total_amount'] = df['quantity'] * df['unit_price']
        
        if 'total_amount' in df.columns:
            df['price_segment'] = pd.cut(
                df['total_amount'],
                bins=[0, 50, 100, 200, 500, float('inf')],
                labels=['0-50', '51-100', '101-200', '201-500', '500+']
            )
        
        logger.info("添加派生字段完成")
        return df
    
    def _normalize_categories(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        标准化类别字段
        """
        valid_regions = set(self.config.REGIONS)
        if 'region' in df.columns:
            df['region'] = df['region'].str.strip()
            invalid_regions = df[~df['region'].isin(valid_regions)]
            if len(invalid_regions) > 0:
                df.loc[~df['region'].isin(valid_regions), 'region'] = '其他'
                logger.info(f"标准化区域名称: {len(invalid_regions)} 条记录被标记为'其他'")
        
        valid_categories = set(self.config.SNACK_CATEGORIES)
        if 'category' in df.columns:
            df['category'] = df['category'].str.strip()
            invalid_categories = df[~df['category'].isin(valid_categories)]
            if len(invalid_categories) > 0:
                df.loc[~df['category'].isin(valid_categories), 'category'] = '其他'
                logger.info(f"标准化类别名称: {len(invalid_categories)} 条记录被标记为'其他'")
        
        return df
    
    def generate_cleaning_report(self, original_df: pd.DataFrame, 
                                   cleaned_df: pd.DataFrame) -> Dict:
        """
        生成数据清洗报告
        """
        report = {
            'original_count': len(original_df),
            'cleaned_count': len(cleaned_df),
            'removed_count': len(original_df) - len(cleaned_df),
            'removal_rate': (len(original_df) - len(cleaned_df)) / len(original_df) * 100 if len(original_df) > 0 else 0,
            'columns': list(cleaned_df.columns),
            'missing_values': cleaned_df.isna().sum().to_dict(),
            'data_types': cleaned_df.dtypes.astype(str).to_dict()
        }
        
        if 'region' in cleaned_df.columns:
            report['region_distribution'] = cleaned_df['region'].value_counts().to_dict()
        
        if 'category' in cleaned_df.columns:
            report['category_distribution'] = cleaned_df['category'].value_counts().to_dict()
        
        if 'total_amount' in cleaned_df.columns:
            report['amount_statistics'] = {
                'total': float(cleaned_df['total_amount'].sum()),
                'mean': float(cleaned_df['total_amount'].mean()),
                'min': float(cleaned_df['total_amount'].min()),
                'max': float(cleaned_df['total_amount'].max())
            }
        
        return report
    
    def save_cleaned_data(self, df: pd.DataFrame, 
                          output_path: Optional[str] = None,
                          format: str = 'csv') -> str:
        """
        保存清洗后的数据
        """
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'cleaned_sales_data_{timestamp}.{format}'
            output_path = os.path.join(self.data_dir, filename)
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        if format.lower() == 'csv':
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        elif format.lower() == 'parquet':
            df.to_parquet(output_path, index=False)
        elif format.lower() == 'json':
            df.to_json(output_path, orient='records', lines=True, force_ascii=False)
        
        logger.info(f"清洗后的数据已保存到: {output_path}")
        return output_path

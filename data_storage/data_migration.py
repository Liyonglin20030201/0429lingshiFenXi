import os
import sys
import logging
from typing import Optional, Dict, List
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config
from data_storage.hive_manager import HiveManager
from data_storage.hive_ddl import HiveDDL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataMigration:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.hive_manager = HiveManager(config)
        self.hive_ddl = HiveDDL(config)
        self.hdfs_base_path = self.config.HDFS_BASE_PATH
        
    def initialize_hive_schema(self) -> Dict:
        """
        初始化Hive schema（创建数据库、表和视图）
        """
        result = {
            'success': True,
            'steps': [],
            'errors': []
        }
        
        logger.info("开始初始化Hive Schema...")
        
        try:
            db_ddl = self.hive_ddl.get_create_database_ddl()
            if self.hive_manager.execute_ddl(db_ddl):
                result['steps'].append('创建数据库成功')
            else:
                result['errors'].append('创建数据库失败')
                result['success'] = False
        except Exception as e:
            result['errors'].append(f'创建数据库异常: {e}')
            result['success'] = False
        
        table_ddls = {
            'sales_data': self.hive_ddl.get_create_sales_table_ddl(),
            'sales_data_orc': self.hive_ddl.get_create_sales_orc_table_ddl(),
            'user_info': self.hive_ddl.get_create_user_table_ddl(),
            'product_info': self.hive_ddl.get_create_product_table_ddl(),
            'store_info': self.hive_ddl.get_create_store_table_ddl()
        }
        
        for table_name, ddl in table_ddls.items():
            try:
                if self.hive_manager.execute_ddl(ddl):
                    result['steps'].append(f'创建表 {table_name} 成功')
                else:
                    result['errors'].append(f'创建表 {table_name} 失败')
            except Exception as e:
                result['errors'].append(f'创建表 {table_name} 异常: {e}')
                result['success'] = False
        
        view_ddls = {
            'region_sales_view': self.hive_ddl.get_create_region_sales_view_ddl(),
            'category_sales_view': self.hive_ddl.get_create_category_sales_view_ddl(),
            'user_purchase_view': self.hive_ddl.get_create_user_frequency_view_ddl(),
            'daily_sales_view': self.hive_ddl.get_create_daily_sales_view_ddl()
        }
        
        for view_name, ddl in view_ddls.items():
            try:
                if self.hive_manager.execute_ddl(ddl):
                    result['steps'].append(f'创建视图 {view_name} 成功')
                else:
                    result['errors'].append(f'创建视图 {view_name} 失败')
            except Exception as e:
                result['errors'].append(f'创建视图 {view_name} 异常: {e}')
                result['success'] = False
        
        logger.info(f"Hive Schema初始化完成，成功: {len(result['steps'])}, 失败: {len(result['errors'])}")
        return result
    
    def load_partition_data(self, year: int, month: int, 
                            hdfs_path: Optional[str] = None) -> Dict:
        """
        加载分区数据到销售表
        """
        result = {
            'success': False,
            'year': year,
            'month': month,
            'hdfs_path': hdfs_path,
            'message': ''
        }
        
        if hdfs_path is None:
            hdfs_path = f"{self.hdfs_base_path}/sales_data/year={year}/month={month}/"
        
        table_name = f"{self.config.HIVE_DATABASE}.sales_data"
        partition_spec = {'year': year, 'month': month}
        
        try:
            if self.hive_manager.load_data(hdfs_path, table_name, partition_spec, overwrite=True):
                result['success'] = True
                result['message'] = f"成功加载分区数据: year={year}, month={month}"
                logger.info(result['message'])
            else:
                result['message'] = f"加载分区数据失败: year={year}, month={month}"
        except Exception as e:
            result['message'] = f"加载分区数据异常: {e}"
            logger.error(result['message'])
        
        return result
    
    def migrate_to_orc(self, source_table: str = 'sales_data', 
                        target_table: str = 'sales_data_orc') -> Dict:
        """
        将数据从文本格式迁移到ORC格式
        """
        result = {
            'success': False,
            'source_table': source_table,
            'target_table': target_table,
            'records_migrated': 0,
            'message': ''
        }
        
        database = self.config.HIVE_DATABASE
        source_full = f"{database}.{source_table}"
        target_full = f"{database}.{target_table}"
        
        migrate_query = f"""
INSERT OVERWRITE TABLE {target_full} PARTITION(year, month)
SELECT 
    order_id,
    order_date,
    order_time,
    region,
    category,
    product_name,
    user_id,
    quantity,
    unit_price,
    total_amount,
    payment_method,
    store_id,
    weekday,
    quarter,
    is_weekend,
    price_segment,
    year,
    month
FROM {source_full}
"""
        
        try:
            self.hive_manager.execute_ddl(migrate_query)
            
            count_query = f"SELECT COUNT(*) as cnt FROM {target_full}"
            count_result = self.hive_manager.execute_query(count_query)
            
            if count_result:
                result['records_migrated'] = count_result[0].get('cnt', 0)
            
            result['success'] = True
            result['message'] = f"成功迁移 {result['records_migrated']} 条记录到ORC表"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"迁移到ORC表异常: {e}"
            logger.error(result['message'])
        
        return result
    
    def refresh_views(self) -> Dict:
        """
        刷新视图
        """
        result = {
            'success': True,
            'views': [],
            'errors': []
        }
        
        views = [
            'region_sales_view',
            'category_sales_view',
            'user_purchase_view',
            'daily_sales_view'
        ]
        
        for view in views:
            try:
                self.hive_manager.execute_query(f"SELECT 1 FROM {self.config.HIVE_DATABASE}.{view} LIMIT 1")
                result['views'].append(view)
            except Exception as e:
                result['errors'].append(f"视图 {view} 访问失败: {e}")
                result['success'] = False
        
        logger.info(f"视图刷新完成，成功: {len(result['views'])}, 失败: {len(result['errors'])}")
        return result
    
    def run_full_etl(self, data_dir: Optional[str] = None) -> Dict:
        """
        运行完整的ETL流程
        """
        result = {
            'success': True,
            'start_time': datetime.now().isoformat(),
            'end_time': None,
            'steps': [],
            'errors': [],
            'total_records': 0
        }
        
        logger.info("开始完整ETL流程...")
        
        schema_result = self.initialize_hive_schema()
        if schema_result['success']:
            result['steps'].extend(schema_result['steps'])
        else:
            result['errors'].extend(schema_result['errors'])
            result['success'] = False
        
        refresh_result = self.refresh_views()
        if refresh_result['success']:
            result['steps'].append('视图刷新成功')
        else:
            result['errors'].extend(refresh_result['errors'])
            result['success'] = False
        
        result['end_time'] = datetime.now().isoformat()
        
        logger.info(f"ETL流程完成: {'成功' if result['success'] else '失败'}")
        return result

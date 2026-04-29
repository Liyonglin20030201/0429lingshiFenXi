import os
import sys
import logging
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HiveManager:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.host = self.config.HIVE_HOST
        self.port = self.config.HIVE_PORT
        self.username = self.config.HIVE_USERNAME
        self.password = self.config.HIVE_PASSWORD
        self.database = self.config.HIVE_DATABASE
        self._connection = None
        
    def _get_connection(self):
        """
        获取Hive连接
        """
        try:
            from pyhive import hive
            logger.info(f"连接到Hive: {self.host}:{self.port}")
            return hive.Connection(
                host=self.host,
                port=self.port,
                username=self.username,
                database=self.database,
                auth='NOSASL'
            )
        except ImportError:
            logger.warning("pyhive未安装，使用模拟模式")
            return None
        except Exception as e:
            logger.error(f"Hive连接失败: {e}")
            return None
    
    @contextmanager
    def get_cursor(self):
        """
        获取游标上下文管理器
        """
        conn = self._get_connection()
        cursor = None
        try:
            if conn:
                cursor = conn.cursor()
                yield cursor
            else:
                yield None
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def execute_query(self, query: str, parameters: Optional[tuple] = None) -> List[Dict]:
        """
        执行查询并返回结果
        """
        with self.get_cursor() as cursor:
            if cursor is None:
                logger.warning("Hive连接不可用，无法执行查询")
                return []
            
            try:
                if parameters:
                    cursor.execute(query, parameters)
                else:
                    cursor.execute(query)
                
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                results = []
                
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))
                
                logger.info(f"查询执行成功，返回 {len(results)} 条记录")
                return results
            except Exception as e:
                logger.error(f"查询执行失败: {e}")
                raise
    
    def execute_ddl(self, ddl: str) -> bool:
        """
        执行DDL语句
        """
        with self.get_cursor() as cursor:
            if cursor is None:
                logger.warning("Hive连接不可用，无法执行DDL")
                return False
            
            try:
                cursor.execute(ddl)
                logger.info(f"DDL执行成功: {ddl[:100]}...")
                return True
            except Exception as e:
                logger.error(f"DDL执行失败: {e}")
                return False
    
    def create_database(self, database_name: str) -> bool:
        """
        创建数据库
        """
        ddl = f"CREATE DATABASE IF NOT EXISTS {database_name}"
        logger.info(f"创建数据库: {database_name}")
        return self.execute_ddl(ddl)
    
    def drop_database(self, database_name: str, cascade: bool = False) -> bool:
        """
        删除数据库
        """
        cascade_clause = " CASCADE" if cascade else ""
        ddl = f"DROP DATABASE IF EXISTS {database_name}{cascade_clause}"
        logger.info(f"删除数据库: {database_name}")
        return self.execute_ddl(ddl)
    
    def show_databases(self) -> List[str]:
        """
        显示所有数据库
        """
        results = self.execute_query("SHOW DATABASES")
        return [list(row.values())[0] for row in results]
    
    def show_tables(self, database_name: Optional[str] = None) -> List[str]:
        """
        显示所有表
        """
        db_clause = f"IN {database_name}" if database_name else ""
        results = self.execute_query(f"SHOW TABLES {db_clause}")
        return [list(row.values())[0] for row in results]
    
    def describe_table(self, table_name: str) -> List[Dict]:
        """
        查看表结构
        """
        return self.execute_query(f"DESCRIBE {table_name}")
    
    def load_data(self, hdfs_path: str, table_name: str, 
                  partition_spec: Optional[Dict] = None,
                  overwrite: bool = True) -> bool:
        """
        从HDFS加载数据到表
        """
        overwrite_clause = "OVERWRITE" if overwrite else "INTO"
        
        partition_clause = ""
        if partition_spec:
            partitions = ", ".join([f"{k}='{v}'" for k, v in partition_spec.items()])
            partition_clause = f" PARTITION ({partitions})"
        
        ddl = f"LOAD DATA INPATH '{hdfs_path}' {overwrite_clause} TABLE {table_name}{partition_clause}"
        logger.info(f"加载数据到表 {table_name}: {ddl}")
        
        return self.execute_ddl(ddl)
    
    def repair_table(self, table_name: str) -> bool:
        """
        修复表（发现新分区）
        """
        ddl = f"MSCK REPAIR TABLE {table_name}"
        logger.info(f"修复表: {table_name}")
        return self.execute_ddl(ddl)
    
    def show_partitions(self, table_name: str) -> List[str]:
        """
        显示表的分区
        """
        results = self.execute_query(f"SHOW PARTITIONS {table_name}")
        return [list(row.values())[0] for row in results]
    
    def add_partition(self, table_name: str, partition_spec: Dict, 
                      location: Optional[str] = None) -> bool:
        """
        添加分区
        """
        partitions = ", ".join([f"{k}='{v}'" for k, v in partition_spec.items()])
        location_clause = f" LOCATION '{location}'" if location else ""
        ddl = f"ALTER TABLE {table_name} ADD IF NOT EXISTS PARTITION ({partitions}){location_clause}"
        
        logger.info(f"添加分区到表 {table_name}: {partitions}")
        return self.execute_ddl(ddl)
    
    def drop_partition(self, table_name: str, partition_spec: Dict) -> bool:
        """
        删除分区
        """
        partitions = ", ".join([f"{k}='{v}'" for k, v in partition_spec.items()])
        ddl = f"ALTER TABLE {table_name} DROP IF EXISTS PARTITION ({partitions})"
        
        logger.info(f"删除表 {table_name} 的分区: {partitions}")
        return self.execute_ddl(ddl)
    
    def get_table_stats(self, table_name: str) -> Dict:
        """
        获取表统计信息
        """
        stats = {
            'table_name': table_name,
            'row_count': 0,
            'columns': []
        }
        
        try:
            count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM {table_name}")
            if count_result:
                stats['row_count'] = count_result[0].get('cnt', 0)
            
            describe_result = self.describe_table(table_name)
            stats['columns'] = describe_result
        except Exception as e:
            logger.error(f"获取表统计信息失败: {e}")
        
        return stats

import os
import sys
import logging
from typing import Optional, Dict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HiveDDL:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.database = self.config.HIVE_DATABASE
        self.hdfs_base_path = self.config.HDFS_BASE_PATH
        
    def get_create_database_ddl(self) -> str:
        """
        获取创建数据库的DDL
        """
        ddl = f"""
CREATE DATABASE IF NOT EXISTS {self.database}
COMMENT '零食销售数据仓库'
LOCATION '{self.hdfs_base_path}/warehouse'
WITH DBPROPERTIES (
    'creator'='snack_sales_analytics',
    'created_date'='2024',
    'description'='零食销售大数据分析系统数据仓库'
)
"""
        return ddl.strip()
    
    def get_create_sales_table_ddl(self) -> str:
        """
        获取创建销售主表的DDL（分区表）
        """
        ddl = f"""
CREATE EXTERNAL TABLE IF NOT EXISTS {self.database}.sales_data (
    order_id STRING COMMENT '订单ID',
    order_date DATE COMMENT '订单日期',
    order_time STRING COMMENT '订单时间',
    region STRING COMMENT '区域',
    category STRING COMMENT '商品类别',
    product_name STRING COMMENT '商品名称',
    user_id STRING COMMENT '用户ID',
    quantity INT COMMENT '购买数量',
    unit_price DOUBLE COMMENT '单价',
    total_amount DOUBLE COMMENT '订单总金额',
    payment_method STRING COMMENT '支付方式',
    store_id STRING COMMENT '门店ID',
    weekday INT COMMENT '星期几(0-6)',
    quarter INT COMMENT '季度',
    is_weekend INT COMMENT '是否周末(1=是,0=否)',
    price_segment STRING COMMENT '价格区间'
)
COMMENT '零食销售主数据表'
PARTITIONED BY (
    year INT COMMENT '年份',
    month INT COMMENT '月份'
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '{self.hdfs_base_path}/sales_data'
TBLPROPERTIES (
    'skip.header.line.count'='1',
    'serialization.null.format'='',
    'creator'='snack_sales_analytics'
)
"""
        return ddl.strip()
    
    def get_create_sales_orc_table_ddl(self) -> str:
        """
        获取创建ORC格式销售表的DDL（优化存储）
        """
        ddl = f"""
CREATE EXTERNAL TABLE IF NOT EXISTS {self.database}.sales_data_orc (
    order_id STRING COMMENT '订单ID',
    order_date DATE COMMENT '订单日期',
    order_time STRING COMMENT '订单时间',
    region STRING COMMENT '区域',
    category STRING COMMENT '商品类别',
    product_name STRING COMMENT '商品名称',
    user_id STRING COMMENT '用户ID',
    quantity INT COMMENT '购买数量',
    unit_price DOUBLE COMMENT '单价',
    total_amount DOUBLE COMMENT '订单总金额',
    payment_method STRING COMMENT '支付方式',
    store_id STRING COMMENT '门店ID',
    weekday INT COMMENT '星期几(0-6)',
    quarter INT COMMENT '季度',
    is_weekend INT COMMENT '是否周末(1=是,0=否)',
    price_segment STRING COMMENT '价格区间'
)
COMMENT '零食销售主数据表(ORC格式)'
PARTITIONED BY (
    year INT COMMENT '年份',
    month INT COMMENT '月份'
)
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS ORC
LOCATION '{self.hdfs_base_path}/sales_data_orc'
TBLPROPERTIES (
    'orc.compress'='SNAPPY',
    'creator'='snack_sales_analytics'
)
"""
        return ddl.strip()
    
    def get_create_user_table_ddl(self) -> str:
        """
        获取创建用户表的DDL
        """
        ddl = f"""
CREATE EXTERNAL TABLE IF NOT EXISTS {self.database}.user_info (
    user_id STRING COMMENT '用户ID',
    user_name STRING COMMENT '用户名',
    region STRING COMMENT '所在区域',
    first_order_date DATE COMMENT '首次下单日期',
    last_order_date DATE COMMENT '最后下单日期',
    total_orders INT COMMENT '总订单数',
    total_amount DOUBLE COMMENT '总消费金额',
    avg_order_amount DOUBLE COMMENT '平均订单金额',
    user_level STRING COMMENT '用户等级'
)
COMMENT '用户信息表'
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '{self.hdfs_base_path}/user_info'
TBLPROPERTIES (
    'skip.header.line.count'='1',
    'creator'='snack_sales_analytics'
)
"""
        return ddl.strip()
    
    def get_create_product_table_ddl(self) -> str:
        """
        获取创建商品表的DDL
        """
        ddl = f"""
CREATE EXTERNAL TABLE IF NOT EXISTS {self.database}.product_info (
    product_id STRING COMMENT '商品ID',
    product_name STRING COMMENT '商品名称',
    category STRING COMMENT '商品类别',
    unit_price DOUBLE COMMENT '单价',
    cost_price DOUBLE COMMENT '成本价',
    supplier STRING COMMENT '供应商',
    launch_date DATE COMMENT '上架日期'
)
COMMENT '商品信息表'
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '{self.hdfs_base_path}/product_info'
TBLPROPERTIES (
    'skip.header.line.count'='1',
    'creator'='snack_sales_analytics'
)
"""
        return ddl.strip()
    
    def get_create_store_table_ddl(self) -> str:
        """
        获取创建门店表的DDL
        """
        ddl = f"""
CREATE EXTERNAL TABLE IF NOT EXISTS {self.database}.store_info (
    store_id STRING COMMENT '门店ID',
    store_name STRING COMMENT '门店名称',
    region STRING COMMENT '所在区域',
    address STRING COMMENT '地址',
    manager STRING COMMENT '负责人',
    open_date DATE COMMENT '开业日期',
    store_level STRING COMMENT '门店等级'
)
COMMENT '门店信息表'
ROW FORMAT DELIMITED
FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '{self.hdfs_base_path}/store_info'
TBLPROPERTIES (
    'skip.header.line.count'='1',
    'creator'='snack_sales_analytics'
)
"""
        return ddl.strip()
    
    def get_create_region_sales_view_ddl(self) -> str:
        """
        获取创建区域销售视图的DDL
        """
        ddl = f"""
CREATE VIEW IF NOT EXISTS {self.database}.region_sales_view
COMMENT '区域销售汇总视图'
AS
SELECT 
    region,
    year,
    month,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS total_quantity,
    SUM(total_amount) AS total_sales,
    AVG(total_amount) AS avg_order_value,
    COUNT(DISTINCT user_id) AS customer_count
FROM {self.database}.sales_data
GROUP BY region, year, month
"""
        return ddl.strip()
    
    def get_create_category_sales_view_ddl(self) -> str:
        """
        获取创建类别销售视图的DDL
        """
        ddl = f"""
CREATE VIEW IF NOT EXISTS {self.database}.category_sales_view
COMMENT '类别销售汇总视图'
AS
SELECT 
    category,
    year,
    month,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS total_quantity,
    SUM(total_amount) AS total_sales,
    AVG(unit_price) AS avg_unit_price
FROM {self.database}.sales_data
GROUP BY category, year, month
"""
        return ddl.strip()
    
    def get_create_user_frequency_view_ddl(self) -> str:
        """
        获取创建用户购买频次视图的DDL
        """
        ddl = f"""
CREATE VIEW IF NOT EXISTS {self.database}.user_purchase_view
COMMENT '用户购买频次视图'
AS
SELECT 
    user_id,
    region,
    COUNT(DISTINCT order_id) AS purchase_count,
    SUM(total_amount) AS total_spent,
    AVG(total_amount) AS avg_order_value,
    MIN(order_date) AS first_purchase_date,
    MAX(order_date) AS last_purchase_date,
    DATEDIFF(MAX(order_date), MIN(order_date)) AS customer_days
FROM {self.database}.sales_data
GROUP BY user_id, region
"""
        return ddl.strip()
    
    def get_create_daily_sales_view_ddl(self) -> str:
        """
        获取创建日销售汇总视图的DDL（用于时间序列预测）
        """
        ddl = f"""
CREATE VIEW IF NOT EXISTS {self.database}.daily_sales_view
COMMENT '日销售汇总视图'
AS
SELECT 
    order_date,
    year,
    month,
    weekday,
    is_weekend,
    region,
    COUNT(DISTINCT order_id) AS daily_orders,
    SUM(quantity) AS daily_quantity,
    SUM(total_amount) AS daily_sales
FROM {self.database}.sales_data
GROUP BY order_date, year, month, weekday, is_weekend, region
"""
        return ddl.strip()
    
    def get_all_ddls(self) -> Dict[str, str]:
        """
        获取所有DDL语句
        """
        return {
            'create_database': self.get_create_database_ddl(),
            'create_sales_table': self.get_create_sales_table_ddl(),
            'create_sales_orc_table': self.get_create_sales_orc_table_ddl(),
            'create_user_table': self.get_create_user_table_ddl(),
            'create_product_table': self.get_create_product_table_ddl(),
            'create_store_table': self.get_create_store_table_ddl(),
            'create_region_sales_view': self.get_create_region_sales_view_ddl(),
            'create_category_sales_view': self.get_create_category_sales_view_ddl(),
            'create_user_frequency_view': self.get_create_user_frequency_view_ddl(),
            'create_daily_sales_view': self.get_create_daily_sales_view_ddl()
        }
    
    def save_ddls_to_file(self, output_path: str) -> str:
        """
        保存所有DDL到文件
        """
        ddls = self.get_all_ddls()
        
        sql_content = """
-- =============================================
-- 零食销售大数据分析系统 - Hive DDL脚本
-- 创建时间: 2024年
-- 描述: 创建数据库、表和视图
-- =============================================

"""
        for name, ddl in ddls.items():
            sql_content += f"\n-- {name.upper()}\n"
            sql_content += ddl
            sql_content += ";\n\n"
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(sql_content)
        
        logger.info(f"DDL脚本已保存到: {output_path}")
        return output_path

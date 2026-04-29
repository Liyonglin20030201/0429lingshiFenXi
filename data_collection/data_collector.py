import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Union, Any
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataCollector:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.data_dir = self.config.DATA_DIR
        os.makedirs(self.data_dir, exist_ok=True)
        
    def read_from_mysql(self, 
                        host: str,
                        port: int,
                        database: str,
                        table: str,
                        user: str,
                        password: str,
                        query: Optional[str] = None,
                        columns: Optional[List[str]] = None) -> pd.DataFrame:
        """
        从MySQL数据库读取数据
        
        参数:
            host: MySQL主机地址
            port: MySQL端口
            database: 数据库名
            table: 表名
            user: 用户名
            password: 密码
            query: 自定义SQL查询（可选，默认为SELECT * FROM table）
            columns: 指定要读取的列名列表（可选）
        """
        logger.info(f"从MySQL读取数据: {host}:{port}/{database}.{table}")
        
        try:
            import pymysql
            from sqlalchemy import create_engine
            
            connection_string = f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}"
            engine = create_engine(connection_string)
            
            if query:
                sql_query = query
            elif columns:
                columns_str = ', '.join([f"`{col}`" for col in columns])
                sql_query = f"SELECT {columns_str} FROM `{table}`"
            else:
                sql_query = f"SELECT * FROM `{table}`"
            
            logger.info(f"执行SQL查询: {sql_query[:100]}...")
            
            df = pd.read_sql(sql_query, engine)
            
            logger.info(f"成功从MySQL读取数据: {len(df)} 条记录, {len(df.columns)} 列")
            
            return df
            
        except ImportError as e:
            logger.error(f"缺少数据库连接库: {e}")
            logger.error("请安装: pip install pymysql sqlalchemy")
            raise
        except Exception as e:
            logger.error(f"从MySQL读取数据失败: {e}")
            raise
    
    def read_from_mysql_batch(self,
                               host: str,
                               port: int,
                               database: str,
                               table: str,
                               user: str,
                               password: str,
                               batch_size: int = 10000,
                               id_column: str = 'id',
                               start_id: Optional[int] = None,
                               end_id: Optional[int] = None) -> pd.DataFrame:
        """
        批量从MySQL读取大数据量数据
        
        参数:
            host: MySQL主机地址
            port: MySQL端口
            database: 数据库名
            table: 表名
            user: 用户名
            password: 密码
            batch_size: 每批读取的记录数
            id_column: 用于分批查询的自增ID列名
            start_id: 起始ID（可选）
            end_id: 结束ID（可选）
        """
        logger.info(f"批量从MySQL读取数据: {table}, 批次大小: {batch_size}")
        
        try:
            import pymysql
            from sqlalchemy import create_engine
            
            connection_string = f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}"
            engine = create_engine(connection_string)
            
            if start_id is None:
                min_query = f"SELECT MIN(`{id_column}`) as min_id FROM `{table}`"
                min_result = pd.read_sql(min_query, engine)
                start_id = min_result.iloc[0]['min_id'] if not min_result.empty else 0
            
            if end_id is None:
                max_query = f"SELECT MAX(`{id_column}`) as max_id FROM `{table}`"
                max_result = pd.read_sql(max_query, engine)
                end_id = max_result.iloc[0]['max_id'] if not max_result.empty else 0
            
            all_dfs = []
            current_id = start_id
            
            while current_id <= end_id:
                next_id = min(current_id + batch_size - 1, end_id)
                
                batch_query = f"""
                    SELECT * FROM `{table}` 
                    WHERE `{id_column}` >= {current_id} AND `{id_column}` <= {next_id}
                    ORDER BY `{id_column}`
                """
                
                logger.info(f"读取批次: ID {current_id} - {next_id}")
                
                try:
                    batch_df = pd.read_sql(batch_query, engine)
                    if not batch_df.empty:
                        all_dfs.append(batch_df)
                        logger.info(f"批次读取成功: {len(batch_df)} 条记录")
                except Exception as e:
                    logger.warning(f"批次 {current_id}-{next_id} 读取失败: {e}")
                
                current_id = next_id + 1
            
            if all_dfs:
                result_df = pd.concat(all_dfs, ignore_index=True)
                logger.info(f"批量读取完成: 总计 {len(result_df)} 条记录")
                return result_df
            else:
                logger.warning("未读取到任何数据")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"批量从MySQL读取数据失败: {e}")
            raise
    
    def read_from_rest_api(self,
                            url: str,
                            method: str = 'GET',
                            headers: Optional[Dict[str, str]] = None,
                            params: Optional[Dict[str, Any]] = None,
                            data: Optional[Dict[str, Any]] = None,
                            auth: Optional[tuple] = None,
                            timeout: int = 30,
                            data_path: Optional[str] = None,
                            pagination: bool = False,
                            page_param: str = 'page',
                            page_size_param: str = 'page_size',
                            page_size: int = 100,
                            max_pages: int = 100) -> pd.DataFrame:
        """
        从REST API读取数据
        
        参数:
            url: API地址
            method: HTTP方法 (GET/POST)
            headers: HTTP请求头
            params: URL查询参数
            data: POST请求数据
            auth: 认证信息 (username, password)
            timeout: 请求超时时间（秒）
            data_path: 嵌套数据的JSON路径（如 'data.records'）
            pagination: 是否启用分页
            page_param: 页码参数名
            page_size_param: 每页数量参数名
            page_size: 每页数量
            max_pages: 最大读取页数
        """
        logger.info(f"从REST API读取数据: {method} {url}")
        
        try:
            import requests
            
            headers = headers or {}
            params = params or {}
            data = data or {}
            
            if not pagination:
                if method.upper() == 'GET':
                    response = requests.get(
                        url,
                        headers=headers,
                        params=params,
                        auth=auth,
                        timeout=timeout
                    )
                else:
                    response = requests.post(
                        url,
                        headers=headers,
                        params=params,
                        json=data,
                        auth=auth,
                        timeout=timeout
                    )
                
                response.raise_for_status()
                
                json_data = response.json()
                
                if data_path:
                    for key in data_path.split('.'):
                        if isinstance(json_data, dict):
                            json_data = json_data.get(key, [])
                        elif isinstance(json_data, list) and key.isdigit():
                            idx = int(key)
                            if 0 <= idx < len(json_data):
                                json_data = json_data[idx]
                            else:
                                json_data = []
                        else:
                            json_data = []
                
                if isinstance(json_data, list):
                    df = pd.DataFrame(json_data)
                elif isinstance(json_data, dict):
                    df = pd.DataFrame([json_data])
                else:
                    df = pd.DataFrame()
                
                logger.info(f"成功从API读取数据: {len(df)} 条记录")
                return df
            
            else:
                all_data = []
                current_page = 1
                
                while current_page <= max_pages:
                    page_params = params.copy()
                    page_params[page_param] = current_page
                    page_params[page_size_param] = page_size
                    
                    logger.info(f"读取第 {current_page} 页数据...")
                    
                    try:
                        if method.upper() == 'GET':
                            response = requests.get(
                                url,
                                headers=headers,
                                params=page_params,
                                auth=auth,
                                timeout=timeout
                            )
                        else:
                            response = requests.post(
                                url,
                                headers=headers,
                                params=page_params,
                                json=data,
                                auth=auth,
                                timeout=timeout
                            )
                        
                        response.raise_for_status()
                        json_data = response.json()
                        
                        if data_path:
                            for key in data_path.split('.'):
                                if isinstance(json_data, dict):
                                    json_data = json_data.get(key, [])
                        
                        if isinstance(json_data, list) and len(json_data) > 0:
                            all_data.extend(json_data)
                            logger.info(f"第 {current_page} 页: {len(json_data)} 条记录")
                            
                            if len(json_data) < page_size:
                                logger.info("已到达最后一页")
                                break
                        else:
                            logger.info("该页无数据，停止分页")
                            break
                        
                        current_page += 1
                        
                    except requests.exceptions.RequestException as e:
                        logger.error(f"分页请求失败: {e}")
                        break
                
                if all_data:
                    df = pd.DataFrame(all_data)
                    logger.info(f"分页读取完成: 总计 {len(df)} 条记录")
                    return df
                else:
                    logger.warning("未从API读取到任何数据")
                    return pd.DataFrame()
                    
        except ImportError as e:
            logger.error(f"缺少requests库: {e}")
            logger.error("请安装: pip install requests")
            raise
        except Exception as e:
            logger.error(f"从REST API读取数据失败: {e}")
            raise
    
    def read_from_log_file(self,
                           file_path: str,
                           log_format: str = 'auto',
                           separator: str = None,
                           columns: Optional[List[str]] = None,
                           encoding: str = 'utf-8',
                           skip_lines: int = 0,
                           max_lines: Optional[int] = None,
                           regex_pattern: Optional[str] = None) -> pd.DataFrame:
        """
        从本地日志文件读取数据
        
        参数:
            file_path: 日志文件路径
            log_format: 日志格式 ('auto', 'csv', 'tsv', 'json', 'regex', 'apache', 'nginx')
            separator: 字段分隔符（用于CSV/TSV格式）
            columns: 列名列表
            encoding: 文件编码
            skip_lines: 跳过的行数
            max_lines: 最大读取行数
            regex_pattern: 正则表达式模式（用于regex格式）
        """
        logger.info(f"从日志文件读取数据: {file_path}")
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"日志文件不存在: {file_path}")
        
        file_size = os.path.getsize(file_path)
        logger.info(f"文件大小: {file_size / 1024 / 1024:.2f} MB")
        
        try:
            if log_format == 'auto':
                log_format = self._detect_log_format(file_path, separator)
                logger.info(f"自动检测到的日志格式: {log_format}")
            
            if log_format == 'csv' or log_format == 'tsv':
                sep = separator or (',' if log_format == 'csv' else '\t')
                
                if max_lines:
                    df = pd.read_csv(
                        file_path,
                        sep=sep,
                        names=columns,
                        encoding=encoding,
                        skiprows=skip_lines,
                        nrows=max_lines
                    )
                else:
                    df = pd.read_csv(
                        file_path,
                        sep=sep,
                        names=columns,
                        encoding=encoding,
                        skiprows=skip_lines
                    )
                
                logger.info(f"CSV/TSV格式读取成功: {len(df)} 条记录")
                return df
            
            elif log_format == 'json':
                import json
                
                all_records = []
                lines_read = 0
                
                with open(file_path, 'r', encoding=encoding) as f:
                    for _ in range(skip_lines):
                        next(f, None)
                    
                    for line in f:
                        if max_lines and lines_read >= max_lines:
                            break
                        
                        line = line.strip()
                        if not line:
                            continue
                        
                        try:
                            record = json.loads(line)
                            all_records.append(record)
                            lines_read += 1
                        except json.JSONDecodeError:
                            pass
                
                if all_records:
                    df = pd.DataFrame(all_records)
                    logger.info(f"JSON格式读取成功: {len(df)} 条记录")
                    return df
                else:
                    logger.warning("未解析到任何JSON记录")
                    return pd.DataFrame()
            
            elif log_format == 'regex' and regex_pattern:
                import re
                
                pattern = re.compile(regex_pattern)
                all_records = []
                lines_read = 0
                
                with open(file_path, 'r', encoding=encoding) as f:
                    for _ in range(skip_lines):
                        next(f, None)
                    
                    for line in f:
                        if max_lines and lines_read >= max_lines:
                            break
                        
                        line = line.strip()
                        if not line:
                            continue
                        
                        match = pattern.match(line)
                        if match:
                            all_records.append(match.groupdict())
                            lines_read += 1
                
                if all_records:
                    df = pd.DataFrame(all_records)
                    logger.info(f"正则表达式解析成功: {len(df)} 条记录")
                    return df
                else:
                    logger.warning("正则表达式未匹配到任何记录")
                    return pd.DataFrame()
            
            elif log_format == 'apache':
                return self._parse_apache_log(file_path, encoding, skip_lines, max_lines)
            
            elif log_format == 'nginx':
                return self._parse_nginx_log(file_path, encoding, skip_lines, max_lines)
            
            else:
                logger.warning(f"不支持的日志格式: {log_format}，尝试按纯文本读取")
                return self._read_plain_text_log(file_path, encoding, skip_lines, max_lines)
                
        except Exception as e:
            logger.error(f"从日志文件读取数据失败: {e}")
            raise
    
    def _detect_log_format(self, file_path: str, separator: Optional[str] = None) -> str:
        """
        自动检测日志文件格式
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                first_lines = []
                for _ in range(5):
                    line = f.readline()
                    if line:
                        first_lines.append(line.strip())
            
            if not first_lines:
                return 'csv'
            
            import json
            for line in first_lines:
                if line:
                    try:
                        json.loads(line)
                        return 'json'
                    except json.JSONDecodeError:
                        pass
            
            for line in first_lines:
                if 'GET ' in line or 'POST ' in line or 'HTTP/' in line:
                    if 'nginx' in line.lower():
                        return 'nginx'
                    return 'apache'
            
            if separator:
                return 'csv'
            
            for line in first_lines:
                if ',' in line and '\t' not in line:
                    return 'csv'
                elif '\t' in line:
                    return 'tsv'
            
            return 'csv'
            
        except Exception as e:
            logger.warning(f"自动检测日志格式失败: {e}，默认使用CSV格式")
            return 'csv'
    
    def _parse_apache_log(self,
                          file_path: str,
                          encoding: str,
                          skip_lines: int,
                          max_lines: Optional[int]) -> pd.DataFrame:
        """
        解析Apache访问日志
        """
        import re
        
        pattern = re.compile(
            r'(?P<ip>\S+)\s+'
            r'(?P<identd>\S+)\s+'
            r'(?P<user>\S+)\s+'
            r'\[(?P<datetime>[^\]]+)\]\s+'
            r'"(?P<method>\S+)\s+(?P<path>\S+)\s+(?P<protocol>\S+)"\s+'
            r'(?P<status>\d+)\s+'
            r'(?P<size>\S+)\s+'
            r'"(?P<referrer>[^"]*)"\s+'
            r'"(?P<user_agent>[^"]*)"'
        )
        
        all_records = []
        lines_read = 0
        
        with open(file_path, 'r', encoding=encoding) as f:
            for _ in range(skip_lines):
                next(f, None)
            
            for line in f:
                if max_lines and lines_read >= max_lines:
                    break
                
                line = line.strip()
                if not line:
                    continue
                
                match = pattern.match(line)
                if match:
                    record = match.groupdict()
                    all_records.append(record)
                    lines_read += 1
        
        if all_records:
            df = pd.DataFrame(all_records)
            logger.info(f"Apache日志解析成功: {len(df)} 条记录")
            return df
        else:
            return pd.DataFrame()
    
    def _parse_nginx_log(self,
                         file_path: str,
                         encoding: str,
                         skip_lines: int,
                         max_lines: Optional[int]) -> pd.DataFrame:
        """
        解析Nginx访问日志
        """
        import re
        
        pattern = re.compile(
            r'(?P<ip>\S+)\s+'
            r'(?P<identd>\S+)\s+'
            r'(?P<user>\S+)\s+'
            r'\[(?P<datetime>[^\]]+)\]\s+'
            r'"(?P<method>\S+)\s+(?P<path>\S+)\s+(?P<protocol>\S+)"\s+'
            r'(?P<status>\d+)\s+'
            r'(?P<size>\S+)\s+'
            r'"(?P<referrer>[^"]*)"\s+'
            r'"(?P<user_agent>[^"]*)"\s+'
            r'(?P<forwarded_for>\S+)'
        )
        
        all_records = []
        lines_read = 0
        
        with open(file_path, 'r', encoding=encoding) as f:
            for _ in range(skip_lines):
                next(f, None)
            
            for line in f:
                if max_lines and lines_read >= max_lines:
                    break
                
                line = line.strip()
                if not line:
                    continue
                
                match = pattern.match(line)
                if match:
                    record = match.groupdict()
                    all_records.append(record)
                    lines_read += 1
        
        if all_records:
            df = pd.DataFrame(all_records)
            logger.info(f"Nginx日志解析成功: {len(df)} 条记录")
            return df
        else:
            return pd.DataFrame()
    
    def _read_plain_text_log(self,
                             file_path: str,
                             encoding: str,
                             skip_lines: int,
                             max_lines: Optional[int]) -> pd.DataFrame:
        """
        读取纯文本日志
        """
        all_lines = []
        lines_read = 0
        
        with open(file_path, 'r', encoding=encoding) as f:
            for _ in range(skip_lines):
                next(f, None)
            
            for line in f:
                if max_lines and lines_read >= max_lines:
                    break
                
                line = line.strip()
                if line:
                    all_lines.append({'line': line, 'line_number': skip_lines + lines_read + 1})
                    lines_read += 1
        
        if all_lines:
            df = pd.DataFrame(all_lines)
            logger.info(f"纯文本读取成功: {len(df)} 条记录")
            return df
        else:
            return pd.DataFrame()
    
    def read_from_multiple_sources(self,
                                    sources: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        从多个数据源读取数据并合并
        
        参数:
            sources: 数据源配置列表，每个元素包含:
                - type: 数据源类型 ('mysql', 'api', 'log', 'csv')
                - config: 该类型的配置参数
        """
        all_dfs = []
        
        for source in sources:
            source_type = source.get('type')
            config = source.get('config', {})
            
            logger.info(f"读取数据源: {source_type}")
            
            try:
                if source_type == 'mysql':
                    df = self.read_from_mysql(**config)
                elif source_type == 'api':
                    df = self.read_from_rest_api(**config)
                elif source_type == 'log':
                    df = self.read_from_log_file(**config)
                elif source_type == 'csv':
                    file_path = config.get('file_path')
                    if file_path:
                        df = self.read_from_csv(file_path)
                    else:
                        logger.warning("CSV数据源缺少file_path配置")
                        continue
                else:
                    logger.warning(f"不支持的数据源类型: {source_type}")
                    continue
                
                if not df.empty:
                    df['_source_type'] = source_type
                    df['_source_time'] = datetime.now().isoformat()
                    all_dfs.append(df)
                    logger.info(f"数据源 {source_type} 读取成功: {len(df)} 条记录")
                else:
                    logger.warning(f"数据源 {source_type} 未读取到数据")
                    
            except Exception as e:
                logger.error(f"读取数据源 {source_type} 失败: {e}")
                continue
        
        if all_dfs:
            result_df = pd.concat(all_dfs, ignore_index=True)
            logger.info(f"多源数据合并完成: 总计 {len(result_df)} 条记录")
            return result_df
        else:
            logger.warning("所有数据源均未读取到数据")
            return pd.DataFrame()
    
    def read_from_csv(self, file_path: str, encoding: str = 'utf-8-sig') -> pd.DataFrame:
        """
        从CSV文件读取数据
        """
        try:
            df = pd.read_csv(file_path, encoding=encoding)
            logger.info(f"成功读取CSV文件: {file_path}, 共 {len(df)} 条记录")
            return df
        except Exception as e:
            logger.error(f"读取CSV文件失败: {e}")
            raise
    
    def read_from_excel(self, file_path: str, sheet_name: Optional[str] = None) -> pd.DataFrame:
        """
        从Excel文件读取数据
        """
        try:
            if sheet_name:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
            else:
                df = pd.read_excel(file_path)
            logger.info(f"成功读取Excel文件: {file_path}, 共 {len(df)} 条记录")
            return df
        except Exception as e:
            logger.error(f"读取Excel文件失败: {e}")
            raise
    
    def save_data(self, df: pd.DataFrame, output_path: str, format: str = 'csv') -> str:
        """
        保存数据到文件
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        if format.lower() == 'csv':
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        elif format.lower() == 'parquet':
            df.to_parquet(output_path, index=False)
        elif format.lower() == 'json':
            df.to_json(output_path, orient='records', lines=True, force_ascii=False)
        elif format.lower() == 'excel':
            df.to_excel(output_path, index=False)
        
        logger.info(f"数据已保存到: {output_path}")
        return output_path

import os
import sys
import logging
import subprocess
import shutil
from datetime import datetime
from typing import Optional, Dict, List
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataLoader:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.hadoop_namenode = self.config.HADOOP_NAMENODE_HOST
        self.hadoop_port = self.config.HADOOP_NAMENODE_PORT
        self.hdfs_base_path = self.config.HDFS_BASE_PATH
        
    def _run_hadoop_command(self, args: List[str]) -> tuple:
        """
        运行Hadoop命令
        """
        cmd = ['hadoop'] + args
        logger.info(f"执行Hadoop命令: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                shell=True
            )
            return result.returncode, result.stdout, result.stderr
        except FileNotFoundError:
            logger.warning("Hadoop命令未找到，运行在本地模式")
            return -1, "", "Hadoop not installed"
    
    def check_hdfs_connection(self) -> bool:
        """
        检查HDFS连接
        """
        returncode, stdout, stderr = self._run_hadoop_command(['fs', '-ls', '/'])
        
        if returncode == 0:
            logger.info("HDFS连接成功")
            return True
        else:
            logger.warning(f"HDFS连接失败，将使用本地存储模式: {stderr}")
            return False
    
    def create_hdfs_directory(self, hdfs_path: str) -> bool:
        """
        在HDFS上创建目录
        """
        returncode, stdout, stderr = self._run_hadoop_command(['fs', '-mkdir', '-p', hdfs_path])
        
        if returncode == 0:
            logger.info(f"HDFS目录创建成功: {hdfs_path}")
            return True
        else:
            logger.warning(f"HDFS目录创建失败: {stderr}")
            return False
    
    def upload_to_hdfs(self, local_path: str, hdfs_path: str, 
                       overwrite: bool = True) -> bool:
        """
        上传文件到HDFS
        """
        if not os.path.exists(local_path):
            logger.error(f"本地文件不存在: {local_path}")
            return False
        
        if overwrite:
            cmd_args = ['fs', '-put', '-f', local_path, hdfs_path]
        else:
            cmd_args = ['fs', '-put', local_path, hdfs_path]
        
        returncode, stdout, stderr = self._run_hadoop_command(cmd_args)
        
        if returncode == 0:
            logger.info(f"文件上传成功: {local_path} -> {hdfs_path}")
            return True
        else:
            logger.warning(f"文件上传失败，保存到本地: {stderr}")
            return False
    
    def load_sales_data(self, df: pd.DataFrame, 
                        data_type: str = 'sales',
                        partition_key: Optional[str] = None,
                        local_fallback: bool = True) -> Dict:
        """
        加载销售数据到HDFS
        """
        result = {
            'success': False,
            'hdfs_path': None,
            'local_path': None,
            'records_count': len(df),
            'message': ''
        }
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        temp_dir = os.path.join(self.config.DATA_DIR, 'temp_upload')
        os.makedirs(temp_dir, exist_ok=True)
        
        if partition_key and partition_key in df.columns:
            partitions = df[partition_key].unique()
            uploaded_paths = []
            
            for partition_value in partitions:
                partition_df = df[df[partition_key] == partition_value]
                
                partition_filename = f'{data_type}_{partition_key}_{partition_value}_{timestamp}.csv'
                local_temp_path = os.path.join(temp_dir, partition_filename)
                partition_df.to_csv(local_temp_path, index=False, encoding='utf-8-sig')
                
                hdfs_partition_path = f"{self.hdfs_base_path}/{data_type}/{partition_key}={partition_value}/{partition_filename}"
                
                if self.upload_to_hdfs(local_temp_path, hdfs_partition_path):
                    uploaded_paths.append(hdfs_partition_path)
                    result['success'] = True
                else:
                    if local_fallback:
                        local_save_path = os.path.join(self.config.DATA_DIR, partition_filename)
                        shutil.move(local_temp_path, local_save_path)
                        uploaded_paths.append(local_save_path)
                        result['local_path'] = local_save_path
                        result['success'] = True
                
                os.remove(local_temp_path) if os.path.exists(local_temp_path) else None
            
            result['hdfs_path'] = f"{self.hdfs_base_path}/{data_type}/"
            result['message'] = f"成功上传 {len(uploaded_paths)} 个分区文件"
        else:
            filename = f'{data_type}_{timestamp}.csv'
            local_temp_path = os.path.join(temp_dir, filename)
            df.to_csv(local_temp_path, index=False, encoding='utf-8-sig')
            
            hdfs_path = f"{self.hdfs_base_path}/{data_type}/{filename}"
            
            if self.upload_to_hdfs(local_temp_path, hdfs_path):
                result['hdfs_path'] = hdfs_path
                result['success'] = True
                result['message'] = f"文件上传到HDFS: {hdfs_path}"
            else:
                if local_fallback:
                    local_save_path = os.path.join(self.config.DATA_DIR, filename)
                    shutil.move(local_temp_path, local_save_path)
                    result['local_path'] = local_save_path
                    result['success'] = True
                    result['message'] = f"HDFS不可用，保存到本地: {local_save_path}"
            
            if os.path.exists(local_temp_path) and not os.path.samefile(local_temp_path, result.get('local_path', '')):
                os.remove(local_temp_path)
        
        return result
    
    def load_by_date_partition(self, df: pd.DataFrame, 
                                date_column: str = 'order_date',
                                data_type: str = 'sales') -> Dict:
        """
        按日期分区加载数据
        """
        if date_column not in df.columns:
            return {
                'success': False,
                'message': f"日期列 {date_column} 不存在"
            }
        
        df['year'] = df[date_column].dt.year
        df['month'] = df[date_column].dt.month
        df['day'] = df[date_column].dt.day
        
        result = {
            'success': True,
            'partitions': [],
            'total_records': len(df)
        }
        
        for (year, month), group in df.groupby(['year', 'month']):
            partition_name = f"year={year}/month={month}"
            hdfs_partition_path = f"{self.hdfs_base_path}/{data_type}/{partition_name}/"
            
            self.create_hdfs_directory(hdfs_partition_path)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'sales_{year}_{month}_{timestamp}.csv'
            
            temp_dir = os.path.join(self.config.DATA_DIR, 'temp_upload')
            os.makedirs(temp_dir, exist_ok=True)
            local_temp_path = os.path.join(temp_dir, filename)
            
            group.to_csv(local_temp_path, index=False, encoding='utf-8-sig')
            
            full_hdfs_path = hdfs_partition_path + filename
            if self.upload_to_hdfs(local_temp_path, full_hdfs_path):
                result['partitions'].append({
                    'partition': partition_name,
                    'hdfs_path': full_hdfs_path,
                    'records': len(group)
                })
            
            os.remove(local_temp_path) if os.path.exists(local_temp_path) else None
        
        result['message'] = f"成功加载 {len(result['partitions'])} 个分区"
        return result
    
    def list_hdfs_files(self, hdfs_path: Optional[str] = None) -> List[Dict]:
        """
        列出HDFS目录下的文件
        """
        path = hdfs_path or self.hdfs_base_path
        
        returncode, stdout, stderr = self._run_hadoop_command(['fs', '-ls', path])
        
        if returncode != 0:
            logger.warning(f"无法列出HDFS文件: {stderr}")
            return []
        
        files = []
        for line in stdout.strip().split('\n')[1:]:
            if line:
                parts = line.split()
                if len(parts) >= 8:
                    files.append({
                        'permissions': parts[0],
                        'replication': parts[1],
                        'owner': parts[2],
                        'group': parts[3],
                        'size': parts[4],
                        'modified_date': parts[5],
                        'modified_time': parts[6],
                        'path': parts[7]
                    })
        
        return files
    
    def get_hdfs_file_content(self, hdfs_path: str, 
                               limit_lines: int = 100) -> str:
        """
        获取HDFS文件内容（前N行）
        """
        returncode, stdout, stderr = self._run_hadoop_command(
            ['fs', '-head', hdfs_path]
        )
        
        if returncode != 0:
            logger.error(f"无法读取HDFS文件: {stderr}")
            return ""
        
        lines = stdout.split('\n')[:limit_lines]
        return '\n'.join(lines)

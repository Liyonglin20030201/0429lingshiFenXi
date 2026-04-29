import os
import sys
import subprocess
import logging
from typing import Optional, Dict, List
from datetime import datetime
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MRRunner:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.mr_dir = os.path.dirname(os.path.abspath(__file__))
        self.hdfs_base_path = self.config.HDFS_BASE_PATH
        
    def _run_hadoop_streaming(self, 
                               mapper_path: str,
                               reducer_path: str,
                               input_path: str,
                               output_path: str,
                               job_name: Optional[str] = None) -> Dict:
        """
        运行Hadoop Streaming任务
        """
        result = {
            'success': False,
            'job_name': job_name,
            'input_path': input_path,
            'output_path': output_path,
            'start_time': datetime.now().isoformat(),
            'end_time': None,
            'message': ''
        }
        
        if not os.path.exists(mapper_path):
            result['message'] = f"Mapper脚本不存在: {mapper_path}"
            logger.error(result['message'])
            return result
        
        if not os.path.exists(reducer_path):
            result['message'] = f"Reducer脚本不存在: {reducer_path}"
            logger.error(result['message'])
            return result
        
        cmd = [
            'hadoop', 'jar', '/usr/local/hadoop/share/hadoop/tools/lib/hadoop-streaming-*.jar',
            '-files', f"{mapper_path},{reducer_path}",
            '-mapper', f"python3 {os.path.basename(mapper_path)}",
            '-reducer', f"python3 {os.path.basename(reducer_path)}",
            '-input', input_path,
            '-output', output_path
        ]
        
        if job_name:
            cmd.extend(['-D', f"mapreduce.job.name={job_name}"])
        
        logger.info(f"执行Hadoop Streaming任务: {' '.join(cmd)}")
        
        try:
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                shell=True
            )
            
            result['end_time'] = datetime.now().isoformat()
            
            if process.returncode == 0:
                result['success'] = True
                result['message'] = f"任务执行成功: {job_name}"
                logger.info(result['message'])
            else:
                result['message'] = f"任务执行失败: {process.stderr}"
                logger.error(result['message'])
                
        except FileNotFoundError:
            result['end_time'] = datetime.now().isoformat()
            result['message'] = "Hadoop命令未找到，请确保Hadoop已安装"
            logger.warning(result['message'])
            result['success'] = self._run_local_mode(mapper_path, reducer_path, input_path, output_path)
            result['message'] = "Hadoop不可用，已切换到本地模式运行"
        
        return result
    
    def _run_local_mode(self, 
                        mapper_path: str,
                        reducer_path: str,
                        input_path: str,
                        output_path: str) -> bool:
        """
        本地模式运行MapReduce（用于测试）
        """
        logger.info(f"本地模式运行: mapper={mapper_path}, reducer={reducer_path}")
        
        try:
            if os.path.isfile(input_path):
                input_files = [input_path]
            elif os.path.isdir(input_path):
                input_files = [os.path.join(input_path, f) for f in os.listdir(input_path) 
                              if f.endswith('.csv') or f.endswith('.txt')]
            else:
                logger.error(f"输入路径不存在: {input_path}")
                return False
            
            if not input_files:
                logger.error(f"未找到输入文件: {input_path}")
                return False
            
            all_output = ""
            for input_file in input_files:
                with open(input_file, 'r', encoding='utf-8') as f:
                    data = f.read()
                
                mapper_process = subprocess.Popen(
                    ['python3', mapper_path],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                mapper_out, mapper_err = mapper_process.communicate(input=data.encode('utf-8'))
                
                if mapper_process.returncode != 0:
                    logger.error(f"Mapper执行错误: {mapper_err.decode('utf-8')}")
                    continue
                
                sorted_lines = sorted(mapper_out.decode('utf-8').split('\n'))
                sorted_data = '\n'.join(sorted_lines)
                
                reducer_process = subprocess.Popen(
                    ['python3', reducer_path],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                reducer_out, reducer_err = reducer_process.communicate(input=sorted_data.encode('utf-8'))
                
                if reducer_process.returncode == 0:
                    all_output += reducer_out.decode('utf-8')
                else:
                    logger.error(f"Reducer执行错误: {reducer_err.decode('utf-8')}")
            
            if all_output:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(all_output)
                logger.info(f"本地模式输出已保存到: {output_path}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"本地模式运行失败: {e}")
            return False
    
    def run_sales_amount_analysis(self, 
                                   input_path: str,
                                   output_path: Optional[str] = None) -> Dict:
        """
        运行销售额统计分析
        """
        mapper_path = os.path.join(self.mr_dir, 'sales_amount_mapper.py')
        reducer_path = os.path.join(self.mr_dir, 'sales_amount_reducer.py')
        
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.hdfs_base_path}/mr_output/sales_amount_{timestamp}"
        
        return self._run_hadoop_streaming(
            mapper_path=mapper_path,
            reducer_path=reducer_path,
            input_path=input_path,
            output_path=output_path,
            job_name='SalesAmountAnalysis'
        )
    
    def run_region_sales_analysis(self,
                                   input_path: str,
                                   output_path: Optional[str] = None) -> Dict:
        """
        运行区域销量排行分析
        """
        mapper_path = os.path.join(self.mr_dir, 'region_sales_mapper.py')
        reducer_path = os.path.join(self.mr_dir, 'region_sales_reducer.py')
        
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.hdfs_base_path}/mr_output/region_sales_{timestamp}"
        
        return self._run_hadoop_streaming(
            mapper_path=mapper_path,
            reducer_path=reducer_path,
            input_path=input_path,
            output_path=output_path,
            job_name='RegionSalesAnalysis'
        )
    
    def run_user_frequency_analysis(self,
                                     input_path: str,
                                     output_path: Optional[str] = None) -> Dict:
        """
        运行用户购买频次分析
        """
        mapper_path = os.path.join(self.mr_dir, 'user_frequency_mapper.py')
        reducer_path = os.path.join(self.mr_dir, 'user_frequency_reducer.py')
        
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.hdfs_base_path}/mr_output/user_frequency_{timestamp}"
        
        return self._run_hadoop_streaming(
            mapper_path=mapper_path,
            reducer_path=reducer_path,
            input_path=input_path,
            output_path=output_path,
            job_name='UserFrequencyAnalysis'
        )
    
    def run_all_analysis(self, input_path: str) -> Dict:
        """
        运行所有分析任务
        """
        results = {
            'success': True,
            'tasks': [],
            'start_time': datetime.now().isoformat(),
            'end_time': None
        }
        
        logger.info("开始运行所有MapReduce分析任务...")
        
        tasks = [
            ('销售额统计', self.run_sales_amount_analysis),
            ('区域销量排行', self.run_region_sales_analysis),
            ('用户购买频次', self.run_user_frequency_analysis)
        ]
        
        for task_name, task_func in tasks:
            logger.info(f"执行任务: {task_name}")
            result = task_func(input_path)
            results['tasks'].append({
                'name': task_name,
                'success': result.get('success', False),
                'message': result.get('message', '')
            })
            
            if not result.get('success', False):
                results['success'] = False
        
        results['end_time'] = datetime.now().isoformat()
        
        logger.info(f"所有MapReduce任务完成: {'全部成功' if results['success'] else '存在失败'}")
        return results
    
    def parse_mr_output(self, output_path: str, 
                        columns: List[str]) -> pd.DataFrame:
        """
        解析MapReduce输出为DataFrame
        """
        if not os.path.exists(output_path):
            logger.error(f"输出路径不存在: {output_path}")
            return pd.DataFrame()
        
        data = []
        if os.path.isfile(output_path):
            with open(output_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('='):
                        parts = line.split('\t')
                        if len(parts) == len(columns):
                            data.append(dict(zip(columns, parts)))
        elif os.path.isdir(output_path):
            for filename in os.listdir(output_path):
                if filename.startswith('part-'):
                    filepath = os.path.join(output_path, filename)
                    with open(filepath, 'r', encoding='utf-8') as f:
                        for line in f:
                            line = line.strip()
                            if line and not line.startswith('='):
                                parts = line.split('\t')
                                if len(parts) == len(columns):
                                    data.append(dict(zip(columns, parts)))
        
        df = pd.DataFrame(data)
        logger.info(f"解析MapReduce输出完成，共 {len(df)} 条记录")
        return df

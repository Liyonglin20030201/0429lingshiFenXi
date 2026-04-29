import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Callable, Any
from enum import Enum
import threading

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.date import DateTrigger
    from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR, EVENT_JOB_MISSED
    APSCHEDULER_AVAILABLE = True
except ImportError:
    logger.warning("apscheduler 未安装，任务调度功能将不可用")
    APSCHEDULER_AVAILABLE = False


class TaskStatus(Enum):
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'
    MISSED = 'missed'


class TaskType(Enum):
    DATA_COLLECTION = 'data_collection'
    DATA_CLEANING = 'data_cleaning'
    DATA_LOADING = 'data_loading'
    MAPREDUCE_ANALYSIS = 'mapreduce_analysis'
    FORECAST = 'forecast'
    REPORT_GENERATION = 'report_generation'
    CUSTOM = 'custom'


class TaskScheduler:
    def __init__(self, db_session=None):
        self.db_session = db_session
        self.scheduler = None
        self.task_callbacks: Dict[str, Callable] = {}
        self.task_statuses: Dict[str, Dict] = {}
        self._lock = threading.Lock()
        
        if APSCHEDULER_AVAILABLE:
            self.scheduler = BackgroundScheduler()
            self._setup_event_listeners()
    
    def _setup_event_listeners(self):
        """
        设置事件监听器
        """
        if not APSCHEDULER_AVAILABLE:
            return
        
        def job_executed(event):
            job_id = event.job_id
            with self._lock:
                if job_id in self.task_statuses:
                    self.task_statuses[job_id].update({
                        'status': TaskStatus.COMPLETED.value,
                        'end_time': datetime.now(),
                        'message': '任务执行成功'
                    })
            
            logger.info(f"任务执行成功: {job_id}")
        
        def job_error(event):
            job_id = event.job_id
            error_message = str(event.exception) if event.exception else '未知错误'
            
            with self._lock:
                if job_id in self.task_statuses:
                    self.task_statuses[job_id].update({
                        'status': TaskStatus.FAILED.value,
                        'end_time': datetime.now(),
                        'error_message': error_message
                    })
            
            logger.error(f"任务执行失败: {job_id}, 错误: {error_message}")
        
        def job_missed(event):
            job_id = event.job_id
            
            with self._lock:
                if job_id in self.task_statuses:
                    self.task_statuses[job_id].update({
                        'status': TaskStatus.MISSED.value,
                        'end_time': datetime.now(),
                        'message': '任务被错过执行'
                    })
            
            logger.warning(f"任务被错过执行: {job_id}")
        
        self.scheduler.add_listener(job_executed, EVENT_JOB_EXECUTED)
        self.scheduler.add_listener(job_error, EVENT_JOB_ERROR)
        self.scheduler.add_listener(job_missed, EVENT_JOB_MISSED)
    
    def start(self):
        """
        启动调度器
        """
        if not APSCHEDULER_AVAILABLE:
            logger.warning("apscheduler 未安装，调度器无法启动")
            return False
        
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("任务调度器已启动")
        
        return True
    
    def stop(self, wait: bool = True):
        """
        停止调度器
        """
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
            logger.info("任务调度器已停止")
    
    def add_task(self,
                  task_id: str,
                  callback: Callable,
                  task_type: TaskType = TaskType.CUSTOM,
                  trigger_type: str = 'cron',
                  trigger_args: Optional[Dict] = None,
                  description: str = '',
                  args: tuple = (),
                  kwargs: Dict = None) -> Dict:
        """
        添加定时任务
        
        参数:
            task_id: 任务唯一标识
            callback: 任务回调函数
            task_type: 任务类型
            trigger_type: 触发器类型 ('cron', 'interval', 'date')
            trigger_args: 触发器参数
            description: 任务描述
            args: 传递给回调的位置参数
            kwargs: 传递给回调的关键字参数
        """
        result = {
            'success': False,
            'task_id': task_id,
            'message': ''
        }
        
        if not APSCHEDULER_AVAILABLE:
            result['message'] = 'apscheduler 未安装，无法添加任务'
            return result
        
        trigger_args = trigger_args or {}
        kwargs = kwargs or {}
        
        try:
            if trigger_type == 'cron':
                trigger = CronTrigger(**trigger_args)
            elif trigger_type == 'interval':
                trigger = IntervalTrigger(**trigger_args)
            elif trigger_type == 'date':
                trigger = DateTrigger(**trigger_args)
            else:
                raise ValueError(f"不支持的触发器类型: {trigger_type}")
            
            def wrapped_callback(*cb_args, **cb_kwargs):
                with self._lock:
                    if task_id in self.task_statuses:
                        self.task_statuses[task_id].update({
                            'status': TaskStatus.RUNNING.value,
                            'start_time': datetime.now()
                        })
                
                try:
                    callback(*cb_args, **cb_kwargs)
                except Exception as e:
                    logger.error(f"任务执行异常: {task_id}, 错误: {e}")
                    raise
            
            self.scheduler.add_job(
                wrapped_callback,
                trigger=trigger,
                id=task_id,
                name=description,
                args=args,
                kwargs=kwargs,
                replace_existing=True
            )
            
            self.task_callbacks[task_id] = callback
            
            with self._lock:
                self.task_statuses[task_id] = {
                    'task_id': task_id,
                    'task_type': task_type.value,
                    'status': TaskStatus.PENDING.value,
                    'description': description,
                    'trigger_type': trigger_type,
                    'trigger_args': trigger_args,
                    'created_time': datetime.now(),
                    'start_time': None,
                    'end_time': None,
                    'message': '',
                    'error_message': ''
                }
            
            result['success'] = True
            result['message'] = f"任务添加成功: {task_id}"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"添加任务失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def remove_task(self, task_id: str) -> Dict:
        """
        移除任务
        """
        result = {
            'success': False,
            'task_id': task_id,
            'message': ''
        }
        
        if not APSCHEDULER_AVAILABLE:
            result['message'] = 'apscheduler 未安装'
            return result
        
        try:
            self.scheduler.remove_job(task_id)
            
            with self._lock:
                if task_id in self.task_statuses:
                    self.task_statuses[task_id]['status'] = TaskStatus.CANCELLED.value
                
                if task_id in self.task_callbacks:
                    del self.task_callbacks[task_id]
            
            result['success'] = True
            result['message'] = f"任务已移除: {task_id}"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"移除任务失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def pause_task(self, task_id: str) -> Dict:
        """
        暂停任务
        """
        result = {
            'success': False,
            'task_id': task_id,
            'message': ''
        }
        
        if not APSCHEDULER_AVAILABLE:
            result['message'] = 'apscheduler 未安装'
            return result
        
        try:
            self.scheduler.pause_job(task_id)
            result['success'] = True
            result['message'] = f"任务已暂停: {task_id}"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"暂停任务失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def resume_task(self, task_id: str) -> Dict:
        """
        恢复任务
        """
        result = {
            'success': False,
            'task_id': task_id,
            'message': ''
        }
        
        if not APSCHEDULER_AVAILABLE:
            result['message'] = 'apscheduler 未安装'
            return result
        
        try:
            self.scheduler.resume_job(task_id)
            result['success'] = True
            result['message'] = f"任务已恢复: {task_id}"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"恢复任务失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def run_task_now(self, task_id: str, args: tuple = (), kwargs: Dict = None) -> Dict:
        """
        立即运行任务
        """
        result = {
            'success': False,
            'task_id': task_id,
            'message': ''
        }
        
        if not APSCHEDULER_AVAILABLE:
            result['message'] = 'apscheduler 未安装'
            return result
        
        try:
            self.scheduler.modify_job(
                task_id,
                next_run_time=datetime.now()
            )
            result['success'] = True
            result['message'] = f"任务已安排立即执行: {task_id}"
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"安排任务失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """
        获取任务状态
        """
        with self._lock:
            return self.task_statuses.get(task_id)
    
    def get_all_tasks(self) -> List[Dict]:
        """
        获取所有任务状态
        """
        with self._lock:
            return list(self.task_statuses.values())
    
    def get_scheduled_jobs(self) -> List[Dict]:
        """
        获取调度器中的所有任务
        """
        if not APSCHEDULER_AVAILABLE or not self.scheduler:
            return []
        
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run_time': job.next_run_time.strftime('%Y-%m-%d %H:%M:%S') if job.next_run_time else None,
                'trigger': str(job.trigger)
            })
        
        return jobs
    
    def setup_default_tasks(self) -> List[Dict]:
        """
        设置默认任务
        """
        results = []
        
        logger.info("设置默认定时任务...")
        
        results.append(self.add_task(
            task_id='daily_data_collection',
            callback=lambda: logger.info("执行数据采集任务..."),
            task_type=TaskType.DATA_COLLECTION,
            trigger_type='cron',
            trigger_args={'hour': 0, 'minute': 0},
            description='每日数据采集任务 (00:00执行)'
        ))
        
        results.append(self.add_task(
            task_id='daily_data_cleaning',
            callback=lambda: logger.info("执行数据清洗任务..."),
            task_type=TaskType.DATA_CLEANING,
            trigger_type='cron',
            trigger_args={'hour': 1, 'minute': 0},
            description='每日数据清洗任务 (01:00执行)'
        ))
        
        results.append(self.add_task(
            task_id='weekly_mapreduce_analysis',
            callback=lambda: logger.info("执行MapReduce分析任务..."),
            task_type=TaskType.MAPREDUCE_ANALYSIS,
            trigger_type='cron',
            trigger_args={'day_of_week': 1, 'hour': 2, 'minute': 0},
            description='每周MapReduce分析任务 (周一02:00执行)'
        ))
        
        results.append(self.add_task(
            task_id='weekly_forecast',
            callback=lambda: logger.info("执行销售预测任务..."),
            task_type=TaskType.FORECAST,
            trigger_type='cron',
            trigger_args={'day_of_week': 0, 'hour': 3, 'minute': 0},
            description='每周销售预测任务 (周日03:00执行)'
        ))
        
        return results

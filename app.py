#!/usr/bin/env python3
"""
零食销售大数据分析系统
Snack Sales Big Data Analytics Platform

功能模块:
- 数据采集清洗模块
- 数据存储模块 (Hive分区存储)
- 数据处理模块 (MapReduce)
- 数据分析模块 (时间序列预测)
- 可视化模块 (Flask + ECharts)
- 系统管理模块 (权限控制 + 任务调度)

技术栈:
- Python 3.9
- Hadoop 3.3
- Hive
- MapReduce
- Flask
- ECharts
- Pandas
- Statsmodels
- Scikit-learn
"""

import os
import sys
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from webapp import create_app
from config.config import config

app = create_app('development')


def print_banner():
    """
    打印启动横幅
    """
    banner = """
╔═══════════════════════════════════════════════════════════════════╗
║                                                                       ║
║      零食销售大数据分析系统 v1.0.0                                   ║
║      Snack Sales Big Data Analytics Platform                        ║
║                                                                       ║
╠═══════════════════════════════════════════════════════════════════╣
║                                                                       ║
║  技术栈: Python 3.9 + Hadoop 3.3 + Hive + MapReduce               ║
║         Flask + ECharts + Pandas + Statsmodels                     ║
║                                                                       ║
║  功能模块:                                                            ║
║    ✓ 数据采集清洗模块                                                ║
║    ✓ 数据存储模块 (Hive分区存储)                                     ║
║    ✓ 数据处理模块 (MapReduce)                                        ║
║    ✓ 数据分析模块 (时间序列预测)                                      ║
║    ✓ 可视化模块 (Flask + ECharts)                                    ║
║    ✓ 系统管理模块 (权限控制 + 任务调度)                               ║
║                                                                       ║
╠═══════════════════════════════════════════════════════════════════╣
║                                                                       ║
║  访问地址: http://localhost:5000                                     ║
║  演示账号: admin / admin123                                           ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════╝
"""
    print(banner)


def init_scheduler(app):
    """
    初始化任务调度器
    """
    try:
        from system_management.task_scheduler import TaskScheduler
        
        scheduler = TaskScheduler()
        scheduler.setup_default_tasks()
        scheduler.start()
        
        logger.info("任务调度器已启动")
        
        return scheduler
    except Exception as e:
        logger.warning(f"任务调度器初始化失败: {e}")
        return None


def main():
    """
    主函数
    """
    print_banner()
    
    scheduler = init_scheduler(app)
    
    logger.info(f"启动Flask应用，调试模式: {app.config.get('DEBUG', False)}")
    logger.info(f"应用配置: {app.config.get('ENV', 'development')}")
    
    try:
        app.run(
            host='0.0.0.0',
            port=5000,
            debug=True,
            use_reloader=False
        )
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在关闭...")
        
        if scheduler:
            scheduler.stop(wait=False)
        
        logger.info("应用已关闭")


if __name__ == '__main__':
    main()

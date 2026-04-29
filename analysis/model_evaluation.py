import os
import sys
import logging
import numpy as np
import pandas as pd
from typing import Optional, Dict, List, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    from sklearn.metrics import (
        mean_absolute_error,
        mean_squared_error,
        mean_absolute_percentage_error,
        r2_score,
        median_absolute_error
    )
    SKLEARN_AVAILABLE = True
except ImportError:
    logger.warning("sklearn 未安装，部分评估指标可能不可用")
    SKLEARN_AVAILABLE = False


class ModelEvaluator:
    def __init__(self):
        pass
    
    def calculate_metrics(self, y_true: np.ndarray, 
                          y_pred: np.ndarray,
                          y_train: Optional[np.ndarray] = None) -> Dict:
        """
        计算各种评估指标
        
        参数:
            y_true: 真实值
            y_pred: 预测值
            y_train: 训练集值（用于计算相对指标）
        """
        y_true = np.array(y_true).flatten()
        y_pred = np.array(y_pred).flatten()
        
        if len(y_true) != len(y_pred):
            raise ValueError("真实值和预测值的长度必须一致")
        
        metrics = {
            'sample_count': len(y_true),
            'actual_min': float(np.min(y_true)),
            'actual_max': float(np.max(y_true)),
            'actual_mean': float(np.mean(y_true)),
            'actual_std': float(np.std(y_true)),
            'predicted_min': float(np.min(y_pred)),
            'predicted_max': float(np.max(y_pred)),
            'predicted_mean': float(np.mean(y_pred)),
            'predicted_std': float(np.std(y_pred))
        }
        
        if SKLEARN_AVAILABLE:
            metrics['mae'] = float(mean_absolute_error(y_true, y_pred))
            metrics['mse'] = float(mean_squared_error(y_true, y_pred))
            metrics['rmse'] = float(np.sqrt(metrics['mse']))
            metrics['mape'] = float(mean_absolute_percentage_error(
                np.where(y_true != 0, y_true, 1), 
                y_pred
            )) * 100
            metrics['r2'] = float(r2_score(y_true, y_pred))
            metrics['median_ae'] = float(median_absolute_error(y_true, y_pred))
        else:
            metrics['mae'] = float(np.mean(np.abs(y_true - y_pred)))
            metrics['mse'] = float(np.mean((y_true - y_pred) ** 2))
            metrics['rmse'] = float(np.sqrt(metrics['mse']))
            absolute_percentage_error = np.abs((y_true - y_pred) / np.where(y_true != 0, y_true, 1))
            metrics['mape'] = float(np.mean(absolute_percentage_error)) * 100
        
        metrics['mean_absolute_scaled_error'] = self._calculate_mase(y_true, y_pred, y_train)
        
        metrics['directional_accuracy'] = self._calculate_directional_accuracy(y_true, y_pred)
        
        metrics['theil_u1'] = self._calculate_theil_u1(y_true, y_pred)
        metrics['theil_u2'] = self._calculate_theil_u2(y_true, y_pred)
        
        return metrics
    
    def _calculate_mase(self, y_true: np.ndarray, 
                        y_pred: np.ndarray,
                        y_train: Optional[np.ndarray] = None) -> float:
        """
        计算平均绝对标度误差 (Mean Absolute Scaled Error)
        """
        if y_train is not None and len(y_train) > 1:
            naive_forecast = y_train[:-1]
            mae_naive = np.mean(np.abs(y_train[1:] - naive_forecast))
        else:
            naive_forecast = y_true[:-1]
            mae_naive = np.mean(np.abs(y_true[1:] - naive_forecast))
        
        if mae_naive == 0:
            return 0.0
        
        mae = np.mean(np.abs(y_true - y_pred))
        return float(mae / mae_naive)
    
    def _calculate_directional_accuracy(self, y_true: np.ndarray, 
                                        y_pred: np.ndarray) -> float:
        """
        计算方向准确率 (Directional Accuracy)
        衡量预测是否正确捕捉了变化方向
        """
        if len(y_true) < 2:
            return 100.0
        
        true_direction = np.diff(y_true) > 0
        pred_direction = np.diff(y_pred) > 0
        
        correct = np.sum(true_direction == pred_direction)
        total = len(true_direction)
        
        return float((correct / total) * 100) if total > 0 else 50.0
    
    def _calculate_theil_u1(self, y_true: np.ndarray, 
                             y_pred: np.ndarray) -> float:
        """
        计算 Theil U1 统计量
        U1 ∈ [0, 1]，越小越好
        """
        numerator = np.sqrt(np.mean((y_pred - y_true) ** 2))
        denominator = np.sqrt(np.mean(y_true ** 2)) + np.sqrt(np.mean(y_pred ** 2))
        
        if denominator == 0:
            return 0.0
        
        return float(numerator / denominator)
    
    def _calculate_theil_u2(self, y_true: np.ndarray, 
                             y_pred: np.ndarray) -> float:
        """
        计算 Theil U2 统计量
        U2 = 1: 与朴素预测相同
        U2 < 1: 优于朴素预测
        U2 > 1: 劣于朴素预测
        """
        if len(y_true) < 2:
            return 1.0
        
        naive_forecast = y_true[:-1]
        actual_changes = y_true[1:]
        
        pred_errors = (y_pred[1:] - actual_changes) ** 2
        naive_errors = (naive_forecast - actual_changes) ** 2
        
        sum_pred = np.sum(pred_errors)
        sum_naive = np.sum(naive_errors)
        
        if sum_naive == 0:
            return 0.0
        
        return float(np.sqrt(sum_pred / sum_naive))
    
    def calculate_confusion_metrics(self, y_true: np.ndarray, 
                                     y_pred: np.ndarray,
                                     threshold: Optional[float] = None) -> Dict:
        """
        计算分类混淆矩阵相关指标（用于趋势预测）
        
        参数:
            y_true: 真实变化方向（1=上升，0=下降）
            y_pred: 预测变化方向
            threshold: 分类阈值（如果输入是连续值）
        """
        y_true = np.array(y_true).flatten()
        y_pred = np.array(y_pred).flatten()
        
        if threshold is not None:
            y_true = (y_true > threshold).astype(int)
            y_pred = (y_pred > threshold).astype(int)
        
        tp = np.sum((y_true == 1) & (y_pred == 1))
        tn = np.sum((y_true == 0) & (y_pred == 0))
        fp = np.sum((y_true == 0) & (y_pred == 1))
        fn = np.sum((y_true == 1) & (y_pred == 0))
        
        total = tp + tn + fp + fn
        accuracy = (tp + tn) / total if total > 0 else 0
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
        
        return {
            'confusion_matrix': {
                'tp': int(tp),
                'tn': int(tn),
                'fp': int(fp),
                'fn': int(fn)
            },
            'accuracy': float(accuracy),
            'precision': float(precision),
            'recall': float(recall),
            'f1_score': float(f1),
            'specificity': float(specificity)
        }
    
    def generate_evaluation_report(self, y_true: np.ndarray,
                                    y_pred: np.ndarray,
                                    model_name: str = 'Model',
                                    y_train: Optional[np.ndarray] = None) -> Dict:
        """
        生成完整的评估报告
        """
        metrics = self.calculate_metrics(y_true, y_pred, y_train)
        
        if len(y_true) >= 2:
            true_direction = np.diff(y_true) > 0
            pred_direction = np.diff(y_pred) > 0
            confusion_metrics = self.calculate_confusion_metrics(true_direction, pred_direction)
        else:
            confusion_metrics = None
        
        report = {
            'model_name': model_name,
            'evaluation_time': pd.Timestamp.now().isoformat(),
            'metrics': metrics,
            'directional_metrics': confusion_metrics
        }
        
        return report
    
    def print_evaluation_report(self, report: Dict):
        """
        打印评估报告
        """
        print("=" * 60)
        print(f"模型评估报告: {report['model_name']}")
        print(f"评估时间: {report['evaluation_time']}")
        print("=" * 60)
        
        metrics = report['metrics']
        print("\n【基本统计】")
        print(f"  样本数量: {metrics['sample_count']}")
        print(f"  真实值范围: {metrics['actual_min']:.2f} ~ {metrics['actual_max']:.2f}")
        print(f"  真实值均值: {metrics['actual_mean']:.2f} (±{metrics['actual_std']:.2f})")
        print(f"  预测值范围: {metrics['predicted_min']:.2f} ~ {metrics['predicted_max']:.2f}")
        print(f"  预测值均值: {metrics['predicted_mean']:.2f} (±{metrics['predicted_std']:.2f})")
        
        print("\n【回归指标】")
        print(f"  MAE (平均绝对误差): {metrics['mae']:.4f}")
        print(f"  MSE (均方误差): {metrics['mse']:.4f}")
        print(f"  RMSE (均方根误差): {metrics['rmse']:.4f}")
        print(f"  MAPE (平均绝对百分比误差): {metrics['mape']:.2f}%")
        print(f"  R² (决定系数): {metrics['r2']:.4f}")
        print(f"  Median AE (中位绝对误差): {metrics.get('median_ae', 'N/A')}")
        
        print("\n【高级指标】")
        print(f"  MASE (平均绝对标度误差): {metrics['mean_absolute_scaled_error']:.4f}")
        print(f"  方向准确率: {metrics['directional_accuracy']:.2f}%")
        print(f"  Theil U1: {metrics['theil_u1']:.4f}")
        print(f"  Theil U2: {metrics['theil_u2']:.4f}")
        
        if report['directional_metrics']:
            dm = report['directional_metrics']
            print("\n【分类指标（方向预测）】")
            print(f"  准确率: {dm['accuracy']:.2%}")
            print(f"  精确率: {dm['precision']:.2%}")
            print(f"  召回率: {dm['recall']:.2%}")
            print(f"  F1分数: {dm['f1_score']:.2%}")
            print(f"  特异度: {dm['specificity']:.2%}")
            
            cm = dm['confusion_matrix']
            print(f"\n  混淆矩阵:")
            print(f"                预测上升  预测下降")
            print(f"    实际上升  {cm['tp']:>8}  {cm['fn']:>8}")
            print(f"    实际下降  {cm['fp']:>8}  {cm['tn']:>8}")
        
        print("\n" + "=" * 60)
    
    def compare_models(self, 
                       results: List[Dict],
                       sort_by: str = 'rmse') -> pd.DataFrame:
        """
        比较多个模型的评估结果
        
        参数:
            results: 模型评估报告列表
            sort_by: 排序依据的指标
        """
        comparison_data = []
        
        for result in results:
            model_name = result['model_name']
            metrics = result['metrics']
            
            row = {
                '模型名称': model_name,
                'MAE': metrics['mae'],
                'RMSE': metrics['rmse'],
                'MAPE (%)': metrics['mape'],
                'R²': metrics['r2'],
                '方向准确率 (%)': metrics['directional_accuracy'],
                'MASE': metrics['mean_absolute_scaled_error'],
                'Theil U2': metrics['theil_u2']
            }
            comparison_data.append(row)
        
        df = pd.DataFrame(comparison_data)
        
        sort_column_map = {
            'rmse': 'RMSE',
            'mae': 'MAE',
            'mape': 'MAPE (%)',
            'r2': 'R²',
            'directional_accuracy': '方向准确率 (%)',
            'mase': 'MASE',
            'theil_u2': 'Theil U2'
        }
        
        sort_col = sort_column_map.get(sort_by.lower(), 'RMSE')
        
        ascending = sort_col not in ['R²', '方向准确率 (%)']
        df = df.sort_values(by=sort_col, ascending=ascending)
        
        return df
    
    def save_evaluation_report(self, report: Dict, filepath: str):
        """
        保存评估报告到JSON文件
        """
        import json
        
        def convert_to_serializable(obj):
            if isinstance(obj, (np.ndarray, np.generic)):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {k: convert_to_serializable(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_to_serializable(item) for item in obj]
            else:
                return obj
        
        serializable_report = convert_to_serializable(report)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(serializable_report, f, ensure_ascii=False, indent=2)
        
        logger.info(f"评估报告已保存到: {filepath}")

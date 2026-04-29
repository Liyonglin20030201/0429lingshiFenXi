import os
import sys
import logging
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings('ignore')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.config import Config

try:
    from statsmodels.tsa.arima.model import ARIMA
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    from statsmodels.tsa.seasonal import seasonal_decompose
    from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
    from statsmodels.tsa.stattools import adfuller
    STATSMODELS_AVAILABLE = True
except ImportError:
    logger.warning("statsmodels 未安装，将使用简化的预测方法")
    STATSMODELS_AVAILABLE = False

try:
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    SKLEARN_AVAILABLE = True
except ImportError:
    logger.warning("sklearn 未安装，模型评估功能可能受限")
    SKLEARN_AVAILABLE = False


class TimeSeriesForecaster:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.model = None
        self.model_results = None
        self.history = None
        self.freq = 'D'
        
    def prepare_data(self, df: pd.DataFrame, 
                     date_column: str = 'order_date',
                     value_column: str = 'total_amount',
                     freq: str = 'D',
                     agg_func: str = 'sum') -> pd.DataFrame:
        """
        准备时间序列数据
        
        参数:
            df: 原始数据DataFrame
            date_column: 日期列名
            value_column: 值列名
            freq: 重采样频率 ('D'=日, 'W'=周, 'M'=月)
            agg_func: 聚合函数 ('sum', 'mean', 'count')
        """
        logger.info(f"准备时间序列数据，频率: {freq}")
        
        if date_column not in df.columns:
            raise ValueError(f"日期列 {date_column} 不存在于数据中")
        
        if value_column not in df.columns:
            raise ValueError(f"值列 {value_column} 不存在于数据中")
        
        ts_df = df[[date_column, value_column]].copy()
        ts_df[date_column] = pd.to_datetime(ts_df[date_column])
        ts_df = ts_df.set_index(date_column)
        
        if agg_func == 'sum':
            ts_resampled = ts_df.resample(freq).sum()
        elif agg_func == 'mean':
            ts_resampled = ts_df.resample(freq).mean()
        elif agg_func == 'count':
            ts_resampled = ts_df.resample(freq).count()
        else:
            ts_resampled = ts_df.resample(freq).sum()
        
        ts_resampled = ts_resampled.dropna()
        
        self.history = ts_resampled
        self.freq = freq
        
        logger.info(f"时间序列数据准备完成，共 {len(ts_resampled)} 个时间点")
        
        return ts_resampled
    
    def check_stationarity(self, series: pd.Series) -> Dict:
        """
        检查时间序列的平稳性（ADF检验）
        """
        result = {
            'is_stationary': False,
            'adf_statistic': None,
            'p_value': None,
            'critical_values': {},
            'message': ''
        }
        
        if not STATSMODELS_AVAILABLE:
            result['message'] = 'statsmodels 未安装，无法进行ADF检验'
            return result
        
        try:
            adf_result = adfuller(series, autolag='AIC')
            
            result['adf_statistic'] = adf_result[0]
            result['p_value'] = adf_result[1]
            result['critical_values'] = adf_result[4]
            
            if adf_result[1] <= 0.05:
                result['is_stationary'] = True
                result['message'] = '序列是平稳的 (p-value <= 0.05)'
            else:
                result['is_stationary'] = False
                result['message'] = '序列是非平稳的，需要进行差分'
            
            logger.info(f"平稳性检验: {result['message']}")
            
        except Exception as e:
            result['message'] = f'ADF检验失败: {e}'
            logger.error(result['message'])
        
        return result
    
    def decompose_series(self, series: pd.Series, 
                         model: str = 'additive',
                         period: Optional[int] = None) -> Dict:
        """
        时间序列分解（趋势、季节性、残差）
        """
        result = {
            'trend': None,
            'seasonal': None,
            'residual': None,
            'observed': series
        }
        
        if not STATSMODELS_AVAILABLE:
            logger.warning("statsmodels 未安装，无法进行时间序列分解")
            return result
        
        try:
            if period is None:
                if self.freq == 'D':
                    period = 7
                elif self.freq == 'W':
                    period = 52
                elif self.freq == 'M':
                    period = 12
                else:
                    period = 7
            
            decomposition = seasonal_decompose(series, model=model, period=period)
            
            result['trend'] = decomposition.trend
            result['seasonal'] = decomposition.seasonal
            result['residual'] = decomposition.resid
            
            logger.info("时间序列分解完成")
            
        except Exception as e:
            logger.error(f"时间序列分解失败: {e}")
        
        return result
    
    def train_arima(self, series: pd.Series,
                    order: Tuple[int, int, int] = (1, 1, 1),
                    seasonal_order: Optional[Tuple[int, int, int, int]] = None) -> Dict:
        """
        训练ARIMA/SARIMA模型
        
        参数:
            series: 时间序列
            order: ARIMA阶数 (p, d, q)
            seasonal_order: 季节性阶数 (P, D, Q, s)，仅SARIMA使用
        """
        result = {
            'success': False,
            'model_type': 'ARIMA' if seasonal_order is None else 'SARIMA',
            'order': order,
            'seasonal_order': seasonal_order,
            'aic': None,
            'bic': None,
            'message': ''
        }
        
        if not STATSMODELS_AVAILABLE:
            result['message'] = 'statsmodels 未安装，使用简化的预测方法'
            self.model = 'simple'
            result['success'] = True
            return result
        
        try:
            logger.info(f"训练 {result['model_type']} 模型，阶数: {order}")
            
            if seasonal_order:
                model = SARIMAX(series, order=order, seasonal_order=seasonal_order)
            else:
                model = ARIMA(series, order=order)
            
            self.model = model
            self.model_results = model.fit()
            
            result['aic'] = self.model_results.aic
            result['bic'] = self.model_results.bic
            result['success'] = True
            result['message'] = f"模型训练成功，AIC: {result['aic']:.2f}"
            
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"模型训练失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def train_auto_arima(self, series: pd.Series,
                          max_p: int = 3,
                          max_d: int = 2,
                          max_q: int = 3,
                          seasonal: bool = True,
                          m: int = 7) -> Dict:
        """
        自动选择最优ARIMA参数
        """
        result = {
            'success': False,
            'best_order': None,
            'best_aic': float('inf'),
            'models_tested': [],
            'message': ''
        }
        
        if not STATSMODELS_AVAILABLE:
            result['message'] = 'statsmodels 未安装'
            return result
        
        best_aic = float('inf')
        best_order = None
        
        for p in range(max_p + 1):
            for d in range(max_d + 1):
                for q in range(max_q + 1):
                    try:
                        if p == 0 and d == 0 and q == 0:
                            continue
                        
                        model = ARIMA(series, order=(p, d, q))
                        results = model.fit()
                        
                        test_result = {
                            'order': (p, d, q),
                            'aic': results.aic,
                            'bic': results.bic
                        }
                        result['models_tested'].append(test_result)
                        
                        if results.aic < best_aic:
                            best_aic = results.aic
                            best_order = (p, d, q)
                            self.model = model
                            self.model_results = results
                    
                    except Exception as e:
                        continue
        
        if best_order:
            result['success'] = True
            result['best_order'] = best_order
            result['best_aic'] = best_aic
            result['message'] = f"找到最优模型，阶数: {best_order}, AIC: {best_aic:.2f}"
            logger.info(result['message'])
        else:
            result['message'] = '未能找到合适的ARIMA模型'
        
        return result
    
    def forecast(self, steps: int = 7,
                 confidence_level: float = 0.95) -> Dict:
        """
        生成预测结果
        
        参数:
            steps: 预测步数
            confidence_level: 置信水平
        """
        result = {
            'success': False,
            'forecast': [],
            'lower_ci': [],
            'upper_ci': [],
            'forecast_dates': [],
            'message': ''
        }
        
        if self.history is None:
            result['message'] = '没有历史数据，请先调用 prepare_data'
            return result
        
        last_date = self.history.index[-1]
        forecast_dates = pd.date_range(
            start=last_date + timedelta(days=1 if self.freq == 'D' else 7),
            periods=steps,
            freq=self.freq
        )
        result['forecast_dates'] = [d.strftime('%Y-%m-%d') for d in forecast_dates]
        
        if self.model == 'simple' or not STATSMODELS_AVAILABLE:
            historical_values = self.history.values.flatten()[-30:]
            trend = np.polyfit(range(len(historical_values)), historical_values, 1)
            
            forecast_values = []
            for i in range(steps):
                forecast_val = trend[0] * (len(historical_values) + i) + trend[1]
                forecast_val = max(forecast_val, 0)
                forecast_values.append(forecast_val)
            
            result['forecast'] = [round(v, 2) for v in forecast_values]
            result['lower_ci'] = [round(v * 0.9, 2) for v in forecast_values]
            result['upper_ci'] = [round(v * 1.1, 2) for v in forecast_values]
            result['success'] = True
            result['message'] = '使用简化预测方法'
            
            return result
        
        if self.model_results is None:
            result['message'] = '模型未训练，请先调用 train_arima 或 train_auto_arima'
            return result
        
        try:
            forecast_result = self.model_results.get_forecast(steps=steps)
            forecast_mean = forecast_result.predicted_mean
            forecast_ci = forecast_result.conf_int(alpha=1 - confidence_level)
            
            result['forecast'] = [round(v, 2) for v in forecast_mean.values]
            result['lower_ci'] = [round(v, 2) for v in forecast_ci.iloc[:, 0].values]
            result['upper_ci'] = [round(v, 2) for v in forecast_ci.iloc[:, 1].values]
            result['success'] = True
            result['message'] = f"成功生成 {steps} 步预测"
            
            logger.info(result['message'])
            
        except Exception as e:
            result['message'] = f"预测失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def evaluate_model(self, test_size: float = 0.2) -> Dict:
        """
        模型评估
        """
        result = {
            'success': False,
            'mae': None,
            'mse': None,
            'rmse': None,
            'mape': None,
            'r2': None,
            'message': ''
        }
        
        if self.history is None:
            result['message'] = '没有历史数据'
            return result
        
        series = self.history.values.flatten()
        split_idx = int(len(series) * (1 - test_size))
        
        if split_idx < 1 or len(series) - split_idx < 1:
            result['message'] = '数据量不足，无法进行训练/测试分割'
            return result
        
        train_series = series[:split_idx]
        test_series = series[split_idx:]
        
        try:
            if STATSMODELS_AVAILABLE and self.model_results:
                model = ARIMA(train_series, order=(1, 1, 1))
                results = model.fit()
                
                forecast_values = results.get_forecast(steps=len(test_series)).predicted_mean
            else:
                historical_values = train_series[-30:]
                trend = np.polyfit(range(len(historical_values)), historical_values, 1)
                forecast_values = []
                for i in range(len(test_series)):
                    val = trend[0] * (len(historical_values) + i) + trend[1]
                    forecast_values.append(max(val, 0))
                forecast_values = np.array(forecast_values)
            
            if SKLEARN_AVAILABLE:
                result['mae'] = mean_absolute_error(test_series, forecast_values)
                result['mse'] = mean_squared_error(test_series, forecast_values)
                result['rmse'] = np.sqrt(result['mse'])
                result['r2'] = r2_score(test_series, forecast_values)
            
            mape = np.mean(np.abs((test_series - forecast_values) / np.where(test_series != 0, test_series, 1))) * 100
            result['mape'] = mape
            
            result['success'] = True
            result['message'] = '模型评估完成'
            
            logger.info(f"模型评估 - MAE: {result['mae']:.2f}, RMSE: {result['rmse']:.2f}, MAPE: {result['mape']:.2f}%")
            
        except Exception as e:
            result['message'] = f"模型评估失败: {e}"
            logger.error(result['message'])
        
        return result
    
    def get_forecast_summary(self, steps: int = 7) -> Dict:
        """
        获取预测结果摘要
        """
        forecast_result = self.forecast(steps=steps)
        
        summary = {
            'dates': forecast_result['forecast_dates'],
            'forecast_values': forecast_result['forecast'],
            'lower_bound': forecast_result['lower_ci'],
            'upper_bound': forecast_result['upper_ci'],
            'total_forecast': sum(forecast_result['forecast']),
            'avg_forecast': np.mean(forecast_result['forecast']) if forecast_result['forecast'] else 0,
            'max_forecast': max(forecast_result['forecast']) if forecast_result['forecast'] else 0,
            'min_forecast': min(forecast_result['forecast']) if forecast_result['forecast'] else 0
        }
        
        return summary
    
    def generate_sample_data(self, start_date: str = '2023-01-01',
                             periods: int = 365) -> pd.DataFrame:
        """
        生成示例时间序列数据
        """
        dates = pd.date_range(start=start_date, periods=periods, freq='D')
        
        np.random.seed(42)
        
        base_value = 10000
        trend = np.linspace(0, 5000, periods)
        seasonal = 2000 * np.sin(2 * np.pi * dates.dayofyear / 365)
        weekly = 1500 * np.sin(2 * np.pi * dates.dayofweek / 7)
        noise = np.random.normal(0, 1000, periods)
        
        values = base_value + trend + seasonal + weekly + noise
        values = np.maximum(values, 0)
        
        df = pd.DataFrame({
            'order_date': dates,
            'total_amount': values
        })
        
        return df

"""
AI 기반 발전량 예측 모델
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, cross_val_score
import joblib
import os
from typing import Dict, Tuple, Optional
from loguru import logger


class PowerGenerationPredictor:
    """AI 기반 발전량 예측 모델"""
    
    def __init__(self, model_type: str = 'gradient_boosting'):
        """
        Parameters:
        -----------
        model_type : str
            'gradient_boosting' 또는 'random_forest'
        """
        self.model_type = model_type
        
        if model_type == 'gradient_boosting':
            self.model = GradientBoostingRegressor(
                n_estimators=200,
                learning_rate=0.1,
                max_depth=5,
                min_samples_split=10,
                min_samples_leaf=5,
                random_state=42,
                verbose=0
            )
        else:
            self.model = RandomForestRegressor(
                n_estimators=200,
                max_depth=10,
                min_samples_split=10,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1
            )
        
        self.scaler = StandardScaler()
        self.is_trained = False
        
        logger.info(f"AI 예측 모델 초기화: {model_type}")
    
    def prepare_features(self, weather_data: pd.DataFrame, 
                        solar_data: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """
        학습 및 예측용 특징 생성
        
        Parameters:
        -----------
        weather_data : pd.DataFrame
            기상 데이터
        solar_data : pd.DataFrame, optional
            태양 위치 데이터
            
        Returns:
        --------
        pd.DataFrame
            특징 데이터
        """
        features = pd.DataFrame(index=weather_data.index)
        
        # 기상 특징
        if 'solar_irradiance' in weather_data.columns:
            # MJ/m² → kWh/m²
            features['ghi'] = weather_data['solar_irradiance'] * 0.278
        
        if 'temperature' in weather_data.columns:
            features['temperature'] = weather_data['temperature']
            # 패널 온도 추정 (주변 온도 + 일사량 효과)
            if 'ghi' in features.columns:
                features['panel_temp'] = features['temperature'] + features['ghi'] * 0.02
        
        if 'humidity' in weather_data.columns:
            features['humidity'] = weather_data['humidity']
        
        if 'wind_speed' in weather_data.columns:
            features['wind_speed'] = weather_data['wind_speed']
        
        if 'cloud_cover' in weather_data.columns:
            features['cloud_cover'] = weather_data['cloud_cover']
        
        # 태양 위치 특징
        if solar_data is not None:
            if 'elevation' in solar_data.columns:
                features['solar_elevation'] = solar_data['elevation']
            if 'azimuth' in solar_data.columns:
                features['solar_azimuth'] = solar_data['azimuth']
        
        # 시간 특징
        features['hour'] = weather_data.index.hour
        features['month'] = weather_data.index.month
        features['day_of_year'] = weather_data.index.dayofyear
        features['season'] = weather_data.index.month.map(self._get_season)
        
        # 주기적 특징 (사인/코사인 변환)
        features['hour_sin'] = np.sin(2 * np.pi * features['hour'] / 24)
        features['hour_cos'] = np.cos(2 * np.pi * features['hour'] / 24)
        features['month_sin'] = np.sin(2 * np.pi * features['month'] / 12)
        features['month_cos'] = np.cos(2 * np.pi * features['month'] / 12)
        
        # 결측값 처리
        features = features.fillna(0)
        
        return features
    
    def train(self, historical_weather: pd.DataFrame, 
             historical_generation: pd.DataFrame,
             solar_data: Optional[pd.DataFrame] = None,
             validation_split: float = 0.2) -> Dict:
        """
        모델 학습
        
        Parameters:
        -----------
        historical_weather : pd.DataFrame
            과거 기상 데이터
        historical_generation : pd.DataFrame
            과거 발전량 데이터 (power_kw 컬럼 필수)
        solar_data : pd.DataFrame, optional
            태양 위치 데이터
        validation_split : float
            검증 데이터 비율
            
        Returns:
        --------
        dict
            학습 결과 (점수, 메트릭 등)
        """
        logger.info("모델 학습 시작")
        
        # 특징 준비
        X = self.prepare_features(historical_weather, solar_data)
        y = historical_generation['power_kw']
        
        # 데이터 분할
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=42, shuffle=False
        )
        
        # 스케일링
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)
        
        # 모델 학습
        self.model.fit(X_train_scaled, y_train)
        
        # 평가
        train_score = self.model.score(X_train_scaled, y_train)
        val_score = self.model.score(X_val_scaled, y_val)
        
        # 교차 검증
        cv_scores = cross_val_score(
            self.model, X_train_scaled, y_train, cv=5, 
            scoring='r2'
        )
        
        # 예측 및 오차 계산
        y_pred = self.model.predict(X_val_scaled)
        mae = np.mean(np.abs(y_val - y_pred))
        rmse = np.sqrt(np.mean((y_val - y_pred) ** 2))
        mape = np.mean(np.abs((y_val - y_pred) / (y_val + 1e-8))) * 100
        
        # 특징 중요도
        if hasattr(self.model, 'feature_importances_'):
            feature_importance = pd.DataFrame({
                'feature': X.columns,
                'importance': self.model.feature_importances_
            }).sort_values('importance', ascending=False)
        else:
            feature_importance = None
        
        self.is_trained = True
        
        results = {
            'train_r2': round(train_score, 4),
            'val_r2': round(val_score, 4),
            'cv_mean_r2': round(cv_scores.mean(), 4),
            'cv_std_r2': round(cv_scores.std(), 4),
            'mae': round(mae, 2),
            'rmse': round(rmse, 2),
            'mape': round(mape, 2),
            'feature_importance': feature_importance
        }
        
        logger.success(f"학습 완료 - Validation R²: {val_score:.4f}")
        
        return results
    
    def predict(self, weather_forecast: pd.DataFrame,
               solar_forecast: Optional[pd.DataFrame] = None,
               confidence_level: float = 0.95) -> Dict:
        """
        발전량 예측
        
        Parameters:
        -----------
        weather_forecast : pd.DataFrame
            예보 기상 데이터
        solar_forecast : pd.DataFrame, optional
            예보 태양 위치 데이터
        confidence_level : float
            신뢰구간 수준
            
        Returns:
        --------
        dict
            예측 결과 및 신뢰구간
        """
        if not self.is_trained:
            raise ValueError("모델이 학습되지 않았습니다. train() 먼저 실행하세요.")
        
        logger.info("발전량 예측 시작")
        
        # 특징 준비
        X = self.prepare_features(weather_forecast, solar_forecast)
        X_scaled = self.scaler.transform(X)
        
        # 예측
        predictions = self.model.predict(X_scaled)
        
        # 음수 값 제거 (발전량은 0 이상)
        predictions = np.maximum(predictions, 0)
        
        # 신뢰구간 계산
        if self.model_type == 'gradient_boosting':
            confidence = self._calculate_gb_confidence(X_scaled, confidence_level)
        else:
            confidence = self._calculate_rf_confidence(X_scaled, confidence_level)
        
        # 일별, 주별 집계
        daily_summary = self._aggregate_predictions(
            predictions, weather_forecast.index, 'D'
        )
        
        weekly_summary = self._aggregate_predictions(
            predictions, weather_forecast.index, 'W'
        )
        
        result = {
            'predicted_power_kw': predictions,
            'timestamps': weather_forecast.index,
            'confidence_interval': confidence,
            'daily_total_kwh': daily_summary,
            'weekly_total_kwh': weekly_summary,
            'peak_hour': weather_forecast.index[predictions.argmax()],
            'peak_power_kw': predictions.max(),
            'total_generation_kwh': predictions.sum()
        }
        
        logger.success(f"예측 완료 - 총 예상 발전량: {predictions.sum():.1f} kWh")
        
        return result
    
    def save_model(self, save_dir: str = './models/saved'):
        """
        모델 저장
        
        Parameters:
        -----------
        save_dir : str
            저장 디렉토리
        """
        if not self.is_trained:
            logger.warning("학습되지 않은 모델은 저장할 수 없습니다")
            return
        
        os.makedirs(save_dir, exist_ok=True)
        
        model_path = os.path.join(save_dir, 'agripv_model.pkl')
        scaler_path = os.path.join(save_dir, 'agripv_scaler.pkl')
        
        joblib.dump(self.model, model_path)
        joblib.dump(self.scaler, scaler_path)
        
        logger.success(f"모델 저장 완료: {save_dir}")
    
    def load_model(self, save_dir: str = './models/saved'):
        """
        모델 로드
        
        Parameters:
        -----------
        save_dir : str
            모델 디렉토리
        """
        model_path = os.path.join(save_dir, 'agripv_model.pkl')
        scaler_path = os.path.join(save_dir, 'agripv_scaler.pkl')
        
        if not os.path.exists(model_path) or not os.path.exists(scaler_path):
            raise FileNotFoundError(f"모델 파일이 없습니다: {save_dir}")
        
        self.model = joblib.load(model_path)
        self.scaler = joblib.load(scaler_path)
        self.is_trained = True
        
        logger.success(f"모델 로드 완료: {save_dir}")
    
    def _get_season(self, month: int) -> int:
        """계절 매핑 (0: 봄, 1: 여름, 2: 가을, 3: 겨울)"""
        if month in [3, 4, 5]:
            return 0
        elif month in [6, 7, 8]:
            return 1
        elif month in [9, 10, 11]:
            return 2
        else:
            return 3
    
    def _calculate_gb_confidence(self, X: np.ndarray, 
                                 confidence_level: float) -> Dict:
        """
        Gradient Boosting 신뢰구간 계산
        """
        # 각 트리의 예측값 분산 활용
        predictions_per_stage = np.array([
            self.model.predict(X, iteration_range=(0, i+1))
            for i in range(min(50, self.model.n_estimators))
        ])
        
        std = predictions_per_stage.std(axis=0)
        mean = predictions_per_stage.mean(axis=0)
        
        # Z-score (95% 신뢰구간 = 1.96)
        z_score = 1.96 if confidence_level == 0.95 else 1.645
        
        return {
            'lower_bound': np.maximum(mean - z_score * std, 0),
            'upper_bound': mean + z_score * std,
            'std': std
        }
    
    def _calculate_rf_confidence(self, X: np.ndarray,
                                 confidence_level: float) -> Dict:
        """
        Random Forest 신뢰구간 계산
        """
        # 각 트리의 예측값 수집
        tree_predictions = np.array([
            tree.predict(X) for tree in self.model.estimators_
        ])
        
        std = tree_predictions.std(axis=0)
        mean = tree_predictions.mean(axis=0)
        
        z_score = 1.96 if confidence_level == 0.95 else 1.645
        
        return {
            'lower_bound': np.maximum(mean - z_score * std, 0),
            'upper_bound': mean + z_score * std,
            'std': std
        }
    
    def _aggregate_predictions(self, predictions: np.ndarray,
                              timestamps: pd.DatetimeIndex,
                              freq: str) -> pd.Series:
        """
        예측값 시간별 집계
        
        Parameters:
        -----------
        predictions : np.ndarray
            예측값
        timestamps : pd.DatetimeIndex
            시간 인덱스
        freq : str
            집계 주기 ('D': 일별, 'W': 주별)
        """
        df = pd.DataFrame({
            'power_kw': predictions
        }, index=timestamps)
        
        # 시간별 발전량 → 일/주별 총 발전량
        aggregated = df.resample(freq).sum()
        
        return aggregated['power_kw']


if __name__ == "__main__":
    # 테스트용 샘플 데이터 생성
    logger.info("샘플 데이터 생성 시작")
    
    # 1년치 시간별 데이터
    dates = pd.date_range(
        start='2023-01-01',
        end='2023-12-31 23:00',
        freq='H'
    )
    
    # 가상 기상 데이터
    np.random.seed(42)
    weather_data = pd.DataFrame({
        'solar_irradiance': np.random.normal(15, 5, len(dates)),  # MJ/m²
        'temperature': 15 + 10 * np.sin(2 * np.pi * dates.dayofyear / 365) + np.random.normal(0, 3, len(dates)),
        'humidity': np.random.normal(60, 15, len(dates)),
        'wind_speed': np.random.exponential(2, len(dates)),
        'cloud_cover': np.random.beta(2, 5, len(dates))
    }, index=dates)
    
    # 가상 발전량 데이터 (일사량과 상관관계)
    generation_data = pd.DataFrame({
        'power_kw': weather_data['solar_irradiance'] * 0.278 * 100 * 0.15 * 0.75 + np.random.normal(0, 5, len(dates))
    }, index=dates)
    generation_data['power_kw'] = generation_data['power_kw'].clip(lower=0)
    
    # 모델 학습
    predictor = PowerGenerationPredictor(model_type='gradient_boosting')
    
    results = predictor.train(
        weather_data,
        generation_data,
        validation_split=0.2
    )
    
    print("\n=== 학습 결과 ===")
    for key, value in results.items():
        if key != 'feature_importance':
            print(f"{key}: {value}")
    
    print("\n=== 특징 중요도 ===")
    if results['feature_importance'] is not None:
        print(results['feature_importance'].head(10))
    
    # 예측 테스트
    forecast_dates = pd.date_range(
        start='2024-01-01',
        end='2024-01-07 23:00',
        freq='H'
    )
    
    forecast_weather = pd.DataFrame({
        'solar_irradiance': np.random.normal(15, 5, len(forecast_dates)),
        'temperature': np.random.normal(5, 3, len(forecast_dates)),
        'humidity': np.random.normal(60, 15, len(forecast_dates)),
        'wind_speed': np.random.exponential(2, len(forecast_dates)),
        'cloud_cover': np.random.beta(2, 5, len(forecast_dates))
    }, index=forecast_dates)
    
    predictions = predictor.predict(forecast_weather)
    
    print("\n=== 예측 결과 ===")
    print(f"총 예상 발전량: {predictions['total_generation_kwh']:.1f} kWh")
    print(f"피크 시각: {predictions['peak_hour']}")
    print(f"피크 발전량: {predictions['peak_power_kw']:.1f} kW")
    
    print("\n=== 일별 발전량 ===")
    print(predictions['daily_total_kwh'])

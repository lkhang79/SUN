"""
태양 위치 추적 및 예측 시스템
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pvlib import location, solarposition
from typing import Dict, Optional
from loguru import logger


class SolarTrackingPredictor:
    """태양 위치 추적 및 예측 시스템"""
    
    def __init__(self, latitude: float, longitude: float, altitude: float = 100):
        """
        Parameters:
        -----------
        latitude : float
            위도
        longitude : float
            경도
        altitude : float
            해발 고도 (m)
        """
        self.latitude = latitude
        self.longitude = longitude
        self.altitude = altitude
        
        self.location = location.Location(
            latitude=latitude,
            longitude=longitude,
            altitude=altitude,
            tz='Asia/Seoul'
        )
        
        logger.info(f"태양 추적 시스템 초기화: ({latitude:.4f}, {longitude:.4f})")
    
    def predict_solar_position(self, target_date: Optional[datetime] = None,
                               hours_ahead: int = 24) -> Dict:
        """
        태양 위치 예측
        
        Parameters:
        -----------
        target_date : datetime, optional
            예측 시작 날짜/시각 (기본: 현재)
        hours_ahead : int
            예측 시간 범위 (시간)
            
        Returns:
        --------
        dict
            시간별 태양 고도각, 방위각, 일출/일몰 등
        """
        if target_date is None:
            target_date = datetime.now()
        
        logger.info(f"{hours_ahead}시간 태양 위치 예측 시작")
        
        # 예측 시간 범위 생성
        times = pd.date_range(
            start=target_date,
            end=target_date + timedelta(hours=hours_ahead),
            freq='1H',
            tz='Asia/Seoul'
        )
        
        # pvlib를 사용한 태양 위치 계산
        solar_position = self.location.get_solarposition(times)
        
        # 일출/일몰 계산
        try:
            sunrise_sunset = self.location.get_sun_rise_set_transit(times[0])
        except Exception as e:
            logger.warning(f"일출/일몰 계산 오류: {e}")
            sunrise_sunset = {
                'sunrise': None,
                'sunset': None,
                'transit': None
            }
        
        # 최적 발전 시간대 계산 (고도각 > 30도)
        optimal_hours = solar_position[solar_position['elevation'] > 30]
        
        # 시간별 예상 일사량 계산
        estimated_irradiance = self._estimate_clear_sky_irradiance(solar_position)
        
        result = {
            'solar_positions': solar_position[['elevation', 'azimuth']],
            'sunrise': sunrise_sunset.get('sunrise'),
            'sunset': sunrise_sunset.get('sunset'),
            'solar_noon': sunrise_sunset.get('transit'),
            'optimal_generation_hours': len(optimal_hours),
            'max_elevation': solar_position['elevation'].max(),
            'max_elevation_time': solar_position['elevation'].idxmax(),
            'estimated_irradiance': estimated_irradiance,
            'daylight_hours': self._calculate_daylight_hours(sunrise_sunset)
        }
        
        logger.success("태양 위치 예측 완료")
        
        return result
    
    def calculate_optimal_tilt_angle(self, seasonal: bool = True) -> Dict:
        """
        최적 태양광 패널 경사각 계산
        
        Parameters:
        -----------
        seasonal : bool
            계절별 각도 포함 여부
            
        Returns:
        --------
        dict
            최적 경사각 정보
        """
        # 연간 최적각: 위도 - 10도
        annual_optimal = self.latitude - 10
        
        result = {
            'annual': round(annual_optimal, 1),
            'agri_pv_recommended': round(annual_optimal * 0.7, 1),  # 영농형 70%
            'reasoning': '영농형은 작물 재배를 위해 표준의 70% 각도 권장'
        }
        
        if seasonal:
            # 여름 최적각: 위도 - 15도
            summer_optimal = self.latitude - 15
            # 겨울 최적각: 위도 + 15도
            winter_optimal = self.latitude + 15
            
            result.update({
                'spring': round((annual_optimal + summer_optimal) / 2, 1),
                'summer': round(summer_optimal, 1),
                'fall': round((annual_optimal + winter_optimal) / 2, 1),
                'winter': round(winter_optimal, 1)
            })
        
        return result
    
    def predict_irradiance(self, target_date: Optional[datetime] = None,
                          days_ahead: int = 3) -> pd.DataFrame:
        """
        맑은 하늘 기준 일사량 예측
        
        Parameters:
        -----------
        target_date : datetime, optional
            예측 시작 날짜
        days_ahead : int
            예측 일수
            
        Returns:
        --------
        pd.DataFrame
            시간별 예상 일사량
        """
        if target_date is None:
            target_date = datetime.now()
        
        times = pd.date_range(
            start=target_date,
            end=target_date + timedelta(days=days_ahead),
            freq='1H',
            tz='Asia/Seoul'
        )
        
        # Clear sky 모델을 사용한 일사량 계산
        clear_sky = self.location.get_clearsky(times)
        
        # 영농형 태양광 특성 반영 (차광 및 효율)
        agri_pv_factor = 0.85  # 85% 효율
        
        result = pd.DataFrame({
            'ghi': clear_sky['ghi'] * agri_pv_factor,  # 전천일사량
            'dni': clear_sky['dni'] * agri_pv_factor,  # 직달일사량
            'dhi': clear_sky['dhi'] * agri_pv_factor,  # 산란일사량
        }, index=times)
        
        return result
    
    def calculate_sun_path(self, date: Optional[datetime] = None) -> pd.DataFrame:
        """
        특정 날짜의 태양 경로 계산
        
        Parameters:
        -----------
        date : datetime, optional
            계산 날짜 (기본: 오늘)
            
        Returns:
        --------
        pd.DataFrame
            일출부터 일몰까지 태양 위치
        """
        if date is None:
            date = datetime.now()
        
        # 해당 날짜 00:00 ~ 23:59
        times = pd.date_range(
            start=date.replace(hour=0, minute=0, second=0),
            end=date.replace(hour=23, minute=59, second=59),
            freq='10min',
            tz='Asia/Seoul'
        )
        
        solar_position = self.location.get_solarposition(times)
        
        # 태양이 지평선 위에 있는 시간만 필터링
        sun_path = solar_position[solar_position['elevation'] > 0]
        
        return sun_path
    
    def get_optimal_panel_orientation(self, mounting_type: str = 'fixed') -> Dict:
        """
        최적 패널 방위각 및 경사각 계산
        
        Parameters:
        -----------
        mounting_type : str
            'fixed': 고정형
            'single_axis': 단축 추적
            'dual_axis': 양축 추적
            
        Returns:
        --------
        dict
            최적 방위 정보
        """
        optimal_tilt = self.calculate_optimal_tilt_angle(seasonal=True)
        
        result = {
            'azimuth': 180,  # 남향 (북반구 기준)
            'tilt': optimal_tilt,
            'mounting_type': mounting_type
        }
        
        if mounting_type == 'single_axis':
            result['tracking_axis'] = 'north-south'
            result['expected_gain'] = '15-25% vs fixed'
        elif mounting_type == 'dual_axis':
            result['tracking_axes'] = 'both'
            result['expected_gain'] = '25-35% vs fixed'
        
        # 영농형 권장사항
        result['agri_pv_recommendation'] = {
            'type': 'fixed',
            'reason': '작물 재배 공간 확보 및 비용 절감',
            'tilt': optimal_tilt['agri_pv_recommended'],
            'row_spacing': '패널 높이의 3배 이상 권장'
        }
        
        return result
    
    def _estimate_clear_sky_irradiance(self, solar_position: pd.DataFrame) -> pd.Series:
        """
        태양 고도각 기반 일사량 추정
        
        Parameters:
        -----------
        solar_position : pd.DataFrame
            태양 위치 데이터
            
        Returns:
        --------
        pd.Series
            예상 일사량 (W/m²)
        """
        # 간단한 모델: GHI ≈ 1000 × sin(elevation) (맑은 날 기준)
        elevation_rad = np.radians(solar_position['elevation'])
        
        # 음수 값 (태양이 지평선 아래) 제거
        ghi = 1000 * np.sin(elevation_rad)
        ghi[ghi < 0] = 0
        
        return ghi
    
    def _calculate_daylight_hours(self, sunrise_sunset: Dict) -> float:
        """
        일조 시간 계산
        
        Parameters:
        -----------
        sunrise_sunset : dict
            일출/일몰 시각
            
        Returns:
        --------
        float
            일조 시간 (시간)
        """
        if sunrise_sunset.get('sunrise') and sunrise_sunset.get('sunset'):
            sunrise = sunrise_sunset['sunrise']
            sunset = sunrise_sunset['sunset']
            
            daylight = (sunset - sunrise).total_seconds() / 3600
            return round(daylight, 2)
        
        return 0.0
    
    def analyze_shading_impact(self, panel_height: float, row_spacing: float,
                               tilt_angle: float) -> Dict:
        """
        패널 간 그림자 영향 분석
        
        Parameters:
        -----------
        panel_height : float
            패널 최상단 높이 (m)
        row_spacing : float
            열 간 간격 (m)
        tilt_angle : float
            패널 경사각 (도)
            
        Returns:
        --------
        dict
            그림자 영향 분석 결과
        """
        # 동지 기준 최소 태양 고도각
        winter_min_elevation = 90 - self.latitude - 23.5
        
        # 그림자 길이 계산
        shadow_length = panel_height / np.tan(np.radians(winter_min_elevation))
        
        # 권장 간격 (그림자 길이의 1.2배)
        recommended_spacing = shadow_length * 1.2
        
        # 간섭 여부
        has_interference = row_spacing < shadow_length
        
        # 작물 일조량 감소율
        shading_ratio = min(shadow_length / row_spacing, 1.0) if row_spacing > 0 else 1.0
        crop_light_reduction = shading_ratio * 100
        
        return {
            'winter_min_elevation': round(winter_min_elevation, 1),
            'shadow_length_m': round(shadow_length, 2),
            'current_spacing_m': row_spacing,
            'recommended_spacing_m': round(recommended_spacing, 2),
            'has_shading_interference': has_interference,
            'crop_light_reduction_percent': round(crop_light_reduction, 1),
            'recommendation': self._get_spacing_recommendation(
                row_spacing, recommended_spacing
            )
        }
    
    def _get_spacing_recommendation(self, current: float, recommended: float) -> str:
        """간격 권장사항 생성"""
        if current >= recommended:
            return "✅ 적정 간격 유지"
        elif current >= recommended * 0.9:
            return "⚠️ 간격 다소 부족, 겨울철 그림자 주의"
        else:
            return f"❌ 간격 부족, 최소 {recommended:.1f}m 이상 권장"


if __name__ == "__main__":
    # 테스트 코드
    tracker = SolarTrackingPredictor(37.5665, 126.9780)
    
    # 1. 태양 위치 예측
    print("=== 24시간 태양 위치 예측 ===")
    solar_data = tracker.predict_solar_position(hours_ahead=24)
    
    print(f"일출: {solar_data['sunrise']}")
    print(f"일몰: {solar_data['sunset']}")
    print(f"정오: {solar_data['solar_noon']}")
    print(f"최대 고도각: {solar_data['max_elevation']:.1f}°")
    print(f"최적 발전 시간: {solar_data['optimal_generation_hours']}시간")
    
    # 2. 최적 경사각
    print("\n=== 최적 패널 경사각 ===")
    tilt_angles = tracker.calculate_optimal_tilt_angle(seasonal=True)
    for key, value in tilt_angles.items():
        print(f"{key}: {value}")
    
    # 3. 그림자 분석
    print("\n=== 그림자 영향 분석 ===")
    shading = tracker.analyze_shading_impact(
        panel_height=3.0,
        row_spacing=10.0,
        tilt_angle=25.0
    )
    for key, value in shading.items():
        print(f"{key}: {value}")

"""
영농형 태양광 사업성 분석 모듈
"""

import pandas as pd
import numpy as np
from pvlib import location
from typing import Dict, Tuple
from loguru import logger


class AgriPVFeasibilityAnalyzer:
    """영농형 태양광 사업성 분석 클래스"""
    
    def __init__(self, latitude: float, longitude: float, altitude: float = 100):
        """
        Parameters:
        -----------
        latitude : float
            설치 위치 위도
        longitude : float
            설치 위치 경도
        altitude : float
            해발 고도 (m)
        """
        self.location = location.Location(
            latitude=latitude,
            longitude=longitude,
            altitude=altitude,
            tz='Asia/Seoul'
        )
        
        logger.info(f"사업성 분석기 초기화: ({latitude:.4f}, {longitude:.4f})")
    
    def analyze_historical_feasibility(self, weather_data: pd.DataFrame, 
                                       years: int = 5) -> Dict:
        """
        과거 데이터 기반 사업성 평가
        
        Parameters:
        -----------
        weather_data : pd.DataFrame
            기상청 과거 데이터
        years : int
            분석 기간 (년)
            
        Returns:
        --------
        dict
            사업성 분석 리포트
        """
        logger.info(f"{years}년 사업성 분석 시작")
        
        # 1. 기본 통계 계산
        avg_sunshine_hours = self._calculate_annual_sunshine(weather_data)
        avg_irradiance = self._calculate_average_irradiance(weather_data)
        
        # 2. 계절별 변동성 분석
        seasonal_variance = self._calculate_seasonal_variance(weather_data)
        
        # 3. 악천후 일수 분석
        bad_weather_days = self._count_bad_weather_days(weather_data)
        
        # 4. 종합 점수 계산
        score = self._calculate_feasibility_score(
            avg_sunshine_hours,
            avg_irradiance,
            seasonal_variance,
            bad_weather_days
        )
        
        # 5. 예상 발전량 계산
        estimated_generation = self._estimate_annual_generation(
            avg_irradiance,
            system_capacity=100  # 기본 100kW
        )
        
        # 6. 영농 적합성 분석
        crop_compatibility = self._analyze_crop_compatibility(
            avg_irradiance,
            shading_ratio=0.3  # 30% 차광
        )
        
        # 7. 재무 분석
        financial_analysis = self._calculate_financial_metrics(
            estimated_generation,
            system_capacity=100
        )
        
        report = {
            'feasibility_score': score,
            'avg_sunshine_hours': avg_sunshine_hours,
            'avg_daily_irradiance': avg_irradiance,
            'estimated_annual_generation_kwh': estimated_generation,
            'seasonal_variance': seasonal_variance,
            'bad_weather_percentage': bad_weather_days / len(weather_data) * 100,
            'crop_compatibility': crop_compatibility,
            'financial_metrics': financial_analysis,
            'recommendation': self._generate_recommendation(score),
            'risk_assessment': self._assess_risks(weather_data)
        }
        
        logger.success(f"분석 완료 - 종합 점수: {score:.1f}")
        
        return report
    
    def _calculate_annual_sunshine(self, weather_data: pd.DataFrame) -> float:
        """연평균 일조시간 계산"""
        if 'sunshine_hours' not in weather_data.columns:
            logger.warning("일조시간 데이터 없음")
            return 0.0
        
        annual_avg = weather_data['sunshine_hours'].mean() * 365
        return round(annual_avg, 2)
    
    def _calculate_average_irradiance(self, weather_data: pd.DataFrame) -> float:
        """평균 일사량 계산 (kWh/m²/day)"""
        if 'solar_irradiance' not in weather_data.columns:
            logger.warning("일사량 데이터 없음")
            return 0.0
        
        # MJ/m² → kWh/m² 변환 (1 MJ = 0.278 kWh)
        avg_irradiance = weather_data['solar_irradiance'].mean() * 0.278
        return round(avg_irradiance, 2)
    
    def _calculate_seasonal_variance(self, weather_data: pd.DataFrame) -> float:
        """계절별 발전량 변동성 계산 (변동계수 %)"""
        if 'date' not in weather_data.columns or 'solar_irradiance' not in weather_data.columns:
            return 0.0
        
        weather_data['month'] = pd.to_datetime(weather_data['date']).dt.month
        monthly_avg = weather_data.groupby('month')['solar_irradiance'].mean()
        
        # 변동계수 = (표준편차 / 평균) × 100
        variance = (monthly_avg.std() / monthly_avg.mean()) * 100
        return round(variance, 2)
    
    def _count_bad_weather_days(self, weather_data: pd.DataFrame) -> int:
        """악천후 일수 계산"""
        bad_days = 0
        
        # 일조시간 < 2시간
        if 'sunshine_hours' in weather_data.columns:
            bad_days += len(weather_data[weather_data['sunshine_hours'] < 2])
        
        # 강수량 > 10mm (있을 경우)
        if 'precipitation' in weather_data.columns:
            bad_days += len(weather_data[weather_data['precipitation'] > 10])
        
        return bad_days
    
    def _calculate_feasibility_score(self, sunshine: float, irradiance: float,
                                     variance: float, bad_days: int) -> float:
        """
        종합 사업성 점수 계산 (0-100)
        
        가중치:
        - 일조시간: 40%
        - 일사량: 35%
        - 안정성(낮은 변동성): 15%
        - 날씨 안정성: 10%
        """
        # 일조시간 점수 (연 2000시간 = 100점)
        sunshine_score = min(sunshine / 2000 * 100, 100)
        
        # 일사량 점수 (4.5 kWh/m²/day = 100점)
        irradiance_score = min(irradiance / 4.5 * 100, 100)
        
        # 변동성 점수 (낮을수록 좋음, 50% 변동 = 0점)
        variance_score = max(100 - variance * 2, 0)
        
        # 날씨 안정성 점수 (악천후 50일 = 0점)
        weather_score = max(100 - bad_days / 365 * 200, 0)
        
        total_score = (
            sunshine_score * 0.40 +
            irradiance_score * 0.35 +
            variance_score * 0.15 +
            weather_score * 0.10
        )
        
        return round(total_score, 2)
    
    def _estimate_annual_generation(self, avg_irradiance: float, 
                                    system_capacity: float) -> float:
        """
        연간 예상 발전량 계산 (kWh)
        
        Parameters:
        -----------
        avg_irradiance : float
            평균 일사량 (kWh/m²/day)
        system_capacity : float
            시스템 용량 (kW)
        """
        # 영농형 태양광 특성
        module_efficiency = 0.15      # 모듈 효율 15%
        performance_ratio = 0.75      # 성능비 75% (일반보다 낮음)
        shading_loss = 0.10          # 차광 손실 10%
        
        annual_generation = (
            avg_irradiance * 365 *
            system_capacity *
            module_efficiency *
            performance_ratio *
            (1 - shading_loss)
        )
        
        return round(annual_generation, 2)
    
    def _analyze_crop_compatibility(self, avg_irradiance: float, 
                                    shading_ratio: float) -> Dict:
        """
        작물 재배 적합성 분석
        
        Parameters:
        -----------
        avg_irradiance : float
            평균 일사량 (kWh/m²/day)
        shading_ratio : float
            차광률 (0.3 = 30%)
        """
        # 차광 후 일사량
        crop_irradiance = avg_irradiance * (1 - shading_ratio)
        
        # 작물별 필요 일사량 (kWh/m²/day)
        crop_requirements = {
            '엽채류': {'requirement': 2.5, 'examples': '상추, 시금치, 케일'},
            '버섯류': {'requirement': 1.0, 'examples': '표고버섯, 느타리버섯'},
            '베리류': {'requirement': 3.0, 'examples': '블루베리, 딸기'},
            '약용작물': {'requirement': 1.5, 'examples': '인삼, 당귀'},
            '과채류': {'requirement': 4.0, 'examples': '고추, 가지'},
            '토마토': {'requirement': 4.5, 'examples': '방울토마토, 대추토마토'}
        }
        
        suitable_crops = []
        marginal_crops = []
        
        for crop, info in crop_requirements.items():
            if crop_irradiance >= info['requirement']:
                suitable_crops.append({
                    'category': crop,
                    'examples': info['examples'],
                    'suitability': '적합'
                })
            elif crop_irradiance >= info['requirement'] * 0.8:
                marginal_crops.append({
                    'category': crop,
                    'examples': info['examples'],
                    'suitability': '조건부 적합'
                })
        
        return {
            'shaded_irradiance': round(crop_irradiance, 2),
            'shading_ratio_percent': shading_ratio * 100,
            'suitable_crops': suitable_crops,
            'marginal_crops': marginal_crops,
            'recommendation': self._get_crop_recommendation(crop_irradiance)
        }
    
    def _calculate_financial_metrics(self, annual_generation: float,
                                     system_capacity: float) -> Dict:
        """
        재무 지표 계산
        
        Parameters:
        -----------
        annual_generation : float
            연간 발전량 (kWh)
        system_capacity : float
            시스템 용량 (kW)
        """
        # 단가 (2024년 기준)
        smp_price = 120  # SMP 평균 단가 (원/kWh)
        rec_price = 80   # REC 가중치 적용 단가 (원/kWh)
        
        # 연간 수익
        annual_revenue = annual_generation * (smp_price + rec_price)
        
        # 설치 비용 (영농형은 일반보다 20% 높음)
        installation_cost_per_kw = 1_800_000  # 180만원/kW
        total_installation_cost = system_capacity * installation_cost_per_kw
        
        # 연간 운영비 (설치비의 1.5%)
        annual_operating_cost = total_installation_cost * 0.015
        
        # 순수익
        net_annual_revenue = annual_revenue - annual_operating_cost
        
        # 회수 기간 (년)
        payback_period = total_installation_cost / net_annual_revenue
        
        # 20년 NPV (할인율 5%)
        discount_rate = 0.05
        npv = sum([
            net_annual_revenue / ((1 + discount_rate) ** year)
            for year in range(1, 21)
        ]) - total_installation_cost
        
        # IRR (내부수익률) 근사 계산
        irr = (net_annual_revenue / total_installation_cost) * 100
        
        return {
            'annual_revenue': round(annual_revenue, 0),
            'annual_operating_cost': round(annual_operating_cost, 0),
            'net_annual_revenue': round(net_annual_revenue, 0),
            'total_installation_cost': round(total_installation_cost, 0),
            'payback_period_years': round(payback_period, 1),
            'npv_20years': round(npv, 0),
            'irr_percent': round(irr, 2),
            'roi_20years_percent': round((npv / total_installation_cost) * 100, 1)
        }
    
    def _generate_recommendation(self, score: float) -> str:
        """점수 기반 추천 생성"""
        if score >= 85:
            return "🟢 매우 우수 - 영농형 태양광 사업 강력 추천"
        elif score >= 70:
            return "🟢 우수 - 높은 사업성, 진행 권장"
        elif score >= 55:
            return "🟡 보통 - 사업성 있음, 조건부 권장"
        elif score >= 40:
            return "🟡 미흡 - 추가 검토 필요, 신중한 접근 권장"
        else:
            return "🔴 부적합 - 다른 지역 검토 강력 권장"
    
    def _get_crop_recommendation(self, irradiance: float) -> str:
        """일사량 기반 작물 추천"""
        if irradiance >= 4.0:
            return "과채류 재배 적합 (고수익 작물 가능)"
        elif irradiance >= 3.0:
            return "베리류 또는 중간 일사량 작물 적합"
        elif irradiance >= 2.0:
            return "엽채류 재배 적합"
        elif irradiance >= 1.0:
            return "버섯류 또는 음지 작물 적합"
        else:
            return "작물 재배 어려움, 차광률 조정 필요"
    
    def _assess_risks(self, weather_data: pd.DataFrame) -> Dict:
        """위험 요소 평가"""
        risks = {
            'high_risk': [],
            'medium_risk': [],
            'low_risk': []
        }
        
        # 변동성 리스크
        if 'solar_irradiance' in weather_data.columns:
            variance = self._calculate_seasonal_variance(weather_data)
            if variance > 40:
                risks['high_risk'].append('계절별 발전량 변동이 매우 큼')
            elif variance > 25:
                risks['medium_risk'].append('계절별 발전량 변동 주의 필요')
        
        # 악천후 리스크
        bad_days = self._count_bad_weather_days(weather_data)
        bad_ratio = bad_days / len(weather_data)
        if bad_ratio > 0.30:
            risks['high_risk'].append('악천후 일수가 많음 (30% 이상)')
        elif bad_ratio > 0.20:
            risks['medium_risk'].append('악천후 일수 다소 많음')
        
        # 일조시간 리스크
        if 'sunshine_hours' in weather_data.columns:
            avg_sunshine = weather_data['sunshine_hours'].mean() * 365
            if avg_sunshine < 1500:
                risks['high_risk'].append('연간 일조시간 부족 (<1500시간)')
            elif avg_sunshine < 1800:
                risks['medium_risk'].append('연간 일조시간 다소 부족')
        
        # 리스크가 없으면 낮음 추가
        if not risks['high_risk'] and not risks['medium_risk']:
            risks['low_risk'].append('기상 조건 양호')
        
        return risks


if __name__ == "__main__":
    # 테스트 코드
    import sys
    import os
    
    # 현재 디렉토리를 경로에 추가
    current_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)
    
    from src.data.kma_collector import KMADataCollector
    from datetime import datetime, timedelta
    
    # 샘플 데이터 생성 (실제로는 KMA API에서 수집)
    dates = pd.date_range(start='2023-01-01', end='2023-12-31', freq='D')
    
    sample_data = pd.DataFrame({
        'date': dates,
        'sunshine_hours': np.random.normal(6.5, 2, len(dates)),
        'solar_irradiance': np.random.normal(15, 3, len(dates)),  # MJ/m²
        'temperature': np.random.normal(15, 10, len(dates))
    })
    
    # 분석 실행
    analyzer = AgriPVFeasibilityAnalyzer(37.5665, 126.9780)
    report = analyzer.analyze_historical_feasibility(sample_data, years=1)
    
    print("\n=== 영농형 태양광 사업성 분석 결과 ===")
    print(f"종합 점수: {report['feasibility_score']}")
    print(f"추천사항: {report['recommendation']}")
    print(f"\n연평균 일조시간: {report['avg_sunshine_hours']:.0f} 시간")
    print(f"평균 일사량: {report['avg_daily_irradiance']:.2f} kWh/m²/day")
    print(f"예상 연간 발전량: {report['estimated_annual_generation_kwh']:,.0f} kWh")
    
    print(f"\n재무 분석:")
    for key, value in report['financial_metrics'].items():
        print(f"  {key}: {value:,}")

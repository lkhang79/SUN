"""
기상청 API 데이터 수집 모듈
"""

import requests
from datetime import datetime, timedelta
import pandas as pd
from typing import Dict, Optional
import os
from dotenv import load_dotenv
from loguru import logger

load_dotenv()


class KMADataCollector:
    """기상청 API 데이터 수집 클래스"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('KMA_API_KEY')
        self.base_url = os.getenv('KMA_BASE_URL', 'https://apihub.kma.go.kr/api')
        
        if not self.api_key:
            raise ValueError("기상청 API 키가 필요합니다. .env 파일에 KMA_API_KEY를 설정하세요.")
        
        logger.info("기상청 데이터 수집기 초기화 완료")
    
    def get_historical_solar_data(self, location: Dict, start_date: datetime, 
                                   end_date: datetime) -> pd.DataFrame:
        """
        과거 일조량 및 기상 데이터 수집
        
        Parameters:
        -----------
        location : dict
            {'station_id': '108', 'name': '서울'}
        start_date : datetime
            시작 날짜
        end_date : datetime
            종료 날짜
            
        Returns:
        --------
        pd.DataFrame
            일별 기상 데이터 (일조시간, 일사량, 기온 등)
        """
        logger.info(f"과거 데이터 수집: {start_date} ~ {end_date}")
        
        endpoint = f"{self.base_url}/typ01/url/kma_sfctm2.php"
        
        params = {
            'tm1': start_date.strftime('%Y%m%d'),
            'tm2': end_date.strftime('%Y%m%d'),
            'stn': location['station_id'],
            'authKey': self.api_key,
            'help': 0
        }
        
        try:
            response = requests.get(endpoint, params=params, timeout=30)
            response.raise_for_status()
            
            df = self._parse_kma_data(response.text)
            logger.success(f"데이터 수집 완료: {len(df)} 행")
            
            return df
            
        except requests.RequestException as e:
            logger.error(f"API 요청 실패: {e}")
            raise
    
    def get_realtime_data(self, location: Dict) -> pd.DataFrame:
        """
        실시간 기상 데이터 수집
        
        Parameters:
        -----------
        location : dict
            {'station_id': '108', 'name': '서울'}
            
        Returns:
        --------
        pd.DataFrame
            현재 시각 기상 데이터
        """
        logger.info(f"실시간 데이터 수집: {location['name']}")
        
        endpoint = f"{self.base_url}/typ01/url/kma_sfcdd.php"
        
        current_time = datetime.now()
        
        params = {
            'tm': current_time.strftime('%Y%m%d%H'),
            'stn': location['station_id'],
            'authKey': self.api_key,
            'help': 0
        }
        
        try:
            response = requests.get(endpoint, params=params, timeout=30)
            response.raise_for_status()
            
            df = self._parse_realtime_data(response.text)
            logger.success("실시간 데이터 수집 완료")
            
            return df
            
        except requests.RequestException as e:
            logger.error(f"실시간 데이터 요청 실패: {e}")
            raise
    
    def get_forecast_data(self, location: Dict, days: int = 3) -> pd.DataFrame:
        """
        예보 데이터 수집 (단기예보)
        
        Parameters:
        -----------
        location : dict
            {'latitude': 37.5665, 'longitude': 126.9780}
        days : int
            예보 일수 (기본 3일)
            
        Returns:
        --------
        pd.DataFrame
            예보 데이터
        """
        logger.info(f"{days}일 예보 데이터 수집")
        
        # 기상청 단기예보 API
        endpoint = f"{self.base_url}/typ01/url/fct_shrt_reg.php"
        
        # 위경도를 격자 좌표로 변환 필요
        grid = self._convert_to_grid(location['latitude'], location['longitude'])
        
        base_date = datetime.now().strftime('%Y%m%d')
        base_time = self._get_base_time()
        
        params = {
            'base_date': base_date,
            'base_time': base_time,
            'nx': grid['nx'],
            'ny': grid['ny'],
            'authKey': self.api_key,
            'help': 0
        }
        
        try:
            response = requests.get(endpoint, params=params, timeout=30)
            response.raise_for_status()
            
            df = self._parse_forecast_data(response.text, days)
            logger.success(f"예보 데이터 수집 완료: {len(df)} 행")
            
            return df
            
        except requests.RequestException as e:
            logger.error(f"예보 데이터 요청 실패: {e}")
            raise
    
    def _parse_kma_data(self, raw_data: str) -> pd.DataFrame:
        """기상청 관측 데이터 파싱"""
        lines = raw_data.strip().split('\n')
        
        if len(lines) < 2:
            logger.warning("데이터가 비어있습니다")
            return pd.DataFrame()
        
        # 헤더 파싱
        headers = lines[0].split()
        
        # 데이터 파싱
        data = []
        for line in lines[1:]:
            values = line.split()
            if len(values) == len(headers):
                data.append(values)
        
        df = pd.DataFrame(data, columns=headers)
        
        # 데이터 타입 변환
        df = self._convert_data_types(df)
        
        return df
    
    def _parse_realtime_data(self, raw_data: str) -> pd.DataFrame:
        """실시간 데이터 파싱"""
        return self._parse_kma_data(raw_data)
    
    def _parse_forecast_data(self, raw_data: str, days: int) -> pd.DataFrame:
        """예보 데이터 파싱"""
        lines = raw_data.strip().split('\n')
        
        if len(lines) < 2:
            logger.warning("예보 데이터가 비어있습니다")
            return pd.DataFrame()
        
        headers = lines[0].split()
        data = []
        
        for line in lines[1:]:
            values = line.split()
            if len(values) == len(headers):
                data.append(values)
        
        df = pd.DataFrame(data, columns=headers)
        df = self._convert_data_types(df)
        
        # 요청한 일수만큼 필터링
        cutoff_date = datetime.now() + timedelta(days=days)
        df = df[pd.to_datetime(df['date']) <= cutoff_date]
        
        return df
    
    def _convert_data_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """데이터 타입 변환"""
        # 날짜 컬럼 변환
        if 'TM' in df.columns:
            df['date'] = pd.to_datetime(df['TM'], format='%Y%m%d', errors='coerce')
        
        # 숫자 컬럼 변환
        numeric_columns = ['TA', 'TD', 'HM', 'WS', 'PA', 'PS', 'SS', 'SI']
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 컬럼명 한글화
        column_mapping = {
            'TM': 'date',
            'TA': 'temperature',  # 기온
            'TD': 'dew_point',    # 이슬점온도
            'HM': 'humidity',     # 습도
            'WS': 'wind_speed',   # 풍속
            'PA': 'pressure',     # 현지기압
            'PS': 'sea_pressure', # 해면기압
            'SS': 'sunshine_hours',  # 일조시간
            'SI': 'solar_irradiance' # 일사량
        }
        
        df = df.rename(columns=column_mapping)
        
        return df
    
    def _convert_to_grid(self, lat: float, lon: float) -> Dict[str, int]:
        """
        위경도를 기상청 격자 좌표로 변환
        
        Parameters:
        -----------
        lat : float
            위도
        lon : float
            경도
            
        Returns:
        --------
        dict
            {'nx': x좌표, 'ny': y좌표}
        """
        # 기상청 격자 변환 상수
        RE = 6371.00877  # 지구 반경(km)
        GRID = 5.0       # 격자 간격(km)
        SLAT1 = 30.0     # 표준위도1
        SLAT2 = 60.0     # 표준위도2
        OLON = 126.0     # 기준점 경도
        OLAT = 38.0      # 기준점 위도
        XO = 43          # 기준점 X좌표
        YO = 136         # 기준점 Y좌표
        
        import math
        
        DEGRAD = math.pi / 180.0
        
        re = RE / GRID
        slat1 = SLAT1 * DEGRAD
        slat2 = SLAT2 * DEGRAD
        olon = OLON * DEGRAD
        olat = OLAT * DEGRAD
        
        sn = math.tan(math.pi * 0.25 + slat2 * 0.5) / math.tan(math.pi * 0.25 + slat1 * 0.5)
        sn = math.log(math.cos(slat1) / math.cos(slat2)) / math.log(sn)
        sf = math.tan(math.pi * 0.25 + slat1 * 0.5)
        sf = math.pow(sf, sn) * math.cos(slat1) / sn
        ro = math.tan(math.pi * 0.25 + olat * 0.5)
        ro = re * sf / math.pow(ro, sn)
        
        ra = math.tan(math.pi * 0.25 + lat * DEGRAD * 0.5)
        ra = re * sf / math.pow(ra, sn)
        
        theta = lon * DEGRAD - olon
        if theta > math.pi:
            theta -= 2.0 * math.pi
        if theta < -math.pi:
            theta += 2.0 * math.pi
        theta *= sn
        
        x = int(ra * math.sin(theta) + XO + 0.5)
        y = int(ro - ra * math.cos(theta) + YO + 0.5)
        
        return {'nx': x, 'ny': y}
    
    def _get_base_time(self) -> str:
        """
        현재 시각 기준 가장 최근 발표 시각 계산
        (기상청은 0200, 0500, 0800, 1100, 1400, 1700, 2000, 2300 발표)
        """
        now = datetime.now()
        hour = now.hour
        
        base_times = ['0200', '0500', '0800', '1100', '1400', '1700', '2000', '2300']
        
        for i in range(len(base_times) - 1, -1, -1):
            base_hour = int(base_times[i][:2])
            if hour >= base_hour:
                return base_times[i]
        
        # 자정 이전이면 전날 마지막 발표
        return '2300'


if __name__ == "__main__":
    # 테스트 코드
    collector = KMADataCollector()
    
    # 서울 관측소
    seoul = {'station_id': '108', 'name': '서울'}
    
    # 과거 1년 데이터 수집 테스트
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    try:
        df = collector.get_historical_solar_data(seoul, start_date, end_date)
        print(f"\n수집된 데이터:\n{df.head()}")
        print(f"\n데이터 정보:\n{df.info()}")
        
    except Exception as e:
        print(f"오류 발생: {e}")

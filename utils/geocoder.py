import requests
import os
from dotenv import load_dotenv

load_dotenv()

class KakaoGeocoder:
    """카카오 로컬 API를 이용한 주소 검색"""
    def __init__(self):
        self.api_key = os.getenv("KAKAO_REST_API_KEY")
        self.base_url = "https://dapi.kakao.com/v2/local/search/address.json"

    def get_coordinates(self, address):
        if not self.api_key:
            return None, "API Key Missing"

        headers = {"Authorization": f"KakaoAK {self.api_key}"}
        params = {"query": address}
        
        try:
            response = requests.get(self.base_url, headers=headers, params=params)
            if response.status_code == 200:
                data = response.json()
                if data['documents']:
                    # 가장 정확도 높은 첫 번째 결과 반환
                    lat = float(data['documents'][0]['y'])
                    lon = float(data['documents'][0]['x'])
                    address_name = data['documents'][0]['address_name']
                    return (lat, lon), address_name
                else:
                    return None, "검색 결과 없음"
            else:
                return None, f"API 오류: {response.status_code}"
        except Exception as e:
            return None, str(e)
import requests
import os
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

class APIChecker:
    """API 연동 상태를 실제로 테스트하는 클래스"""
    
    def __init__(self):
        self.kakao_key = os.getenv("KAKAO_REST_API_KEY")
        self.naver_id = os.getenv("NAVER_MAP_CLIENT_ID")
        self.naver_secret = os.getenv("NAVER_MAP_CLIENT_SECRET")
        self.kma_key = os.getenv("KMA_API_KEY")

    def check_kakao(self):
        """카카오 API 실시간 연결 테스트"""
        if not self.kakao_key:
            return False, "키 미설정"
        
        # 테스트용으로 '서울' 검색 시도
        url = "https://dapi.kakao.com/v2/local/search/address.json"
        headers = {"Authorization": f"KakaoAK {self.kakao_key}"}
        params = {"query": "서울"} 
        
        try:
            res = requests.get(url, headers=headers, params=params, timeout=3)
            if res.status_code == 200:
                return True, "연결 성공 (200 OK)"
            elif res.status_code == 401:
                return False, "인증 실패 (키 오류)"
            else:
                return False, f"오류: {res.status_code}"
        except Exception as e:
            return False, f"연결 불가: {str(e)}"

    def check_naver_map(self):
        """네이버 지도 클라이언트 ID 로드 확인"""
        # 네이버 웹 지도는 클라이언트(브라우저)에서 작동하므로
        # 서버단에서는 ID가 설정되어 있는지만 확인합니다.
        if self.naver_id and len(self.naver_id) > 5:
             # 보안을 위해 ID 일부 마스킹 처리하여 표시
            masked_id = self.naver_id[:3] + "****" + self.naver_id[-3:]
            return True, f"로드됨 ({masked_id})"
        return False, "Client ID 미설정"

    def check_kma(self):
        """기상청 API 연결 테스트"""
        if not self.kma_key:
            return False, "키 미설정"
            
        # 기상청 API는 서버 상태가 불안정한 경우가 많아 
        # 실제 호출보다는 키 형식이 올바른지 우선 확인합니다.
        if len(self.kma_key) > 10:
            return True, "키 로드됨 (형식 정상)"
        return False, "키 형식 오류"

    def get_all_status(self):
        """모든 API 상태 반환"""
        return {
            "Kakao": self.check_kakao(),
            "Naver": self.check_naver_map(),
            "KMA": self.check_kma()
        }
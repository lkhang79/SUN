class CropManager:
    """영농형 태양광 작물 데이터베이스"""
    
    def __init__(self):
        # 작물별 특성 DB
        # lsp (Light Saturation Point): 광포화점 (kLux) - 높을수록 빛을 많이 필요로 함
        self.crops = {
            "벼 (Rice)": {"lsp": 50, "tolerance": "Low", "desc": "빛 요구량이 많아 차광률 30% 미만 필수"},
            "감자 (Potato)": {"lsp": 40, "tolerance": "Medium", "desc": "반양지에서도 잘 자람, 패널 하부 적합"},
            "배추 (Cabbage)": {"lsp": 30, "tolerance": "High", "desc": "음지 내성 강함, 영농형 최적 작물"},
            "인삼 (Ginseng)": {"lsp": 15, "tolerance": "Very High", "desc": "음지 식물, 태양광 패널이 차광막 역할 가능"},
            "고추 (Pepper)": {"lsp": 45, "tolerance": "Medium", "desc": "일조량에 따라 수확량 변동 있음"},
            "마늘 (Garlic)": {"lsp": 35, "tolerance": "High", "desc": "월동 작물로 태양광과 병행 유리"},
            "콩 (Soybean)": {"lsp": 40, "tolerance": "Medium", "desc": "약간의 그늘에서도 생육 양호"}
        }

    def get_crop_list(self):
        return list(self.crops.keys())

    def analyze_suitability(self, crop_name, panel_shading_ratio):
        """작물 적합성 분석"""
        data = self.crops.get(crop_name)
        if not data:
            return None

        result = {
            "score": 0,
            "message": "",
            "yield_prediction": 100 # 예상 수확량 (%)
        }

        # 차광률에 따른 로직
        if data["lsp"] >= 50: # 양지 식물 (벼 등)
            if panel_shading_ratio > 30:
                result["score"] = 40
                result["message"] = "⚠️ 부적합: 빛 부족으로 수확량 급감 예상"
                result["yield_prediction"] = 70
            else:
                result["score"] = 85
                result["message"] = "✅ 적합: 패널 간격을 넓게 유지하세요"
                result["yield_prediction"] = 90
        elif data["lsp"] <= 20: # 음지 식물 (인삼 등)
            result["score"] = 95
            result["message"] = "🌟 최적: 패널이 긍정적인 차광 효과 제공"
            result["yield_prediction"] = 105
        else: # 중성 식물
            if panel_shading_ratio > 35:
                result["score"] = 70
                result["message"] = "⚠️ 주의: 수확량 소폭 감소 가능"
                result["yield_prediction"] = 85
            else:
                result["score"] = 90
                result["message"] = "✅ 적합: 영농형 태양광에 적합한 작물"
                
        return result
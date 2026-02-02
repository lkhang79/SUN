class MarketDataManager:
    """전력 시장(SMP, REC) 데이터 및 수익 분석 관리"""
    
    def __init__(self):
        # 2025년 기준 추정치
        self.default_smp = 135.0  # 원/kWh
        self.default_rec = 60000.0   # 원/1REC (1REC=1000kWh)
        
    def get_current_prices(self):
        return {"smp": self.default_smp, "rec": self.default_rec}

    def calculate_profit_details(self, capacity_kw, smp, rec_price, rec_weight=1.2):
        """
        수익 계산의 상세 과정을 포함하여 반환
        """
        # 1. 발전량 계산 (월 기준)
        # 한국 평균 일조시간 3.6시간, 30일 기준
        daily_gen = capacity_kw * 3.6
        monthly_gen = daily_gen * 30
        annual_gen = monthly_gen * 12
        
        # 2. SMP 수익 계산 (원단위 절사)
        smp_monthly_revenue = int(monthly_gen * smp)
        
        # 3. REC 수익 계산
        # 공식: 발전량(kWh) × 가중치 × (REC단가 / 1000)
        rec_unit_value = (rec_price / 1000) * rec_weight
        rec_monthly_revenue = int(monthly_gen * rec_unit_value)
        
        total_monthly_revenue = smp_monthly_revenue + rec_monthly_revenue
        
        return {
            "capacity": capacity_kw,
            "monthly_gen": monthly_gen,
            "annual_gen": annual_gen,
            "smp_price": smp,
            "rec_price": rec_price,
            "rec_weight": rec_weight,
            "rec_unit_value": rec_unit_value,
            "smp_revenue": smp_monthly_revenue,
            "rec_revenue": rec_monthly_revenue,
            "total_revenue": total_monthly_revenue
        }
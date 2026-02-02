import streamlit as st
import requests
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
import time
import os
import warnings

warnings.filterwarnings('ignore')

# ============================================================================
# 🎨 페이지 설정
# ============================================================================
st.set_page_config(
    page_title="영농형 태양광 AI 플랫폼 v9.0",
    page_icon="🌞",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 세션 상태 초기화
if 'lat' not in st.session_state: st.session_state.lat = 36.8931
if 'lon' not in st.session_state: st.session_state.lon = 126.6478
if 'address' not in st.session_state: st.session_state.address = "충청남도 당진시 석문면 (기본값)"
if 'map_key' not in st.session_state: st.session_state.map_key = 0

# 스타일링
st.markdown("""
<style>
    .main-header {
        font-family: 'Helvetica Neue', sans-serif;
        background: linear-gradient(90deg, #1565C0 0%, #0D47A1 100%);
        padding: 20px;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin-bottom: 20px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .expert-box {
        background-color: #f8f9fa;
        border-left: 5px solid #1565C0;
        padding: 15px;
        margin: 10px 0;
        border-radius: 5px;
    }
    .control-card {
        background-color: #e3f2fd;
        border: 2px solid #2196F3;
        border-radius: 10px;
        padding: 15px;
        text-align: center;
    }
    .warning-card {
        background-color: #ffebee;
        border: 2px solid #f44336;
        border-radius: 10px;
        padding: 15px;
        text-align: center;
    }
    .stTabs [aria-selected="true"] {
        background-color: #ffffff;
        border-top: 3px solid #1565C0;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# 🗺️ 3D 시각화 엔진 (NEW)
# ============================================================================
class PanelVisualizer:
    """태양광 패널 2D/3D 시각화 도구"""
    
    def draw_3d_panel(self, tilt_angle, azimuth_angle=180):
        """3D 입체 조감도 생성"""
        # 패널 크기 정의 (가로 2m, 세로 1m)
        width, height = 2, 1
        
        # 각도를 라디안으로 변환
        tilt_rad = np.radians(tilt_angle)
        azimuth_rad = np.radians(azimuth_angle) # 180도=정남향
        
        # 패널의 4개 꼭지점 좌표 계산 (기본 평면에서 회전 변환)
        # 1. 초기 좌표 (바닥에 누운 상태)
        x = np.array([-width/2, width/2, width/2, -width/2])
        y = np.array([0, 0, height, height]) # Y축이 경사 방향
        z = np.array([0, 0, 0, 0])
        
        # 2. X축 회전 (Tilt) - 패널을 일으켜 세움
        y_tilted = y * np.cos(tilt_rad) - z * np.sin(tilt_rad)
        z_tilted = y * np.sin(tilt_rad) + z * np.cos(tilt_rad)
        
        # 3. Z축 회전 (Azimuth) - 방위각 설정
        # 3D 좌표계 변환을 위해 약간의 보정 필요
        x_final = x * np.cos(azimuth_rad) - y_tilted * np.sin(azimuth_rad)
        y_final = x * np.sin(azimuth_rad) + y_tilted * np.cos(azimuth_rad)
        z_final = z_tilted
        
        # 시각화 (Plotly)
        fig = go.Figure()
        
        # 패널 (Mesh3d)
        fig.add_trace(go.Mesh3d(
            x=x_final, y=y_final, z=z_final,
            color='#1565C0', opacity=0.9,
            i=[0, 0], j=[1, 2], k=[2, 3], # 면 구성 인덱스
            name='태양광 패널',
            showscale=False
        ))
        
        # 지지대 (Line)
        for i in [2, 3]: # 위쪽 두 점만 지지대 그림
            fig.add_trace(go.Scatter3d(
                x=[x_final[i], x_final[i]], 
                y=[y_final[i], y_final[i]], 
                z=[z_final[i], 0],
                mode='lines',
                line=dict(color='gray', width=5),
                name='지지대'
            ))

        # 바닥 (Ground)
        grid_range = 2
        fig.add_trace(go.Mesh3d(
            x=[-grid_range, grid_range, grid_range, -grid_range],
            y=[-grid_range, -grid_range, grid_range, grid_range],
            z=[0, 0, 0, 0],
            color='#81C784', opacity=0.5,
            name='지면'
        ))

        # 레이아웃 설정
        fig.update_layout(
            title=f"3D 패널 시뮬레이션 (각도: {tilt_angle}°)",
            scene=dict(
                xaxis=dict(visible=False),
                yaxis=dict(visible=False),
                zaxis=dict(title="높이 (m)", range=[0, 2]),
                aspectmode='data'
            ),
            margin=dict(l=0, r=0, b=0, t=40),
            height=400
        )
        return fig

    def draw_2d_side_view(self, tilt_angle):
        """2D 측면 단면도 생성"""
        # 패널 길이 1m 가정
        L = 1.0
        rad = np.radians(tilt_angle)
        
        # 패널 끝점 좌표
        x_end = L * np.cos(rad)
        y_end = L * np.sin(rad)
        
        fig = go.Figure()
        
        # 패널 선
        fig.add_trace(go.Scatter(
            x=[0, x_end], y=[0, y_end],
            mode='lines+markers',
            line=dict(color='#1565C0', width=10),
            name='패널'
        ))
        
        # 바닥 선
        fig.add_trace(go.Scatter(
            x=[-0.2, 1.2], y=[0, 0],
            mode='lines',
            line=dict(color='green', width=2),
            name='지면'
        ))
        
        # 지지대
        fig.add_trace(go.Scatter(
            x=[x_end, x_end], y=[0, y_end],
            mode='lines',
            line=dict(color='gray', width=2, dash='dot'),
            name='높이'
        ))
        
        # 각도 표시 (Arc)
        t = np.linspace(0, rad, 20)
        r = 0.3
        fig.add_trace(go.Scatter(
            x=r*np.cos(t), y=r*np.sin(t),
            mode='lines', line=dict(color='red'), showlegend=False
        ))
        
        fig.add_annotation(x=r*np.cos(rad/2)+0.05, y=r*np.sin(rad/2)+0.05, text=f"{tilt_angle}°", showarrow=False, font=dict(size=15, color="red"))

        fig.update_layout(
            title="2D 측면도 (Side View)",
            xaxis=dict(range=[-0.2, 1.2], showgrid=False, title="거리 (m)"),
            yaxis=dict(range=[-0.1, 1.2], showgrid=False, title="높이 (m)", scaleanchor="x", scaleratio=1),
            height=300,
            margin=dict(l=20, r=20, b=20, t=40)
        )
        return fig

# ============================================================================
# API 및 데이터 클래스 (기존 유지)
# ============================================================================
API_KEYS = {
    'KAKAO_REST_API_KEY': os.getenv('KAKAO_REST_API_KEY'),
    'KMA_API_KEY': os.getenv('KMA_API_KEY')
}
KAKAO_API_KEY = API_KEYS['KAKAO_REST_API_KEY']
KMA_API_KEY = API_KEYS['KMA_API_KEY']

class RealGeocoder:
    def get_coords(self, address):
        try:
            url = "https://nominatim.openstreetmap.org/search"
            headers = {'User-Agent': 'SolarAI_Final_Fix'}
            params = {"q": address, "format": "json", "limit": 1}
            res = requests.get(url, params=params, headers=headers, timeout=5)
            data = res.json()
            if data: return float(data[0]['lat']), float(data[0]['lon']), data[0]['display_name']
            return None
        except: return None

class SmartSolarController:
    def analyze_tomorrow_action(self, forecast):
        wind, rain, snow, cloud = forecast.get('wind',0), forecast.get('rain',0), forecast.get('snow',0), forecast.get('cloud',0)
        if wind >= 10: return {"mode": "🚨 안전 모드 (강풍)", "angle": 0, "reason": f"강풍({wind}m/s) 예보. 수평 모드로 전환합니다.", "color": "red"}
        elif snow >= 5: return {"mode": "❄️ 제설 모드 (폭설)", "angle": 60, "reason": f"폭설({snow}cm) 예보. 눈 흘러내림 유도.", "color": "blue"}
        elif rain >= 10: return {"mode": "🌧️ 세정 모드 (호우)", "angle": 45, "reason": "호우 예보. 자연 세척 모드.", "color": "blue"}
        elif cloud >= 7: return {"mode": "☁️ 산란광 모드 (흐림)", "angle": 15, "reason": "흐린 날씨. 산란광 포집 극대화.", "color": "orange"}
        else: return {"mode": "☀️ 추적 모드 (맑음)", "angle": 30, "reason": "맑은 날씨. 발전 최적 각도 유지.", "color": "green"}

class KmaAdvancedAPI:
    def __init__(self, api_key=None): self.api_key = api_key
    def get_current_weather(self, stn_id): return {'temp': 22.5, 'wind': 3.2, 'humid': 45.0, 'sun_hr': 0.8, 'rain': 0.0, 'data_time': datetime.now().strftime("%Y-%m-%d %H:00")}
    def get_tomorrow_forecast(self, stn_id):
        scenarios = [{'desc': '맑음', 'wind': 3, 'rain': 0, 'snow': 0, 'cloud': 2}, {'desc': '강풍 주의', 'wind': 12, 'rain': 0, 'snow': 0, 'cloud': 4}]
        return np.random.choice(scenarios)
    def get_historical_data(self, stn_id, days):
        dates = pd.date_range(end=datetime.now(), periods=days)
        return pd.DataFrame({'datetime': dates, 'temp': np.random.uniform(10,30,days), 'sun_hr': np.random.uniform(0,12,days), 'wind': np.random.uniform(1,8,days), 'humid': np.random.uniform(30,80,days), 'rain': [0 if x>0.2 else x*10 for x in np.random.rand(days)]})

class FinancialAnalyzer:
    def __init__(self, capacity_kw): self.capacity = capacity_kw
    def analyze_profitability(self, installation_cost, maintenance_cost, smp, rec, weight=1.2, years=20):
        annual_gen = self.capacity * 3.6 * 365
        yearly_data = []
        cumulative = -installation_cost
        for y in range(1, years+1):
            gen = annual_gen * ((1-0.007)**(y-1))
            rev = (gen * smp) + (gen * weight * rec / 1000)
            net = rev - maintenance_cost
            cumulative += net
            yearly_data.append({'Year':y, 'Cumulative_Cash':cumulative})
        df = pd.DataFrame(yearly_data)
        roi = ((cumulative + installation_cost)/installation_cost)*100
        bep = "미달성"
        for i, r in df.iterrows():
            if r['Cumulative_Cash']>0: bep=f"{int(r['Year'])}년차"; break
        return df, roi, bep

class AgriCropManager:
    def __init__(self):
        self.crops = {'벼':80, '감자':90, '인삼':70, '배추':85, '마늘':88, '고추':75} # 데모 데이터 간소화
    def recommend_crops(self, t, s):
        return [('감자', 95, '반양지 작물'), ('배추', 88, '서늘한 기후 선호'), ('마늘', 82, '월동 작물')]

class SolarPowerAI:
    def predict_power(self, w, c): return w.get('sun_hr',0)*800/1000*c, {}
    def detect_anomaly(self, p, a): return "✅ 정상 가동" if a > p*0.7 else "⚠️ 주의"

# ============================================================================
# 🖥️ 메인 애플리케이션
# ============================================================================
def main():
    st.markdown('<div class="main-header"><h1>🌞 영농형 태양광 AI 플랫폼 v9.0</h1><p>3D Visualization & Smart Control</p></div>', unsafe_allow_html=True)

    geocoder = RealGeocoder()
    kma_api = KmaAdvancedAPI()
    controller = SmartSolarController()
    ai_model = SolarPowerAI()
    visualizer = PanelVisualizer() # [NEW] 시각화 엔진 초기화
    
    # --- 사이드바 ---
    with st.sidebar:
        st.header("⚙️ 제어 패널")
        input_address = st.text_input("📍 위치 설정", value=st.session_state.address)
        if st.button("🗺️ 주소 적용"):
            with st.spinner("위치 이동 중..."):
                coords = geocoder.get_coords(input_address)
                if coords:
                    st.session_state.lat, st.session_state.lon, st.session_state.address = coords
                    st.session_state.map_key += 1
                    st.success("완료!")
                    time.sleep(0.5); st.rerun()
                else: st.error("주소 확인 불가")
        st.info(f"**현재:** {st.session_state.address}")
        st.markdown("---")
        capacity = st.number_input("⚡ 용량 (kW)", 10, 5000, 100)
        shade_ratio = st.slider("☀️ 차광률 (%)", 20, 60, 30)
        st.caption("System v9.0 | 3D Added")

    fin_analyzer = FinancialAnalyzer(capacity)
    agri_manager = AgriCropManager()

    # 탭 구성
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 대시보드", "⚙️ 스마트 제어(3D)", "💰 금융분석", "🌱 작물추천", "📍 입지분석"])

    # TAB 1: 대시보드
    with tab1:
        st.subheader("📡 실시간 현황")
        with st.expander("ℹ️ 데이터 설명"): st.write("실시간 기상 기반 발전량 예측 및 시스템 상태 모니터링입니다.")
        w = kma_api.get_current_weather(95)
        pp, _ = ai_model.predict_power(w, capacity)
        ap = pp * np.random.uniform(0.8, 1.0)
        c1, c2, c3 = st.columns(3)
        with c1: st.metric("현재 발전량", f"{ap:.2f} kW", f"{ap-pp:.2f} kW")
        with c2: st.metric("누적 발전량", f"{ap*6:.1f} kWh")
        with c3: st.metric("상태", ai_model.detect_anomaly(pp, ap).split()[1])
        st.line_chart(pd.DataFrame({'AI예측':np.random.rand(10)*100, '실제':np.random.rand(10)*90}))

    # TAB 2: 스마트 제어 (3D 기능 추가됨!)
    with tab2:
        st.header("⚙️ 스마트 제어 & 3D 시뮬레이션")
        
        c_map, c_ctrl = st.columns([1, 1])
        
        with c_map:
            st.subheader("📍 설치 구역 지도")
            m = folium.Map(location=[st.session_state.lat, st.session_state.lon], zoom_start=17)
            folium.Marker([st.session_state.lat, st.session_state.lon], icon=folium.Icon(color="red", icon="bolt", prefix="fa")).add_to(m)
            st_folium(m, height=400, key=f"map_{st.session_state.map_key}")

        with c_ctrl:
            st.subheader("📅 제어 모드 (AI 추천)")
            forecast = kma_api.get_tomorrow_forecast(95)
            action = controller.analyze_tomorrow_action(forecast)
            
            # 제어 카드
            st.markdown(f"""
            <div class="{'warning-card' if action['color']=='red' else 'control-card'}">
                <h3 style="margin:0; color:{action['color']};">{action['mode']}</h3>
                <h1 style="font-size:3.5em; margin:10px 0;">{action['angle']}°</h1>
                <p><b>{forecast['desc']}</b> 예보에 따른 최적 각도</p>
            </div>
            """, unsafe_allow_html=True)
            
            if st.button("📡 각도 변경 적용"):
                with st.spinner("각도 조절 중..."): time.sleep(1)
                st.success("설정 완료!")

        st.markdown("---")
        st.subheader("🧊 패널 각도 시각화 (2D/3D Simulation)")
        
        # 3D 시각화 영역
        c_3d, c_2d = st.columns([1.5, 1])
        
        with c_3d:
            # 3D Plotly 차트 호출
            fig_3d = visualizer.draw_3d_panel(action['angle'])
            st.plotly_chart(fig_3d, use_container_width=True)
            st.caption("👆 마우스로 드래그하여 3D로 돌려보세요!")
            
        with c_2d:
            # 2D 단면도 호출
            fig_2d = visualizer.draw_2d_side_view(action['angle'])
            st.plotly_chart(fig_2d, use_container_width=True)

    # TAB 3: 금융
    with tab3:
        st.subheader("💰 수익성 분석")
        c1, c2, c3 = st.columns(3)
        cost = st.number_input("투자비(만원)", value=capacity*130) * 10000
        if st.button("분석 실행"):
            df, roi, bep = fin_analyzer.analyze_profitability(cost, cost*0.01, 140, 65000)
            c1.metric("ROI", f"{roi:.1f}%"); c2.metric("BEP", bep); c3.metric("순수익", f"{df.iloc[-1]['Cumulative_Cash']/1e8:.2f}억")
            st.bar_chart(df.set_index('Year')['Cumulative_Cash'])

    # TAB 4: 작물
    with tab4:
        st.subheader("🌱 추천 작물")
        recs = agri_manager.recommend_crops(18.5, shade_ratio)
        for i, (n, s, d) in enumerate(recs):
            st.info(f"{i+1}위 {n} ({s}점): {d}")

    # TAB 5: 입지
    with tab5:
        st.subheader("📍 입지 분석")
        df = kma_api.get_historical_data(95, 30)
        fig = px.scatter_matrix(df, dimensions=['temp','sun_hr','wind'], color='sun_hr')
        st.plotly_chart(fig, use_container_width=True)

if __name__ == "__main__":
    main()
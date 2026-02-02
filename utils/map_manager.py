import os
from dotenv import load_dotenv

load_dotenv()

class MapManager:
    """네이버 Web Dynamic Map HTML 생성"""
    def __init__(self):
        self.client_id = os.getenv("NAVER_MAP_CLIENT_ID")
        
    def get_naver_map_html(self, lat, lon, height=500):
        if not self.client_id:
            return f"<div style='padding:20px; color:red;'>⚠️ .env 파일에 NAVER_MAP_CLIENT_ID가 설정되지 않았습니다.</div>"

        # HTML/JS 템플릿 (위성, 지적편집도 컨트롤 포함)
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
            <script type="text/javascript" src="https://oapi.map.naver.com/openapi/v3/maps.js?ncpClientId={self.client_id}"></script>
            <style>
                body, html {{ margin: 0; padding: 0; height: 100%; overflow: hidden; }}
                #map {{ width: 100%; height: {height}px; }}
            </style>
        </head>
        <body>
            <div id="map"></div>
            <script>
                var position = new naver.maps.LatLng({lat}, {lon});
                
                var mapOptions = {{
                    center: position,
                    zoom: 17,
                    mapTypeControl: true,
                    mapTypeControlOptions: {{
                        style: naver.maps.MapTypeControlStyle.BUTTON,
                        position: naver.maps.Position.TOP_RIGHT
                    }},
                    zoomControl: true,
                    scaleControl: true,
                    logoControl: false,
                    mapDataControl: false,
                    mapTypeId: naver.maps.MapTypeId.SATELLITE // 기본 위성지도
                }};
                
                var map = new naver.maps.Map('map', mapOptions);
                
                // 지적편집도 레이어 (영농형 태양광 필수)
                var cadastralLayer = new naver.maps.CadastralLayer();
                
                var btn = document.createElement('button');
                btn.innerHTML = '📐 지적도 On/Off';
                btn.style.cssText = 'position:absolute;top:10px;left:10px;z-index:100;padding:5px;background:white;border:1px solid #ccc;cursor:pointer;';
                document.body.appendChild(btn);
                
                btn.addEventListener('click', function(e) {{
                    if (cadastralLayer.getMap()) {{
                        cadastralLayer.setMap(null);
                        btn.style.background = 'white';
                        btn.style.color = 'black';
                    }} else {{
                        cadastralLayer.setMap(map);
                        btn.style.background = '#FF6B35';
                        btn.style.color = 'white';
                    }}
                }});

                var marker = new naver.maps.Marker({{
                    position: position,
                    map: map,
                    animation: naver.maps.Animation.BOUNCE
                }});
            </script>
        </body>
        </html>
        """
        return html
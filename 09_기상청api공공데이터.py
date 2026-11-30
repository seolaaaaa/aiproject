
import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import unquote

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="오늘의 날씨",
    page_icon="☀️",
    layout="wide"
)

KST = ZoneInfo("Asia/Seoul")

BASE_URL = (
    "https://apis.data.go.kr/1360000/"
    "VilageFcstInfoService_2.0"
)

# 전국 주요 도시와 기상청 예보 격자 좌표
CITIES = {
    "서울특별시": (60, 127),
    "부산광역시": (98, 76),
    "대구광역시": (89, 90),
    "인천광역시": (55, 124),
    "광주광역시": (58, 74),
    "대전광역시": (67, 100),
    "울산광역시": (102, 84),
    "세종특별자치시": (66, 103),
    "수원시": (60, 121),
    "춘천시": (73, 134),
    "청주시": (69, 106),
    "전주시": (63, 89),
    "포항시": (102, 94),
    "창원시": (90, 77),
    "제주시": (52, 38)
}

# ==========================================
# 2. 디자인
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #FAF8F4;
    color: #51483F;
}

.block-container {
    max-width: 1150px;
    padding-top: 2rem;
}

h1, h2, h3 {
    color: #51483F !important;
}

.weather-card {
    background-color: #FFFFFF;
    border: 1px solid #EAE3D9;
    border-radius: 20px;
    padding: 24px;
    margin-bottom: 15px;
}

.main-weather {
    background: linear-gradient(135deg, #FFFFFF, #F1EBDD);
    border: 1px solid #E8DFD1;
    border-radius: 24px;
    padding: 35px;
    text-align: center;
}

.temperature {
    font-size: 76px;
    font-weight: 700;
    color: #65594B;
    margin: 5px 0;
}

.weather-icon {
    font-size: 55px;
}

.weather-info {
    font-size: 17px;
    color: #827566;
}

.forecast-time {
    background-color: #FFFFFF;
    border: 1px solid #EAE3D9;
    border-radius: 16px;
    padding: 17px 10px;
    text-align: center;
    min-height: 190px;
}

.forecast-icon {
    font-size: 30px;
}

.forecast-temp {
    font-size: 24px;
    font-weight: bold;
    color: #65594B;
}

.small-info {
    color: #8C8175;
    font-size: 13px;
}

div[data-testid="stSelectbox"] {
    background-color: white;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. API 키 불러오기
# ==========================================

try:
    API_KEY = unquote(str(st.secrets["kma_api"]).strip())

except Exception:
    st.error(
        "API 키를 찾을 수 없습니다. "
        "Streamlit Cloud의 Settings → Secrets에서 "
        "kma_api 설정을 확인해 주세요."
    )
    st.stop()

# ==========================================
# 4. 기상청 발표 시각 계산
# ==========================================

def get_latest_forecast_time():
    now = datetime.now(KST)
    cutoff = now - timedelta(minutes=10)

    base_times = [
        "0200", "0500", "0800", "1100",
        "1400", "1700", "2000", "2300"
    ]

    candidates = []

    for day_offset in [-1, 0]:
        date = (now + timedelta(days=day_offset)).date()

        for t in base_times:
            dt = datetime.strptime(
                date.strftime("%Y%m%d") + t,
                "%Y%m%d%H%M"
            ).replace(tzinfo=KST)

            if dt <= cutoff:
                candidates.append(dt)

    latest = max(candidates)

    return (
        latest.strftime("%Y%m%d"),
        latest.strftime("%H%M")
    )


def get_latest_observation_time():
    now = datetime.now(KST)
    cutoff = now - timedelta(minutes=10)

    hour = cutoff.replace(minute=0, second=0, microsecond=0)

    return hour.strftime("%Y%m%d"), hour.strftime("%H00")


# ==========================================
# 5. 기상청 단기예보 API
# ==========================================

@st.cache_data(ttl=600)
def get_forecast(nx, ny, base_date, base_time, api_key):

    url = BASE_URL + "/getVilageFcst"

    params = {
        "serviceKey": api_key,
        "pageNo": 1,
        "numOfRows": 1000,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    header = data.get("response", {}).get("header", {})

    if header.get("resultCode") != "00":
        raise ValueError(
            "기상청 예보 API 오류: "
            + str(header.get("resultMsg", "알 수 없는 오류"))
        )

    items = (
        data.get("response", {})
        .get("body", {})
        .get("items", {})
        .get("item", [])
    )

    if not items:
        raise ValueError("예보 데이터가 없습니다.")

    return items


# ==========================================
# 6. 현재 기온 API
# ==========================================

@st.cache_data(ttl=600)
def get_current_temperature(
    nx, ny, base_date, base_time, api_key
):

    url = BASE_URL + "/getUltraSrtNcst"

    params = {
        "serviceKey": api_key,
        "pageNo": 1,
        "numOfRows": 100,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    header = data.get("response", {}).get("header", {})

    if header.get("resultCode") != "00":
        return None

    items = (
        data.get("response", {})
        .get("body", {})
        .get("items", {})
        .get("item", [])
    )

    for item in items:
        if item["category"] == "T1H":
            return float(item["obsrValue"])

    return None


# ==========================================
# 7. 날씨 정보 변환
# ==========================================

def weather_status(sky, pty):

    pty = str(pty)
    sky = str(sky)

    if pty == "1":
        return "🌧️", "비"
    elif pty == "2":
        return "🌨️", "비/눈"
    elif pty == "3":
        return "❄️", "눈"
    elif pty == "4":
        return "🌦️", "소나기"
    elif pty == "5":
        return "🌦️", "빗방울"
    elif pty == "6":
        return "🌨️", "빗방울눈날림"
    elif pty == "7":
        return "🌨️", "눈날림"

    if sky == "1":
        return "☀️", "맑음"
    elif sky == "3":
        return "🌤️", "구름 많음"
    elif sky == "4":
        return "☁️", "흐림"

    return "🌤️", "정보 없음"


def get_value(data, category):

    for item in data:
        if item["category"] == category:
            return item["fcstValue"]

    return "-"


def to_float(value):

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


# ==========================================
# 8. 특정 날짜와 시간의 예보 찾기
# ==========================================

def get_time_forecast(items, target_date, target_time):

    target = datetime.strptime(
        target_date + target_time,
        "%Y%m%d%H%M"
    )

    grouped = {}

    for item in items:

        if item["fcstDate"] != target_date:
            continue

        time = item["fcstTime"]

        grouped.setdefault(time, []).append(item)

    if not grouped:
        return None

    # 요청한 시간과 가장 가까운 같은 날짜의 예보
    nearest_time = min(
        grouped.keys(),
        key=lambda t: abs(
            datetime.strptime(
                target_date + t,
                "%Y%m%d%H%M"
            ) - target
        )
    )

    return grouped[nearest_time]


# ==========================================
# 9. 오늘의 최저 / 최고 기온
# ==========================================

def get_daily_min_max(items, target_date):

    day_items = [
        item for item in items
        if item["fcstDate"] == target_date
    ]

    min_values = [
        to_float(item["fcstValue"])
        for item in day_items
        if item["category"] == "TMN"
    ]

    max_values = [
        to_float(item["fcstValue"])
        for item in day_items
        if item["category"] == "TMX"
    ]

    min_values = [v for v in min_values if v is not None]
    max_values = [v for v in max_values if v is not None]

    # 최저 / 최고 기온 항목이 없을 경우 TMP로 대체
    temperatures = [
        to_float(item["fcstValue"])
        for item in day_items
        if item["category"] == "TMP"
    ]

    temperatures = [
        v for v in temperatures if v is not None
    ]

    low = (
        min(min_values) if min_values
        else min(temperatures) if temperatures
        else None
    )

    high = (
        max(max_values) if max_values
        else max(temperatures) if temperatures
        else None
    )

    return low, high


# ==========================================
# 10. 화면 제목
# ==========================================

st.title("☀️ 오늘의 날씨")
st.write("기상청 단기예보로 확인하는 전국 날씨")

now = datetime.now(KST)

st.caption(
    f"기준 시각: {now.strftime('%Y년 %m월 %d일 %H:%M')}"
)

st.divider()

# ==========================================
# 11. 지역 선택
# ==========================================

col1, col2 = st.columns([3, 1])

with col1:

    city = st.selectbox(
        "📍 날씨를 확인할 지역을 선택하세요.",
        list(CITIES.keys())
    )

with col2:

    st.write("")
    st.write("")

    if st.button("🔄 날씨 새로고침"):
        st.cache_data.clear()
        st.rerun()

nx, ny = CITIES[city]

# ==========================================
# 12. API 데이터 불러오기
# ==========================================

try:

    base_date, base_time = get_latest_forecast_time()

    forecast_data = get_forecast(
        nx, ny,
        base_date,
        base_time,
        API_KEY
    )

    obs_date, obs_time = get_latest_observation_time()

    current_temp = get_current_temperature(
        nx, ny,
        obs_date,
        obs_time,
        API_KEY
    )

except Exception as e:

    st.error(
        "날씨 정보를 불러오지 못했습니다.\n\n"
        f"오류 내용: {e}"
    )

    st.info(
        "API 활용 승인 상태, 인증키, "
        "기상청 API 호출 제한을 확인해 주세요."
    )

    st.stop()


# ==========================================
# 13. 오늘 날씨 표시
# ==========================================

today = now.date()
today_str = today.strftime("%Y%m%d")

# 현재 시각과 가장 가까운 예보
current_forecast = get_time_forecast(
    forecast_data,
    today_str,
    now.strftime("%H00")
)

if current_forecast is None:

    current_forecast = get_time_forecast(
        forecast_data,
        today_str,
        "1200"
    )

if current_forecast is None:

    st.error("오늘의 날씨 예보를 찾을 수 없습니다.")
    st.stop()

sky = get_value(current_forecast, "SKY")
pty = get_value(current_forecast, "PTY")
pop = get_value(current_forecast, "POP")

icon, status = weather_status(sky, pty)

if current_temp is None:
    current_temp = to_float(
        get_value(current_forecast, "TMP")
    )

if current_temp is None:
    st.error("현재 기온 정보를 찾을 수 없습니다.")
    st.stop()

low, high = get_daily_min_max(
    forecast_data,
    today_str
)

low_text = f"{low:.1f}°" if low is not None else "-"
high_text = f"{high:.1f}°" if high is not None else "-"

st.markdown(f"""
<div class="main-weather">
    <div class="weather-info">{today.strftime('%Y년 %m월 %d일')}</div>
    <h2>{city}</h2>
    <div class="weather-icon">{icon}</div>
    <div class="temperature">{current_temp:.1f}°</div>
    <h3>{status}</h3>
    <div class="weather-info">
        최저 {low_text} &nbsp; | &nbsp; 최고 {high_text}
    </div>
    <br>
    <div class="weather-info">
        강수 확률 &nbsp; <b>{pop}%</b>
    </div>
</div>
""", unsafe_allow_html=True)


# ==========================================
# 14. 3일간 시간대별 예보
# ==========================================

st.divider()

st.header("📅 3일간 시간대별 날씨")

st.caption(
    "아침 07시 · 정오 12시 · 저녁 19시"
)

time_settings = [
    ("아침", "0700"),
    ("정오", "1200"),
    ("저녁", "1900")
]

for day_offset in range(3):

    forecast_date = today + timedelta(days=day_offset)
    date_str = forecast_date.strftime("%Y%m%d")

    st.subheader(
        f"{forecast_date.strftime('%m월 %d일')} "
        f"({['월','화','수','목','금','토','일'][forecast_date.weekday()]})"
    )

    day_low, day_high = get_daily_min_max(
        forecast_data,
        date_str
    )

    if day_low is not None and day_high is not None:

        st.caption(
            f"예상 최저 {day_low:.1f}° "
            f"· 예상 최고 {day_high:.1f}°"
        )

    columns = st.columns(3)

    for col, (period, target_time) in zip(
        columns, time_settings
    ):

        with col:

            time_data = get_time_forecast(
                forecast_data,
                date_str,
                target_time
            )

            if time_data is None:

                st.markdown("""
                <div class="forecast-time">
                    <b>예보 없음</b>
                </div>
                """, unsafe_allow_html=True)

                continue

            temp = get_value(time_data, "TMP")
            sky = get_value(time_data, "SKY")
            pty = get_value(time_data, "PTY")
            pop = get_value(time_data, "POP")
            pcp = get_value(time_data, "PCP")

            icon, status = weather_status(sky, pty)

            if pcp == "강수없음":
                rain = "없음"
            elif pcp == "적설없음":
                rain = "없음"
            elif pcp == "0":
                rain = "없음"
            elif pcp == "-":
                rain = "정보 없음"
            else:
                rain = pcp

            st.markdown(f"""
            <div class="forecast-time">
                <div class="small-info">{period}</div>
                <b>{target_time[:2]}시</b>
                <div class="forecast-icon">{icon}</div>
                <div>{status}</div>
                <div class="forecast-temp">{temp}°</div>
                <div class="small-info">
                    강수 확률 {pop}%
                </div>
                <div class="small-info">
                    강수량 {rain}
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.write("")

# ==========================================
# 15. 하단 안내
# ==========================================

st.divider()

st.caption(
    "자료 출처: 기상청 단기예보 조회서비스 "
    "(공공데이터포털)"
)

st.caption(
    "기상청 예보 발표 시각과 자료 제공 상황에 따라 "
    "일부 시간대의 예보가 없을 수 있습니다."
)

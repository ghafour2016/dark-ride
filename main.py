
import math
from dataclasses import dataclass
import streamlit as st

# -------------------------
# Core Calculation Logic
# -------------------------
@dataclass
class RideParams:
    vehicles: int
    seats_per_vehicle: int
    load_factor: float        # 0..1
    track_length_m: float
    inter_turn_distance_m: float   # kept in UI but NOT used in calculations
    approx_turns: int
    stop_points: int               # Screen & Stop Points (count)
    stop_dwell_sec: float          # dwell time per stop point
    vehicle_type: str              # "V1" or "V2"
    top_speed_mps: float
    accel_mps2: float
    fixed_dispatch_sec: float      # minimum dispatch interval (s), default 45

@dataclass
class RideMetrics:
    motion_time_sec: float
    stop_dwell_total_sec: float
    ride_duration_sec: float
    effective_blocks: int
    block_spacing_sec: float
    dispatch_interval_sec: float
    dispatches_per_hour: float
    vehicles_on_course_est: int
    cycle_time_per_vehicle_sec: float
    cycles_per_hour_per_vehicle: float
    capacity_pph: float
    avg_speed_mps: float

def time_from_rest_over_distance(distance_m: float, v_max: float, a: float) -> float:
    """Minimal time to cover distance starting and ending at rest with accel limit a and speed cap v_max."""
    if distance_m <= 0 or v_max <= 0 or a <= 0:
        return 0.0
    d_accel = 0.5 * (v_max**2) / a  # distance to accel to v_max
    if distance_m >= 2.0 * d_accel:
        # accelerate to v_max, cruise, decelerate to rest symmetrically
        t_accel = v_max / a
        d_cruise = distance_m - 2.0 * d_accel
        t_cruise = d_cruise / v_max
        return 2.0 * t_accel + t_cruise
    else:
        # never reaches v_max: symmetric triangular profile
        return math.sqrt(2.0 * distance_m / a)

def compute_metrics(p: RideParams) -> RideMetrics:
    # NOTE: per your rule, "inter_turn_distance_m" DOES NOT affect calculations.
    # Compute motion time for whole track start-stop
    motion_time = time_from_rest_over_distance(p.track_length_m, p.top_speed_mps, p.accel_mps2)

    # Dwell across screen/stop points
    stop_dwell_total = p.stop_points * p.stop_dwell_sec

    # Total ride duration (motion + scripted stops)
    ride_duration = motion_time + stop_dwell_total

    # Blocks: stop_points + 1
    effective_blocks = max(1, p.stop_points + 1)
    block_spacing = ride_duration / effective_blocks  # how closely vehicles can be spaced on-course

    # Headway: can't be faster than fixed 45s rule, and can't be faster than block spacing
    dispatch_interval = max(p.fixed_dispatch_sec, block_spacing)
    dispatches_per_hour = 3600.0 / dispatch_interval if dispatch_interval > 0 else 0.0

    # Vehicles simultaneously on course (ceil of ride_duration/headway, but not more than fleet size)
    vehicles_on_course_est = min(
        p.vehicles,
        int((ride_duration / dispatch_interval) + 0.9999)
    ) if dispatch_interval > 0 else p.vehicles

    # Vehicle cycle time ~ N * headway
    cycle_time_per_vehicle_sec = p.vehicles * dispatch_interval if dispatch_interval > 0 else 0.0

    # cycles per hour per vehicle is limited by fleet headway AND full ride duration
    cph_headway_limited = 3600.0 / cycle_time_per_vehicle_sec if cycle_time_per_vehicle_sec > 0 else 0.0
    cph_ride_limited = 3600.0 / ride_duration if ride_duration > 0 else 0.0
    cycles_per_hour_per_vehicle = min(cph_headway_limited, cph_ride_limited)

    # Capacity (pph) with single metric
    capacity_pph = dispatches_per_hour * p.seats_per_vehicle * p.load_factor

    avg_speed = p.track_length_m / motion_time if motion_time > 0 else 0.0

    return RideMetrics(
        motion_time_sec=motion_time,
        stop_dwell_total_sec=stop_dwell_total,
        ride_duration_sec=ride_duration,
        effective_blocks=effective_blocks,
        block_spacing_sec=block_spacing,
        dispatch_interval_sec=dispatch_interval,
        dispatches_per_hour=dispatches_per_hour,
        vehicles_on_course_est=vehicles_on_course_est,
        cycle_time_per_vehicle_sec=cycle_time_per_vehicle_sec,
        cycles_per_hour_per_vehicle=cycles_per_hour_per_vehicle,
        capacity_pph=capacity_pph,
        avg_speed_mps=avg_speed
    )

# -------------------------
# UI Texts (EN / TR)
# -------------------------
TEXTS = {
    "EN": {
        "page_title": "Dark Ride Cycle & Capacity Calculator",
        "title": "Dark Ride Cycle & Capacity Calculator",
        "language": "Language",
        "vehicle_type": "Vehicle Type",
        "v1": "V1 (1.8 m/s, 1.8 m/s²)",
        "v2": "V2 (1.0 m/s, 1.0 m/s²)",
        "selected_info": "Selected: **{vt}** | Top speed: **{v} m/s** | Acceleration: **{a} m/s²**",
        "inputs": "Inputs",
        "vehicles": "Number of vehicles",
        "seats": "Seats per vehicle",
        "load_factor": "Load factor",
        "track_len": "Track length (m)",
        "inter_turn": "Average inter-turn distance (m) (does not affect)",
        "turns": "Turns (approx)",
        "stop_points": "Screen & Stop Points (count)",
        "stop_dwell": "Stop dwell per point (s)",
        "fixed_dispatch": "Fixed dispatch (s, min)",
        "results": "Results",
        "dispatch": "Dispatch (s)",
        "dph": "Dispatches per hour",
        "cap": "Capacity (pph)",
        "on_course": "Vehicles on course (est.)",
        "cycles_per_vehicle": "Cycles/hour per vehicle",
        "ride_motion": "Ride motion time (s)",
        "ride_stops": "Total stop dwell (s)",
        "ride_total": "Total ride duration (s)",
        "avg_speed": "Avg speed over track (m/s)",
        "blocks": "Effective blocks",
        "block_spacing": "Block spacing (s)"
    },
    "TR": {
        "page_title": "Dark Ride Döngü & Kapasite Hesaplayıcı",
        "title": "Dark Ride Saatlik Döngü (Cycle) & Kapasite Hesaplayıcı",
        "language": "Dil",
        "vehicle_type": "Araç Tipi",
        "v1": "V1 (1.8 m/s, 1.8 m/s²)",
        "v2": "V2 (1.0 m/s, 1.0 m/s²)",
        "selected_info": "Seçilen: **{vt}** | En yüksek hız: **{v} m/s** | İvme: **{a} m/s²**",
        "inputs": "Girdiler",
        "vehicles": "Araç sayısı",
        "seats": "Araç başı koltuk",
        "load_factor": "Doluluk oranı",
        "track_len": "Pist uzunluğu (m)",
        "inter_turn": "Virajlar arası ort. mesafe (m) (etkilemez)",
        "turns": "Viraj sayısı (yaklaşık)",
        "stop_points": "Screen & Stop Points (adet)",
        "stop_dwell": "Her bir stop noktası bekleme (sn)",
        "fixed_dispatch": "Sabit dispatch (sn, asgari)",
        "results": "Sonuçlar",
        "dispatch": "Dispatch (sn)",
        "dph": "Saatlik dispatch",
        "cap": "Kapasite (pph)",
        "on_course": "Parkurda aynı anda araç (tahmini)",
        "cycles_per_vehicle": "Araç başına cycle/saat",
        "ride_motion": "Hareket süresi (sn)",
        "ride_stops": "Toplam stop bekleme (sn)",
        "ride_total": "Toplam ride süresi (sn)",
        "avg_speed": "Parkur ort. hız (m/s)",
        "blocks": "Efektif blok",
        "block_spacing": "Blok aralığı (sn)"
    }
}

def t(lang: str, key: str) -> str:
    return TEXTS.get(lang, TEXTS["EN"]).get(key, key)

# -------------------------
# Streamlit UI
# -------------------------
st.set_page_config(page_title=TEXTS["EN"]["page_title"], layout="wide")

# Header row: Language selector (left) | Title (center) | Logo (right)
col_lang, col_title, col_logo = st.columns([1.5, 3, 1.5])

with col_lang:
    st.markdown("<div style='padding-top: 15px;'></div>", unsafe_allow_html=True)
    # Language selection with horizontal radio buttons
    lang_selection = st.radio(
        "Language Selection",
        options=["🇺🇸 English", "🇹🇷 Türkçe"],
        index=0,
        horizontal=True,
        label_visibility="collapsed"
    )

with col_title:
    # Extract language code
    lang = "EN" if "English" in lang_selection else "TR"
    st.markdown(f"""
    <div style="text-align: center; padding: 0px 0; margin-top: -10px;">
        <h1 style="margin: 0; color: #1f77b4; font-size: 1.8rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"> {t(lang, "title")}</h1>
    </div>
    """, unsafe_allow_html=True)

with col_logo:
    st.markdown("<div style='padding-top: 5px;'></div>", unsafe_allow_html=True)
    try:
        # Display logo with explicit styling to prevent rounded corners
        st.markdown(f"""
        <div style="text-align: center; padding: 10px;">
            <img src="data:image/png;base64,{__import__('base64').b64encode(open('logo.png', 'rb').read()).decode()}" 
                 width="140" 
                 style="border-radius: 0 !important; border: none; max-width: 100%;">
        </div>
        """, unsafe_allow_html=True)
    except:
        st.markdown("🏢")

# Add some spacing
st.markdown("---")

# Vehicle type selection
st.subheader(t(lang, "vehicle_type"))
vehicle_opt_v1 = t(lang, "v1")
vehicle_opt_v2 = t(lang, "v2")

vehicle_type = st.selectbox(
    "",
    options=[vehicle_opt_v1, vehicle_opt_v2],
    index=0,
    label_visibility="collapsed"
)

if vehicle_type.startswith("V1"):
    top_speed_mps = 1.8
    accel_mps2 = 1.8
    vt_code = "V1"
else:
    top_speed_mps = 1.0
    accel_mps2 = 1.0
    vt_code = "V2"

st.info(t(lang, "selected_info").format(vt=vt_code, v=top_speed_mps, a=accel_mps2))

st.subheader(t(lang, "inputs"))
col1, col2, col3, col4 = st.columns(4)

with col1:
    vehicles = st.number_input(t(lang, "vehicles"), min_value=1, max_value=200, value=8, step=1)  # default 8
    seats_per_vehicle = st.number_input(t(lang, "seats"), min_value=1, max_value=50, value=6, step=1)  # default 6
with col2:
    load_factor = st.slider(t(lang, "load_factor"), 0.0, 1.0, 0.92, 0.01)
    fixed_dispatch_sec = st.number_input(t(lang, "fixed_dispatch"), min_value=1.0, max_value=600.0, value=45.0, step=1.0)  # default 45s (min)
with col3:
    track_length_m = st.number_input(t(lang, "track_len"), min_value=10.0, max_value=20000.0, value=100.0, step=5.0)  # default 100m
    inter_turn_distance_m = st.number_input(t(lang, "inter_turn"), min_value=5.0, max_value=100.0, value=10.0, step=0.5)  # default 10, NOT USED
with col4:
    approx_turns = st.number_input(t(lang, "turns"), min_value=0, max_value=100, value=8, step=1)  # default 8
    stop_points = st.number_input(t(lang, "stop_points"), min_value=0, max_value=50, value=10, step=1)  # default 10

stop_dwell_sec = st.number_input(t(lang, "stop_dwell"), min_value=0.0, max_value=600.0, value=25.0, step=1.0)  # default 25s

params = RideParams(
    vehicles=vehicles,
    seats_per_vehicle=seats_per_vehicle,
    load_factor=load_factor,
    track_length_m=track_length_m,
    inter_turn_distance_m=inter_turn_distance_m,
    approx_turns=approx_turns,
    stop_points=stop_points,
    stop_dwell_sec=stop_dwell_sec,
    vehicle_type=vt_code,
    top_speed_mps=top_speed_mps,
    accel_mps2=accel_mps2,
    fixed_dispatch_sec=fixed_dispatch_sec,
)

metrics = compute_metrics(params)

st.subheader(t(lang, "results"))
mcol1, mcol2, mcol3 = st.columns(3)
with mcol1:
    st.metric(t(lang, "dispatch"), f"{metrics.dispatch_interval_sec:.2f}")
    st.metric(t(lang, "block_spacing"), f"{metrics.block_spacing_sec:.2f}")
with mcol2:
    st.metric(t(lang, "dph"), f"{metrics.dispatches_per_hour:.2f}")
    st.metric(t(lang, "cap"), f"{metrics.capacity_pph:.0f}")
with mcol3:
    st.metric(t(lang, "on_course"), f"{metrics.vehicles_on_course_est}")
    st.metric(t(lang, "cycles_per_vehicle"), f"{metrics.cycles_per_hour_per_vehicle:.2f}")

# Explanatory caption
st.caption(
    f"{t(lang, 'ride_motion')}: {metrics.motion_time_sec:.2f} s  |  "
    f"{t(lang, 'ride_stops')}: {metrics.stop_dwell_total_sec:.2f} s  |  "
    f"{t(lang, 'ride_total')}: {metrics.ride_duration_sec:.2f} s  |  "
    f"{t(lang, 'avg_speed')}: {metrics.avg_speed_mps:.3f} m/s  |  "
    f"{t(lang, 'blocks')}: {metrics.effective_blocks}"
)

import streamlit as st
import json
import os

from automation_engine import (
    fetch_open_meteo_data,
    get_beach_status_from_api,
    get_current_origin_location,
    get_travel_time_range,
)
from main import EXPERT_RULES, VALID_LOCATIONS, initialize_status, update_status
from search_engine import beaches, search_beach
from structures import BeachCondition


DATABASE_FILE = os.path.join(os.path.dirname(__file__), "playacheck_data.json")


def load_saved_data():
    """Load saved PlayaCheck selections from the local JSON file."""
    if not os.path.exists(DATABASE_FILE):
        return None

    try:
        with open(DATABASE_FILE, "r", encoding="utf-8") as data_file:
            data = json.load(data_file)
            return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, OSError):
        return None


def save_data(status, selected_beach):
    """Save the current status and selected beach immediately."""
    condition = BeachCondition(
        beach_quality=int(status.get("beach_quality", 7)),
        travel_time=int(status.get("travel_time", 15)),
        sargassum_level=int(status.get("sargassum_level", 3)),
    )
    data = {
        "status": {
            "beach_quality": max(0, min(10, condition.beach_quality)),
            "travel_time": max(0, condition.travel_time),
            "sargassum_level": max(0, min(10, condition.sargassum_level)),
            "starting_location": status.get("starting_location", "Hotel Zone"),
            "travel_time_range": status.get("travel_time_range", "5–8 minutes"),
        },
        "selected_beach": selected_beach if selected_beach in beaches else "Playa Delfines",
    }

    try:
        with open(DATABASE_FILE, "w", encoding="utf-8") as data_file:
            json.dump(data, data_file, indent=4, ensure_ascii=False)
            data_file.flush()
            os.fsync(data_file.fileno())
        return True
    except (OSError, TypeError, ValueError):
        return False


st.set_page_config(page_title="PlayaCheck", page_icon="🌊", layout="wide")

st.markdown(
    """
    <style>
        .main {
            padding-top: 1.5rem;
        }
        .block-container {
            max-width: 1100px;
            padding-left: 1rem;
            padding-right: 1rem;
        }
        section[data-testid="stSidebar"],
        div[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #e0f2fe 0%, #f0fdf4 100%);
        }
        .stButton > button {
            background: linear-gradient(135deg, #0ea5e9, #22c55e);
            color: white;
            border: none;
            border-radius: 12px;
            font-weight: 600;
            padding: 0.6rem 1.2rem;
            min-height: 44px;
            max-width: 320px;
        }
        .stButton > button:hover {
            opacity: 0.95;
        }
        .stSelectbox > div,
        .stTextInput > div,
        .stNumberInput > div {
            border-radius: 10px;
        }
        [data-testid="stMetric"] {
            padding: 0.25rem 0;
        }
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stCaptionContainer"],
        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"] {
            overflow-wrap: anywhere;
        }

        @media (max-width: 900px) {
            .main {
                padding-top: 0.5rem;
            }
            .block-container {
                max-width: 100%;
                padding-left: 0.75rem;
                padding-right: 0.75rem;
            }
            div[data-testid="stHorizontalBlock"] {
                flex-wrap: wrap !important;
                gap: 0.5rem !important;
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
                flex: 1 1 calc(50% - 0.5rem) !important;
                width: calc(50% - 0.5rem) !important;
                min-width: 0 !important;
            }
            .stTextInput input,
            .stSelectbox input,
            .stNumberInput input {
                font-size: 16px;
            }
            section[data-testid="stSidebar"],
            div[data-testid="stSidebar"] {
                max-width: 85vw;
            }
        }

        @media (max-width: 640px) {
            .block-container {
                max-width: 100%;
                padding: 0.75rem 0.65rem 2rem 0.65rem;
            }
            h1 {
                font-size: 1.75rem;
                line-height: 1.2;
                overflow-wrap: anywhere;
            }
            h2 {
                font-size: 1.35rem;
                line-height: 1.25;
                overflow-wrap: anywhere;
            }
            h3, h4 {
                overflow-wrap: anywhere;
            }
            div[data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
                gap: 0.5rem !important;
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
                width: 100% !important;
                flex: 1 1 100% !important;
                min-width: 0 !important;
            }
            .stButton,
            .stButton > button {
                width: 100%;
            }
            .stButton > button {
                min-height: 46px;
                max-width: 100%;
                white-space: normal;
                overflow-wrap: anywhere;
            }
            .stSelectbox,
            .stTextInput,
            .stNumberInput,
            [data-testid="stMetric"] {
                width: 100%;
            }
            [data-testid="stMetricValue"] {
                font-size: 1.35rem;
                white-space: normal;
                overflow-wrap: anywhere;
            }
            [data-testid="stMetricLabel"] {
                white-space: normal;
                overflow-wrap: anywhere;
            }
            section[data-testid="stSidebar"],
            div[data-testid="stSidebar"] {
                width: 82vw !important;
                max-width: 320px;
            }
            div[data-testid="stSidebar"] .stButton > button {
                width: 100%;
            }
            div[data-testid="stSidebar"] [role="radiogroup"] label {
                min-height: 44px;
                align-items: center;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_beach_info(beach_name):
    """Return the beach name and record from the existing beach dictionary."""
    if not beach_name:
        return None, None

    clean_name = beach_name.strip()
    if clean_name in beaches:
        return clean_name, beaches[clean_name]

    for name, info in beaches.items():
        if name.lower() == clean_name.lower():
            return name, info

    return None, None


def initialize_session_state():
    """Create the session state, restoring saved data when available."""
    if "status" not in st.session_state:
        origin_lat, origin_lon = get_current_origin_location()
        st.session_state.origin_lat = origin_lat
        st.session_state.origin_lon = origin_lon

        saved = load_saved_data()
        if saved:
            saved_status = saved.get("status", {})
            starting_location = saved_status.get("starting_location", "Hotel Zone")
            if starting_location not in VALID_LOCATIONS:
                starting_location = "Hotel Zone"

            travel_range = get_travel_time_range(starting_location) or (5, 8)
            status = initialize_status(starting_location, travel_range)

            try:
                status["beach_quality"] = max(0, min(10, int(saved_status.get("beach_quality", 7))))
                status["travel_time"] = max(0, int(saved_status.get("travel_time", travel_range[0])))
                status["sargassum_level"] = max(0, min(10, int(saved_status.get("sargassum_level", 3))))
                if saved_status.get("travel_time_range"):
                    status["travel_time_range"] = str(saved_status["travel_time_range"])
            except (TypeError, ValueError):
                status = initialize_status(starting_location, travel_range)

            st.session_state.status = status
        else:
            default_location = "Hotel Zone"
            default_range = get_travel_time_range(default_location) or (5, 8)
            st.session_state.status = initialize_status(default_location, default_range)
            st.session_state.status["starting_location"] = default_location

    if "selected_beach" not in st.session_state:
        saved = load_saved_data() or {}
        selected = saved.get("selected_beach", "Playa Delfines")
        st.session_state.selected_beach = selected if get_beach_info(selected)[1] else "Playa Delfines"

    if "weather" not in st.session_state:
        st.session_state.weather = None

    if not os.path.exists(DATABASE_FILE):
        save_data(st.session_state.status, st.session_state.selected_beach)


def update_starting_point(location_name):
    """Apply the chosen start location and save it immediately."""
    if location_name not in VALID_LOCATIONS:
        return False

    travel_range = get_travel_time_range(location_name) or (5, 8)
    old_status = st.session_state.status.copy()
    st.session_state.status = initialize_status(location_name, travel_range)
    st.session_state.status["starting_location"] = location_name

    # Keep user-adjusted quality and sargassum values when changing only the starting point.
    st.session_state.status["beach_quality"] = old_status.get("beach_quality", 7)
    st.session_state.status["sargassum_level"] = old_status.get("sargassum_level", 3)
    save_data(st.session_state.status, st.session_state.selected_beach)
    return True


def get_live_beach_metrics(beach_name):
    """Use the real weather and beach helpers already in the project."""
    beach_name, beach_info = get_beach_info(beach_name)
    if beach_info is None:
        return None, None, None

    weather = fetch_open_meteo_data(beach_info["latitude"], beach_info["longitude"])
    if weather and "current" in weather:
        live_status = get_beach_status_from_api(
            latitude=beach_info["latitude"],
            longitude=beach_info["longitude"],
        )
    else:
        live_status = None

    return beach_name, beach_info, weather, live_status


def render_expectation_vs_reality(selected_beach_name, beach_info, weather_data, live_status, session_status):
    """Show the gap between an ideal beach expectation and the live reality."""
    st.subheader("Beach Expectations vs. Reality")
    left_col, right_col = st.columns(2)

    with left_col:
        st.markdown(
            "<div style='background: #e0f2fe; border: 1px solid #bae6fd; border-radius: 12px; padding: 1rem; margin-bottom: 0.5rem;'>"
            "<h4 style='margin: 0 0 0.5rem 0; color: #0f172a;'>What You Expect</h4>"
            "<p style='margin: 0; color: #0f172a;'>You expect a sunny, clean beach day.</p>"
            "<p style='margin: 0.5rem 0 0 0; color: #475569; font-size: 0.9rem;'>This is your expectation, not measured data.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        if selected_beach_name:
            st.caption(f"Selected beach: {selected_beach_name}")
        st.info("Expectations are a plan. Actual beach quality comes from live conditions and the selected beach data.")

    with right_col:
        st.markdown(
            "<div style='background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 1rem; margin-bottom: 0.5rem;'>"
            "<h4 style='margin: 0 0 0.5rem 0; color: #14532d;'>What You Actually Get</h4>"
            "</div>",
            unsafe_allow_html=True,
        )

        actual_quality = live_status.get("beach_quality") if live_status else session_status.get("beach_quality", 7)
        actual_sargassum = live_status.get("sargassum_level") if live_status else session_status.get("sargassum_level", 3)

        st.metric("Beach quality", f"{actual_quality}/10")
        st.metric("Sargassum level", f"{actual_sargassum}/10")
        st.progress(min(1.0, max(0.0, actual_quality / 10)))

        current = weather_data["current"] if weather_data and "current" in weather_data else {}
        if current:
            temp = current.get("temperature_2m", "N/A")
            humidity = current.get("relative_humidity_2m", "N/A")
            wind = current.get("wind_speed_10m", "N/A")
            direction = current.get("wind_direction_10m", "N/A")

            weather_col1, weather_col2, weather_col3, weather_col4 = st.columns(4)
            weather_col1.metric("Temp", f"{temp}°C")
            weather_col2.metric("Humidity", f"{humidity}%")
            weather_col3.metric("Wind", f"{wind} m/s")
            weather_col4.metric("Direction", f"{direction}°")

            try:
                wind_value = float(wind)
            except (TypeError, ValueError):
                wind_value = 0.0

            if actual_quality >= 7 and actual_sargassum <= 4 and wind_value < 6:
                st.success("Good beach day: the weather and sargassum are looking favorable for a relaxing visit.")
            elif actual_sargassum >= 6 or wind_value >= 7:
                st.warning("Conditions are mixed right now. Higher wind or sargassum may affect the beach experience.")
            else:
                st.error("Current conditions are not ideal for a simple beach day right now.")
        else:
            st.warning("Weather data is not available right now for this beach.")

        if beach_info:
            st.caption(f"Travel time: {beach_info.get('travel_time', 'N/A')} minutes")
            st.caption(f"Beach profile: {beach_info.get('sargassum', 'N/A')} sargassum")

    st.markdown("---")


def render_sortable_beach_list():
    """Show the existing beach list sorted by the selected field."""
    sort_choice = st.selectbox("Sort beaches by", ["Travel time", "Beach name", "Sargassum"])

    if sort_choice == "Beach name":
        ordered = sorted(beaches.items(), key=lambda item: item[0].lower())
    elif sort_choice == "Sargassum":
        ordered = sorted(
            beaches.items(),
            key=lambda item: {"Low": 1, "Medium": 2, "High": 3}.get(item[1].get("sargassum", "Medium"), 99),
        )
    else:
        ordered = sorted(beaches.items(), key=lambda item: item[1].get("travel_time", 999))

    for beach_name, info in ordered:
        col1, col2, col3, col4 = st.columns([2.5, 1.2, 1.2, 1])
        col1.write(beach_name)
        col2.write(f"{info.get('travel_time', 'N/A')} min")
        col3.write(info.get('sargassum', 'N/A'))
        if col4.button("Choose", key=f"select_{beach_name}"):
            st.session_state.selected_beach = beach_name
            travel_range = get_travel_time_range(st.session_state.status.get("starting_location", "Hotel Zone")) or (5, 8)
            search_result = search_beach(
                beach_name,
                travel_time_range=travel_range,
                origin_latitude=st.session_state.origin_lat,
                origin_longitude=st.session_state.origin_lon,
            )
            if search_result and search_result.get("travel_time_range"):
                st.session_state.status["travel_time_range"] = search_result["travel_time_range"]
            save_data(st.session_state.status, st.session_state.selected_beach)
            st.rerun()


initialize_session_state()

with st.sidebar:
    st.title("🌴 PlayaCheck")
    st.caption("Beach quality tracker")

    page = st.radio("Navigation", ["Overview", "Search beach", "Weather"])

    st.markdown("---")
    st.subheader("Trip setup")
    start_choice = st.selectbox(
        "Starting location",
        VALID_LOCATIONS,
        index=VALID_LOCATIONS.index(st.session_state.status.get("starting_location", "Hotel Zone")),
    )
    if st.button("Update starting point"):
        if update_starting_point(start_choice):
            st.success(f"Starting location updated to {start_choice}.")
        else:
            st.warning("Please choose a valid starting location.")

    st.markdown("---")
    st.subheader("Beach search")
    beach_query = st.text_input(
        "Destination beach",
        value=st.session_state.get("selected_beach", "Playa Delfines"),
    )
    if st.button("Search now"):
        beach_name, beach_info = get_beach_info(beach_query)
        if beach_info is None:
            st.warning(f"Sorry, '{beach_query.strip()}' was not found in the beach list.")
        else:
            st.session_state.selected_beach = beach_name
            travel_range = get_travel_time_range(st.session_state.status.get("starting_location", "Hotel Zone")) or (5, 8)
            search_result = search_beach(
                beach_name,
                travel_time_range=travel_range,
                origin_latitude=st.session_state.origin_lat,
                origin_longitude=st.session_state.origin_lon,
            )
            if search_result and search_result.get("travel_time_range"):
                st.session_state.status["travel_time_range"] = search_result["travel_time_range"]
            save_data(st.session_state.status, st.session_state.selected_beach)
            st.success(f"Beach found and saved: {beach_name}")

status = st.session_state.status
selected_beach = st.session_state.get("selected_beach", "Playa Delfines")
selected_beach_name, beach_info, weather_data, live_status = get_live_beach_metrics(selected_beach)

st.title("🌊 PlayaCheck")
st.caption("Quick, simple beach decisions for your next trip to Cancún.")

if page == "Overview":
    render_expectation_vs_reality(selected_beach_name, beach_info, weather_data, live_status, status)

    st.subheader("Current beach summary")

    beach_quality = live_status["beach_quality"] if live_status else status.get("beach_quality", 7)
    sargassum_level = live_status["sargassum_level"] if live_status else status.get("sargassum_level", 3)
    travel_time_label = status.get("travel_time_range") or f"{status.get('travel_time', 15)} minutes"

    col1, col2, col3 = st.columns(3)
    col1.metric("Beach quality", f"{beach_quality}/10")
    col2.metric("Sargassum level", f"{sargassum_level}/10")
    col3.metric("Travel time", travel_time_label)

    st.write(f"Starting location: {status.get('starting_location', 'Hotel Zone')}")
    if selected_beach_name and beach_info:
        st.write(f"Selected beach: {selected_beach_name}")
        st.write(f"Sargassum: {beach_info.get('sargassum', 'N/A')}")
        st.write(f"Travel time: {beach_info.get('travel_time', 'N/A')} minutes")

    st.markdown("---")
    st.subheader("Choose beach conditions")

    scenario_options = [
        (key, rule["name"]) for key, rule in sorted(EXPERT_RULES.items(), key=lambda item: int(item[0]))
    ]
    selected_rule = st.selectbox("Scenario", options=scenario_options, format_func=lambda x: x[1])
    rule_key = selected_rule[0]

    if st.button("Apply scenario"):
        current_status = st.session_state.status.copy()
        result = update_status(rule_key, current_status)
        if result["accepted"]:
            st.session_state.status = result["status"]
            if save_data(st.session_state.status, st.session_state.selected_beach):
                st.success(result["message"])
            else:
                st.error("The scenario was applied, but it could not be saved.")
        else:
            st.warning(result["message"])

    st.markdown("---")
    st.subheader("Edit saved beach values")
    manual_quality = st.number_input("Beach quality (0–10)", 0, 10, int(st.session_state.status.get("beach_quality", 7)))
    manual_sargassum = st.number_input("Sargassum level (0–10)", 0, 10, int(st.session_state.status.get("sargassum_level", 3)))
    manual_travel = st.number_input("Travel time (minutes)", 0, 240, int(st.session_state.status.get("travel_time", 15)))
    if st.button("Save beach values"):
        condition = BeachCondition(
            beach_quality=int(manual_quality),
            travel_time=int(manual_travel),
            sargassum_level=int(manual_sargassum),
        )
        st.session_state.status["beach_quality"] = condition.beach_quality
        st.session_state.status["travel_time"] = condition.travel_time
        st.session_state.status["sargassum_level"] = condition.sargassum_level
        if save_data(st.session_state.status, st.session_state.selected_beach):
            st.success("Beach values saved.")
        else:
            st.error("Could not save beach values. Please check the JSON file permissions.")

elif page == "Search beach":
    st.subheader("Beach search")

    query = st.text_input("Search for a beach", value=selected_beach)
    if st.button("Look up beach"):
        beach_name, beach_info = get_beach_info(query)
        if beach_info is None:
            st.warning(f"Sorry, '{query.strip()}' was not found in the beach list.")
        else:
            st.session_state.selected_beach = beach_name
            travel_range = get_travel_time_range(st.session_state.status.get("starting_location", "Hotel Zone")) or (5, 8)
            search_result = search_beach(
                beach_name,
                travel_time_range=travel_range,
                origin_latitude=st.session_state.origin_lat,
                origin_longitude=st.session_state.origin_lon,
            )
            if search_result and search_result.get("travel_time_range"):
                st.session_state.status["travel_time_range"] = search_result["travel_time_range"]
            save_data(st.session_state.status, st.session_state.selected_beach)
            st.success(f"Beach found and saved: {beach_name}")

    render_sortable_beach_list()

    if selected_beach_name and beach_info:
        st.markdown("---")
        st.subheader(f"Selected beach: {selected_beach_name}")
        st.write(f"Sargassum: {beach_info.get('sargassum', 'N/A')}")
        st.write(f"Travel time: {beach_info.get('travel_time', 'N/A')} minutes")

else:
    st.subheader("Weather information")

    if selected_beach_name and beach_info and weather_data and "current" in weather_data:
        current = weather_data["current"]
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Temperature", f"{current.get('temperature_2m', 'N/A')}°C")
        col2.metric("Humidity", f"{current.get('relative_humidity_2m', 'N/A')}%")
        col3.metric("Wind", f"{current.get('wind_speed_10m', 'N/A')} m/s")
        col4.metric("Direction", f"{current.get('wind_direction_10m', 'N/A')}°")

        st.write(f"Selected beach: {selected_beach_name}")
        st.write(
            f"Beach status: {beach_info.get('sargassum', 'N/A')} sargassum, "
            f"travel time {beach_info.get('travel_time', 'N/A')} minutes"
        )
    else:
        st.warning("Weather data is not available right now for this beach.")

st.markdown("---")
st.subheader("Current PlayaCheck status")
status_summary = st.session_state.status
travel_time_summary = status_summary.get("travel_time_range", f"{status_summary.get('travel_time', 15)} minutes")
st.write(
    f"- Beach quality: {status_summary.get('beach_quality', 7)}/10\n"
    f"- Estimated travel time: {travel_time_summary}\n"
    f"- Sargassum level: {status_summary.get('sargassum_level', 3)}/10\n"
    f"- Starting location: {status_summary.get('starting_location', 'Hotel Zone')}"
)

st.caption("Source data is pulled from the existing PlayaCheck project logic and Open-Meteo weather API.")

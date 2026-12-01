import math
import os
import requests
import json
from urllib.parse import quote
from typing import Optional, Dict, Any


GOOGLE_MAPS_API_KEY = "AIzaSyDcnrOijw0t2rWYqcJo6oOBLmGxg_imLOU"
DEFAULT_TRAVEL_ORIGIN = (21.1619, -86.8515)

TRAVEL_TIME_RANGES = {
    "hotel zone": (5, 8),
    "downtown cancún": (20, 25),
    "downtown cancun": (20, 25),
    "cancún airport": (15, 20),
    "cancun airport": (15, 20),
    "marina": (6, 9),
    "puerto juárez": (25, 30),
    "puerto juarez": (25, 30),
}

COMMON_CANCUN_LOCATIONS = {
    "hotel zone": "Hotel Zone, Cancun, Quintana Roo, Mexico",
    "hotel-zone": "Hotel Zone, Cancun, Quintana Roo, Mexico",
    "downtown": "Downtown Cancun, Quintana Roo, Mexico",
    "cancun centro": "Cancun Centro, Quintana Roo, Mexico",
    "cancun center": "Cancun Centro, Quintana Roo, Mexico",
    "playa del carmen": "Playa del Carmen, Quintana Roo, Mexico",
    "puerto juarez": "Puerto Juarez, Quintana Roo, Mexico",
    "airport": "Cancun International Airport, Cancun, Quintana Roo, Mexico",
    "cancun airport": "Cancun International Airport, Cancun, Quintana Roo, Mexico",
    "supermanzana": "Supermanzana, Cancun, Quintana Roo, Mexico",
    "marina": "Marina Puerto Juarez, Quintana Roo, Mexico",
}


def get_travel_time_range(location_name: str) -> Optional[tuple[int, int]]:
    """Return the correct travel-time range for a valid start location."""
    if not location_name:
        return None

    key = location_name.strip().lower()
    return TRAVEL_TIME_RANGES.get(key)


def geocode_address(address: str, api_key: str = GOOGLE_MAPS_API_KEY) -> Optional[tuple[float, float]]:
    """Convert a user-friendly address into latitude/longitude coordinates."""
    if not address or not api_key:
        return None

    normalized = address.strip().lower()
    if normalized in COMMON_CANCUN_LOCATIONS:
        address = COMMON_CANCUN_LOCATIONS[normalized]

    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": address, "key": api_key}

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        payload = response.json()

        results = payload.get("results") or []
        if not results:
            return None

        location = results[0].get("geometry", {}).get("location", {})
        latitude = location.get("lat")
        longitude = location.get("lng")
        if latitude is None or longitude is None:
            return None

        return float(latitude), float(longitude)
    except (requests.exceptions.RequestException, json.JSONDecodeError, ValueError, TypeError) as e:
        print(f"Error geocoding address: {e}")
        return None


def get_current_origin_location() -> tuple[float, float]:
    """Resolve the current user location from env vars or the default fallback origin."""
    env_lat = os.getenv("PLAYACHECK_ORIGIN_LAT")
    env_lon = os.getenv("PLAYACHECK_ORIGIN_LON")
    if env_lat and env_lon:
        try:
            return float(env_lat), float(env_lon)
        except ValueError:
            pass

    return DEFAULT_TRAVEL_ORIGIN


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Estimate the distance between two lat/lon points in kilometers."""
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius_km * c


def estimate_travel_time_from_distance(origin_latitude: float, origin_longitude: float, destination_latitude: float, destination_longitude: float) -> int:
    """Return a realistic travel-time estimate in minutes when Google Maps is unavailable."""
    distance_km = haversine_distance_km(origin_latitude, origin_longitude, destination_latitude, destination_longitude)
    minutes = max(8, int(round(distance_km * 4)))
    return min(90, minutes)


def fetch_google_maps_travel_time(
    destination_latitude: float,
    destination_longitude: float,
    origin_latitude: Optional[float] = None,
    origin_longitude: Optional[float] = None,
    api_key: str = GOOGLE_MAPS_API_KEY,
) -> Optional[int]:
    """Fetch the travel time in minutes from the current Google Routes API."""
    if origin_latitude is None or origin_longitude is None:
        origin_latitude, origin_longitude = get_current_origin_location()

    if not api_key:
        return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)

    url = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
    payload = {
        "origins": [{
            "waypoint": {
                "location": {
                    "latLng": {
                        "latitude": origin_latitude,
                        "longitude": origin_longitude,
                    }
                }
            }
        }],
        "destinations": [{
            "waypoint": {
                "location": {
                    "latLng": {
                        "latitude": destination_latitude,
                        "longitude": destination_longitude,
                    }
                }
            }
        }],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
        "departureTime": "2026-10-09T12:00:00Z",
    }
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "originIndex,destinationIndex,duration,distanceMeters,status",
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=20)
        response.raise_for_status()
        data = response.json()

        rows = data.get("matrix") or data.get("rows") or []
        if not rows:
            return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)

        first_row = rows[0] if isinstance(rows, list) else []
        if not first_row:
            return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)

        duration = first_row[0].get("duration") if isinstance(first_row[0], dict) else None
        if duration is None:
            return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)

        duration_value = duration
        if isinstance(duration_value, str):
            try:
                duration_value = int(float(duration_value))
            except ValueError:
                duration_value = None

        if duration_value is None:
            return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)

        return max(1, int(round(float(duration_value) / 60)))
    except (requests.exceptions.RequestException, json.JSONDecodeError, ValueError, TypeError) as e:
        print(f"Error fetching Google Maps travel time: {e}")
        return estimate_travel_time_from_distance(origin_latitude, origin_longitude, destination_latitude, destination_longitude)


def fetch_open_meteo_data(latitude: float, longitude: float) -> Optional[Dict[str, Any]]:
    """
    Fetch current weather data from Open-Meteo.

    Args:
        latitude: latitude of the beach location
        longitude: longitude of the beach location

    Returns:
        Dictionary with current weather values or None if the API fails
    """
    try:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
            "timezone": "auto",
            "forecast_days": 1,
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not isinstance(data, dict) or "current" not in data:
            return None

        return data

    except (requests.exceptions.RequestException, json.JSONDecodeError, ValueError) as e:
        print(f"Error fetching Open-Meteo data: {e}")
        return None


def fetch_windguru_data(station_id: str, hours: int = 1, uid: str = None, password: str = None) -> Optional[Dict[str, Any]]:
    """Backward-compatible wrapper kept for older callers."""
    return fetch_open_meteo_data(21.16, -86.85)


def calculate_sargassum_from_wind(wind_avg: float, wind_direction: int) -> int:
    """
    Estimate sargassum level based on wind speed and direction.
    Higher wind speeds from certain directions increase sargassum.
    
    Args:
        wind_avg: Average wind speed in knots
        wind_direction: Wind direction in degrees (0=N, 90=E, 180=S, 270=W)
        
    Returns:
        Estimated sargassum level (0-10)
    """
    # Convert knots to m/s for easier calculation
    wind_ms = wind_avg * 0.51444
    
    # Base sargassum on wind speed
    if wind_ms < 2:
        base_sargassum = 2
    elif wind_ms < 5:
        base_sargassum = 3
    elif wind_ms < 10:
        base_sargassum = 5
    else:
        base_sargassum = 7
    
    # Adjust based on wind direction (offshore winds reduce sargassum, onshore increase it)
    # Assuming direction 0-90 and 270-360 are more offshore, 90-270 are more onshore
    if 90 < wind_direction < 270:  # Onshore
        base_sargassum = min(10, base_sargassum + 2)
    else:  # Offshore
        base_sargassum = max(0, base_sargassum - 1)
    
    return min(10, max(0, base_sargassum))


def calculate_beach_quality_from_weather(temperature: float, wind_avg: float, humidity: Optional[int] = None) -> int:
    """
    Estimate beach quality based on weather conditions.
    
    Args:
        temperature: Temperature in Celsius
        wind_avg: Average wind speed in knots
        humidity: Relative humidity percentage
        
    Returns:
        Beach quality score (0-10)
    """
    quality = 7  # Start with baseline
    
    # Temperature effects
    if temperature < 10:
        quality -= 3
    elif temperature < 15:
        quality -= 1
    elif temperature > 35:
        quality -= 2
    elif 20 <= temperature <= 28:
        quality += 1
    
    # Wind effects (too much wind makes beach unpleasant)
    wind_ms = wind_avg * 0.51444
    if wind_ms > 8:
        quality -= 2
    elif wind_ms > 5:
        quality -= 1
    
    # Humidity effects
    if humidity and humidity > 80:
        quality -= 1
    
    return min(10, max(0, quality))


def get_beach_status_from_api(
    station_id: str = None,
    uid: str = None,
    password: str = None,
    latitude: float = 21.16,
    longitude: float = -86.85,
) -> Optional[Dict[str, Any]]:
    """
    Fetch real weather data from Open-Meteo and convert it to beach metrics.

    The app uses the Cancun / Isla Blanca area by default because that matches the
    original Windguru beach reference.
    """
    data = fetch_open_meteo_data(latitude, longitude)
    if not data:
        return None

    try:
        current = data.get("current", {})
        wind_avg = current.get("wind_speed_10m", 5)
        wind_direction = current.get("wind_direction_10m", 0)
        temperature = current.get("temperature_2m", 20)
        humidity = current.get("relative_humidity_2m")

        beach_quality = calculate_beach_quality_from_weather(temperature, wind_avg, humidity)
        sargassum_level = calculate_sargassum_from_wind(wind_avg, wind_direction)
        travel_time = fetch_google_maps_travel_time(latitude, longitude) or 25

        return {
            "beach_quality": beach_quality,
            "travel_time": travel_time,
            "sargassum_level": sargassum_level,
            "temperature": temperature,
            "wind_speed": wind_avg,
            "wind_direction": wind_direction,
            "humidity": humidity,
        }
    except (KeyError, IndexError, TypeError):
        print("Error parsing weather data")
        return None


def check_clothing_eligibility(clothing_items):
    """
    REFACTORED: Returns eligibility report as dict instead of printing.
    
    Args:
        clothing_items: List of tuples (item_name, quality_score)
        
    Returns:
        Dict with eligible_for_exchange, not_eligible, and report string
    """
    eligible = []
    ineligible = []
    
    for item, quality in clothing_items:
        if quality >= 7:
            eligible.append(item)
        else:
            ineligible.append(item)
    
    report = ""
    for item in eligible:
        report += f"{item}: Eligible for exchange\n"
    for item in ineligible:
        report += f"{item}: Not eligible for exchange\n"
    
    return {
        "eligible_for_exchange": eligible,
        "not_eligible": ineligible,
        "report": report
    }

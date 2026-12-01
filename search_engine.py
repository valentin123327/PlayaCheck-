import time

from automation_engine import fetch_google_maps_travel_time

# Nested beach data for Cancun beaches
beaches = {
    "Playa Delfines": {
        "sargassum": "Low",
        "travel_time": 15,
        "latitude": 21.1667,
        "longitude": -86.8222,
    },
    "Playa Tortugas": {
        "sargassum": "Medium",
        "travel_time": 20,
        "latitude": 21.1548,
        "longitude": -86.8438,
    },
    "Playa Norte": {
        "sargassum": "High",
        "travel_time": 25,
        "latitude": 21.1427,
        "longitude": -86.8474,
    },
}


def search_beach(beach_name, travel_time_range=None, origin_latitude=None, origin_longitude=None):
    """Search for a beach, show its details, and return the selected travel-time range."""
    start_time = time.perf_counter()

    clean_name = beach_name.strip()
    beach = beaches.get(clean_name)

    if beach is None:
        # Try a case-insensitive search for easier use
        for name, info in beaches.items():
            if name.lower() == clean_name.lower():
                beach = info
                clean_name = name
                break

    search_time = time.perf_counter() - start_time

    if beach is None:
        print(f"\nSorry, '{beach_name}' was not found in the beach list.")
        print(f"Search time: {search_time:.6f} seconds")
        return {"travel_time_range": None}

    if travel_time_range is not None:
        beach["travel_time"] = travel_time_range[0]
        display_range = f"{travel_time_range[0]}–{travel_time_range[1]} minutes"
    else:
        display_range = f"{beach['travel_time']} minutes"

    print(f"\nBeach found: {clean_name}")
    print(f"Sargassum level: {beach['sargassum']}")
    print(f"Travel time: {display_range}")
    print(f"Search time: {search_time:.6f} seconds")

    return {
        "travel_time_range": display_range,
        "travel_time": beach["travel_time"],
    }

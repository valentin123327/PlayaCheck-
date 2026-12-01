import os

from automation_engine import geocode_address, get_current_origin_location, get_travel_time_range
from search_engine import search_beach


VALID_LOCATIONS = [
    "Hotel Zone",
    "Downtown Cancún",
    "Cancún Airport",
    "Marina",
    "Puerto Juárez",
]


def prompt_for_location():
    """Ask the user for a valid start location and return its name and time range."""
    default_lat, default_lon = get_current_origin_location()

    while True:
        try:
            print("\nWhere are you starting from?")
            print("Choose one: Hotel Zone, Downtown Cancún, Cancún Airport, Marina, Puerto Juárez")
            location_name = input("Enter your starting location: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nUsing detected default location.")
            return "Hotel Zone", (5, 8), default_lat, default_lon

        travel_range = get_travel_time_range(location_name)
        if travel_range is not None:
            return location_name, travel_range, default_lat, default_lon

        print("Invalid location. Please choose one of: Hotel Zone, Downtown Cancún, Cancún Airport, Marina, Puerto Juárez.")


def show_title():
    """REFACTORED: Returns formatted title string (was printing)."""
    title = "\n====================================\n"
    title += "          PlayaCheck\n"
    title += "====================================\n"
    title += "Beach quality tracker for smart travel decisions"
    return title


def initialize_status(starting_location="Hotel Zone", travel_time_range=(5, 8)):
    """Returns initial beach status dict with the selected starting location and travel-time range."""
    return {
        "beach_quality": 7,
        "travel_time": travel_time_range[0],
        "sargassum_level": 3,
        "starting_location": starting_location,
        "travel_time_range": f"{travel_time_range[0]}–{travel_time_range[1]} minutes",
    }


EXPERT_RULES = {
    "1": {
        "name": "Early morning visit",
        "deltas": {"beach_quality": 2, "travel_time": -10, "sargassum_level": -1},
        "desc": "The beach looks calmer, travel is easier, and sargassum is lower."
    },
    "2": {
        "name": "Weekend afternoon peak",
        "deltas": {"beach_quality": -1, "travel_time": 20, "sargassum_level": 2},
        "desc": "The beach is busier and the trip takes longer."
    },
    "3": {
        "name": "Post-cleanup day",
        "deltas": {"beach_quality": 3, "travel_time": 5, "sargassum_level": -2},
        "desc": "The water and shore look cleaner after maintenance work."
    },
    "4": {
        "name": "Windy / high-sargassum day",
        "deltas": {"beach_quality": -2, "travel_time": 15, "sargassum_level": 4},
        "desc": "The beach may be less enjoyable, and more seaweed is present."
    },
}

OR_GROUPS = {
    "weekend_or_windy": {"2", "4"},
    "morning_or_cleanup": {"1", "3"},
}


def display_menu():
    """REFACTORED: Returns formatted menu string (was printing)."""
    menu = "\nChoose beach condition(s):\n"
    # Ensure rules are displayed in numeric order (1..4)
    for key in sorted(EXPERT_RULES.keys(), key=int):
        rule = EXPERT_RULES[key]
        menu += f"  {key}. {rule['name']}\n"
    menu += "  5. Search for a beach\n"
    menu += "  6. Exit\n"
    menu += "  (Enter multiple numbers separated by commas, e.g., '1,3')\n"
    menu += "  (Use 'or' for alternatives, e.g., '2 or 4')"
    return menu


def parse_choices(choice_str):
    """REFACTORED: Accepts parameter (choice_str) and returns (choices, logic)."""
    choice_str = choice_str.strip().lower()
    if choice_str == "6":
        return ["6"], "single"

    if " or " in choice_str:
        parts = [p.strip() for p in choice_str.split(" or ")]
        return parts, "or"

    if "," in choice_str:
        parts = [p.strip() for p in choice_str.split(",")]
        return parts, "and"

    return [choice_str], "single"


def apply_rule(choice, status, applied_rules):
    """REFACTORED: Accepts parameters, returns success flag (was printing)."""
    if choice not in EXPERT_RULES:
        return False

    rule = EXPERT_RULES[choice]
    for key, delta in rule["deltas"].items():
        status[key] += delta
    applied_rules.append((rule["name"], rule["desc"]))
    return True


def clamp_status(status):
    """Returns new clamped dict while keeping the selected location and travel-time range."""
    clamped = {
        "beach_quality": max(0, min(10, status["beach_quality"])),
        "travel_time": max(0, status["travel_time"]),
        "sargassum_level": max(0, min(10, status["sargassum_level"])),
    }

    if "starting_location" in status:
        clamped["starting_location"] = status["starting_location"]
    if "travel_time_range" in status:
        clamped["travel_time_range"] = status["travel_time_range"]

    return clamped


VALID_CHOICES = ["1", "2", "3", "4", "5", "6"]


def invalid_choice_message():
    """Builds one clear message listing every valid menu number."""
    return "\nInvalid choice. Please enter " + ", ".join(VALID_CHOICES[:-1]) + ", or " + VALID_CHOICES[-1] + "."


def update_status(choice_str, status):
    """REFACTORED: Accepts parameters, returns dict with status/message/continue (was printing and returning bool)."""
    choices, logic = parse_choices(choice_str)

    if logic == "single" and choices[0] == "6":
        return {
            "status": status,
            "message": "\nThanks for using PlayaCheck. Safe travels!",
            "continue": False,
            "accepted": False
        }

    applied_rules = []

    if logic == "or":
        matched = False
        for choice in choices:
            if apply_rule(choice, status, applied_rules):
                matched = True
                break
        if not matched:
            return {
                "status": status,
                "message": invalid_choice_message(),
                "continue": True,
                "accepted": False
            }
        message = f"\nApplied (OR logic): {applied_rules[0][0]}\n{applied_rules[0][1]}"

    elif logic == "and":
        all_valid = True
        for choice in choices:
            if not apply_rule(choice, status, applied_rules):
                all_valid = False
        if not all_valid:
            return {
                "status": status,
                "message": invalid_choice_message(),
                "continue": True,
                "accepted": False
            }
        message = "\nApplied (AND logic):\n"
        for name, desc in applied_rules:
            message += f"  - {name}: {desc}\n"

    else:
        if not apply_rule(choices[0], status, applied_rules):
            return {
                "status": status,
                "message": invalid_choice_message(),
                "continue": True,
                "accepted": False
            }
        message = f"\nScenario: {applied_rules[0][0]}\n{applied_rules[0][1]}"

    updated_status = clamp_status(status)
    return {
        "status": updated_status,
        "message": message,
        "continue": True,
        "accepted": True
    }


def show_status(status):
    """Returns a summary that clearly includes the selected travel-time range."""
    summary = "\nCurrent PlayaCheck summary:\n"
    summary += f"- Beach quality: {status['beach_quality']}/10\n"
    if "travel_time_range" in status:
        summary += f"- Estimated travel time: {status['travel_time_range']}\n"
    else:
        summary += f"- Travel time: {status['travel_time']} minutes\n"
    summary += f"- Sargassum level: {status['sargassum_level']}/10\n"

    if "temperature" in status:
        summary += f"- Temperature: {status['temperature']:.1f}°C\n"
        summary += f"- Wind speed: {status['wind_speed']:.1f} m/s\n"
        summary += f"- Wind direction: {status.get('wind_direction', 0)}°\n"
        summary += f"- Humidity: {status.get('humidity', 'N/A')}%\n"

    return summary


def run_app():
    """Simple app entry point that uses the selected start location for travel time."""
    print(show_title())
    starting_location, travel_time_range, origin_lat, origin_lon = prompt_for_location()
    status = initialize_status(starting_location, travel_time_range)
    print(f"Starting location: {starting_location}")
    print(f"Estimated travel time: {status['travel_time_range']}\n")

    while True:
        print(display_menu())

        try:
            choice = input("\nEnter your choice(s): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if choice == "5":
            try:
                beach_name = input("\nEnter beach name to search: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break

            if beach_name:
                beach_result = search_beach(
                    beach_name,
                    travel_time_range=travel_time_range,
                    origin_latitude=origin_lat,
                    origin_longitude=origin_lon,
                )
                if beach_result and beach_result.get("travel_time_range"):
                    status["travel_time_range"] = beach_result["travel_time_range"]
                    status["travel_time"] = travel_time_range[0]
            else:
                print("Please enter a beach name.")
            continue

        result = update_status(choice, status)

        print(result["message"])

        if not result["continue"]:
            break

        if not result["accepted"]:
            continue

        status = result["status"]
        print(show_status(status))


if __name__ == "__main__":
    run_app()

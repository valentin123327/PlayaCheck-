import unittest
from unittest.mock import Mock, patch

from automation_engine import (
    get_beach_status_from_api,
    fetch_google_maps_travel_time,
    geocode_address,
    estimate_travel_time_from_distance,
)


class OpenMeteoApiTests(unittest.TestCase):
    @patch("automation_engine.requests.get")
    def test_get_beach_status_from_api_uses_open_meteo_payload(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "current": {
                "temperature_2m": 28.4,
                "relative_humidity_2m": 72,
                "wind_speed_10m": 16.2,
                "wind_direction_10m": 135,
            }
        }
        mock_get.return_value = response

        status = get_beach_status_from_api(latitude=21.16, longitude=-86.85)

        self.assertIsNotNone(status)
        self.assertIn("wind_speed", status)
        self.assertEqual(status["temperature"], 28.4)
        self.assertEqual(status["humidity"], 72)
        self.assertGreaterEqual(status["sargassum_level"], 0)

    @patch("automation_engine.requests.get")
    def test_get_beach_status_from_api_uses_google_maps_travel_time(self, mock_get):
        def make_response(payload):
            response = Mock()
            response.status_code = 200
            response.raise_for_status.return_value = None
            response.json.return_value = payload
            return response

        mock_get.side_effect = [
            make_response({
                "current": {
                    "temperature_2m": 27.5,
                    "relative_humidity_2m": 70,
                    "wind_speed_10m": 12,
                    "wind_direction_10m": 180,
                }
            }),
            make_response({
                "rows": [{
                    "elements": [{
                        "duration": {"value": 1800},
                        "distance": {"value": 2500},
                    }]
                }]
            }),
        ]

        status = get_beach_status_from_api(latitude=21.16, longitude=-86.85)

        self.assertIsNotNone(status)
        self.assertEqual(status["travel_time"], 30)

    @patch("automation_engine.requests.get")
    def test_fetch_google_maps_travel_time_uses_supplied_origin(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "rows": [{
                "elements": [{
                    "duration": {"value": 1200},
                    "distance": {"value": 1500},
                }]
            }]
        }
        mock_get.return_value = response

        minutes = fetch_google_maps_travel_time(21.17, -86.83, origin_latitude=20.0, origin_longitude=-87.0)

        self.assertEqual(minutes, 20)
        self.assertIn("20.0,-87.0", mock_get.call_args.kwargs["params"]["origins"])

    @patch("automation_engine.requests.get")
    def test_geocode_address_returns_coordinates(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "results": [{
                "geometry": {"location": {"lat": 20.5, "lng": -87.1}}
            }]
        }
        mock_get.return_value = response

        coords = geocode_address("Hotel Zone, Cancun")

        self.assertEqual(coords, (20.5, -87.1))

    def test_estimate_travel_time_from_distance_varies_by_beach(self):
        origin_lat, origin_lon = 21.174012, -86.846425
        playa_delfines = estimate_travel_time_from_distance(origin_lat, origin_lon, 21.1667, -86.8222)
        playa_tortugas = estimate_travel_time_from_distance(origin_lat, origin_lon, 21.1548, -86.8438)
        playa_norte = estimate_travel_time_from_distance(origin_lat, origin_lon, 21.1427, -86.8474)

        self.assertNotEqual(playa_delfines, playa_tortugas)
        self.assertNotEqual(playa_tortugas, playa_norte)
        self.assertGreater(playa_delfines, 0)


if __name__ == "__main__":
    unittest.main()

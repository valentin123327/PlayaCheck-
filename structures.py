from dataclasses import dataclass


@dataclass
class BeachCondition:
    beach_quality: int
    travel_time: int
    sargassum_level: int
    
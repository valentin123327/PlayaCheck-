# Simple nested dictionary with 3 Cancún beaches
beaches = {
    "Playa Delfines": {
        "sargassum": "Low",
        "travel_time": 15
    },
    "Playa Tortugas": {
        "sargassum": "Medium",
        "travel_time": 20
    },
    "Playa Norte": {
        "sargassum": "High",
        "travel_time": 25
    }
}

# Loop through each beach and its information
for beach, info in beaches.items():
    print(f"Beach: {beach}")
    print(f"  Sargassum level: {info['sargassum']}")
    print(f"  Travel time: {info['travel_time']} minutes")
    print() 

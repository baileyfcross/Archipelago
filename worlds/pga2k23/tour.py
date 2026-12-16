GAME = "PGA TOUR 2K23"
COURSES = ("TPC Deere Run", "TPC Scottsdale", "TPC Sawgrass")
PASS = "Progressive Tour Pass"
FILLER = "Souvenir Golf Ball"
BASE = 22371000  # provisional IDs for private seeds
ITEMS = {PASS: BASE, FILLER: BASE + 1}
LOCATIONS = {f"{course} - Hole {hole}": BASE + 100 + i * 10 + hole
             for i, course in enumerate(COURSES) for hole in range(1, 10)}


def schedule(passes, checked):
    for name, address in LOCATIONS.items():
        if address not in checked:
            stage = (address - BASE - 100) // 10
            return name, address if passes >= stage else None
    return "Tour complete", None

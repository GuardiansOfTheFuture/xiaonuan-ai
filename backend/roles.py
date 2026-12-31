"""Legacy rows can exist until the database migration runs."""
RETIRED_ID = "mentor"


def retired(role: str) -> bool:
    return role.strip().casefold() == RETIRED_ID

ACTIVE = ("sweet", "pure", "mature", "spicy")

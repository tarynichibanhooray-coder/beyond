import os

# Force mock mode before app settings load during pytest collection.
os.environ["MOCK_MODE"] = "true"
# Tests use the original council unless they say otherwise; the live default rotates by the hour.
os.environ["COUNCIL_ROSTER"] = "arabi,morrison,kierkegaard"

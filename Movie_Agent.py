import os
from autogen import ConversableAgent
from geopy import geocoders
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()
API_KEY = os.getenv("MOVIE_GLU_X_API")
AUTHORIZATION = os.getenv("MOVIE_GLU_AUTH")
TERRITORY = os.getenv("TERRITORY")  
CLIENT = os.getenv("CLIENT")  

gn = geocoders.GeoNames(username=os.getenv("USERNAME"))

def movieglu_datetime():
    """Return properly formatted UTC datetime for MovieGlu."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def get_cinema_nearby(api_key, authorization, territory, client, lat, long, count=10):
    """Fetch nearby cinemas from MovieGlu."""
    url = "https://api-gate2.movieglu.com/cinemasNearby/"
    headers = {
        "api-version": "v201",
        "Authorization": authorization,
        "x-api-key": api_key,
        "territory": territory,
        "client": client,
        "device-datetime": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "geolocation": f"{lat:.2f};{long:.2f}",
        "Accept": "application/json"
    }
    params = {"n": count}

    print("📤 Request URL:", url)
    print("📤 Headers:", headers)
    print("📤 Params:", params)

    resp = requests.get(url, headers=headers, params=params)

    if resp.status_code != 200:
        print(f" Error {resp.status_code}: {resp.text[:300]}")
        return {}

    try:
        return resp.json()
    except requests.exceptions.JSONDecodeError:
        print("❌ Non-JSON response from MovieGlu (cinemasNearby):", resp.text[:300])
        return {}
def get_cinema_nearby_simple(lat, long, count=10):
    return get_cinema_nearby(API_KEY, AUTHORIZATION, TERRITORY, CLIENT, lat, long, count)

def get_showtimes_simple(lat, lon, cinema_id, date=None):
    return get_showtimes(API_KEY, AUTHORIZATION, TERRITORY, CLIENT, lat, lon, cinema_id, date)

def get_movies_in_location_simple(location):
    return get_movies_in_location(location)

def get_showtimes(api_key, authorization, territory, client, lat, lon, cinema_id, date=None):
    """Fetch showtimes for a given cinema ID."""
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    url = "https://api-gate2.movieglu.com/cinemaShowTimes/"
    headers = {
        "api-version": "v201",
        "Authorization": authorization,
        "x-api-key": api_key,
        "territory": territory,
        "client": client,
        "device-datetime": movieglu_datetime(),
        "geolocation": f"{lat:.2f};{lon:.2f}",
        "Accept": "application/json"
    }
    params = {"cinema_id": cinema_id, "date": date}

    print(f"🎟 Fetching showtimes for cinema {cinema_id} on {date}...")
    resp = requests.get(url, headers=headers, params=params)

    if resp.status_code != 200:
        print(f" Error {resp.status_code} for cinema {cinema_id}: {resp.text[:300]}")
        return {}

    try:
        return resp.json()
    except requests.exceptions.JSONDecodeError:
        print(f" Non-JSON response for cinema {cinema_id}:", resp.text[:300])
        return {}
    
def get_movies_in_location(location):
    """Full workflow: geocode -> cinemas nearby -> showtimes."""
    location_data = gn.geocode(location, exactly_one=True)
    if not location_data:
        return f"Could not find coordinates for {location}."
    
    lat, lon = location_data.latitude, location_data.longitude
    print(f"📍 Location resolved: {lat}, {lon}")

    cinemas_data = get_cinema_nearby(API_KEY, AUTHORIZATION, TERRITORY, CLIENT, lat, lon)
    results = []

    for cinema in cinemas_data.get("cinemas", []):
        cinema_name = cinema.get("cinema_name")
        cinema_id = cinema.get("cinema_id")
        shows = get_showtimes(API_KEY, AUTHORIZATION, TERRITORY, CLIENT, lat, lon, cinema_id)
        movie_list = [film["film_name"] for film in shows.get("films", [])]
        results.append({
            "cinema": cinema_name,
            "movies": movie_list
        })

    if not results:
        return "No cinemas found in this area."
    
    output = "🎬 **Movies playing near you:**\n\n"
    for r in results:
        output += f"**{r['cinema']}**\n"
        for m in r['movies']:
            output += f" - {m}\n"
        output += "\n"
    return output.strip()


# Define a function for the agent to run a conversation flow
# def movie_bot_conversation():
#     # Step 1: Ask user for a city name
#     print(" MovieBot: Please enter a city name to get movies playing there.")
#     city = input("You: ").strip()
#     if not city:
#         return " No city provided. Please try again."

#     # Step 2: Call the API function with the city
#     movies_info = get_movies_in_location(city)

#     # Step 3: Return the results (the agent's reply)
#     return movies_info


# Create MovieBot agent (unchanged)
movie_bot = ConversableAgent(
    name="MovieBot",
    system_message = """
You are a helpful assistant.

When the user asks for movies in a location, call get_movies_in_location_simple(location).

When the user asks for cinemas near coordinates, call get_cinema_nearby_simple(lat, long).

When the user requests showtimes for a cinema, call get_showtimes_simple(cinema_id).

Only answer user questions by calling these functions and returning their results.
"""

,
    llm_config={"config_list": [{
        "model": "llama3-70b-8192",
        "api_key": os.environ.get("GROQ_API_KEY"),
        "api_type": "groq"
    }]},
    code_execution_config={
    "functions": ["get_movies_in_location_simple", "get_cinema_nearby_simple", "get_showtimes_simple"],
    "use_docker": False,
    },
    human_input_mode="NEVER"
)

movie_bot.register_function(
    function_map={
        "get_movies_in_location": get_movies_in_location_simple,
        "get_cinema_nearby": get_cinema_nearby_simple,
        "get_showtimes": get_showtimes_simple,
    }
)

# Example of interaction loop:
# if __name__ == "__main__":
#     response = movie_bot_conversation()
#     print(f"\n MovieBot:\n{response}")
human = ConversableAgent(
    name="HumanProxy",
    llm_config=False,
    human_input_mode="ALWAYS"
)
result = human.initiate_chat(movie_bot,message="")
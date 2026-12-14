from pathlib import Path

import streamlit as st
from streamlit_js_eval import get_geolocation
import mygeotab
import folium
from requests.exceptions import RequestException
from streamlit_folium import folium_static
from shapely.geometry import Point, Polygon

GEOTAB_DATABASE = 'nycsbus'
GEOTAB_SERVER = 'afmfe.att.com'
MAPBOX_STYLE = 'vr00n-nycsbus/cm0404e2900bj01qvc6c381fn'

@st.cache_data(show_spinner=False)
def get_device_ids(username, password):
    api = geotab_api(username, password)
    ids_by_name = {}
    for device in api.get('Device') or []:
        if device.get('name') and device.get('id'):
            ids_by_name.setdefault(device['name'], device['id'])
    return ids_by_name


def geotab_api(username, password):
    return mygeotab.API(
        username=username, password=password, database=GEOTAB_DATABASE, server=GEOTAB_SERVER
    )

# Display the logo and the title at the top
col1, col2 = st.columns([0.8, 0.2])
with col1:
    st.title("Where's my Bus (Depot)")
    st.subheader("For security reasons, this only works if you are located in a NYCSBUS depot")

with col2:
    st.image(str(Path(__file__).with_name('nycsbus-small-logo.png')), width=80)

# Define boundaries for depots
greenpoint_bounds = [
    [-73.94226338858698, 40.72931657250524],
    [-73.94226338858698, 40.72698871645508],
    [-73.93862947535852, 40.72698871645508],
    [-73.93862947535852, 40.72931657250524]
]

zerega_bounds = [
    [-73.84305114100036, 40.829178521810235],
    [-73.84305114100036, 40.83253559646761],
    [-73.84929847524617, 40.83253559646761],
    [-73.84929847524617, 40.829178521810235]
]

conner_bounds = [
    [-73.83038775843255, 40.88696837878996],
    [-73.83038775843255, 40.88480162587726],
    [-73.82786994700692, 40.88480162587726],
    [-73.82786994700692, 40.88696837878996]
]

jamaica_bounds = [
    [-73.77827652778593, 40.70321775639505],
    [-73.77827652778593, 40.699744658752905],
    [-73.77595909919668, 40.699744658752905],
    [-73.77595909919668, 40.70321775639505]
]

richmond_terrace_bounds = [
    [-74.13017255085087, 40.64051079380465],
    [-74.13017255085087, 40.63795904666881],
    [-74.12692989053916, 40.63795904666881],
    [-74.12692989053916, 40.64051079380465]
]

# New Sharrotts depot bounds
sharrotts_bounds = [
    [-74.24196409313406, 40.54024199200984],
    [-74.24196409313406, 40.53846294386625],
    [-74.2407447373859, 40.53846294386625],
    [-74.2407447373859, 40.54024199200984]
]

DEPOTS = {
    'Greenpoint': Polygon(greenpoint_bounds),
    'Zerega': Polygon(zerega_bounds),
    'Conner': Polygon(conner_bounds),
    'Jamaica': Polygon(jamaica_bounds),
    'Richmond Terrace': Polygon(richmond_terrace_bounds),
    'Sharrotts': Polygon(sharrotts_bounds),
}


def coordinates(data):
    if not isinstance(data, dict):
        return None
    lat, lon = data.get('latitude'), data.get('longitude')
    if (isinstance(lat, (int, float)) and -90 <= lat <= 90
            and isinstance(lon, (int, float)) and -180 <= lon <= 180):
        return lat, lon
    return None


def depot_at(location):
    lat, lon = location
    point = Point(lon, lat)
    return next((name for name, polygon in DEPOTS.items() if polygon.contains(point)), None)

def clean_vehicle_name(vehicle_name):
    vehicle_name = vehicle_name.upper().strip()
    if not vehicle_name.startswith("NT"):
        vehicle_name = "NT" + vehicle_name
    return vehicle_name

def display_bus_location(user_location):
    vehicle_name = st.text_input("Please enter the four digit Bus ID.", placeholder="1234")

    if not st.button("Show Bus Location"):
        return
    if not vehicle_name.strip():
        st.error("Please enter the four digit Bus ID.")
        return
    vehicle_name = clean_vehicle_name(vehicle_name)

    try:
        username = st.secrets['geotab_username']
        password = st.secrets['geotab_password']
        mapbox_token = st.secrets['mapbox_token']
    except (FileNotFoundError, KeyError):
        st.error("Bus lookup is not configured. Please contact the app administrator.")
        return
    if not all(isinstance(value, str) and value.strip() for value in (username, password, mapbox_token)):
        st.error("Bus lookup is not configured. Please contact the app administrator.")
        return

    try:
        geotab_id = get_device_ids(username, password).get(vehicle_name)
        if geotab_id is None:
            st.error(f"No Geotab ID found for vehicle '{vehicle_name}'.")
            return
        api = geotab_api(username, password)
        statuses = api.get('DeviceStatusInfo', search={'deviceSearch': {'id': geotab_id}})
    except mygeotab.exceptions.AuthenticationException:
        st.error("Geotab authentication failed. Please contact the app administrator.")
        return
    except (mygeotab.exceptions.MyGeotabException, mygeotab.exceptions.TimeoutException, RequestException):
        st.error("Geotab is temporarily unavailable. Please try again.")
        return

    if not statuses:
        st.error("No data found for this vehicle.")
        return
    bus_location = coordinates(statuses[0])
    if bus_location is None:
        st.error("Bus location not available.")
        return
    if depot_at(bus_location) is None:
        st.error("The bus is not currently inside a depot. For privacy reasons, we cannot show its location.")
        return

    tiles = f"https://api.mapbox.com/styles/v1/{MAPBOX_STYLE}/tiles/256/{{z}}/{{x}}/{{y}}@2x?access_token={mapbox_token}"
    m = folium.Map(location=bus_location, zoom_start=19, tiles=tiles, attr="Mapbox")
    folium.Marker(bus_location, popup=vehicle_name, icon=folium.Icon(color='red', icon='bus', prefix='fa')).add_to(m)
    folium.Marker(user_location, popup='Your Location', icon=folium.Icon(color='blue', icon='user', prefix='fa')).add_to(m)
    folium_static(m, width=350, height=500)


location = get_geolocation()
user_location = coordinates(location.get('coords')) if isinstance(location, dict) else None
if location is None:
    st.info("Waiting for your location. Allow location access in your browser to continue.")
elif user_location is None:
    st.warning("Unable to determine your location. Enable location access in your browser and reload this page.")
else:
    depot = depot_at(user_location)
    if depot is None:
        st.warning("You are not within any defined bus yard boundaries.")
    else:
        st.header(f"You are in the {depot} area")
        display_bus_location(user_location)

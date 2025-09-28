import requests, math, random, time, hashlib
from urllib.parse import urlencode

def get_ip_location():
    """
    Try multiple free IP geolocation providers and return:
    {'latitude': float, 'longitude': float, 'city': str, 'region': str, 'country': str}
    Returns None if all providers fail.
    """
    headers = {'User-Agent': 'ResQ-Demo/1.0'}

    # Provider 1: ipapi.co
    try:
        r = requests.get('https://ipapi.co/json/', headers=headers, timeout=5)
        if r.status_code == 200:
            j = r.json()
            lat = j.get('latitude') or j.get('lat')
            lon = j.get('longitude') or j.get('lon')
            if lat and lon:
                return {
                    'latitude': float(lat),
                    'longitude': float(lon),
                    'city': j.get('city') or '',
                    'region': j.get('region') or '',
                    'country': j.get('country_name') or j.get('country') or ''
                }
    except Exception:
        pass

    # Provider 2: ipinfo.io
    try:
        r = requests.get('https://ipinfo.io/json', headers=headers, timeout=5)
        if r.status_code == 200:
            j = r.json()
            loc = j.get('loc')
            if loc and ',' in loc:
                lat_str, lon_str = loc.split(',', 1)
                return {
                    'latitude': float(lat_str),
                    'longitude': float(lon_str),
                    'city': j.get('city') or '',
                    'region': j.get('region') or '',
                    'country': j.get('country') or ''
                }
    except Exception:
        pass

    # Provider 3: ipwhois.app
    try:
        r = requests.get('https://ipwhois.app/json/', headers=headers, timeout=5)
        if r.status_code == 200:
            j = r.json()
            lat = j.get('latitude')
            lon = j.get('longitude')
            if lat and lon:
                return {
                    'latitude': float(lat),
                    'longitude': float(lon),
                    'city': j.get('city') or '',
                    'region': j.get('region') or '',
                    'country': j.get('country') or ''
                }
    except Exception:
        pass

    return None


def geocode_place(place):
    """Geocode a place name or address to lat/lon using OpenStreetMap Nominatim."""
    try:
        params = {'q': place, 'format': 'json', 'limit': 1}
        url = 'https://nominatim.openstreetmap.org/search?' + urlencode(params)
        headers = {'User-Agent': 'ResQ-Demo/1.0'}
        r = requests.get(url, headers=headers, timeout=8)
        if r.status_code == 200 and r.json():
            j = r.json()[0]
            return {'lat': float(j['lat']), 'lon': float(j['lon']), 'display_name': j.get('display_name')}
    except Exception:
        return None


def generate_hazard_points(center_lat, center_lon, n_clusters=6, radius_km=20):
    """Generate synthetic hazard points around a center location."""
    def random_point(lat, lon, max_km):
        r = max_km * math.sqrt(random.random())  # km
        theta = random.random() * 2 * math.pi
        dx = r * math.cos(theta)
        dy = r * math.sin(theta)
        new_lat = lat + (dy / 110.574)
        new_lon = lon + (dx / (111.320 * math.cos(math.radians(lat))))
        return new_lat, new_lon

    types = ['Landslide-prone','Flood-prone','Steep-cliff','Wildlife-area','Poor-connectivity','Rockfall']
    points = []
    for i in range(n_clusters):
        cluster_center = random_point(center_lat, center_lon, radius_km)
        cluster_size = random.randint(3, 10)
        base_severity = random.random()
        htype = random.choice(types)
        for j in range(cluster_size):
            lat, lon = random_point(cluster_center[0], cluster_center[1], max_km=radius_km*0.08)
            severity = max(0.05, min(1.0, random.gauss(base_severity, 0.2)))
            points.append({'lat': lat, 'lon': lon, 'type': htype, 'severity': severity, 'notes': f'Auto-generated {htype} point'})
    return points


def fetch_recent_earthquakes(lat, lon, max_radius_km=100):
    """Query USGS earthquake API for last 7 days within radius (km)."""
    try:
        import datetime
        end = datetime.datetime.utcnow()
        start = end - datetime.timedelta(days=7)
        url = ('https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson'
               f'&starttime={start.strftime("%Y-%m-%d")}&endtime={end.strftime("%Y-%m-%d")}&latitude={lat}&longitude={lon}&maxradiuskm={max_radius_km}')
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            data = r.json()
            events = []
            for feat in data.get('features', [])[:30]:
                props = feat.get('properties', {})
                geom = feat.get('geometry', {})
                events.append({
                    'time': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(props.get('time',0)/1000)),
                    'place': props.get('place'),
                    'mag': props.get('mag'),
                    'depth_km': geom.get('coordinates',[None,None,None])[2] if geom.get('coordinates') else None,
                })
            return events
    except Exception:
        return None


def fetch_precip_forecast(lat, lon):
    """Use Open-Meteo free API for short term precipitation forecast."""
    try:
        params = {
            'latitude': lat,
            'longitude': lon,
            'hourly': 'precipitation',
            'forecast_days': 1,
            'timezone': 'UTC'
        }
        url = 'https://api.open-meteo.com/v1/forecast?' + urlencode(params)
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200:
            j = resp.json()
            hourly = j.get('hourly', {}).get('precipitation', [])
            if hourly:
                total_mm = sum(hourly)
                prob = min(1.0, total_mm / 50.0)
                return {'total_precip_mm': total_mm, 'flood_probability': prob}
    except Exception:
        return None


def make_blockchain_tx_hash(payload_str):
    """Create a simulated SHA256 hash to represent an anchored evidence pointer."""
    h = hashlib.sha256()
    h.update(payload_str.encode('utf-8'))
    return h.hexdigest()

# -------- Global Helpline Helpers (API-based) --------
import requests
from urllib.parse import urlencode

def reverse_country_code(lat: float, lon: float):
    """
    Reverse geocode (Nominatim) to get 2-letter ISO country code (e.g., 'IN', 'US').
    """
    try:
        url = "https://nominatim.openstreetmap.org/reverse?" + urlencode({
            "lat": lat,
            "lon": lon,
            "format": "json",
            "zoom": 3,  # country level
            "addressdetails": 1
        })
        r = requests.get(url, headers={"User-Agent": "ResQ-Demo/1.0"}, timeout=8)
        if r.status_code == 200:
            j = r.json()
            code = j.get("address", {}).get("country_code")
            return code.upper() if code else None
    except Exception:
        return None

def get_emergency_numbers(country_iso: str):
    """
    Fetch emergency numbers from EmergencyNumberAPI (no API key required).
    Docs: https://emergencynumberapi.com/
    Returns a dict like:
    {
      "country": "India",
      "iso": "IN",
      "data": {
         "ambulance": {"all": "102", ...},
         "police": {"all": "100", ...},
         "fire": {"all": "101", ...},
         ...
      }
    }
    """
    try:
        iso = (country_iso or "").strip().upper()
        if not iso:
            return None
        url = f"https://emergencynumberapi.com/api/country/{iso}"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            j = r.json()
            # normalize a tiny bit
            country_name = j.get("country", iso)
            data = j.get("data") or j
            return {"country": country_name, "iso": iso, "data": data}
    except Exception:
        return None

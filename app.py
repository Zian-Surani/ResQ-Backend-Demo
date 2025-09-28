import streamlit as st
import pandas as pd
import numpy as np
import time, random, logging

import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium

from utils import (
    geocode_place,
    get_ip_location,
    generate_hazard_points,
    fetch_recent_earthquakes,
    fetch_precip_forecast,
    make_blockchain_tx_hash,
)

# ---------- Page config FIRST ----------
st.set_page_config(page_title='ResQ — Tourist Safety Demo', layout='wide', initial_sidebar_state='expanded')

# ---------- Logging ----------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resq-demo")

# ---------- Helpers (cached wrappers) ----------
@st.cache_data(ttl=60)
def _geo_ip():
    return get_ip_location()

@st.cache_data(ttl=300)
def _geocode(place: str):
    return geocode_place(place)

@st.cache_data(ttl=90)
def _quakes(lat: float, lon: float, r_km: int):
    return fetch_recent_earthquakes(lat, lon, max_radius_km=r_km) or []

@st.cache_data(ttl=90)
def _precip(lat: float, lon: float):
    return fetch_precip_forecast(lat, lon)

# ---------- Init session state ----------
if "resq" not in st.session_state:
    st.session_state.resq = {
        "ready": False,
        "lat": None,
        "lon": None,
        "radius_km": 20,
        "n_hazards": 6,
        "hazards": None,
        "quakes": None,
        "precip": None,
        "alerts": None,
        "safety_score": None,
        "source": "",
    }

S = st.session_state.resq  # shorthand

# ---------- Title ----------
st.title('ResQ — Smart Tourist Safety Grid (Demo)')
st.markdown('**Predict. Protect. Prove.** This interactive demo simulates the ResQ system.')

# ---------- Sidebar controls ----------
st.sidebar.header('Demo Controls')
use_ip = st.sidebar.checkbox('Use my approximate location (IP)', value=True, key="use_ip")
place_input = st.sidebar.text_input('Or enter place / coordinates', value='', help='e.g., Manali, India or 32.2431,77.1892', key="place_input")
S["radius_km"] = st.sidebar.slider('Analysis radius (km)', 5, 50, S["radius_km"], step=5)
S["n_hazards"] = st.sidebar.slider('Hazard clusters', 3, 12, S["n_hazards"])

col_btn = st.sidebar.columns(2)
analyze = col_btn[0].button("Analyze", use_container_width=True)
reset = col_btn[1].button("Reset", type="secondary", use_container_width=True)

if reset:
    st.session_state.resq = {
        "ready": False,
        "lat": None,
        "lon": None,
        "radius_km": 20,
        "n_hazards": 6,
        "hazards": None,
        "quakes": None,
        "precip": None,
        "alerts": None,
        "safety_score": None,
        "source": "",
    }
    st.success("Reset complete. Configure and click Analyze.")
    st.stop()

# ---------- On Analyze: resolve location & compute once ----------
if analyze:
    lat = lon = None
    source = ""

    if use_ip:
        st.info("Detecting location via IP…")
        ip = _geo_ip()
        if ip:
            lat, lon = ip["latitude"], ip["longitude"]
            source = f"IP: {ip.get('city','')}, {ip.get('country','')}"
        else:
            st.warning("IP geolocation failed. Enter a place or coordinates.")

    if (lat is None or lon is None) and place_input:
        # coordinates like "12.3,77.6"?
        coords = None
        if "," in place_input:
            try:
                a, b = [p.strip() for p in place_input.split(",", 1)]
                coords = (float(a), float(b))
            except Exception:
                coords = None
        if coords:
            lat, lon = coords
            source = f"Coords: {lat:.5f},{lon:.5f}"
        else:
            st.info("Geocoding place…")
            g = _geocode(place_input)
            if g:
                lat, lon = g["lat"], g["lon"]
                source = f"Place: {g.get('display_name','')}"
            else:
                st.error("Geocoding failed. Try a different place or direct coordinates.")

    if lat is None or lon is None:
        st.error("No valid location. Please enter a place/coordinates or try IP again.")
        S["ready"] = False
    else:
        # Compute once and store
        hazards = generate_hazard_points(lat, lon, n_clusters=S["n_hazards"], radius_km=S["radius_km"])
        quakes = _quakes(lat, lon, S["radius_km"])
        precip = _precip(lat, lon) or {"flood_probability": float(np.clip(np.random.normal(0.12, 0.08), 0, 1))}

        # Alerts (simulated)
        alerts = []
        for i in range(3):
            alerts.append({
                'id': f'ALRT-{1000+i}',
                'type': random.choice(['SOS','Anomaly','GeoFence']),
                'priority': random.choice(['High','Medium','Low']),
                'lat': float(lat) + (random.random()-0.5)/50,
                'lon': float(lon) + (random.random()-0.5)/50,
            })

        # Safety score
        df_h = pd.DataFrame(hazards)
        avg_hazard = float(df_h["severity"].mean()) if not df_h.empty else 0.0
        quake_risk = max([q.get("mag", 0) for q in quakes], default=0) if quakes else 0
        flood_prob = float(precip.get("flood_probability", 0.0))
        crime_risk = float(np.clip(np.random.beta(2, 8), 0, 1))
        safety = int(np.clip(100 - (avg_hazard*30 + quake_risk*5 + flood_prob*30 + crime_risk*10), 5, 99))

        # Persist to session
        S.update({
            "ready": True,
            "lat": float(lat),
            "lon": float(lon),
            "source": source,
            "hazards": hazards,
            "quakes": quakes,
            "precip": precip,
            "alerts": alerts,
            "safety_score": safety,
        })
        st.success("Analysis completed. Results locked until you click Reset.")

# ---------- Render from session state (stable) ----------
if not S["ready"]:
    st.info("Configure options on the left and click **Analyze** to run.")
    st.stop()

lat, lon = S["lat"], S["lon"]
st.subheader("Location Overview")
st.write(f"**Center:** {lat:.5f}, {lon:.5f} · **Radius:** {S['radius_km']} km")
if S["source"]:
    st.caption(S["source"])

# Hazards & Heatmap
df_haz = pd.DataFrame(S["hazards"])
st.markdown("**Hazard Heatmap**")
try:
    fmap = folium.Map(location=[lat, lon], zoom_start=11, tiles='OpenStreetMap')
    HeatMap([[h['lat'], h['lon'], h['severity']] for h in S["hazards"]]).add_to(fmap)
    folium.CircleMarker([lat, lon], radius=6, color='blue', fill=True, fill_opacity=0.9, popup="Analysis Center").add_to(fmap)
    st_folium(fmap, width=900, height=480, key="main_map")
except Exception as e:
    logger.exception("Map render error")
    st.error(f"Map render error: {e}")

st.markdown("**Hazard clusters (table)**")
st.dataframe(df_haz[['lat','lon','type','severity','notes']].sort_values('severity', ascending=False), use_container_width=True)

# Indicators
st.subheader("Environmental Indicators")
quakes = S["quakes"]
if quakes:
    qdf = pd.DataFrame(quakes)
    display_cols = [c for c in ['time','place','mag','depth_km'] if c in qdf.columns]
    st.table(qdf[display_cols].head(5))
else:
    st.info("No recent seismic events found (or feed unavailable).")

precip = S["precip"]
flood_prob = float(precip.get("flood_probability", 0.0))
st.metric("Flood Probability (24h)", f"{flood_prob*100:.1f}%")
st.caption("Flood probability estimated from Open-Meteo precipitation + heuristics.")

# Safety Score
st.subheader("Safety Score")
st.metric("Safety Score", f"{S['safety_score']}/100")

# SOS simulation (does not recompute analysis)
st.subheader("Panic (SOS) Simulation")
with st.form("sos_form"):
    name = st.text_input("Tourist name", "Demo User")
    reason = st.selectbox("Reason", ["Medical","Lost","Assault","Other"])
    sos_submit = st.form_submit_button("Trigger SOS")
if sos_submit:
    tx = make_blockchain_tx_hash(f"{name}{time.time()}{lat}{lon}")
    st.success("SOS triggered (simulated).")
    st.code(tx)
    st.write("Nearest responder accepted. ETA:", random.randint(3, 15), "minutes.")
    st.write("Auto E-FIR created (simulated). Evidence pointer hashed to simulated chain.")

# Authority dashboard (stable render)
st.subheader("Authority Dashboard (Simulated)")
alert_df = pd.DataFrame(S["alerts"]).dropna(subset=['lat','lon'])
st.table(alert_df)

try:
    am = folium.Map(location=[lat, lon], zoom_start=12, tiles='OpenStreetMap')
    for _, r in alert_df.iterrows():
        folium.CircleMarker(
            location=[float(r['lat']), float(r['lon'])],
            radius=7,
            color='red' if r['priority'] == 'High' else 'orange',
            fill=True,
            fill_opacity=0.8,
            popup=f"Alert: {r['type']} ({r['priority']})"
        ).add_to(am)
    st_folium(am, width=700, height=350, key="alerts_map")
except Exception as e:
    logger.exception("Alerts map render error")
    st.error(f"Alerts map render error: {e}")

# ---------------- Stampede Protection Module ----------------
st.subheader("🚨 Stampede Protection Module")

# Initialize session state if not present
if "stampede" not in st.session_state:
    st.session_state.stampede = {
        "ready": False,
        "df_sri": None,
        "best_exit": None
    }

colS = st.columns([1,1])
run_stampede = colS[0].button("Run Stampede Analysis", use_container_width=True)
reset_stampede = colS[1].button("Reset Stampede Module", use_container_width=True)

if reset_stampede:
    st.session_state.stampede = {"ready": False, "df_sri": None, "best_exit": None}
    st.info("Stampede module reset. Click **Run Stampede Analysis** to compute again.")
    st.stop()

if run_stampede:
    # Simulate risk index per hazard cluster
    stampede_points = []
    for h in S["hazards"]:
        density = h['severity']
        panic = random.random() * 0.6
        flow = random.random() * 0.4
        sri = (density*0.5 + panic*0.3 + flow*0.2) * 100
        level = "Low"
        if sri > 80: level = "High"
        elif sri > 50: level = "Medium"
        stampede_points.append({
            "lat": h['lat'],
            "lon": h['lon'],
            "SRI": sri,
            "level": level
        })
    df_sri = pd.DataFrame(stampede_points)

    # Compute best exit (farthest from high-risk)
    exits = {
        "Gate A (North)": (S["lat"]+0.01, S["lon"]),
        "Gate B (East)":  (S["lat"], S["lon"]+0.01),
        "Gate C (South)": (S["lat"]-0.01, S["lon"]),
        "Gate D (West)":  (S["lat"], S["lon"]-0.01)
    }
    best_exit = None
    high_risk = df_sri[df_sri['level']=="High"]
    if not high_risk.empty:
        high_center = (high_risk['lat'].mean(), high_risk['lon'].mean())
        best_dist = -1
        for name, coords in exits.items():
            d = np.sqrt((coords[0]-high_center[0])**2 + (coords[1]-high_center[1])**2)
            if d > best_dist:
                best_exit = name
                best_dist = d

    # Save to session
    st.session_state.stampede = {
        "ready": True,
        "df_sri": df_sri,
        "best_exit": best_exit
    }

# ----- Always render from session state -----
SST = st.session_state.stampede
if not SST["ready"]:
    st.info("Click **Run Stampede Analysis** to compute crowd risk zones.")
else:
    df_sri = SST["df_sri"]
    st.markdown("**Crowd Risk Index (SRI) by zone**")
    st.dataframe(df_sri[['lat','lon','SRI','level']].sort_values('SRI', ascending=False))

    try:
        smap = folium.Map(location=[S["lat"], S["lon"]], zoom_start=13, tiles="OpenStreetMap")
        for _, row in df_sri.iterrows():
            color = "green"
            if row['level']=="Medium": color="orange"
            elif row['level']=="High": color="red"
            folium.CircleMarker(
                location=[row['lat'], row['lon']],
                radius=10,
                color=color,
                fill=True,
                fill_opacity=0.7,
                popup=f"SRI {row['SRI']:.1f} ({row['level']} risk)"
            ).add_to(smap)

        # exits
        exits = {
            "Gate A (North)": (S["lat"]+0.01, S["lon"]),
            "Gate B (East)":  (S["lat"], S["lon"]+0.01),
            "Gate C (South)": (S["lat"]-0.01, S["lon"]),
            "Gate D (West)":  (S["lat"], S["lon"]-0.01)
        }
        for name, coords in exits.items():
            folium.Marker(coords, icon=folium.Icon(color="blue", icon="arrow-up"), popup=name).add_to(smap)
            folium.PolyLine([(S["lat"], S["lon"]), coords], color="blue", weight=2, dash_array="5").add_to(smap)

        st.markdown("**Stampede Risk Map with Safe Exits**")
        st_folium(smap, width=900, height=500, key="stampede_map")

        if SST["best_exit"]:
            st.warning(f"⚠️ High crowd risk detected. Recommended evacuation route: **{SST['best_exit']}**")
        else:
            st.success("✅ No high-risk stampede zones detected. All exits are safe.")
    except Exception as e:
        st.error(f"Stampede map render error: {e}")


# ---------------- Global Helpline Directory (API) ----------------
from utils import reverse_country_code, get_emergency_numbers
from urllib.parse import quote

st.subheader("📞 Global Helpline Directory")

# Decide which country ISO to use: from current analysis center by default
detected_iso = None
if S.get("lat") is not None and S.get("lon") is not None:
    detected_iso = reverse_country_code(S["lat"], S["lon"])

col_iso = st.columns([2, 1, 2])
with col_iso[0]:
    st.write("Detected country ISO:", detected_iso or "Not available")
with col_iso[1]:
    manual_iso = st.text_input("Override ISO (optional)", value=detected_iso or "", max_chars=3)
with col_iso[2]:
    fetch_btn = st.button("Fetch Helplines")

# Cache to avoid refetching on small reruns
@st.cache_data(ttl=3600)
def _fetch_helplines(iso: str):
    return get_emergency_numbers(iso)

if fetch_btn or (detected_iso and not manual_iso):
    iso_to_use = (manual_iso or detected_iso or "").upper()
    if not iso_to_use:
        st.warning("No ISO provided/detected. Enter a two-letter country code like IN, US, GB.")
    else:
        with st.spinner(f"Fetching emergency numbers for {iso_to_use}…"):
            helplines = _fetch_helplines(iso_to_use)
        if not helplines or not helplines.get("data"):
            st.error("Could not fetch helplines (API unavailable or invalid ISO). Try another country code.")
        else:
            st.success(f"Emergency numbers for {helplines['country']} ({helplines['iso']})")
            data = helplines["data"]

            # Friendly table (common categories if present)
            rows = []
            def getnum(bucket, key):
                # Many countries return {'all': 'xxx', 'gsm': 'xxx', ...}. Prefer 'all'.
                val = (bucket or {}).get('all') if isinstance(bucket, dict) else None
                if not val and isinstance(bucket, dict) and len(bucket) > 0:
                    # pick any value in dict as fallback
                    try:
                        val = next(iter(bucket.values()))
                    except Exception:
                        val = None
                return val

            rows.append(("Police", getnum(data.get("police"), "police")))
            rows.append(("Ambulance", getnum(data.get("ambulance"), "ambulance")))
            rows.append(("Fire", getnum(data.get("fire"), "fire")))
            # Optional categories many countries provide
            for extra in ["dispatch", "marine", "mountain", "gas", "electric", "poison", "crime_stop"]:
                if data.get(extra):
                    rows.append((extra.replace("_", " ").title(), getnum(data.get(extra), extra)))

            # Render
            rows = [(k, v) for (k, v) in rows if v]
            if rows:
                df_help = pd.DataFrame(rows, columns=["Service", "Number"])
                st.table(df_help)
                st.caption("Tap a number on mobile to dial.")
                # Click-to-call list
                for label, num in rows:
                    st.write(f"**{label}:** [{num}](tel:{quote(str(num))})")
            else:
                st.info("This country’s record didn’t include standard categories. Check local authorities.")


st.markdown('---')
st.caption('ResQ demo — PoC. For production connect to real responder systems, persistent DB, and real blockchain anchoring.')

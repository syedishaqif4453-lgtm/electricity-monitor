import random
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

# ================= SETTINGS (you can change these) =================
# Leave empty for DEMO mode. Fill both to show real ESP32 data from ThingSpeak.
THINGSPEAK_CHANNEL_ID = ""
THINGSPEAK_READ_KEY = ""
# ESP32 must send: field1 = voltage (V), field2 = current (A), field3 = leakage (mA)

REFRESH_SECONDS = 2
IST = timezone(timedelta(hours=5, minutes=30))
LIVE = bool(THINGSPEAK_CHANNEL_ID and THINGSPEAK_READ_KEY)

st.set_page_config(page_title="Electricity Leakage Monitor", page_icon="⚡",
                   layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;700&family=Share+Tech+Mono&display=swap');
#MainMenu, footer, header, [data-testid="stToolbar"], [data-testid="stSidebar"] {display:none !important;}
.stApp {background-color:#05080d; color:#d8f6ff; font-family:'Rajdhani',sans-serif;
  background-image:linear-gradient(rgba(0,255,200,.05) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(0,255,200,.05) 1px,transparent 1px);
  background-size:34px 34px;}
.block-container {padding:1.2rem 1rem 3rem; max-width:1200px;}
.top {border:1px solid #14554f; border-radius:14px; padding:16px 20px; margin-bottom:12px;
  background:linear-gradient(110deg,#07151c,#0a2025);}
.top h1 {font-size:clamp(1.5rem,5vw,2.5rem); margin:0; padding:0; color:#19ffc6;
  letter-spacing:2px; text-shadow:0 0 18px rgba(25,255,198,.55);}
.top p {margin:2px 0 0; color:#7fa9b5; font-size:1rem;}
.status {border-radius:14px; padding:16px; text-align:center; margin:6px 0 14px;
  font-size:clamp(1.2rem,4.5vw,2rem); font-weight:700; letter-spacing:3px; border:2px solid;}
.status small {display:block; font-size:.95rem; letter-spacing:1px; font-weight:500; color:#d8f6ff;}
.ok   {color:#19ffc6; border-color:#19ffc6; background:rgba(25,255,198,.08);}
.warn {color:#ffc233; border-color:#ffc233; background:rgba(255,194,51,.10);}
.bad  {color:#ff3b5c; border-color:#ff3b5c; background:rgba(255,59,92,.12); box-shadow:0 0 22px #ff3b5c88;}
.grid {display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:12px;}
.tile {background:#09141b; border:1px solid #143b45; border-top:3px solid #19ffc6; border-radius:12px; padding:12px 14px;}
.tile span {color:#7fa9b5; font-size:.9rem; letter-spacing:1px;}
.tile b {display:block; font-family:'Share Tech Mono',monospace; font-size:1.8rem; font-weight:400; color:#eafffb;}
.tile.alarm {border-top-color:#ff3b5c;} .tile.alarm b {color:#ff3b5c;}
.log {background:#09141b; border:1px solid #143b45; border-left:4px solid; border-radius:8px;
  padding:9px 12px; margin-bottom:7px; font-family:'Share Tech Mono',monospace; font-size:.9rem;}
div[role="radiogroup"] {gap:8px;}
div[role="radiogroup"] label {background:#09141b; border:1px solid #14554f; border-radius:10px; padding:7px 14px; margin:0;}
div[role="radiogroup"] label:has(input:checked) {background:#0f3d38; border-color:#19ffc6;}
div[role="radiogroup"] p, label p {color:#d8f6ff !important; font-weight:600;}
.stButton button, .stDownloadButton button {
  background:#19ffc6; color:#04110e; border:none; font-weight:700; border-radius:10px;}
.stButton button p, .stDownloadButton button p {color:#04110e !important;}
.scroll {max-height:360px; overflow:auto; border:1px solid #143b45; border-radius:12px; margin-bottom:10px;}
.scroll table {width:100%; border-collapse:collapse; background:#09141b; font-family:'Share Tech Mono',monospace; font-size:.85rem;}
.scroll th, .scroll td {padding:7px 10px; border:none; border-bottom:1px solid #143b45; text-align:right; color:#d8f6ff;}
.scroll th {color:#19ffc6;}
[data-stale="true"], .stale-element {opacity:1 !important; transition:none !important;}
[data-testid="stStatusWidget"] {display:none !important;}
html {overflow-y:scroll;}
.tile b {white-space:nowrap; font-variant-numeric:tabular-nums;}
.charts {display:grid; grid-template-columns:2fr 1fr; gap:10px;}
@media (max-width:700px) {.charts {grid-template-columns:1fr;}}
.panel {background:#09141b; border:1px solid #143b45; border-radius:12px; padding:12px 14px; min-width:0;}
.ptitle {font-size:1.1rem; font-weight:700;}
.scale {color:#7fa9b5; font-size:.8rem;}
.ends {display:flex; justify-content:space-between;}
h3 {color:#19ffc6 !important; font-family:'Rajdhani',sans-serif !important;}
</style>
""", unsafe_allow_html=True)

st.markdown("""<div class="top"><h1>⚡ ELECTRICITY LEAKAGE &amp; CONSUMPTION MONITOR</h1>
<p>IoT-Based Monitoring System using ESP32</p></div>""",
            unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("rows", [])
ss.setdefault("alerts", [])
ss.setdefault("kwh", 0.0)
ss.setdefault("last_state", "NORMAL")

# ================= MENU =================
page = st.radio("Menu", ["📡 Live Monitor", "🚨 Alerts", "📑 Report"],
                horizontal=True, label_visibility="collapsed")

with st.expander("⚙️ Settings"):
    power_limit = st.number_input("High usage alert limit (W)", 100, 20000, 1500, 100)
    leak_limit = st.slider("Leakage alert limit (mA)", 5, 100, 30)
    tariff = st.number_input("Tariff (₹ per kWh)", 1.0, 20.0, 7.0, 0.5)
    if st.button("Reset data"):
        ss.rows, ss.alerts, ss.kwh, ss.last_state = [], [], 0.0, "NORMAL"
        st.rerun()
scenario = "Normal"
if not LIVE and page == "📡 Live Monitor":
    st.caption("DEMO MODE: tap a condition to show it during your presentation")
    if "demo" not in ss:
        ss.demo = ss.get("scenario", "Normal")
    ss.scenario = st.radio("Demo condition", ["Normal", "Leakage", "High usage"], key="demo",
                           horizontal=True, label_visibility="collapsed")
scenario = ss.get("scenario", "Normal")


# ================= DATA =================
def demo_reading():
    base = power_limit * (1.35 if scenario == "High usage" else 0.6)
    voltage = random.uniform(226, 234)
    power = base * random.uniform(0.95, 1.05)
    leak = random.uniform(45, 80) if scenario == "Leakage" else random.uniform(1, 6)
    return dict(time=datetime.now(IST), voltage=voltage, current=power / voltage,
                power=power, leak=leak)


@st.cache_data(ttl=10, show_spinner=False)
def thingspeak():
    url = (f"https://api.thingspeak.com/channels/{THINGSPEAK_CHANNEL_ID}/feeds.csv"
           f"?api_key={THINGSPEAK_READ_KEY}&results=100")
    d = pd.read_csv(url)
    d = d.rename(columns={"created_at": "time", "field1": "voltage",
                          "field2": "current", "field3": "leak"}).dropna(
        subset=["voltage", "current", "leak"])
    d["time"] = pd.to_datetime(d["time"], utc=True).dt.tz_convert(IST)
    d["power"] = d["voltage"] * d["current"]
    return d[["time", "voltage", "current", "power", "leak"]]


def classify(power, leak):
    if leak > leak_limit:
        return "LEAKAGE DETECTED", "bad", "Residual current is above the set limit"
    if power > power_limit:
        return "HIGH USAGE", "warn", "Power is above the set limit"
    return "NORMAL", "ok", "Readings are within the set limits"


def collect():
    if LIVE:
        d = thingspeak()
        hours = d["time"].diff().dt.total_seconds().clip(0, 120).fillna(0) / 3600
        return d, float((d["power"] * hours).sum() / 1000)
    now = datetime.now(IST)
    if not ss.rows:
        for i in range(60, 0, -1):
            old = demo_reading()
            old["time"] = now - timedelta(seconds=i * REFRESH_SECONDS)
            ss.rows.append(old)
        ss.kwh = sum(x["power"] for x in ss.rows) * REFRESH_SECONDS / 3_600_000
    if not ss.rows or (now - ss.rows[-1]["time"]).total_seconds() >= REFRESH_SECONDS * 0.8:
        r = demo_reading()
        if ss.rows:
            gap = min((now - ss.rows[-1]["time"]).total_seconds(), 10)
            ss.kwh += r["power"] * gap / 3_600_000
        ss.rows = (ss.rows + [r])[-300:]
    return pd.DataFrame(ss.rows), ss.kwh


def power_chart(recent):
    values = list(recent["power"])
    top = max(power_limit * 1.3, max(values) * 1.1)
    step = 600 / max(len(values) - 1, 1)
    points = " ".join(f"{i * step:.1f},{200 - v / top * 200:.1f}" for i, v in enumerate(values))
    y = 200 - power_limit / top * 200
    return ('<div class="panel"><div class="ptitle">Live power usage (W)</div>'
            f'<div class="scale">top {top:.0f} W | dashed line = alert limit {power_limit:.0f} W</div>'
            '<svg viewBox="0 0 600 200" preserveAspectRatio="none" width="100%" height="220">'
            f'<polygon points="0,200 {points} {(len(values) - 1) * step:.1f},200" fill="rgba(25,255,198,.13)"/>'
            f'<polyline points="{points}" fill="none" stroke="#19ffc6" stroke-width="3" vector-effect="non-scaling-stroke"/>'
            f'<line x1="0" x2="600" y1="{y:.1f}" y2="{y:.1f}" stroke="#ffc233" stroke-dasharray="7 6" vector-effect="non-scaling-stroke"/>'
            f'</svg><div class="scale ends"><span>{recent["time"].iloc[0]:%H:%M:%S}</span>'
            f'<span>{recent["time"].iloc[-1]:%H:%M:%S}</span></div></div>')


def leak_gauge(leak):
    color = "#ff3b5c" if leak > leak_limit else "#19ffc6"
    arc = 'd="M 20 110 A 90 90 0 0 1 200 110" fill="none" stroke-width="18" pathLength="100"'
    return ('<div class="panel"><div class="ptitle">Leakage current</div>'
            '<svg viewBox="0 0 220 125" width="100%" height="220">'
            f'<path {arc} stroke="#12303a"/>'
            f'<path {arc} stroke="{color}" stroke-dasharray="{min(leak, 100):.1f} 100"/>'
            f'<text x="110" y="105" text-anchor="middle" font-size="28" fill="{color}">{leak:.1f} mA</text>'
            f'</svg><div class="scale">0 to 100 mA | alert above {leak_limit} mA</div></div>')


def tile(label, value, alarm=False):
    return f'<div class="tile {"alarm" if alarm else ""}"><span>{label}</span><b>{value}</b></div>'


def alert_box(a):
    return (f'<div class="log {a["css"]}">{a["time"]} | <b>{a["state"]}</b> | '
            f'{a["power"]} W | leak {a["leak"]} mA</div>')


# ================= PAGES (auto refresh) =================
@st.fragment(run_every=REFRESH_SECONDS)
def screen():
    try:
        d, kwh = collect()
    except Exception:
        st.error("Cannot read ThingSpeak. Check the Channel ID, Read Key and internet.")
        return
    if d.empty:
        st.info("Waiting for data from ESP32...")
        return

    r = d.iloc[-1]
    if LIVE and (datetime.now(IST) - r["time"]).total_seconds() > 60:
        state, css, note = "ESP32 OFFLINE", "warn", f"Last data: {r['time']:%d-%m %H:%M:%S}"
    else:
        state, css, note = classify(r["power"], r["leak"])

    if state != ss.last_state and state != "NORMAL":
        ss.alerts.insert(0, dict(time=f"{datetime.now(IST):%d-%m %H:%M:%S}", state=state,
                                 css=css, power=round(r["power"]), leak=round(r["leak"], 1)))
        st.toast(state, icon="🚨")
    ss.last_state = state

    st.markdown(f'<div class="status {css}">{state}<small>{note}</small></div>',
                unsafe_allow_html=True)

    if page == "📡 Live Monitor":
        st.markdown('<div class="grid">'
                    + tile("VOLTAGE", f"{r['voltage']:.0f} V")
                    + tile("CURRENT", f"{r['current']:.2f} A")
                    + tile("POWER", f"{r['power']:.0f} W", r["power"] > power_limit)
                    + tile("LEAKAGE", f"{r['leak']:.1f} mA", r["leak"] > leak_limit)
                    + tile("ENERGY", f"{kwh:.3f} kWh")
                    + tile("COST", f"₹ {kwh * tariff:.2f}")
                    + "</div>", unsafe_allow_html=True)

        st.markdown('<div class="charts">' + power_chart(d.tail(60)) + leak_gauge(float(r["leak"]))
                    + "</div>", unsafe_allow_html=True)

    elif page == "🚨 Alerts":
        st.markdown(f"### Alert history ({len(ss.alerts)})")
        if ss.alerts:
            st.markdown("".join(alert_box(a) for a in ss.alerts[:30]), unsafe_allow_html=True)
        else:
            st.success("No alerts so far.")

    else:
        st.markdown("### Consumption report")
        st.markdown('<div class="grid">'
                import random
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

# ================= SETTINGS (you can change these) =================
# Leave empty for DEMO mode. Fill both to show real ESP32 data from ThingSpeak.
THINGSPEAK_CHANNEL_ID = ""
THINGSPEAK_READ_KEY = ""
# ESP32 must send: field1 = voltage (V), field2 = current (A), field3 = leakage (mA)

REFRESH_SECONDS = 2
IST = timezone(timedelta(hours=5, minutes=30))
LIVE = bool(THINGSPEAK_CHANNEL_ID and THINGSPEAK_READ_KEY)

st.set_page_config(page_title="Electricity Leakage Monitor", page_icon="⚡",
                   layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;700&family=Share+Tech+Mono&display=swap');
#MainMenu, footer, header, [data-testid="stToolbar"], [data-testid="stSidebar"] {display:none !important;}
.stApp {background-color:#05080d; color:#d8f6ff; font-family:'Rajdhani',sans-serif;
  background-image:linear-gradient(rgba(0,255,200,.05) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(0,255,200,.05) 1px,transparent 1px);
  background-size:34px 34px;}
.block-container {padding:1.2rem 1rem 3rem; max-width:1200px;}
.top {border:1px solid #14554f; border-radius:14px; padding:16px 20px; margin-bottom:12px;
  background:linear-gradient(110deg,#07151c,#0a2025);}
.top h1 {font-size:clamp(1.5rem,5vw,2.5rem); margin:0; padding:0; color:#19ffc6;
  letter-spacing:2px; text-shadow:0 0 18px rgba(25,255,198,.55);}
.top p {margin:2px 0 0; color:#7fa9b5; font-size:1rem;}
.status {border-radius:14px; padding:16px; text-align:center; margin:6px 0 14px;
  font-size:clamp(1.2rem,4.5vw,2rem); font-weight:700; letter-spacing:3px; border:2px solid;}
.status small {display:block; font-size:.95rem; letter-spacing:1px; font-weight:500; color:#d8f6ff;}
.ok   {color:#19ffc6; border-color:#19ffc6; background:rgba(25,255,198,.08);}
.warn {color:#ffc233; border-color:#ffc233; background:rgba(255,194,51,.10);}
.bad  {color:#ff3b5c; border-color:#ff3b5c; background:rgba(255,59,92,.12); box-shadow:0 0 22px #ff3b5c88;}
.grid {display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:12px;}
.tile {background:#09141b; border:1px solid #143b45; border-top:3px solid #19ffc6; border-radius:12px; padding:12px 14px;}
.tile span {color:#7fa9b5; font-size:.9rem; letter-spacing:1px;}
.tile b {display:block; font-family:'Share Tech Mono',monospace; font-size:1.8rem; font-weight:400; color:#eafffb;}
.tile.alarm {border-top-color:#ff3b5c;} .tile.alarm b {color:#ff3b5c;}
.log {background:#09141b; border:1px solid #143b45; border-left:4px solid; border-radius:8px;
  padding:9px 12px; margin-bottom:7px; font-family:'Share Tech Mono',monospace; font-size:.9rem;}
div[role="radiogroup"] {gap:8px;}
div[role="radiogroup"] label {background:#09141b; border:1px solid #14554f; border-radius:10px; padding:7px 14px; margin:0;}
div[role="radiogroup"] label:has(input:checked) {background:#0f3d38; border-color:#19ffc6;}
div[role="radiogroup"] p, label p {color:#d8f6ff !important; font-weight:600;}
.stButton button, .stDownloadButton button {
  background:#19ffc6; color:#04110e; border:none; font-weight:700; border-radius:10px;}
.stButton button p, .stDownloadButton button p {color:#04110e !important;}
.scroll {max-height:360px; overflow:auto; border:1px solid #143b45; border-radius:12px; margin-bottom:10px;}
.scroll table {width:100%; border-collapse:collapse; background:#09141b; font-family:'Share Tech Mono',monospace; font-size:.85rem;}
.scroll th, .scroll td {padding:7px 10px; border:none; border-bottom:1px solid #143b45; text-align:right; color:#d8f6ff;}
.scroll th {color:#19ffc6;}
[data-stale="true"], .stale-element {opacity:1 !important; transition:none !important;}
[data-testid="stStatusWidget"] {display:none !important;}
html {overflow-y:scroll;}
.tile b {white-space:nowrap; font-variant-numeric:tabular-nums;}
.charts {display:grid; grid-template-columns:2fr 1fr; gap:10px;}
@media (max-width:700px) {.charts {grid-template-columns:1fr;}}
.panel {background:#09141b; border:1px solid #143b45; border-radius:12px; padding:12px 14px; min-width:0;}
.ptitle {font-size:1.1rem; font-weight:700;}
.scale {color:#7fa9b5; font-size:.8rem;}
.ends {display:flex; justify-content:space-between;}
h3 {color:#19ffc6 !important; font-family:'Rajdhani',sans-serif !important;}
</style>
""", unsafe_allow_html=True)

st.markdown("""<div class="top"><h1>⚡ ELECTRICITY LEAKAGE &amp; CONSUMPTION MONITOR</h1>
<p>IoT-Based Monitoring System using ESP32</p></div>""",
            unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("rows", [])
ss.setdefault("alerts", [])
ss.setdefault("kwh", 0.0)
ss.setdefault("last_state", "NORMAL")

# ================= MENU =================
page = st.radio("Menu", ["📡 Live Monitor", "🚨 Alerts", "📑 Report"],
                horizontal=True, label_visibility="collapsed")

with st.expander("⚙️ Settings"):
    power_limit = st.number_input("High usage alert limit (W)", 100, 20000, 1500, 100)
    leak_limit = st.slider("Leakage alert limit (mA)", 5, 100, 30)
    tariff = st.number_input("Tariff (₹ per kWh)", 1.0, 20.0, 7.0, 0.5)
    if st.button("Reset data"):
        ss.rows, ss.alerts, ss.kwh, ss.last_state = [], [], 0.0, "NORMAL"
        st.rerun()
scenario = "Normal"
if not LIVE and page == "📡 Live Monitor":
    st.caption("DEMO MODE: tap a condition to show it during your presentation")
    if "demo" not in ss:
        ss.demo = ss.get("scenario", "Normal")
    ss.scenario = st.radio("Demo condition", ["Normal", "Leakage", "High usage"], key="demo",
                           horizontal=True, label_visibility="collapsed")
scenario = ss.get("scenario", "Normal")


# ================= DATA =================
def demo_reading():
    base = power_limit * (1.35 if scenario == "High usage" else 0.6)
    voltage = random.uniform(226, 234)
    power = base * random.uniform(0.95, 1.05)
    leak = random.uniform(45, 80) if scenario == "Leakage" else random.uniform(1, 6)
    return dict(time=datetime.now(IST), voltage=voltage, current=power / voltage,
                power=power, leak=leak)


@st.cache_data(ttl=10, show_spinner=False)
def thingspeak():
    url = (f"https://api.thingspeak.com/channels/{THINGSPEAK_CHANNEL_ID}/feeds.csv"
           f"?api_key={THINGSPEAK_READ_KEY}&results=100")
    d = pd.read_csv(url)
    d = d.rename(columns={"created_at": "time", "field1": "voltage",
                          "field2": "current", "field3": "leak"}).dropna(
        subset=["voltage", "current", "leak"])
    d["time"] = pd.to_datetime(d["time"], utc=True).dt.tz_convert(IST)
    d["power"] = d["voltage"] * d["current"]
    return d[["time", "voltage", "current", "power", "leak"]]


def classify(power, leak):
    if leak > leak_limit:
        return "LEAKAGE DETECTED", "bad", "Residual current is above the set limit"
    if power > power_limit:
        return "HIGH USAGE", "warn", "Power is above the set limit"
    return "NORMAL", "ok", "Readings are within the set limits"


def collect():
    if LIVE:
        d = thingspeak()
        hours = d["time"].diff().dt.total_seconds().clip(0, 120).fillna(0) / 3600
        return d, float((d["power"] * hours).sum() / 1000)
    now = datetime.now(IST)
    if not ss.rows:
        for i in range(60, 0, -1):
            old = demo_reading()
            old["time"] = now - timedelta(seconds=i * REFRESH_SECONDS)
            ss.rows.append(old)
        ss.kwh = sum(x["power"] for x in ss.rows) * REFRESH_SECONDS / 3_600_000
    if not ss.rows or (now - ss.rows[-1]["time"]).total_seconds() >= REFRESH_SECONDS * 0.8:
        r = demo_reading()
        if ss.rows:
            gap = min((now - ss.rows[-1]["time"]).total_seconds(), 10)
            ss.kwh += r["power"] * gap / 3_600_000
        ss.rows = (ss.rows + [r])[-300:]
    return pd.DataFrame(ss.rows), ss.kwh


def power_chart(recent):
    values = list(recent["power"])
    top = max(power_limit * 1.3, max(values) * 1.1)
    step = 600 / max(len(values) - 1, 1)
    points = " ".join(f"{i * step:.1f},{200 - v / top * 200:.1f}" for i, v in enumerate(values))
    y = 200 - power_limit / top * 200
    return ('<div class="panel"><div class="ptitle">Live power usage (W)</div>'
            f'<div class="scale">top {top:.0f} W | dashed line = alert limit {power_limit:.0f} W</div>'
            '<svg viewBox="0 0 600 200" preserveAspectRatio="none" width="100%" height="220">'
            f'<polygon points="0,200 {points} {(len(values) - 1) * step:.1f},200" fill="rgba(25,255,198,.13)"/>'
            f'<polyline points="{points}" fill="none" stroke="#19ffc6" stroke-width="3" vector-effect="non-scaling-stroke"/>'
            f'<line x1="0" x2="600" y1="{y:.1f}" y2="{y:.1f}" stroke="#ffc233" stroke-dasharray="7 6" vector-effect="non-scaling-stroke"/>'
            f'</svg><div class="scale ends"><span>{recent["time"].iloc[0]:%H:%M:%S}</span>'
            f'<span>{recent["time"].iloc[-1]:%H:%M:%S}</span></div></div>')


def leak_gauge(leak):
    color = "#ff3b5c" if leak > leak_limit else "#19ffc6"
    arc = 'd="M 20 110 A 90 90 0 0 1 200 110" fill="none" stroke-width="18" pathLength="100"'
    return ('<div class="panel"><div class="ptitle">Leakage current</div>'
            '<svg viewBox="0 0 220 125" width="100%" height="220">'
            f'<path {arc} stroke="#12303a"/>'
            f'<path {arc} stroke="{color}" stroke-dasharray="{min(leak, 100):.1f} 100"/>'
            f'<text x="110" y="105" text-anchor="middle" font-size="28" fill="{color}">{leak:.1f} mA</text>'
            f'</svg><div class="scale">0 to 100 mA | alert above {leak_limit} mA</div></div>')


def tile(label, value, alarm=False):
    return f'<div class="tile {"alarm" if alarm else ""}"><span>{label}</span><b>{value}</b></div>'


def alert_box(a):
    return (f'<div class="log {a["css"]}">{a["time"]} | <b>{a["state"]}</b> | '
            f'{a["power"]} W | leak {a["leak"]} mA</div>')


# ================= PAGES (auto refresh) =================
@st.fragment(run_every=REFRESH_SECONDS)
def screen():
    try:
        d, kwh = collect()
    except Exception:
        st.error("Cannot read ThingSpeak. Check the Channel ID, Read Key and internet.")
        return
    if d.empty:
        st.info("Waiting for data from ESP32...")
        return

    r = d.iloc[-1]
    if LIVE and (datetime.now(IST) - r["time"]).total_seconds() > 60:
        state, css, note = "ESP32 OFFLINE", "warn", f"Last data: {r['time']:%d-%m %H:%M:%S}"
    else:
        state, css, note = classify(r["power"], r["leak"])

    if state != ss.last_state and state != "NORMAL":
        ss.alerts.insert(0, dict(time=f"{datetime.now(IST):%d-%m %H:%M:%S}", state=state,
                                 css=css, power=round(r["power"]), leak=round(r["leak"], 1)))
        st.toast(state, icon="🚨")
    ss.last_state = state

    st.markdown(f'<div class="status {css}">{state}<small>{note}</small></div>',
                unsafe_allow_html=True)

    if page == "📡 Live Monitor":
        st.markdown('<div class="grid">'
                    + tile("VOLTAGE", f"{r['voltage']:.0f} V")
                    + tile("CURRENT", f"{r['current']:.2f} A")
                    + tile("POWER", f"{r['power']:.0f} W", r["power"] > power_limit)
                    + tile("LEAKAGE", f"{r['leak']:.1f} mA", r["leak"] > leak_limit)
                    + tile("ENERGY", f"{kwh:.3f} kWh")
                    + tile("COST", f"₹ {kwh * tariff:.2f}")
                    + "</div>", unsafe_allow_html=True)

        st.markdown('<div class="charts">' + power_chart(d.tail(60)) + leak_gauge(float(r["leak"]))
                    + "</div>", unsafe_allow_html=True)

    elif page == "🚨 Alerts":
        st.markdown(f"### Alert history ({len(ss.alerts)})")
        if ss.alerts:
            st.markdown("".join(alert_box(a) for a in ss.alerts[:30]), unsafe_allow_html=True)
        else:
            st.success("No alerts so far.")

    else:
        st.markdown("### Consumption report")
        st.markdown('<div class="grid">'
                    + tile("ENERGY", f"{kwh:.3f} kWh")
                    + tile("ESTIMATED COST", f"₹ {kwh * tariff:.2f}")
                    + tile("PEAK POWER", f"{d['power'].max():.0f} W")
                    + tile("ALERTS", len(ss.alerts), bool(ss.alerts))
                    + "</div>", unsafe_allow_html=True)
        out = d.copy()
        out["time"] = out["time"].dt.strftime("%d-%m-%Y %H:%M:%S")
        out = out.round(2).iloc[::-1]
        st.markdown('<div class="scroll">' + out.head(50).to_html(index=False, border=0)
                    + "</div>", unsafe_allow_html=True)
        st.download_button("⬇ Download report (CSV)", out.to_csv(index=False),
                           "power_report.csv", width="stretch")


screen()
st.caption("Prototype for monitoring and education. It does not replace an RCD/RCCB.")
    + tile("ENERGY", f"{kwh:.3f} kWh")
                    + tile("ESTIMATED COST", f"₹ {kwh * tariff:.2f}")
                    + tile("PEAK POWER", f"{d['power'].max():.0f} W")
                    + tile("ALERTS", len(ss.alerts), bool(ss.alerts))
                    + "</div>", unsafe_allow_html=True)
        out = d.copy()
        out["time"] = out["time"].dt.strftime("%d-%m-%Y %H:%M:%S")
        out = out.round(2).iloc[::-1]
        st.markdown('<div class="scroll">' + out.head(50).to_html(index=False, border=0)
                    + "</div>", unsafe_allow_html=True)
        st.download_button("⬇ Download report (CSV)", out.to_csv(index=False),
                           "power_report.csv", width="stretch")


screen()
st.caption("Prototype for monitoring and education. It does not replace an RCD/RCCB.")

"""
Browser Geolocation Service for SesameAI.
Requests device GPS permission ONLY after the farmer clicks 'Get My Current Location'.
Never invents or fabricates GPS coordinates.
"""
from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components


def render_browser_gps_button() -> None:
    """
    Render an interactive HTML/JS button that requests browser geolocation
    ONLY on user click and updates URL query parameters (gps_lat, gps_lon, gps_acc)
    or shows an explicit permission/availability error inside the widget.
    """
    html = """
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;">
      <button id="sesame-gps-btn"
        onclick="requestFarmerGPS()"
        style="
          background:#14532D; color:#FFFFFF; border:none; border-radius:8px;
          padding:10px 18px; font-size:14px; font-weight:600; cursor:pointer;
          display:inline-flex; align-items:center; gap:8px;
          box-shadow:0 1px 3px rgba(0,0,0,0.12);
        ">
        📍 Get My Current Location (Browser GPS)
      </button>
      <div id="sesame-gps-status" style="margin-top:8px; font-size:13px; color:#475569;">
        Click the button above to request device GPS permission. Your browser will ask for consent.
      </div>
    </div>
    <script>
      function requestFarmerGPS() {
        const statusEl = document.getElementById('sesame-gps-status');
        if (!navigator.geolocation) {
          statusEl.style.color = '#DC2626';
          statusEl.innerText = 'Geolocation is not supported by your browser. Please select your farm manually on the map below.';
          return;
        }
        statusEl.style.color = '#0284C7';
        statusEl.innerText = 'Requesting GPS fix from your device...';
        navigator.geolocation.getCurrentPosition(
          function(pos) {
            const lat = pos.coords.latitude.toFixed(6);
            const lon = pos.coords.longitude.toFixed(6);
            const acc = Math.round(pos.coords.accuracy);
            statusEl.style.color = '#166534';
            statusEl.innerText = `GPS fix acquired: ${lat}, ${lon} (±${acc} m). Syncing with SesameAI...`;
            try {
              const url = new URL(window.parent.location.href);
              url.searchParams.set('gps_lat', lat);
              url.searchParams.set('gps_lon', lon);
              url.searchParams.set('gps_acc', acc);
              window.parent.location.href = url.toString();
            } catch (e) {
              statusEl.innerText = `GPS acquired (${lat}, ${lon}, ±${acc} m). Enter these coordinates in the manual input if auto-sync is blocked.`;
            }
          },
          function(err) {
            statusEl.style.color = '#DC2626';
            if (err.code === err.PERMISSION_DENIED) {
              statusEl.innerText = 'Location permission denied. Please select your farm manually on the map or search by village/district.';
            } else if (err.code === err.POSITION_UNAVAILABLE) {
              statusEl.innerText = 'Device GPS position is unavailable. Use manual map selection below.';
            } else if (err.code === err.TIMEOUT) {
              statusEl.innerText = 'GPS request timed out. Please try again or select your farm manually.';
            } else {
              statusEl.innerText = 'Unable to retrieve GPS location. Please use manual map selection.';
            }
          },
          { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
        );
      }
    </script>
    """
    components.html(html, height=88)


def consume_gps_query_params() -> tuple[float, float, float] | None:
    """
    Read gps_lat, gps_lon, gps_acc from Streamlit query_params if present,
    clear them from the URL, and return (lat, lon, acc_m).
    """
    qp = st.query_params
    if "gps_lat" in qp and "gps_lon" in qp:
        try:
            lat = float(qp["gps_lat"])
            lon = float(qp["gps_lon"])
            acc = float(qp.get("gps_acc", 0.0))
            del qp["gps_lat"]
            del qp["gps_lon"]
            if "gps_acc" in qp:
                del qp["gps_acc"]
            return lat, lon, acc
        except (TypeError, ValueError):
            return None
    return None

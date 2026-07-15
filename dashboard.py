import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
# Note: If you want to plot graphs easily within Streamlit using Matplotlib backend visualization:
try:
    import matplotlib.pyplot as plt
except ImportError:
    st.warning("Matplotlib not found. Graph visualizations will be unavailable.")


# --- Configuration ---
# IMPORTANT: Change this if your API is running on a different host or port!
API_BASE_URL = "http://127.0.0.1:8000"

# --- Helper Functions to Interface with the Backend API ---

@st.cache_data(ttl=60) # Cache data for 60 seconds to reduce API calls
def fetch_global_status():
    """Fetches the current operational status from the backend."""
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Error connecting to the backend API at {API_BASE_URL}: {e}")
        return None

@st.cache_data(ttl=300) # Cache reports for 5 minutes
def fetch_traffic_reports():
    """Fetches aggregated traffic distribution data."""
    try:
        response = requests.get(f"{API_BASE_URL}/reports/fingerprint_distribution")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Error fetching reports from API: {e}")
        return None

@st.cache_data(ttl=300)
def fetch_ip_usage():
    """Fetches usage logs for individual IPs."""
    try:
        response = requests.get(f"{API_BASE_URL}/reports/ip_usage")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Error fetching IP usage from API: {e}")
        return None

# --- Streamlit UI Layout ---

st.set_page_config(
    page_title="CyberNeurova X-Worm Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

def main():
    """Main function to render the dashboard."""
    st.title("️ CyberNeurova Scanning Engine Monitor")
    st.markdown("""
    Welcome to the monitoring interface for the X-Worm data collection engine.
    This dashboard provides real-time operational status and historical performance metrics
    by interfacing with a FastAPI backend server running on port 8000 (default).
    """)

    # --- Sidebar Controls ---
    with st.sidebar:
        st.header("⚙️ Engine Controls")
        run_button = st.button("▶️ Start New Scan Run", type="primary")
        refresh_interval = st.slider("Auto-Refresh Interval (seconds)", 5, 60, 10)
        st.markdown("---")
        st.info(f"Dashboard Last Refresh Check: {datetime.now().strftime('%H:%M:%S')}")

    # --- Main Content Area ---

    # 1. Operational Status Row (Top Level Metrics)
    col_status, col_logs = st.columns([3, 2])

    with col_status:
        st.subheader(" System Health Overview")
        status_data = fetch_global_status()
        if status_data:
            # Assuming the backend returns 'health', 'workers_active', etc.
            st.metric(label="Engine Status", value=status_data.get('health', 'N/A'), delta=0)
            st.markdown(f"**Active Workers:** {status_data.get('workers_active', 0)} / {status_data.get('max_workers', 10)}")

            # Simulate a live progress bar if available in the API response
            progress = status_data.get('scan_progress', 0) * 100
            st.progress(progress)
            st.caption("Scan Progress Bar (Updates based on backend)")

    with col_logs:
        st.subheader(" Quick Stats")
        reports = fetch_traffic_reports()
        if reports and 'total_targets' in reports:
             st.metric("Total Targets Scanned", f"{reports['total_targets']:,}")
        else:
            st.info("Awaiting initial scan data...")

    # --- Trigger Actions ---
    if run_button:
        try:
            # API call to trigger the worker engine (assuming endpoint /trigger/run)
            trigger_response = requests.post(f"{API_BASE_URL}/trigger/run")
            if trigger_response.status_code == 200:
                st.success("✅ Scan process successfully triggered by the backend!")
            else:
                st.error(f"❌ Failed to trigger scan: {trigger_response.text}")
        except requests.exceptions.RequestException as e:
             st.error(f" 🔴 Could not reach API endpoint at {API_BASE_URL} to start scan: {e}")

    st.markdown("---")

    # 2. Detailed Reports Section (Tabs for Organization)
    tab1, tab2, tab3 = st.tabs(["📊 Traffic Distribution", "🕒 IP Usage Log", "⚙️ System Diagnostics"])

    with tab1:
        st.subheader("Fingerprint & Hash Distribution Analysis")
        traffic_data = fetch_traffic_reports()
        if traffic_data and 'distribution' in traffic_data:
            # Convert the dict of counts into a DataFrame for easy visualization
            dist_df = pd.DataFrame(list(traffic_data['distribution'].items()), columns=['Hash/Fingerprint', 'Count'])

            st.dataframe(dist_df, use_container_width=True)

            # Simple Visualization (using Streamlit's built-in charting capability)
            st.subheader("Top 10 Fingerprints")
            top_n = dist_df.sort_values(by='Count', ascending=False).head(10)
            st.bar_chart(top_n.set_index('Hash/Fingerprint'))

        else:
            st.info("No fingerprint distribution data available yet, ensure the backend is running and reporting.")

    with tab2:
        st.subheader("IP Usage Timeline")
        ip_data = fetch_ip_usage()
        if ip_data and 'logs' in ip_data: # Corrected key check for robustness
            # Convert log list to DataFrame
            df = pd.DataFrame(ip_data['logs'])

            st.dataframe(df, use_container_width=True)

            # Plotting frequency if timestamps are robustly available and Matplotlib is installed
            if 'timestamp' in df.columns and 'count' in df.columns:
                try:
                    fig = plt.figure(figsize=(10, 5))
                    df.set_index('timestamp')['count'].plot(kind='line', title="IP Activity Trend")
                    st.pyplot(fig)
                except Exception as e:
                     st.warning(f"Could not plot timeline due to error: {e}")


        else:
            st.info("No IP usage logs found, check API endpoint.")

    with tab3:
        st.subheader("API & System Diagnostics")
        status_data = fetch_global_status()
        if status_data:
             # Displaying the raw state dictionary is useful for debugging what the backend sends
             st.json(status_data)

if __name__ == "__main__":
    main()

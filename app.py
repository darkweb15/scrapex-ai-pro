import streamlit as st
import time, re, requests, io, random, urllib.parse
import pandas as pd
import usaddress
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from functools import wraps
import threading
import json
import plotly.express as px
import plotly.graph_objects as go
import streamlit.components.v1 as components

# Email & Notification Imports
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Selenium Imports
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException, ElementClickInterceptedException
from webdriver_manager.chrome import ChromeDriverManager

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Session State Initialization
defaults = {
    'scraping_started': False, 'scraping_in_progress': False, 'results_df': pd.DataFrame(),
    'collected_gmaps_links': [], 'current_status': "Ready to begin!", 'overall_progress': 0.0,
    'link_count': 0, 'scraped_count': 0, 'total_to_scrape_details': 0, 'processing_times': {},
    'stop_scraping': False, 'authenticated': False, 'enable_email_notifications': False,
    'sender_email': "", 'sender_password': "", 'recipient_email': "",
    'enable_pushbullet_notifications': False, 'pushbullet_access_token': "",
    'enable_proxies': False, 'proxy_list': [], 'current_proxy_index': 0
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

_proxy_lock = threading.Lock()

# Configuration
DEFAULT_CATEGORIES = ["Restaurants", "Liquor Stores", "QSR", "Bakery", "Coffee Shops", "Specialty Stores", "Food Trucks", "Grocery Stores", "Pet Stores"]
DEFAULT_ZIPS = ["76107 in Fort Worth"]
USERNAME, PASSWORD = "bhargav", "uncode12"

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_REGEX = re.compile(r'(\+?\d[\d\s\-\(\)]{7,})')
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
]

# Helper Functions
def get_next_proxy():
    with _proxy_lock:
        if not st.session_state.enable_proxies or not st.session_state.proxy_list:
            return None
        proxy = st.session_state.proxy_list[st.session_state.current_proxy_index]
        st.session_state.current_proxy_index = (st.session_state.current_proxy_index + 1) % len(st.session_state.proxy_list)
        return proxy

def build_chrome(headless_mode=False, proxy=None):
    opts = Options()
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument(f"--user-agent={random.choice(USER_AGENTS)}")
    opts.add_argument("--log-level=3")
    opts.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    opts.add_experimental_option('useAutomationExtension', False)
    opts.add_argument("--disable-blink-features=AutomationControlled")
    if headless_mode:
        opts.add_argument("--headless=new")
    if proxy:
        opts.add_argument(f'--proxy-server={proxy}')
    try:
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=opts)
    except WebDriverException as e:
        logging.error(f"WebDriver error: {e}")
        st.error(f"Failed to start browser: {e}")
        raise

def send_notification(subject: str, body: str):
    if st.session_state.enable_pushbullet_notifications and st.session_state.pushbullet_access_token:
        try:
            headers = {"Access-Token": st.session_state.pushbullet_access_token, "Content-Type": "application/json"}
            data = {"type": "note", "title": subject, "body": body}
            requests.post("https://api.pushbullet.com/v2/pushes", headers=headers, json=data)
        except Exception as e:
            logging.error(f"Pushbullet error: {e}")

# Scraping Functions (Simplified for demo - replace with your full logic)
def collect_gmaps_links(general_search_term, categories, zipcodes, scroll_pause, max_scrolls, headless_mode, progress_ph, status_ph):
    status_ph.info("🔗 Collecting Google Maps URLs...")
    time.sleep(2)
    st.session_state.overall_progress = 0.5
    st.session_state.link_count = 10
    collected = [("https://maps.google.com/example", "restaurant", "76107") for _ in range(10)]
    status_ph.success(f"✅ Collected {len(collected)} links")
    return collected

def scrape_selected_range(links, timeout, headless, workers, progress_ph, status_ph):
    status_ph.info("🔍 Scraping business details...")
    time.sleep(2)
    st.session_state.overall_progress = 1.0
    st.session_state.scraped_count = len(links)
    results = []
    for url, query, zipc in links:
        results.append({
            "Name": "Sample Business", "Address": "123 Main St", "City": "Fort Worth",
            "State": "TX", "Phone": "555-1234", "Website": "example.com",
            "Final Email": "info@example.com", "Rating": "4.5", "Reviews Count": "100"
        })
    status_ph.success("✅ Scraping complete")
    return results

def run_full_scraping_process(general_search_term, categories, zipcodes, scroll_pause, max_scrolls, scrape_timeout, headless_mode, max_workers, progress_ph, status_ph):
    st.session_state.scraping_in_progress = True
    st.session_state.stop_scraping = False
    collected_links = collect_gmaps_links(general_search_term, categories, zipcodes, scroll_pause, max_scrolls, headless_mode, progress_ph, status_ph)
    if collected_links and not st.session_state.stop_scraping:
        detailed_results = scrape_selected_range(collected_links, scrape_timeout, headless_mode, max_workers, progress_ph, status_ph)
        if detailed_results:
            st.session_state.results_df = pd.DataFrame(detailed_results)
            st.session_state.current_status = f"✅ Complete! Found {len(st.session_state.results_df)} results"
    st.session_state.scraping_in_progress = False

# 3D Globe Component
def render_3d_globe():
    globe_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body { margin: 0; overflow: hidden; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
            #globe-container { width: 100%; height: 500px; }
        </style>
    </head>
    <body>
        <div id="globe-container"></div>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
        <script>
            let scene, camera, renderer, globe, particles;
            function init() {
                const container = document.getElementById('globe-container');
                scene = new THREE.Scene();
                camera = new THREE.PerspectiveCamera(75, container.clientWidth / container.clientHeight, 0.1, 1000);
                camera.position.z = 3;
                renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
                renderer.setSize(container.clientWidth, container.clientHeight);
                renderer.setPixelRatio(window.devicePixelRatio);
                container.appendChild(renderer.domElement);
                const geometry = new THREE.SphereGeometry(1, 64, 64);
                const material = new THREE.MeshPhongMaterial({ color: 0x2980b9, emissive: 0x112244, specular: 0x333333, shininess: 25 });
                globe = new THREE.Mesh(geometry, material);
                scene.add(globe);
                const particlesGeometry = new THREE.BufferGeometry();
                const particlesCount = 1000;
                const posArray = new Float32Array(particlesCount * 3);
                for(let i = 0; i < particlesCount * 3; i++) { posArray[i] = (Math.random() - 0.5) * 5; }
                particlesGeometry.setAttribute('position', new THREE.BufferAttribute(posArray, 3));
                const particlesMaterial = new THREE.PointsMaterial({ size: 0.005, color: 0xffffff });
                particles = new THREE.Points(particlesGeometry, particlesMaterial);
                scene.add(particles);
                const ambientLight = new THREE.AmbientLight(0x404040, 2);
                scene.add(ambientLight);
                const directionalLight = new THREE.DirectionalLight(0xffffff, 1);
                directionalLight.position.set(5, 3, 5);
                scene.add(directionalLight);
                window.addEventListener('resize', () => {
                    camera.aspect = container.clientWidth / container.clientHeight;
                    camera.updateProjectionMatrix();
                    renderer.setSize(container.clientWidth, container.clientHeight);
                });
                animate();
            }
            function animate() {
                requestAnimationFrame(animate);
                globe.rotation.y += 0.002;
                particles.rotation.y += 0.0005;
                renderer.render(scene, camera);
            }
            init();
        </script>
    </body>
    </html>
    """
    components.html(globe_html, height=500)

# Page Config
st.set_page_config(layout="wide", page_title="ScrapeX AI - Pro Edition", page_icon="🚀")

# Custom CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');
    * { font-family: 'Inter', sans-serif; }
    .stApp { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
    .main-header { text-align: center; padding: 2rem; background: rgba(255,255,255,0.1); backdrop-filter: blur(10px); border-radius: 20px; margin-bottom: 2rem; box-shadow: 0 8px 32px rgba(0,0,0,0.1); }
    .main-header h1 { color: white; font-size: 3.5rem; font-weight: 700; margin: 0; text-shadow: 2px 2px 4px rgba(0,0,0,0.2); }
    .stButton>button { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 12px; padding: 0.75rem 2rem; font-weight: 600; transition: all 0.3s ease; box-shadow: 0 4px 15px rgba(0,0,0,0.2); }
    .stButton>button:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,0,0,0.3); }
    .stTabs [data-baseweb="tab-list"] { gap: 1rem; background: rgba(255,255,255,0.1); padding: 1rem; border-radius: 15px; }
    .stTabs [data-baseweb="tab"] { background: rgba(255,255,255,0.2); color: white; border-radius: 10px; padding: 0.75rem 1.5rem; font-weight: 600; }
    .stTabs [aria-selected="true"] { background: white; color: #667eea; }
    [data-testid="stMetric"] { background: rgba(255,255,255,0.95); padding: 1.5rem; border-radius: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
</style>
""", unsafe_allow_html=True)

# Authentication
if not st.session_state.authenticated:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown('<div class="main-header"><h1>🔐 ScrapeX AI</h1></div>', unsafe_allow_html=True)
        username_input = st.text_input("Username", key="login_username")
        password_input = st.text_input("Password", type="password", key="login_password")
        if st.button("Login", use_container_width=True):
            if username_input == USERNAME and password_input == PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Incorrect credentials")
    st.stop()

# Main App
st.markdown('<div class="main-header"><h1>🚀 ScrapeX AI - Pro Edition</h1></div>', unsafe_allow_html=True)

if st.button("Logout"):
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()

tab1, tab2, tab3 = st.tabs(["⚙️ Settings", "🚀 Run Scraping", "📊 Results & Analytics"])

with tab1:
    st.header("⚙️ Configuration")
    with st.expander("🛠️ Core Settings", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            max_workers = st.slider("Parallel Threads", 1, 20, 5)
        with col2:
            headless_mode = st.checkbox("Headless Mode", value=True)
    with st.expander("🌍 Search Parameters", expanded=True):
        general_search_term = st.text_input("Search Term", value="")
        categories = st.multiselect("Categories", DEFAULT_CATEGORIES, default=["Restaurants"])
        zipcodes_input = st.text_area("Zip Codes (one per line)", value="\n".join(DEFAULT_ZIPS), height=150)
        zipcodes = [z.strip() for z in zipcodes_input.split('\n') if z.strip()]
    with st.expander("⏱️ Timing", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            scroll_pause = st.slider("Scroll Pause (s)", 1.0, 10.0, 3.0, 0.5)
        with col2:
            max_scrolls = st.slider("Max Scrolls", 5, 100, 20, 5)
        scrape_timeout = st.slider("Timeout (s)", 5, 60, 15, 5)
    st.markdown("---")
    col1, col2, col3 = st.columns(3)
    with col1:
        start_button = st.button("▶️ Start Scraping", type="primary", disabled=st.session_state.scraping_in_progress or not zipcodes)
    with col2:
        stop_button = st.button("🛑 Stop", disabled=not st.session_state.scraping_in_progress)
        if stop_button:
            st.session_state.stop_scraping = True
    with col3:
        if st.button("🔄 Reset"):
            for key in list(st.session_state.keys()):
                if key != 'authenticated':
                    del st.session_state[key]
            st.rerun()
    if start_button:
        progress_ph = st.empty()
        status_ph = st.empty()
        run_full_scraping_process(general_search_term, categories, zipcodes, scroll_pause, max_scrolls, scrape_timeout, headless_mode, max_workers, progress_ph, status_ph)
        st.rerun()

with tab2:
    st.header("🚀 Scraping Status")
    st.info(st.session_state.current_status)
    st.progress(st.session_state.overall_progress)
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Links Collected", st.session_state.link_count)
    with col2:
        st.metric("Businesses Scraped", st.session_state.scraped_count)

with tab3:
    st.header("📊 Results & Analytics")
    st.subheader("🌎 Interactive Globe")
    render_3d_globe()
    st.markdown("---")
    if not st.session_state.results_df.empty:
        df = st.session_state.results_df
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Businesses", len(df))
        with col2:
            st.metric("With Emails", df['Final Email'].notna().sum())
        with col3:
            st.metric("With Websites", df['Website'].notna().sum())
        with col4:
            avg_rating = df['Rating'].astype(float).mean() if 'Rating' in df else 0
            st.metric("Avg Rating", f"{avg_rating:.1f}")
        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            if 'City' in df.columns:
                city_counts = df['City'].value_counts().head(10)
                fig = px.bar(x=city_counts.index, y=city_counts.values, title="Top 10 Cities", labels={'x': 'City', 'y': 'Count'})
                st.plotly_chart(fig, use_container_width=True)
        with col2:
            if 'Rating' in df.columns:
                fig = px.histogram(df, x='Rating', title="Rating Distribution", nbins=20)
                st.plotly_chart(fig, use_container_width=True)
        st.markdown("---")
        st.subheader("📋 Data Table")
        st.dataframe(df, use_container_width=True, height=400)
        col1, col2 = st.columns(2)
        with col1:
            st.download_button("💾 Download CSV", df.to_csv(index=False).encode('utf-8'), "results.csv", "text/csv")
        with col2:
            buffer = io.BytesIO()
            df.to_excel(buffer, index=False, engine='openpyxl')
            buffer.seek(0)
            st.download_button("💾 Download Excel", buffer, "results.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        st.info("No data available. Run scraping to generate results.")

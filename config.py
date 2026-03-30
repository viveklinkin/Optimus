import os
from datetime import datetime

# =============================================================================
# OPTIMUS CONFIGURATION
# =============================================================================
# This file contains all the settings and paths used by the Optimus agent.
# Using a centralized config file makes it easy to change behavior without
# modifying the core logic in other scripts.
# =============================================================================

# --- WhatsApp Settings ---
# The name of the group chat (kept for reference, no longer used for scraping).
WHATSAPP_GROUP = "Point Analytics"

# Directory containing the daily WhatsApp SQLite backup files.
# Files should follow the naming pattern: wa_YYYY-MM-DD.db
WA_DATABASE_DIR = "/mnt/swamp/wa_database/"

# Only process messages on or after this date (YYYY-MM-DD).
# Zoom recordings are only available from 2026-03-08 onwards.
WA_START_DATE = "2026-03-08"

# The base URL for WhatsApp Web.
WHATSAPP_URL = "https://web.whatsapp.com"

# Directory where browser session data (cookies, login etc.) is stored.
# This allows the script to remember your WhatsApp login across runs.
SESSION_DATA_DIR = os.path.join(os.getcwd(), "whatsapp_session")

# How many seconds to wait after opening a group before starting to scroll.
# WhatsApp Web takes time to sync messages from the mobile app.
# Increase this if your group chat doesn't finish loading in time.
INITIAL_SYNC_WAIT_SECONDS = 60

# Maximum number of scroll attempts before stopping.
# At ~20 messages per scroll, 2000 scrolls covers ~40,000 messages of history.
MAX_SCROLL_ATTEMPTS = 2000


# --- AI / Ollama Settings ---
# URL for the local Ollama API. Ensure Ollama is running before starting.
OLLAMA_URL = "http://localhost:11434/api/generate"

# The name of the model to use for text extraction. 
# 'gemma' is recommended for its balance of speed and intelligence.
OLLAMA_MODEL = "gemma"


# --- Storage & Download Settings ---
# The primary directory where all downloaded Zoom artifacts will be stored.
# Update this to your preferred location.
BASE_DOWNLOAD_DIR = "/mnt/swamp/Projects/Market Analysis data/"

# Generate a folder name based on the current date (e.g., "2026-03-21").
# This creates a new folder every day you run the script.
CURRENT_DATE_FOLDER = datetime.now().strftime("%Y-%m-%d")

# Final path for today's downloads.
TODAY_DOWNLOAD_PATH = os.path.join(BASE_DOWNLOAD_DIR, CURRENT_DATE_FOLDER)


# --- Browser Execution Settings ---
# Use 'chromium' (recommended). Playwright's Firefox uses a custom patched build
# and CANNOT use the system Firefox binary, so chromium is the reliable choice.
BROWSER_TYPE = "chromium"

# Path to your Firefox profile to use an existing session (optional).
# NOTE: This is only relevant if BROWSER_TYPE is 'firefox' and using Playwright's
# own Firefox build. Leave as-is when using Chromium.
FIREFOX_PROFILE_PATH = "/home/vivek/.mozilla/firefox/7jk5vq7g.default-release"

# Executable path override. Leave as None to use Playwright's bundled Chromium.
# Playwright's bundled Chromium works out-of-the-box, so this is usually not needed.
BROWSER_EXECUTABLE_PATH = None

# Set to 'True' to run the browser in the background (no window).
HEADLESS = False

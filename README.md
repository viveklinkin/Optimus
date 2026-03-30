# 🪐 OPTIMUS: The Agentic Zoom Recording Downloader

**Optimus** is an automated pipeline designed to extract Zoom recording links and passcodes from daily WhatsApp SQLite database exports and download the associated video files. It is built to streamline the process of archiving meetings shared through messaging platforms.

---

## 🚀 Key Features

*   **📱 WhatsApp Database Integration**: Directly reads messages from SQLite exports (avoiding fragile browser-based scraping).
*   **🔍 Intelligent Extraction**: Uses regular expressions and pattern matching to identify Zoom URLs and their corresponding passcodes.
*   **🤖 Automated Downloads**: Leverages **Playwright** to handle Zoom's passcode entry and capture multiple simultaneous file downloads.
*   **📂 Automatic Organization**: Files are saved into date-stamped folders based on the time the message was originally sent.
*   **⏰ Scheduled Execution**: Designed to be run daily via `cron` or manual triggers.

---

## 🛠️ Project Structure

```text
Optimus/
├── main.py             # Main entry point (coordinates the extraction and download phases)
├── config.py           # Centralized configuration (paths, browser settings, target dates)
├── db_reader.py        # Logic for reading WhatsApp SQLite databases
├── extractor.py        # Regex and pattern matching for Zoom URLs and passcodes
├── zoom_downloader.py  # Playwright-based browser automation for downloading recordings
├── logger.py           # Logging configuration for tracking progress and errors
├── requirements.txt    # Standard pip dependencies
├── environment.yml     # Conda environment definition
└── logs/               # Directory for execution logs
```

---

## ⚙️ Setup Instructions

### 1. Environment Setup

It is recommended to use **Conda** for environment management:

```bash
# Create the environment from the yml file
conda env create -f environment.yml

# Activate the environment
conda activate optimus
```

Alternatively, you can use **pip**:

```bash
pip install -r requirements.txt
```

### 2. Install Playwright Browsers

Since the project uses Playwright, you must install the required browser binaries:

```bash
playwright install chromium
```

### 3. Configuration

Edit `config.py` to match your local environment:
*   `WA_DATABASE_DIR`: Path to your WhatsApp `.db` files (naming convention: `wa_YYYY-MM-DD.db`).
*   `BASE_DOWNLOAD_DIR`: Where the Zoom recordings should be saved.
*   `HEADLESS`: Set to `True` for server environments, or `False` to watch the browser work.

---

## 📖 Usage

### Manual Run
To process recordings for the current date:
```bash
python main.py
```

To process recordings for a specific date:
```bash
python main.py 2026-03-24
```

### Scheduled Run (Cron)
Example cron job to run daily at 10:00 PM:
```bash
0 22 * * * /path/to/conda/envs/optimus/bin/python /path/to/Optimus/main.py >> /path/to/Optimus/cron.log 2>&1
```

---

## 🧩 Dependencies

*   [Playwright](https://playwright.dev/python/): Browser automation for Zoom downloads.
*   [HTTPX](https://www.python-httpx.org/): For API interactions.
*   [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/): For parsing page content if needed.
*   [Python-dateutil](https://dateutil.readthedocs.io/): For flexible date parsing.

---

## ⚖️ License

Internal/Private Project. All rights reserved.

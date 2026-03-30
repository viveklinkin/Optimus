import asyncio
import os
import sys
from datetime import datetime
import config
from db_reader import WhatsAppDBReader
from extractor import Extractor
from zoom_downloader import ZoomDownloader
from logger import get_logger

# =============================================================================
# OPTIMUS: THE AGENTIC DOWNLOADER (MAIN ENTRY POINT)
# =============================================================================

log = get_logger("main")

async def main():
    """
    Main loop that coordinates the three major phases of the workflow.
    """
    # Parse command line arguments for a specific date (YYYY-MM-DD).
    # Usage: python main.py [2026-03-24]
    target_date = None
    if len(sys.argv) > 1:
        target_date = sys.argv[1]
        log.info(f"Target date specified via command line: {target_date}")
    else:
        # Default to today's date in YYYY-MM-DD format.
        target_date = datetime.now().strftime("%Y-%m-%d")
        log.info(f"No date specified. Defaulting to today: {target_date}")

    log.info("=========================================================")
    log.info("      OPTIMUS: ZOOM ARTIFACT DOWNLOADER (v2.1)           ")
    log.info("=========================================================")
    log.info(f"Base Storage     : {config.BASE_DOWNLOAD_DIR}")
    log.info(f"Processing Date  : {target_date}")
    log.info(f"Log file         : logs/optimus_{datetime.now().strftime('%Y-%m-%d')}.log")
    log.info("=========================================================")

    # -------------------------------------------------------------------------
    # PHASE 1: READ MESSAGES FROM SQLITE DATABASES
    # -------------------------------------------------------------------------
    log.info(f"[PHASE 1] Reading messages for {target_date} from {config.WA_DATABASE_DIR}")
    reader = WhatsAppDBReader()
    try:
        # We only read the database file for the target date.
        full_chat_text = reader.get_all_messages(date_str=target_date)
    except Exception as e:
        log.error(f"Critical error reading databases: {e}", exc_info=True)
        return

    if not full_chat_text:
        log.warning(f"No messages found for {target_date}. Process complete.")
        return

    log.info(f"Loaded {len(full_chat_text)} characters for {target_date}.")

    # -------------------------------------------------------------------------
    # PHASE 2: PATTERN EXTRACTION (URL, Passcode, Date)
    # -------------------------------------------------------------------------
    log.info(f"[PHASE 2] Extracting Zoom info from history...")
    extractor = Extractor()
    zoom_info_list = await extractor.extract_zoom_info(full_chat_text)

    if not zoom_info_list:
        log.warning(f"No Zoom recording links were found in the chat history for {target_date}.")
        return

    log.info(f"Found {len(zoom_info_list)} Zoom recording(s).")
    for index, info in enumerate(zoom_info_list):
        url_preview = info['url'][:60] + "..." if len(info['url']) > 60 else info['url']
        log.info(f"  {index+1}. [{info['date']}] {url_preview}")
        log.debug(f"      Passcode: {info.get('passcode', 'None')}")

    # -------------------------------------------------------------------------
    # PHASE 3: AUTOMATED ZOOM DOWNLOADS
    # -------------------------------------------------------------------------
    log.info(f"[PHASE 3] Starting downloads for {len(zoom_info_list)} recording(s)...")
    downloader = ZoomDownloader()

    for index, info in enumerate(zoom_info_list):
        url = info['url']
        passcode = info.get('passcode')
        # Use the date from the message to organize the folder.
        message_date = info.get('date', target_date)
        
        log.info(f"Processing recording ({index+1}/{len(zoom_info_list)}): {url[:60]}")
        try:
            # Pass the message date to ensure files are saved in the correct folder.
            await downloader.download_recording(url, passcode, date_str=message_date)
        except Exception as e:
            log.error(f"Error downloading recording {index+1}: {e}", exc_info=True)

    log.info("=========================================================")
    log.info("              PROCESS COMPLETE!                          ")
    log.info("=========================================================")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.warning("Process cancelled by user.")
    except Exception as e:
        log.critical(f"Unexpected Fatal Error: {e}", exc_info=True)

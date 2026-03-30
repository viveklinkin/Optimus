import asyncio
import os
from playwright.async_api import async_playwright
import config
from logger import get_logger

# =============================================================================
# ZOOM DOWNLOADER AGENT
# =============================================================================
# Automates downloading recording files from a Zoom share link.
#
# Flow:
#   1. Navigate to the /rec/share/ URL.
#   2. If a passcode input appears, fill it in and submit.
#   3. Page redirects to /rec/play/ — the actual player.
#   4. Wait for the "Download (N files)" button (a.download-btn) to appear.
#   5. Click it — the browser pops up N individual file downloads.
#   6. Capture each download and save to the configured directory.
# =============================================================================

log = get_logger("zoom_downloader")

class ZoomDownloader:
    """
    Automates browsing a Zoom recording page and downloading all files.
    """

    async def download_recording(self, url, passcode=None, date_str=None):
        """
        Main download workflow for a single Zoom share URL.

        Args:
            url:      The /rec/share/ URL extracted from the WhatsApp messages.
            passcode: Optional passcode string extracted alongside the URL.
            date_str: Optional date string (YYYY-MM-DD) for organization.
        """
        async with async_playwright() as p:
            browser_type = getattr(p, config.BROWSER_TYPE)

            # Force X11 mode to avoid Wayland display failures.
            display_env = {
                "DISPLAY": os.environ.get("DISPLAY", ":1"),
                "MOZ_ENABLE_WAYLAND": "0",
                "XAUTHORITY": os.environ.get("XAUTHORITY", os.path.expanduser("~/.Xauthority")),
            }

            launch_kwargs = {
                "headless": config.HEADLESS,
                "env": display_env,
            }
            if config.BROWSER_EXECUTABLE_PATH:
                launch_kwargs["executable_path"] = config.BROWSER_EXECUTABLE_PATH

            browser = await browser_type.launch(**launch_kwargs)

            # accept_downloads=True is required for Playwright to intercept downloads.
            context = await browser.new_context(accept_downloads=True)
            page = await context.new_page()

            log.info(f"Navigating to: {url[:80]}...")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)

            # ----------------------------------------------------------------
            # STEP 1: HANDLE PASSCODE PROMPT
            # ----------------------------------------------------------------
            # Zoom shows a password input on the /rec/share/ page before
            # redirecting to the /rec/play/ player.
            try:
                pwd_input = await page.wait_for_selector(
                    'input[type="password"], input[name="password"]',
                    timeout=8000
                )
                if passcode:
                    log.info("Passcode prompt detected — entering passcode.")
                    await pwd_input.fill(passcode)
                    # Click the submit button (Zoom labels it "Access Recording").
                    submit = await page.query_selector(
                        'button[type="submit"], input[type="submit"]'
                    )
                    if submit:
                        await submit.click()
                    else:
                        await page.keyboard.press("Enter")
                    log.info("Passcode submitted — waiting for player to load...")
                    await page.wait_for_load_state("networkidle", timeout=30000)
                else:
                    log.warning("Passcode input found but no passcode available. Skipping this recording.")
                    await browser.close()
                    return
            except Exception:
                # No password prompt — the page is either public or already on the player.
                log.debug("No passcode prompt found (public recording or direct play URL).")

            # ----------------------------------------------------------------
            # STEP 2: WAIT FOR THE DOWNLOAD BUTTON ON THE PLAYER PAGE
            # ----------------------------------------------------------------
            # After passcode entry, Zoom redirects to the /rec/play/ page.
            # The download button has class "download-btn" and triggers N files.
            log.info("Waiting for download button to appear...")
            try:
                download_btn = await page.wait_for_selector(
                    "a.download-btn",
                    timeout=30000
                )
            except Exception:
                log.error(f"Download button (a.download-btn) not found on {page.url}")
                log.debug(f"Page title: {await page.title()}")
                await browser.close()
                return

            btn_text = (await download_btn.inner_text()).strip()
            log.info(f"Found download button: '{btn_text}'")

            # ----------------------------------------------------------------
            # STEP 3: PREPARE SAVE DIRECTORY
            # ----------------------------------------------------------------
            # We use the date from the message history if provided, fallback to today.
            folder_name = date_str if date_str else config.CURRENT_DATE_FOLDER
            target_dir = os.path.join(config.BASE_DOWNLOAD_DIR, folder_name)

            os.makedirs(target_dir, exist_ok=True)
            log.info(f"Saving to: {target_dir}")

            # ----------------------------------------------------------------
            # STEP 4: CLICK DOWNLOAD AND CAPTURE ALL FILES
            # ----------------------------------------------------------------
            # Clicking a.download-btn triggers multiple simultaneous downloads
            # (one per recorded file). We listen for ALL download events that
            # fire within a short window after the click.

            downloads = []

            async def on_download(dl):
                """Callback invoked by Playwright for each download event."""
                downloads.append(dl)
                log.debug(f"Download event fired: {dl.suggested_filename}")

            # Register the listener before clicking so we don't miss any events.
            page.on("download", on_download)

            log.info("Clicking download button...")
            await download_btn.click()

            # Wait for all download events to arrive.
            # Zoom fires them quickly after the click; 10s is generous.
            log.info("Waiting for downloads to start...")
            await asyncio.sleep(10)

            if not downloads:
                log.error("No download events were captured after clicking the button.")
                await browser.close()
                return

            log.info(f"{len(downloads)} download(s) captured — saving files...")

            # Save each file to the target directory.
            for dl in downloads:
                filename = dl.suggested_filename or "zoom_recording"
                save_path = os.path.join(target_dir, filename)
                await dl.save_as(save_path)
                size_mb = os.path.getsize(save_path) / (1024 * 1024)
                log.info(f"  Saved: {filename} ({size_mb:.1f} MB)")

            await browser.close()
            log.info(f"All {len(downloads)} file(s) saved to: {target_dir}")

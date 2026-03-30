import asyncio
import os
import time
from playwright.async_api import async_playwright
import config
from logger import get_logger

# =============================================================================
# WHATSAPP AGENT
# =============================================================================
# This class handles all interactions with the WhatsApp Web interface using
# the Playwright automation library. It can log in, search for a group,
# and scroll through the entire message history to collect data.
# =============================================================================

# Module-level logger. All log messages from this file will be prefixed
# with 'whatsapp_agent' so you can filter them in the log file.
log = get_logger("whatsapp_agent")

class WhatsAppAgent:
    """
    Automates WhatsApp Web to scrape message history from a specific group.
    """

    def __init__(self):
        # Use the local project session directory for Chromium.
        # This saves the WhatsApp login between runs so you only need to scan
        # the QR code once.
        self.session_data_dir = config.SESSION_DATA_DIR
        if not os.path.exists(self.session_data_dir):
            os.makedirs(self.session_data_dir)
        log.info(f"Using session directory: {self.session_data_dir}")

    async def get_all_messages(self, group_name):
        """
        Main method to launch browser, navigate to a group, and scroll to extract messages.
        """
        async with async_playwright() as p:
            # Select the browser type based on config (defaults to 'chromium').
            browser_type = getattr(p, config.BROWSER_TYPE)
            log.debug(f"Browser type: {config.BROWSER_TYPE}")

            # --- DISPLAY ENVIRONMENT FIX ---
            # On Wayland desktops, we force X11 mode and pass the X11 auth
            # cookie so the subprocess is allowed to open a window.
            display_env = {
                "DISPLAY": os.environ.get("DISPLAY", ":1"),
                "MOZ_ENABLE_WAYLAND": "0",
                "XAUTHORITY": os.environ.get("XAUTHORITY", os.path.expanduser("~/.Xauthority")),
            }
            log.debug(f"Display env: DISPLAY={display_env['DISPLAY']}, XAUTHORITY={display_env['XAUTHORITY']}")

            # Build kwargs — only add executable_path if explicitly set in config.
            launch_kwargs = {
                "user_data_dir": self.session_data_dir,
                "headless": config.HEADLESS,
                "env": display_env,
                "viewport": {'width': 1280, 'height': 800},
            }
            if config.BROWSER_EXECUTABLE_PATH:
                launch_kwargs["executable_path"] = config.BROWSER_EXECUTABLE_PATH
                log.debug(f"Using custom browser executable: {config.BROWSER_EXECUTABLE_PATH}")

            # Launch a persistent browser context (saves your login session).
            log.info("Launching browser...")
            browser = await browser_type.launch_persistent_context(**launch_kwargs)

            # Create a new page/tab.
            page = await browser.new_page()

            # Navigate to WhatsApp Web.
            log.info(f"Navigating to {config.WHATSAPP_URL}...")
            await page.goto(config.WHATSAPP_URL, wait_until="domcontentloaded")

            # --- ROBUST LOGIN DETECTION ---
            # We wait for EITHER the QR code container OR the main chat search box
            # to appear. This handles both fresh logins and saved sessions correctly.
            # We give WhatsApp up to 60 seconds to finish loading first.
            log.info("Waiting for WhatsApp Web to load...")
            try:
                # Poll the DOM every 500ms for either the QR code element or the
                # logged-in chat UI, allowing up to 60 seconds for the page to load.
                await page.wait_for_function("""
                    () => {
                        const qr   = document.querySelector('[data-ref]');
                        const chat = document.querySelector('[data-tab="3"]') ||
                                     document.querySelector('div[aria-label="Search input textbox"]');
                        return !!(qr || chat);
                    }
                """, timeout=60000)
            except Exception as e:
                log.error(f"Timed out waiting for WhatsApp to load. URL: {page.url}")
                log.debug(f"Exception detail: {e}")
                await browser.close()
                return ""

            # Determine which state we ended up in.
            qr_element = await page.query_selector('[data-ref]')
            if qr_element:
                log.warning("QR CODE detected - please scan it with your phone.")
                log.info("Waiting up to 3 minutes for QR scan...")
                # Wait until the QR area disappears and the chat UI appears.
                await page.wait_for_selector(
                    '[data-tab="3"], div[aria-label="Search input textbox"]',
                    timeout=180000
                )
                log.info("QR scan successful. Logged in!")
            else:
                log.info("Existing session found. Already logged in!")

            # Small pause to allow WhatsApp to fully render the chat list.
            await page.wait_for_load_state("networkidle", timeout=15000)
            log.info("Chat interface ready.")

            # --- SEARCH FOR THE GROUP ---
            # Try multiple known selectors for the search box.
            log.info(f"Searching for group: '{group_name}'")
            search_box = (
                await page.query_selector('[data-tab="3"]') or
                await page.query_selector('div[aria-label="Search input textbox"]')
            )
            if not search_box:
                log.error("Could not find the search box. WhatsApp Web may have updated its HTML.")
                log.debug(f"Page HTML snippet: {await page.inner_html('body')}"[:500])
                await browser.close()
                return ""
            await search_box.click()
            await search_box.fill(group_name)
            # Wait a moment for the search results to appear, then press Enter.
            await asyncio.sleep(1)
            await page.keyboard.press("Enter")

            # Wait for the group chat to appear and click it.
            # We use a selector that looks for the exact title of the group.
            target_chat_selector = f'span[title="{group_name}"]'
            try:
                await page.wait_for_selector(target_chat_selector, timeout=15000)
            except Exception:
                log.error(f"Group '{group_name}' not found in search results.")
                log.debug(f"Page URL at failure: {page.url}")
                await browser.close()
                return ""
            await page.click(target_chat_selector)
            log.info(f"Opened group: '{group_name}'")

            # --- AUTO-SCROLLING LOGIC ---
            # WhatsApp Web uses virtual/lazy loading — older messages only render when
            # the user scrolls up. We inject JavaScript to:
            #   1. Find the REAL scrollable container by walking up from a message node.
            #   2. Scroll it to the very top (scrollTop = 0).
            # After each scroll we wait for new messages to appear before continuing.

            log.info("Scrolling to retrieve full chat history (this may take a moment)...")

            # Step 1: wait for at least one message to exist so we can anchor from it.
            await page.wait_for_selector('[data-id]', timeout=15000)

            last_count = 0
            scroll_count = 0
            stall_count = 0      # How many consecutive scrolls produced no new messages.
            max_stalls  = 3      # Stop after 3 consecutive scroll attempts with no new messages.

            while scroll_count < config.MAX_SCROLL_ATTEMPTS and stall_count < max_stalls:

                # --- SMART SCROLL: find the real scrollable container ---
                # We pick any [data-id] message element and walk up its ancestors
                # until we find one that is actually scrollable.
                # We check overflowY directly (not overflow+overflowY concatenated)
                # to avoid false negatives in Chromium's computed style output.
                scrolled = await page.evaluate("""
                    () => {
                        const anchor = document.querySelector('[data-id]');
                        if (!anchor) return false;

                        let el = anchor.parentElement;
                        while (el && el !== document.body) {
                            const overflowY = window.getComputedStyle(el).overflowY;
                            if ((overflowY === 'auto' || overflowY === 'scroll')
                                    && el.scrollHeight > el.clientHeight) {
                                el.scrollTop = 0;  // Scroll to the oldest messages.
                                return true;
                            }
                            el = el.parentElement;
                        }
                        return false;
                    }
                """)

                if not scrolled:
                    log.warning("Could not find scrollable container. Trying keyboard fallback...")
                    await page.keyboard.press("Home")

                # After scrolling up, wait for WhatsApp to fetch and render the older batch.
                # WhatsApp syncs messages in chunks; INITIAL_SYNC_WAIT_SECONDS (default 60s)
                # gives it enough time to load the next batch before we count and scroll again.
                log.debug(f"Waiting {config.INITIAL_SYNC_WAIT_SECONDS}s for messages to load...")
                await asyncio.sleep(config.INITIAL_SYNC_WAIT_SECONDS)

                # Count only real message nodes (those with a data-id attribute).
                # This avoids counting decorative or structural divs.
                new_count = await page.evaluate("""
                    () => document.querySelectorAll('[data-id]').length
                """)

                log.debug(f"Scroll {scroll_count}: {new_count} messages in DOM (was {last_count})")

                if new_count > last_count:
                    # New messages loaded — reset the stall counter and keep going.
                    stall_count = 0
                    log.info(f"  Loaded {new_count - last_count} more messages (total: {new_count})")
                else:
                    # No new messages appeared — could be at the very top.
                    stall_count += 1
                    log.debug(f"  No new messages (stall {stall_count}/{max_stalls})")

                last_count = new_count
                scroll_count += 1

            log.info(f"Scroll complete: {last_count} total messages found in {scroll_count} scroll(s).")

            # --- MESSAGE EXTRACTION ---
            # Now read all the text from the loaded message bubbles.
            # We read from [data-id] nodes — the same ones we counted during scrolling.
            final_messages = await page.query_selector_all('[data-id]')
            all_text = []

            for msg in final_messages:
                # inner_text() returns the full visible text of the message bubble.
                text = await msg.inner_text()
                if text and text.strip():
                    all_text.append(text.strip())

            log.info(f"Extracted text from {len(all_text)} message(s) in '{group_name}'.")

            # Close the browser to free up resources.
            await browser.close()

            # Return everything as one large block of text for the AI to analyze.
            return "\n---\n".join(all_text)

if __name__ == "__main__":
    # Test script to verify scrolling and extraction.
    agent = WhatsAppAgent()
    results = asyncio.run(agent.get_all_messages(config.WHATSAPP_GROUP))
    log.info(f"Extracted {len(results)} characters of text history.")

import os
import glob
import sqlite3
from logger import get_logger
import config

# =============================================================================
# WHATSAPP DATABASE READER
# =============================================================================
# Replaces the browser-based WhatsApp scraper. Reads directly from the SQLite
# database files produced by the WhatsApp backup/mirror system.
#
# Schema expected:
#   CREATE TABLE IF NOT EXISTS messages (
#       id        INTEGER PRIMARY KEY AUTOINCREMENT,
#       timestamp DATETIME,
#       sender    TEXT,
#       content   TEXT,
#       is_emailed INTEGER DEFAULT 0
#   )
#
# Files are named: wa_YYYY-MM-DD.db  (e.g. wa_2026-03-09.db)
# =============================================================================

log = get_logger("db_reader")


class WhatsAppDBReader:
    """
    Reads all WhatsApp messages from the daily SQLite .db files
    and returns them as a single block of text for the AI extractor.
    """

    def __init__(self):
        # Root directory that holds all the daily .db files.
        self.db_dir = config.WA_DATABASE_DIR
        log.info(f"WhatsApp DB directory: {self.db_dir}")

    def _find_all_db_files(self, date_str=None):
        """
        Scans the database directory for all files matching the expected
        naming pattern: wa_YYYY-MM-DD.db.
        If date_str is provided (YYYY-MM-DD), only returns that specific file.
        Otherwise, returns all files on/after config.WA_START_DATE.
        """
        if date_str:
            target_file = os.path.join(self.db_dir, f"wa_{date_str}.db")
            if os.path.exists(target_file):
                log.info(f"Targeting specific database: {os.path.basename(target_file)}")
                return [target_file]
            else:
                log.warning(f"Database for date {date_str} not found: {target_file}")
                return []

        pattern = os.path.join(self.db_dir, "wa_*.db")
        all_files = sorted(glob.glob(pattern))

        # Filter out files before the configured start date.
        start = config.WA_START_DATE
        files = [f for f in all_files if os.path.basename(f)[3:13] >= start]

        log.info(f"Found {len(files)} database file(s) on/after {start}.")
        return files

    def _read_db(self, db_path):
        """
        Opens a single SQLite file and returns all message rows as a list
        of (timestamp, sender, content) tuples.
        """
        rows = []
        try:
            # connect() is safe to call even if the file is read-only.
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Fetch timestamp, sender, and content for every message.
            # Ordered by timestamp so the text block is chronological.
            cursor.execute(
                "SELECT timestamp, sender, content FROM messages ORDER BY timestamp ASC"
            )
            rows = cursor.fetchall()
            conn.close()

            log.debug(f"  {os.path.basename(db_path)}: {len(rows)} row(s)")
        except Exception as e:
            # Log the error but keep going — one bad file shouldn't abort everything.
            log.error(f"Failed to read {db_path}: {e}")
        return rows

    def get_all_messages(self, date_str=None):
        """
        Reads WhatsApp messages from the database files.
        If date_str is provided, only reads that day.
        Otherwise reads all files from WA_START_DATE onwards.
        """
        db_files = self._find_all_db_files(date_str)
        if not db_files:
            log.warning(f"No .db files found in {self.db_dir}. Check WA_DATABASE_DIR in config.py.")
            return ""

        all_lines = []
        total_rows = 0

        for db_path in db_files:
            rows = self._read_db(db_path)
            for timestamp, sender, content in rows:
                # Format each row as a readable line for the AI extractor.
                line = f"{timestamp} | {sender}: {content}"
                all_lines.append(line)
                total_rows += 1

        log.info(f"Total messages loaded from all databases: {total_rows}")

        # Join everything into one block of text separated by newlines.
        return "\n".join(all_lines)


if __name__ == "__main__":
    # Quick test: print the number of messages and a sample.
    reader = WhatsAppDBReader()
    text = reader.get_all_messages()
    lines = text.splitlines()
    log.info(f"Total lines: {len(lines)}")
    if lines:
        log.info(f"First message: {lines[0]}")
        log.info(f"Last message:  {lines[-1]}")

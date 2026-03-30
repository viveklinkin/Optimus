import httpx
import json
import config
import re
from logger import get_logger

# =============================================================================
# AI EXTRACTOR (GEMMA)
# =============================================================================
# This module uses the local Gemma model (running via Ollama) to parse 
# complex WhatsApp messages and find Zoom recording links and passcodes.
# =============================================================================

log = get_logger("extractor")

class Extractor:
    """
    Interfaces with the Ollama API to perform AI-driven text extraction.
    """

    def __init__(self):
        # Configure variables from the central config file.
        self.url = config.OLLAMA_URL
        self.model = config.OLLAMA_MODEL
        log.debug(f"Extractor using model '{self.model}' at {self.url}")

    async def extract_zoom_info(self, text):
        """
        Sends the message history to Gemma and asks it to return a JSON array
        of all found Zoom links and their associated passcodes.
        """
        log.info(f"Sending {len(text)} characters to Gemma for extraction...")

        # We use a structured prompt to tell Gemma exactly what to look for.
        # This includes the specific emoji and 'Passcode' format provided by the user.
        prompt = f"""
        Extract ALL Zoom recording links and their corresponding passcodes from the following WhatsApp chat text.
        
        Specifically look for patterns like:
        "📽️📽️https://us02web.zoom.us/rec/share/[ID] Passcode: [PASS]"
        
        ASSOCIATE the passcode immediately following a link with that link.
        
        RETURN your answer STRICTLY as a JSON array of objects. 
        Each object MUST have 'url' and 'passcode' keys.
        If no link is found, return an empty array [].
        
        CHAT TEXT:
        {text}
        
        EXAMPLE JSON OUTPUT:
        [
            {{"url": "https://us02web.zoom.us/rec/share/abc123xyz", "passcode": "getsetg0!"}},
            {{"url": "https://us02web.zoom.us/rec/share/def456lmn", "passcode": ".iC+J0kxgetsetg0!"}}
        ]
        """

        # Prepare the payload for the Ollama /api/generate endpoint.
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,   # Set stream=False to get the full response at once.
            "format": "json"   # Ask Ollama/Gemma for structured JSON output.
        }

        try:
            # Send the request to Ollama using an asynchronous HTTP client.
            async with httpx.AsyncClient(timeout=60.0) as client:
                log.debug(f"POST {self.url} with model={self.model}")
                response = await client.post(self.url, json=payload)
                response.raise_for_status()

                # Parse the AI's response text.
                response_data = response.json()
                result_text = response_data.get("response", "[]")
                log.debug(f"Raw AI response: {result_text[:200]}")

                # Convert the JSON string from the AI into a Python list.
                results = json.loads(result_text)
                log.info(f"AI extracted {len(results)} Zoom link(s).")
                return results

        except Exception as e:
            # If the AI extraction fails (e.g., Ollama not running),
            # we fall back to a simple Regular Expression (Regex) to find URLs.
            log.warning(f"AI extraction failed: {e}. Falling back to Regex...")

            # Improved regex with timestamp capture:
            # Group 1: Timestamp (e.g. 2026-03-24T12:00:00.000)
            # Group 2: Zoom URL
            # Group 3: Optional Passcode
            # We use re.MULTILINE so ^ matches the start of each message line.
            pattern = r'^([\d\-\–T:\.]+)\s*\|\s*.*?(https://\w+\.zoom\.us/rec/(?:share|play)/[^\s\n\u200e]+)(?:[\s\n\u200e]*Passcode:\s*(\S+))?'
            
            matches = re.finditer(pattern, text, re.MULTILINE)
            results = []
            
            for match in matches:
                timestamp = match.group(1)
                url = match.group(2)
                passcode = match.group(3)
                
                # Extract the date part (YYYY-MM-DD) from the ISO timestamp.
                message_date = timestamp[:10] if timestamp else None
                
                if passcode:
                    passcode = passcode.strip()
                
                results.append({
                    "url": url, 
                    "passcode": passcode,
                    "date": message_date,
                    "timestamp": timestamp
                })
                log.debug(f"Regex match: Source Date={message_date}, URL={url}, Passcode={passcode}")
            
            log.info(f"Regex found {len(results)} Zoom link(s) with potential passcodes.")
            return results

if __name__ == "__main__":
    import asyncio
    extractor = Extractor()
    # Sample matching the actual format found in the logs:
    sample_text = """
    Hari Kattana‎: 📽️📽️https://us02web.zoom.us/rec/share/q2D2UgxH1EOnTetr-Nvg4ex6JFuSbpW1ZGoNoTpX1LTsuDD_gawuCMDTwU03CD4.ceybg1jaQbGr7T0M
    Passcode: getsetg0! - Market Analysis Recording - March 23, 2026‎
    """
    result = asyncio.run(extractor.extract_zoom_info(sample_text))
    log.info(f"Test results: {result}")

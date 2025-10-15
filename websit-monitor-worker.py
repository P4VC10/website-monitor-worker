import time
import requests
from datetime import datetime
import hashlib
import os

# Optional: Load from .env file (install python-dotenv if using)
try:
    from dotenv import load_dotenv
    load_dotenv()  # Loads variables from .env if the file exists
except ImportError:
    pass  # If you don't have dotenv, it skips – variables must be set in the terminal/system

# Read configuration from environment variables (no defaults)
EMAIL_SENDER_API_URL = os.getenv('EMAIL_SENDER_API_URL')
SENDER_EMAIL = os.getenv('SENDER_EMAIL')
MESSAGE_TOKEN = os.getenv('MESSAGE_TOKEN')
RECIPIENT_NAME = os.getenv('RECIPIENT_NAME')
CHECK_INTERVAL = os.getenv('CHECK_INTERVAL')
MONITOR_URLS = os.getenv('MONITOR_URLS')

# Validate required environment variables
required_vars = {
    'EMAIL_SENDER_API_URL': EMAIL_SENDER_API_URL,
    'SENDER_EMAIL': SENDER_EMAIL,
    'MESSAGE_TOKEN': MESSAGE_TOKEN,
    'RECIPIENT_NAME': RECIPIENT_NAME,
    'CHECK_INTERVAL': CHECK_INTERVAL,
    'MONITOR_URLS': MONITOR_URLS
}
missing_vars = [key for key, value in required_vars.items() if not value]
if missing_vars:
    raise ValueError(
        f"Missing required environment variables: {', '.join(missing_vars)}. Set them in .env or system environment.")

# Ensure MESSAGE_TOKEN is not a placeholder
if MESSAGE_TOKEN == "MESSAGE_TOKEN":
    raise ValueError(
        "MESSAGE_TOKEN is set to a placeholder value. Set a real token in environment variables.")

# Parse interval as integer
try:
    interval = int(CHECK_INTERVAL)
except (TypeError, ValueError):
    raise ValueError(
        "CHECK_INTERVAL must be a valid integer (e.g., 60 for seconds).")

# Parse URLs into a list
urls = [url.strip() for url in MONITOR_URLS.split(
    ',') if url.strip()] if MONITOR_URLS else []
if not urls:
    raise ValueError(
        "MONITOR_URLS is empty or invalid. Provide at least one URL in environment variables.")

# Initialize previous data dictionary for tracking status and content hash
previous_data = {url: {"status_code": None, "content_hash": None}
                 for url in urls}
request_count = 1


def send_email(subject, body):
    """Send an email via the external email sender API with retries."""
    payload = {
        "from": SENDER_EMAIL,
        "text": f"{body}\n\n{RECIPIENT_NAME}",
        "token": MESSAGE_TOKEN
    }
    for attempt in range(3):
        try:
            response = requests.post(
                EMAIL_SENDER_API_URL, json=payload, timeout=60)
            response.raise_for_status()  # Raise an exception for bad status codes
            print(f"Email sent via API: {subject}")
            return
        except requests.exceptions.RequestException as e:
            print(f"API attempt {attempt + 1} failed: {e}")
            if attempt < 2:  # Don't sleep on the last attempt
                time.sleep(2 ** attempt)  # Exponential backoff: 1s, 2s
    print(f"Failed to send email via API after 3 attempts: {subject}")


while True:
    start_time = time.time()
    log_messages = []  # Collect all log messages for this cycle

    for url in urls:
        try:
            response = requests.get(url, timeout=10)
            current_status_code = response.status_code
            current_content_hash = hashlib.sha256(response.content).hexdigest()
            log_message = f"Request {request_count} for {url}: Status Code: {current_status_code} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)

            if previous_data[url]["status_code"] is None and previous_data[url]["content_hash"] is None:
                log_message = f"Request {request_count} for {url}: First request, no previous data to compare."
            else:
                if current_status_code != previous_data[url]["status_code"]:
                    log_message = f"Request {request_count} for {url}: Status code changed from {previous_data[url]['status_code']} to {current_status_code}."
                else:
                    log_message = f"Request {request_count} for {url}: Status code unchanged ({current_status_code})."
                print(log_message)
                log_messages.append(log_message)

                if current_content_hash != previous_data[url]["content_hash"]:
                    log_message = f"Request {request_count} for {url}: Response content changed (hash differs)."
                else:
                    log_message = f"Request {request_count} for {url}: Response content unchanged."
                print(log_message)
                log_messages.append(log_message)

            previous_data[url]["status_code"] = current_status_code
            previous_data[url]["content_hash"] = current_content_hash

        except requests.exceptions.ConnectionError as e:
            log_message = f"Request {request_count} for {url}: Connection Error - {e} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)
        except requests.exceptions.Timeout as e:
            log_message = f"Request {request_count} for {url}: Timeout Error - {e} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)
        except requests.exceptions.HTTPError as e:
            log_message = f"Request {request_count} for {url}: HTTP Error - {e} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)
        except requests.exceptions.RequestException as e:
            log_message = f"Request {request_count} for {url}: General Request Error - {e} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)
        except Exception as e:
            log_message = f"Request {request_count} for {url}: Unexpected Error - {e} at {datetime.now().strftime('%H:%M:%S')}"
            print(log_message)
            log_messages.append(log_message)

    # Send a single email with all log messages for this cycle
    if log_messages:
        email_body = "\n".join(log_messages)
        send_email(
            f"Website Monitor: Update for Request {request_count}", email_body)

    request_count += 1
    elapsed_time = time.time() - start_time
    sleep_time = max(0, interval - elapsed_time)
    time.sleep(sleep_time)

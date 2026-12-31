import os, sys, urllib.request
import time
from playwright.sync_api import sync_playwright

URL = "https://www.flipkart.com/timewear-338bbtg-new-track-number-dial-day-date-black-fabric-strap-analog-watch-men/p/itm6d93decfeb05c?pid=WATHKE5ZWSGZWZNG&lid=LSTWATHKE5ZWSGZWZNGV2NVHN&marketplace=FLIPKART&pageUID=1798721210238"
# MODEL = "w-218hc-8avdf"
MODEL = "338BBTG"
OUT = ["sold out", "currently out of stock", "notify me", "coming soon",
       "currently unavailable", "not deliverable"]
IN = ["buy now", "buy at ₹", "add to cart"]

def classify(text, pin_expected=False):
    t = text.lower()
    main = t.split("similar products")[0]   # ignore recommended items
    if MODEL not in main:
        return "UNKNOWN"                    # blocked, captcha or wrong page
    if pin_expected and "location not set" in main:
        return "UNKNOWN"                    # PIN did not apply
    if any(s in main for s in OUT):
        return "OUT_OF_STOCK"
    if any(s in main for s in IN):
        return "IN_STOCK"
    return "UNKNOWN"

def fetch(state):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        opts = {"locale": "en-IN", "timezone_id": "Asia/Kolkata",
                "viewport": {"width": 1366, "height": 850},
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"}
        if state:
            opts["storage_state"] = state
        page = browser.new_context(**opts).new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(8000)
        text = page.inner_text("body")
        browser.close()
        return text

def notify(message):
    req = urllib.request.Request(
        "https://ntfy.sh/" + os.environ["NTFY_TOPIC"], data=message.encode(),
        headers={"Title": "Casio watch in stock", "Priority": "urgent", "Click": URL})
    urllib.request.urlopen(req, timeout=20)

if __name__ == "__main__":
    if "--test" in sys.argv:
        notify("Test alert: notifications work.")
        sys.exit()
    state = None
    if os.environ.get("FK_STATE"):
        with open("state.json", "w") as f:
            f.write(os.environ["FK_STATE"])
        state = "state.json"
    text, status = "", "UNKNOWN"
    for attempt in range(3):
        try:
            text = fetch(state)
            status = classify(text, pin_expected=bool(state))
        except Exception as e:
            text = str(e)
        if status != "UNKNOWN":
            break
        if attempt < 2:
            time.sleep(40)
    # print(status)
    main = text.lower().split("similar products")[0]
    print(status,
          "| out:", [s for s in OUT if s in main],
          "| in:", [s for s in IN if s in main])
    if status == "IN_STOCK":
        notify("Available now. Tap to open Flipkart.")
    elif status == "UNKNOWN":
        print(text[:1000])
        sys.exit(1)   # failed run, so GitHub emails you

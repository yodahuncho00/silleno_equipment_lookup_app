import sys
import os
import time
import traceback
from playwright.sync_api import sync_playwright

def main():
    if len(sys.argv) < 2:
        print("Usage: python run_portal.py <MR_NUMBER>")
        return

    mr_num = sys.argv[1].strip()
    portal_search_term = mr_num
    if portal_search_term.upper().startswith("4503-"):
        portal_search_term = portal_search_term[5:]

    user_data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "portal_user_data"))
    os.makedirs(user_data_dir, exist_ok=True)

    log_file = os.path.join(os.path.dirname(__file__), "portal_automation.log")

    def log(msg):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] {msg}", flush=True)
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {msg}\n")
        except Exception:
            pass

    log(f"Starting Portal Automation for MR: {mr_num} (Query: {portal_search_term})")

    try:
        with sync_playwright() as p:
            try:
                context = p.chromium.launch_persistent_context(
                    user_data_dir=user_data_dir,
                    channel="chrome",
                    headless=False,
                    args=[
                        "--start-maximized",
                        "--disable-blink-features=AutomationControlled"
                    ]
                )
                log("Launched persistent Chrome context.")
            except Exception as e1:
                log(f"Persistent Chrome note ({e1}), trying standalone Chrome.")
                try:
                    browser = p.chromium.launch(
                        channel="chrome",
                        headless=False,
                        args=["--start-maximized", "--disable-blink-features=AutomationControlled"]
                    )
                    context = browser.new_context(no_viewport=True)
                except Exception as e2:
                    log(f"Standalone Chrome note ({e2}), launching bundled Chromium.")
                    browser = p.chromium.launch(
                        headless=False,
                        args=["--start-maximized"]
                    )
                    context = browser.new_context(no_viewport=True)

            page = context.pages[0] if context.pages else context.new_page()
            page.bring_to_front()

            # Step 1: Navigate to Project Portal
            log("Navigating to http://project-portal.silleno.kz/SPC/default.aspx?xml=scmo&page=M000")
            try:
                page.goto("http://project-portal.silleno.kz/SPC/default.aspx?xml=scmo&page=M000", timeout=60000)
            except Exception as e:
                log(f"Navigation warning: {e}")

            # Step 2: Wait for Project card or user login (up to 3 minutes)
            tile_selector = "#projects_content > div:nth-of-type(2)"
            tile = None
            log("Waiting for Project Portal main page (#projects_content)...")
            for _ in range(180):
                try:
                    tile = page.query_selector(tile_selector)
                    if tile and tile.is_visible():
                        break
                except Exception:
                    pass
                time.sleep(1)

            if tile:
                time.sleep(1)
                tile.click()
                log("Clicked 2nd project card successfully.")
            else:
                log("Could not locate project tile within timeout.")

            # Step 3: Wait for Power BI frame & search input
            search_input = None
            log("Waiting for Power BI search input in frames...")
            for _ in range(60):
                for frame in page.frames:
                    try:
                        el = frame.query_selector("input[aria-label='Поиск'], #sandbox-host input, input")
                        if el and el.is_visible():
                            search_input = el
                            break
                    except Exception:
                        pass
                if search_input:
                    break
                time.sleep(1)

            if search_input:
                time.sleep(0.5)
                try:
                    search_input.click()
                    time.sleep(0.3)
                    search_input.fill("")
                    search_input.fill(portal_search_term)
                    log(f"Typed search term: {portal_search_term}")
                    time.sleep(0.4)
                    search_input.press("Enter")
                    log("Filter applied successfully!")
                except Exception as e:
                    log(f"Error typing search term: {e}")
            else:
                log("Power BI input not located.")

            log("Browser window is active on screen. Keeping open.")
            try:
                while len(context.pages) > 0:
                    time.sleep(2)
            except Exception:
                pass

    except Exception as e:
        log(f"Automation Exception: {e}\n{traceback.format_exc()}")

if __name__ == "__main__":
    main()

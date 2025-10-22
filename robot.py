from playwright.sync_api import sync_playwright, Page, TimeoutError as PlaywrightTimeoutError
from typing import List, Optional, Dict, Any
import logging
import random
import string
import time
import re
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

# URL to navigate for login. Defaults to local test page if not set in environment.
# HEADLESS controls whether the browser UI is shown (True = hidden, False = visible)
LOGIN_URL = os.environ.get("LOGIN_URL", "file:///C:/Code_Projects/Python_Projects/web_robot/Test_Login.html")
HEADLESS = os.environ.get("HEADLESS", "True").lower() in ("1", "true", "yes")


def detect_login_result(
        page: Page,
        *,
        success_selectors: Optional[List[str]] = None,
        error_selectors: Optional[List[str]] = None,
        account_selectors: Optional[List[str]] = None,
        success_url_patterns: Optional[List[str]] = None,
        timeout_ms: int = 15000,
        poll_interval: float = 0.25
) -> Dict[str, Any]:
    """
    Detects whether a login attempt succeeded, failed or is unknown.
    Checks for visible success, error, account, elements, and URL patterns.
    Polls until timeout. Returns a dictionary with:
     - status: "success", "failure", "error_page", or "unknown"
     - reason: explanation of result
     - matched_selector: first matching selector if applicable
     - final_url: page URL
     - title: page title
     - debug_snippet: snippet of page HTML on timeout
    """

    start = time.time()
    deadline = start + (timeout_ms / 1000.0)
    success_selectors = success_selectors or []
    error_selectors = error_selectors or []
    account_selectors = account_selectors or []
    success_url_patterns = success_url_patterns or []

    def quick_visible(sel: str) -> bool:
        try:
            return page.locator(sel).first.is_visible(timeout=250)
        except PlaywrightTimeoutError:
            return False
        except Exception as err:
            logger.debug("quick_visible: unexpected error for selector %s: %s", sel, err, exc_info=True)
            return False

    while time.time() < deadline:
        try:
            current_title = page.title()
        except Exception as e:
            logger.debug("detect_login_result: page.title() failed: %s", e, exc_info=True)
            current_title = ""

        # Fast-fail: check visible error selectors (highest-priority failure indicators)
        for e_sel in error_selectors:
            if quick_visible(e_sel):
                return {
                    "status": "failure",
                    "reason": f"Error selector visible: {e_sel}",
                    "matched_selector": e_sel,
                    "final_url": page.url,
                    "title": current_title
                }

        # Check explicit success selectors (welcome messages, dashboard widgets)
        for s_sel in success_selectors:
            if quick_visible(s_sel):
                return {
                    "status": "success",
                    "reason": f"Success selector visible: {s_sel}",
                    "matched_selector": s_sel,
                    "final_url": page.url,
                    "title": current_title
                }

        # Check account/logout UI elements -- strong signal of a successful authenticated session
        for a_sel in account_selectors:
            if quick_visible(a_sel):
                return {
                    "status": "success",
                    "reason": f"Account element detected: {a_sel}",
                    "matched_selector": a_sel,
                    "final_url": page.url,
                    "title": current_title
                }

        # Check URL patterns (many apps redirect to /dashboard or /account after login)
        cur_url = page.url
        for pattern in success_url_patterns:
            try:
                if re.search(pattern, cur_url):
                    return {
                        "status": "success",
                        "reason": f"URL matched pattern: {pattern}",
                        "matched_selector": None,
                        "final_url": cur_url,
                        "title": current_title
                    }
            except re.error:
                if  pattern in cur_url:
                    return {
                        "status": "success",
                        "reason": f"URL contains literal string: {pattern}",
                        "matched_selector": None,
                        "final_url": cur_url,
                        "title": current_title
                    }

        # Title heuristics: a title may indicate server error or 404 pages
        if re.search(r"(error|403|404|not found|service unavailable|problem)", current_title, flags=re.I):
            return {
                "status": "error_page",
                "reason": "Title indicates error",
                "matched_selector": None,
                "final_url": page.url,
                "title": current_title
            }

        time.sleep(poll_interval)

    try:
        debug_snippet = page.content()[:5000]
    except Exception as e:
        logger.debug("Could not retrieve page content: %s", e, exc_info=True)
        debug_snippet = "<could not retrieve page content>"

    try:
        page.screenshot(path="debug_login_timeout.png", full_page=True)
    except Exception as e:
        logger.debug("Could not receive screenshot content: %s", e, exc_info=True)
        pass

    try:
        current_title = page.title()
    except Exception as e:
        logger.debug("detect_login_result: page.title() failed: %s", e, exc_info=True)
        current_title = ""

    return {
        "status": "unknown",
        "reason": "Timed out waiting for success or error signals",
        "matched_selector": None,
        "final_url": page.url,
        "title": current_title,
        "debug_snippet": debug_snippet
    }


def generate_email():
    username = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    return f"{username}@example.com"


def generate_password(max_len = None):
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(random.choices(chars, k=12))
    if max_len:
        password = password[:max_len]

    return password


def login(page: Page, login_url: str = LOGIN_URL) -> bool:
    """Attempts to log into the specified target using the provided credentials."""

    page.goto(login_url, timeout=15000)

    try:
        page.wait_for_selector("input", timeout=5000)
    except PlaywrightTimeoutError:
        logger.error("Login page didn't load inputs in time.")
        return False

    inputs = page.locator("input")
    try:
        total = inputs.count()
    except Exception as e:
        logger.warning("Could not enumerate inputs: %s", e)
        total = 0

    for i in range(total):
        field = inputs.nth(i)

        # Determine field type (email, password, other) and generate appropriate value
        try:
            field_type = (field.get_attribute("type") or "").lower()
        except Exception as e:
            logger.debug("Failed to read field type for input #%d: %s", i, e, exc_info=True)
            field_type = ""

        # Truncate to maxlength to avoid client-side validation failures or rejected input
        try:
            max_len_attr = field.get_attribute("maxlength")
            max_len = int(max_len_attr) if max_len_attr and max_len_attr.isdigit() else None
        except (TypeError, ValueError) as e:
            logger.debug("Invalid maxlength attr on field #%d: %s", i, e, exc_info=True)
            max_len = None
        except Exception as e:
            logger.debug("Unexpected error reading maxlength for field #%d: %s", i, e, exc_info=True)
            max_len = None

        if field_type == "email":
            value = generate_email()
        elif field_type == "password":
            value = generate_password(max_len)
        else:
            value = "Some text"

        if max_len is not None:
            value = value[:max_len]

        # Wait until the input is visible to avoid filling before the element is attached/rendered (prevents race conditions)
        try:
            field.wait_for(state="visible", timeout=2500)
            field.fill(value, timeout=2000)
        except PlaywrightTimeoutError as e:
            logger.warning("Field #%d not visible in time: %s", i, e)
        except Exception as e:
            logger.warning("Warning: failed to fill field #%d (%s): %s", i, field_type, e, exc_info=True)

    try:
        page.wait_for_selector("#loginBtn", state="visible", timeout=5000)
        page.click("#loginBtn")
    except PlaywrightTimeoutError as e:
        logger.error("Login button not visible/clickable: %s", e)
        return False
    except Exception as e:
        logger.exception("Error: could not click login button: %s", e)
        return False

    success_selectors = ["#welcome", ".dashboard", "text=Welcome", "#account-balance"]
    error_selectors = [".error-msg", "#login-error", "text=Invalid"]
    account_selectors = ["text=Log out", "text=Logout", "a[href*='logout']", ".user-menu", ".account", "#account"]
    success_url_patterns = [r"/dashboard", r"/account", "welcome"]

    result = detect_login_result(
        page,
        success_selectors=success_selectors,
        error_selectors=error_selectors,
        account_selectors=account_selectors,
        success_url_patterns=success_url_patterns,
        timeout_ms=15000
    )

    if result["status"] == "success":
        logger.info("Login success -- reason: %s", result["reason"])
        return True
    elif result["status"] == "failure":
        logger.info("login failure -- reason: %s", result["reason"])
        return False
    else:
        logger.warning("Login unknown -- reason: %s", result["reason"])
        logger.debug("debug_url: %s", result.get("final_url"))
        if "debug_snippet" in result:
            logger.debug("debug_snippet (first 500 chars): %s", result["debug_snippet"][:500])
        return False


def scan_targets(page: Page, targets: List[str]) -> List[Dict[str, str]]:
    """Scans for available targets and returns a list of targets identifiers."""

    results = []

    # For each target selector, check visibility and retrieve inner text.
    for sel in targets:

        # If element is not found within timeout, skip and continue
        try:
            locator = page.locator(sel).first
            if locator.is_visible(timeout=2000):
                text_val = locator.inner_text(timeout=1000).strip()
                results.append({"selector": sel, "text": text_val})
        except PlaywrightTimeoutError:
            continue
        except Exception as e:
            logger.warning("Could not read element %s: %s", sel, e, exc_info=True)

    return results


def run_robot(
        login_url: Optional[str] = LOGIN_URL,
        targets: Optional[List[str]] = None,
        headless: Optional[bool] = HEADLESS
) -> Dict[str, Any]:
    """
    Run the automation and return a structured result dict suitable for JSON serialization.
    Keeps the old behavior but returns data (does not print).
    """

    login_url = login_url or LOGIN_URL
    targets = targets or ["#account-balance", ".product-price", ".user-menu", "#dashboard-value"]
    headless = headless if headless is not None else HEADLESS

    result: Dict[str, Any] = {
        "status": "error",
        "reason": "not started",
        "targets": [],
        "final_url": None,
        "title": None,
        "debug_snippet": None,
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context()
        page = context.new_page()
        try:
            success = login(page, login_url=login_url)
            if not success:
                result["status"] = "failure"
                result["reason"] = "login_failed"

                try:
                    result["final_url"] = page.url
                    result["title"] = page.title()
                except Exception as e:
                    logger.debug("run_robot could not read page state after failed login: %s", e, exc_info=True)

                return result

            found = scan_targets(page, targets)
            result["targets"] = found
            result["final_url"] = page.url
            try:
                result["title"] = page.title()
            except Exception as e:
                logger.debug("run_robot: could not read title: %S", e, exc_info=True)
                result["title"] = None

            if found:
                result["status"] = "success"
                result["reason"] = "targets_found"
            else:
                result["status"] = "success"
                result["reason"] = "no_targets_found"

            return result
        except Exception as e:
            logger.exception("run_robot: unexpected error")
            result["status"] = "error"
            result["reason"] = "exception"
            result["debug_snippet"] = None
            try:
                result["final_url"] = page.url
                result["title"] = page.title()
                result["debug_snippet"] = page.content()[:2000]
            except Exception as e:
                logger.debug("run_robot: failed to read page state during exception handling: %s", e, exc_info=True)

            result["exception_message"] = str(e)
            return result
        finally:
            try:
                context.close()
            except Exception as e:
                logger.warning("Failed to close context: %s", e, exc_info=True)

            try:
                browser.close()
            except Exception as e:
                logger.warning("Failed to close browser: %s", e, exc_info=True)


def main():
    """CLI entry: run robot and print summary to stdout."""

    res = run_robot()
    if res["status"] == "success" and res.get("targets"):
        print("SUCCESS: Logged in and targets found:")
        for r in res["targets"]:
            print(f" - {r['selector']}: {r['text']}")
    elif res["status"] == "success":
        print("SUCCESS: Logged in but no targets found.")
    elif res["status"] == "failure":
        print("Failure: Login failed. See logs or debug_snippet.")
    else:
        print("ERROR: Unexpected problem:", res.get("reason"), res.get("exception_message"))


if __name__ == "__main__":
    main()
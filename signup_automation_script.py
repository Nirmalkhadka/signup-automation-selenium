"""
Full automation for https://authorized-partner.netlify.app/login
- Uses Selenium to drive the browser
- Uses Gmail IMAP to fetch 6-digit verification codes automatically
Make sure to set TEST_EMAIL_APP_PASSWORD environment variable.
"""

import os
import time
import re
import datetime
import random
import imaplib
import email as pyemail
from html.parser import HTMLParser
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ---------------- CONFIG ----------------
URL = "https://authorized-partner.netlify.app/login"
HEADLESS = False  # Set True to run without browser window
TEST_FILE = os.path.abspath("Screenshot (4).png")  # File for upload
DEFAULT_APP_PASSWORD = os.getenv("TEST_EMAIL_APP_PASSWORD") or "your-app-password"
IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993
SHORT_WAIT = 6
MID_WAIT = 12
LONG_WAIT = 90  # Increased to 90 seconds for dynamic content
EMAIL_TIMEOUT = 600  # 10 minutes

# Utility: unique test email local-part
def unique_local_part(base="nirmal.test"):
    ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{base}+{ts}@gmail.com"

# Utility: Strip HTML tags
class HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []

    def handle_data(self, data):
        self.text.append(data)

    @staticmethod
    def strip_tags(html):
        stripper = HTMLStripper()
        stripper.feed(html)
        return " ".join(stripper.text).strip()

# ---------------- DRIVER ----------------
def setup_driver(headless=False):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1920,1080")
    else:
        opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    return driver

# ---------------- EMAIL FETCH ----------------
def fetch_6_digit_code_from_gmail(email_user, app_password, timeout=EMAIL_TIMEOUT):
    """
    Look for a 6-digit OTP from theauthorizedpartner.com in Gmail.
    """
    pattern = re.compile(r"\b\d{6}\b")
    end_time = time.time() + timeout
    retries = 3

    mailboxes = ["INBOX", "[Gmail]/Promotions", "[Gmail]/All Mail", "[Gmail]/Spam", "[Gmail]/Trash"]
    for attempt in range(1, retries + 1):
        for mailbox in mailboxes:
            M = None
            try:
                M = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
                M.login(email_user, app_password)
                print(f"✅ IMAP login successful for {mailbox} (attempt {attempt})")
            except Exception as e:
                print(f"❌ IMAP login failed for {mailbox}: {e}")
                continue

            try:
                M.select(mailbox, readonly=True)
                print(f"🔍 Searching in {mailbox}...")
                typ, data = M.search(None, '(UNSEEN)')
                if typ != "OK" or not data[0]:
                    print(f"No unread emails in {mailbox}")
                    # Fallback to all emails for debugging
                    typ, all_data = M.search(None, 'ALL')
                    if all_data[0]:
                        print(f"Found {len(all_data[0].split())} total emails in {mailbox}")
                    M.logout()
                    continue

                mail_ids = data[0].split()
                print(f"Found {len(mail_ids)} unread emails in {mailbox}")
                for mid in reversed(mail_ids[-20:]):
                    try:
                        typ, msg_data = M.fetch(mid, '(RFC822)')
                        raw = msg_data[0][1]
                        msg = pyemail.message_from_bytes(raw)
                        subject = msg.get("Subject", "")
                        sender = msg.get("From", "").lower()
                        body = ""

                        if msg.is_multipart():
                            for part in msg.walk():
                                ctype = part.get_content_type()
                                if ctype in ("text/plain", "text/html"):
                                    try:
                                        payload = part.get_payload(decode=True).decode(errors="ignore")
                                        if ctype == "text/html":
                                            payload = HTMLStripper.strip_tags(payload)
                                            payload = re.sub(r'\s+', ' ', payload).strip()
                                        body += payload + " "
                                    except Exception:
                                        pass
                        else:
                            body = msg.get_payload(decode=True).decode(errors="ignore")

                        # Log all emails for debugging
                        print(f"📧 Subject: {subject} | From: {sender}")
                        print(f"📧 Body snippet: {body[:1500]}")

                        # Check for Authorized Partner emails
                        if "theauthorizedpartner.com" in sender:
                            match = pattern.search(body)
                            if match:
                                code = match.group(0)
                                print(f"✅ OTP found in {mailbox}: {code}")
                                M.logout()
                                return code

                    except Exception as e:
                        print(f"⚠️ Error processing email {mid} in {mailbox}: {e}")

                M.logout()
                time.sleep(5)

            except Exception as e:
                print(f"⚠️ Error in {mailbox}: {e}")
                try:
                    M.logout()
                except:
                    pass
                time.sleep(5)

        if time.time() > end_time:
            break

    print("❌ No OTP found in time")
    return None

# ---------------- HELPERS ----------------
def safe_click(driver, xpath, timeout=MID_WAIT):
    try:
        el = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable((By.XPATH, xpath)))
        el.click()
        return True
    except Exception:
        return False

def safe_find(driver, by, value, timeout=MID_WAIT):
    try:
        return WebDriverWait(driver, timeout).until(EC.presence_of_element_located((by, value)))
    except Exception:
        return None

def fill_by_placeholder(driver, placeholder, value, timeout=MID_WAIT):
    el = safe_find(driver, By.XPATH, f"//input[@placeholder='{placeholder}']", timeout)
    if el:
        el.clear()
        el.send_keys(value)
        time.sleep(1)  # Wait for DOM update
        return True
    return False

def fill_any_text_input_by_label_text(driver, label_text, value):
    xpaths = [
        f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), '{label_text.lower()}')]/following::input[1]",
        f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), '{label_text.lower()}')]/ancestor::div[1]//input[1]",
        f"//input[@aria-label and contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), '{label_text.lower()}')]",
    ]
    for xp in xpaths:
        try:
            el = WebDriverWait(driver, SHORT_WAIT).until(EC.presence_of_element_located((By.XPATH, xp)))
            el.clear()
            el.send_keys(value)
            time.sleep(1)  # Wait for DOM update
            return True
        except Exception:
            continue
    return False

def click_button_with_text(driver, text):
    texts = [
        f"//button[normalize-space()='{text}']",
        f"//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), '{text.lower()}')]",
        f"//a[normalize-space()='{text}']"
    ]
    for xp in texts:
        if safe_click(driver, xp, timeout=SHORT_WAIT):
            return True
    return False

# ---------------- STEP ACTIONS ----------------
def goto_signup_from_login(driver):
    sign_selectors = [
        "//a[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'sign up')]",
        "//button[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'sign up')]",
        "//a[contains(@href,'signup') or contains(@href,'register')]",
        "//p//a[contains(., 'Sign Up')]"
    ]
    for xp in sign_selectors:
        if safe_click(driver, xp, timeout=5):
            return True
    return False

def accept_terms_and_continue(driver):
    try:
        el = safe_find(driver, By.XPATH, "//button[@role='checkbox' or @aria-checked]", timeout=5)
        if el:
            el.click()
        else:
            lbl = safe_find(driver, By.XPATH, "//label[contains(.,'I agree') or contains(.,'I accept')]", timeout=5)
            if lbl:
                lbl.click()
    except Exception:
        pass
    if click_button_with_text(driver, "Continue"):
        return True
    return safe_click(driver, "//button[contains(text(),'Continue') or contains(text(),'continue')]", timeout=5)

def fill_step1_account_and_submit(driver, account_data):
    # Fill all fields with explicit clearing
    fill_by_placeholder(driver, "Enter Your First Name", account_data["first_name"])
    fill_by_placeholder(driver, "Enter Your Last Name", account_data["last_name"])
    fill_by_placeholder(driver, "Enter Your Email Address", account_data["email"])
    
    # Specific phone input
    phone_xpaths = [
        "//input[contains(@class,'flex h-[44px]') and @type='tel' and contains(@class,'pl-[120px]')]",
        "//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'phone')]/following::input[1]",
        "//input[contains(@id,'phone') or contains(@name,'phone')]"
    ]
    phone_found = False
    for xp in phone_xpaths:
        try:
            p = WebDriverWait(driver, SHORT_WAIT).until(EC.presence_of_element_located((By.XPATH, xp)))
            p.clear()
            p.send_keys(account_data["phone"])
            phone_found = True
            break
        except Exception:
            continue
    if not phone_found:
        print("Phone input not found; skipping.")

    # Explicit password and confirm password with debugging
    pw_elements = driver.find_elements(By.XPATH, "//input[@type='password']")
    if pw_elements:
        print(f"Found {len(pw_elements)} password fields. Attributes: {[el.get_attribute('class') for el in pw_elements]}")
        pw_elements[0].clear()
        pw_elements[0].send_keys(account_data["password"])
        time.sleep(1)  # Wait for password to register
    else:
        print("No password input found; skipping.")

    if len(pw_elements) > 1:
        pw_elements[1].clear()
        pw_elements[1].send_keys(account_data["password"])
        time.sleep(1)  # Wait for confirm password to sync
    else:
        print("No confirm password input found; skipping.")

    # Log filled field values for debugging
    inputs = driver.find_elements(By.XPATH, "//input[not(@type='hidden')]")
    filled_values = {i.get_attribute("placeholder"): i.get_attribute("value") for i in inputs if i.get_attribute("value")}
    print("Filled field values:", filled_values)

    # Wait before submission to ensure form updates
    time.sleep(2)

    if click_button_with_text(driver, "Next"):
        WebDriverWait(driver, LONG_WAIT).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        if any(err in driver.page_source.lower() for err in ["error", "invalid", "failed"]):
            print("Form submission error detected.")
            # Broader and more flexible error message search
            error_xpath = "//div[contains(@class,'error') or contains(@class,'alert') or contains(@class,'danger')]//p | //div[contains(text(), 'error') or contains(text(), 'invalid') or contains(text(), 'failed')] | //p[contains(text(), 'error') or contains(text(), 'invalid') or contains(text(), 'failed')] | //span[contains(text(), 'error') or contains(text(), 'invalid') or contains(text(), 'failed')] | //*[contains(@role, 'alert')]//text()"
            try:
                error_msg = driver.find_element(By.XPATH, error_xpath)
                print(f"Error message: {error_msg.text}")
            except Exception:
                print("No specific error message element found. Page source snippet (body):", driver.find_element(By.TAG_NAME, "body").get_attribute("outerHTML")[:2000])
            driver.save_screenshot("screenshots/step1_error.png")
            driver.save_screenshot("screenshots/step1_fail.png")
            return False
        return True
    return False

def enter_email_verification_code(driver, code):
    if not code:
        print("No code provided to enter.")
        return False
    try:
        # Try multiple selectors for OTP inputs
        otp_xpaths = [
            "//input[contains(@class,'otp') or @maxlength='1' or contains(@inputmode,'numeric')]",
            "//div[contains(@class,'otp')]//input",
            "//input[contains(@class,'flex h-[44px]') and @type='text']"
        ]
        for xp in otp_xpaths:
            inputs = driver.find_elements(By.XPATH, xp)
            if len(inputs) >= 6:
                for idx, ch in enumerate(code[:6]):
                    inputs[idx].clear()
                    inputs[idx].send_keys(ch)
                if click_button_with_text(driver, "Verify Code"):
                    print("Entered code into 6 boxes and clicked Verify.")
                    return True
                break
        else:
            print(f"No 6-input OTP field found with selectors: {otp_xpaths}")
    except Exception as e:
        print(f"Error finding 6-input OTP: {e}")
    
    try:
        otp_input = WebDriverWait(driver, SHORT_WAIT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[autocomplete='one-time-code'], input[type='text'][contains(@class,'flex h-[44px]')]"))
        )
        otp_input.clear()
        otp_input.send_keys(code)
        if click_button_with_text(driver, "Verify Code"):
            print("Entered code into single input and clicked Verify.")
            return True
    except Exception as e:
        print(f"Error entering OTP: {e}")
        return False
    return False

def fill_step2_agency_details(driver, data):
    fill_by_placeholder(driver, "Enter Agency Name", data["agency_name"])
    fill_by_placeholder(driver, "Enter Your Role in Agency", data["role"])
    fill_by_placeholder(driver, "Enter Your Agency Email Address", data["agency_email"])
    try:
        site = safe_find(driver, By.XPATH, "//input[contains(@placeholder,'Enter Your Agency Website') or contains(@aria-label,'Website') or contains(@name,'website')]", timeout=SHORT_WAIT)
        if site:
            site.clear()
            site.send_keys(data["website"])
    except Exception:
        print("Website input not found; skipping.")
    fill_by_placeholder(driver, "Enter Your Agency Address", data["address"])

    try:
        regions = driver.find_elements(By.XPATH, "//label[contains(@for,'region') or contains(@class,'region')]")
        print("Available regions:", [r.text for r in regions])
    except Exception:
        print("No regions found for debugging.")
    
    for region in data.get("regions", []):
        xpaths = [
            f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{region.lower()}')]",
            f"//input[contains(@id, 'region') or contains(@name, 'region') and contains(@class,'checkbox')]//following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{region.lower()}')]",
            f"//input[contains(@value, '{region.lower()}')]"
        ]
        for xp in xpaths:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp)))
                el.click()
                break
            except Exception:
                continue
        else:
            print(f"Region option not found or clickable: {region}")
    
    if click_button_with_text(driver, "Next"):
        time.sleep(2)
        return True
    return False

def fill_step3_professional(driver, data):
    try:
        el = safe_find(driver, By.XPATH, "//select[contains(@name,'experience') or contains(@aria-label,'Experience')]", timeout=SHORT_WAIT)
        if el:
            for opt in el.find_elements(By.TAG_NAME, "option"):
                if data["experience"] in opt.text:
                    opt.click()
                    break
        else:
            xp = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{data['experience'].lower()}')]/input"
            safe_click(driver, xp)
    except Exception:
        print("Experience selection not found; skipping.")

    fill_by_placeholder(driver, "Enter an approximate number.", str(data["num_students"]))
    fill_by_placeholder(driver, "E.g., Undergraduate admissions to Canada.", data["focus_area"])
    fill_by_placeholder(driver, "E.g., 90%", str(data["success_metrics"]))

    try:
        services = driver.find_elements(By.XPATH, "//label[contains(@for,'service') or contains(@class,'service')]")
        print("Available services:", [s.text for s in services])
    except Exception:
        print("No services found for debugging.")

    for svc in data.get("services", []):
        xpaths = [
            f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{svc.lower()}')]",
            f"//input[contains(@id, 'service') or contains(@name, 'service') and contains(@class,'checkbox')]//following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{svc.lower()}')]",
            f"//input[contains(@value, '{svc.lower()}')]"
        ]
        for xp in xpaths:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp)))
                el.click()
                break
            except Exception:
                continue
        else:
            print(f"Service option not found: {svc}")

    if click_button_with_text(driver, "Next"):
        time.sleep(2)
        return True
    return False

def fill_step4_verification_and_submit(driver, data):
    fill_by_placeholder(driver, "Enter your registration number", data["business_reg"])

    try:
        countries = driver.find_elements(By.XPATH, "//label[contains(@for,'country') or contains(@class,'country')]")
        print("Available countries:", [c.text for c in countries])
    except Exception:
        print("No countries found for debugging.")

    for country in data.get("preferred_countries", []):
        xpaths = [
            f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{country.lower()}')]",
            f"//input[contains(@id, 'country') or contains(@name, 'country') and contains(@class,'checkbox')]//following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{country.lower()}')]",
            f"//input[contains(@value, '{country.lower()}')]"
        ]
        for xp in xpaths:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp)))
                el.click()
                break
            except Exception:
                continue
        else:
            print(f"Preferred country not found: {country}")

    try:
        inst_types = driver.find_elements(By.XPATH, "//label[contains(@for,'country') or contains(@class,'institution')]")
        print("Available institution types:", [i.text for i in inst_types])
    except Exception:
        print("No institution types found for debugging.")

    for itype in data.get("institution_types", []):
        xpaths = [
            f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{itype.lower()}')]",
            f"//input[contains(@id, 'institution') or contains(@name, 'institution') and contains(@class,'checkbox')]//following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{itype.lower()}')]",
            f"//input[contains(@value, '{itype.lower()}')]"
        ]
        for xp in xpaths:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp)))
                el.click()
                break
            except Exception:
                continue
        else:
            print(f"Institution type not found: {itype}")

    try:
        file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
        if file_inputs:
            file_inputs[0].send_keys(TEST_FILE)
            if len(file_inputs) > 1:
                file_inputs[1].send_keys(TEST_FILE)
    except Exception as e:
        print("File upload failed:", e)

    if click_button_with_text(driver, "Submit"):
        time.sleep(2)
        return True
    return False

# ---------------- MAIN FLOW ----------------
def run_full_flow():
    account_data = {
    "first_name": "TestFirst",
    "last_name": "TestLast",
    "email": f"nirmal205818.qa{int(time.time())}@gmail.com",
    "phone": str(random.randint(9800000000, 9899999999)),  # Nepal format
    "password": "TestPass@12345678"
    }



    agency_data = {
        "agency_name": "NK",
        "role": "Man",
        "agency_email": "nk7335213@gmail.com",
        "website": "google.com",
        "address": "bal",
        "regions": ["Nepal", "Bahrain"]
    }
    prof_data = {
        "experience": "2 years",
        "num_students": 1,
        "focus_area": "mas",
        "success_metrics": 1,
        "services": ["Career Counseling", "Admission Applications", "Visa Processing", "Test Preparation"]
    }
    verify_data = {
        "business_reg": "00",
        "preferred_countries": ["Australia"],
        "institution_types": ["Universities", "Colleges", "Vocational School", "Other"]
    }

    driver = setup_driver(headless=HEADLESS)
    os.makedirs("screenshots", exist_ok=True)
    try:
        driver.get(URL)
        WebDriverWait(driver, MID_WAIT).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(1)

        if not goto_signup_from_login(driver):
            print("Could not find Sign Up link/button automatically. Inspect and update selectors.")
            driver.save_screenshot("screenshots/no_signup.png")
            return False
        time.sleep(1)

        if not accept_terms_and_continue(driver):
            print("Could not accept terms or click Continue")
            driver.save_screenshot("screenshots/terms_fail.png")
            return False
        time.sleep(1)

        if not fill_step1_account_and_submit(driver, account_data):
            print("Step 1 submission failed")
            driver.save_screenshot("screenshots/step1_fail.png")
            return False

        WebDriverWait(driver, LONG_WAIT).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(2)

        # Broader verification step detection
        if any(kw in driver.page_source.lower() for kw in ["verification", "verify", "otp", "code", "confirm"]) or \
           safe_find(driver, By.CSS_SELECTOR, "input[autocomplete='one-time-code'], input[type='text'], input[type='number']", timeout=5):
            print("Verification step detected, fetching code from email...")
            code = fetch_6_digit_code_from_gmail(account_data["email"], DEFAULT_APP_PASSWORD)
            if not code:
                print("Could not fetch verification code from email.")
                driver.save_screenshot("screenshots/no_code.png")
                return False
            print("Fetched code:", code)
            if not enter_email_verification_code(driver, code):
                print("Failed to enter code automatically.")
                driver.save_screenshot("screenshots/code_entry_fail.png")
                print("Verification page source snippet:", driver.page_source[:500])
                return False
        else:
            print("No email verification step detected — continuing.")
            driver.save_screenshot("screenshots/no_verification.png")

        time.sleep(2)
        if not fill_step2_agency_details(driver, agency_data):
            print("Step 2 submission failed")
            driver.save_screenshot("screenshots/step2_fail.png")
            return False

        time.sleep(2)
        if not fill_step3_professional(driver, prof_data):
            print("Step 3 submission failed")
            driver.save_screenshot("screenshots/step3_fail.png")
            return False

        time.sleep(2)
        if not fill_step4_verification_and_submit(driver, verify_data):
            print("Step 4 submission failed")
            driver.save_screenshot("screenshots/step4_fail.png")
            return False

        time.sleep(3)
        if any(x in driver.page_source.lower() for x in ["thank you", "success", "dashboard", "profile created", "registration complete"]):
            print("Signup flow likely successful ✅")
            driver.save_screenshot("screenshots/success_final.png")
            return True
        else:
            print("Could not confirm success. Saved final screenshot.")
            driver.save_screenshot("screenshots/final_state.png")
            return False

    except Exception as e:
        print("Exception during flow:", e)
        driver.save_screenshot("screenshots/error.png")
        return False
    finally:
        driver.quit()

if __name__ == "__main__":
    ok = run_full_flow()
    print("Done. Success:", ok)
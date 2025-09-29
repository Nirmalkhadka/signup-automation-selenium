"""
Full automation for https://authorized-partner.netlify.app/login
- Uses Selenium to drive the browser
- Uses Gmail IMAP to fetch 6-digit verification codes automatically
Make sure to set TEST_EMAIL and TEST_EMAIL_APP_PASSWORD environment variables,
or replace the placeholders below directly (not recommended for real credentials).
"""

import os
import time
import re
import datetime
import imaplib
import email as pyemail
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ---------------- CONFIG ----------------
URL = "https://authorized-partner.netlify.app/login"
HEADLESS = False            # set True to run without opening browser window
TEST_FILE = os.path.abspath("test_doc.pdf")  # file to upload in step 4
# Use env vars for security, fallback to placeholders you must change
TEST_EMAIL = os.getenv("TEST_EMAIL") or "your.test.email@gmail.com"
TEST_EMAIL_APP_PASSWORD = os.getenv("TEST_EMAIL_APP_PASSWORD") or "your-app-password"
IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993
# Timeout settings
SHORT_WAIT = 6
MID_WAIT = 12
LONG_WAIT = 45

# Utility: unique test email local-part (to avoid duplicate email database checks)
def unique_local_part(base="nirmal.test"):
    ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{base}+{ts}@gmail.com"

# ---------------- DRIVER ----------------
def setup_driver(headless=False):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1920,1080")
    else:
        opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    # Use webdriver-manager to install matching chromedriver
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    return driver

# ---------------- EMAIL FETCH ----------------
def fetch_6_digit_code_from_gmail(email_user, app_password, timeout=180):
    """
    Look for a 6-digit OTP in Gmail Inbox specifically from Authorized Partner.
    """
    pattern = re.compile(r"\b\d{6}\b")
    end_time = time.time() + timeout

    try:
        M = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
        M.login(email_user, app_password)
        print("✅ IMAP login successful")
    except Exception as e:
        print("❌ IMAP login failed:", e)
        return None

    while time.time() < end_time:
        try:
            M.select("INBOX")
            # Only unread mails to reduce noise
            typ, data = M.search(None, '(UNSEEN FROM "theauthorizedpartner.com")')
            if typ != "OK" or not data[0]:
                time.sleep(5)
                continue

            mail_ids = data[0].split()
            for mid in reversed(mail_ids[-10:]):  # last 10 unread mails
                typ, msg_data = M.fetch(mid, '(RFC822)')
                raw = msg_data[0][1]
                msg = pyemail.message_from_bytes(raw)
                subject = msg.get("Subject", "")
                body = ""

                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body += part.get_payload(decode=True).decode(errors="ignore")
                else:
                    body = msg.get_payload(decode=True).decode(errors="ignore")

                print("📧 Subject:", subject)
                print("📧 Body snippet:", body[:120])

                match = pattern.search(body)
                if match:
                    code = match.group(0)
                    print("✅ OTP found:", code)
                    M.logout()
                    return code

            time.sleep(5)

        except Exception as e:
            print("⚠️ Error while reading email:", e)
            time.sleep(5)

    try:
        M.logout()
    except:
        pass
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
        return True
    return False

def fill_any_text_input_by_label_text(driver, label_text, value):
    """
    Tries several locator strategies for inputs related to a visible label text.
    """
    # 1) input following a label node with text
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
    # try link texts that could represent Sign Up (several fallbacks)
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
    # 1) find checkbox or button that toggles "I agree"
    # try common label text
    try:
        # checkbox may be a button element with role='checkbox'
        el = safe_find(driver, By.XPATH, "//button[@role='checkbox' or @aria-checked]", timeout=5)
        if el:
            el.click()
        else:
            # fallback: label containing "I agree"
            lbl = safe_find(driver, By.XPATH, "//label[contains(.,'I agree') or contains(.,'I accept')]", timeout=5)
            if lbl:
                lbl.click()
    except Exception:
        pass

    # 2) click "Continue"
    if click_button_with_text(driver, "Continue"):
        return True
    # fallback to a button that looks like Continue by text
    return safe_click(driver, "//button[contains(text(),'Continue') or contains(text(),'continue')]", timeout=5)

def fill_step1_account_and_submit(driver, account_data):
    # placeholders observed:
    # "Enter Your First Name", "Enter Your Last Name", "Enter Your Email Address", phone placeholder "00-00000000"
    fill_by_placeholder(driver, "Enter Your First Name", account_data["first_name"])
    fill_by_placeholder(driver, "Enter Your Last Name", account_data["last_name"])
    # email: use unique local-part to avoid duplicate rejection
    fill_by_placeholder(driver, "Enter Your Email Address", account_data["email"])
    # phone input:
    phone_input_xp = "//input[contains(@placeholder, '00-00000000') or contains(@aria-label,'Phone') or contains(@name,'phone')]"
    try:
        p = WebDriverWait(driver, SHORT_WAIT).until(EC.presence_of_element_located((By.XPATH, phone_input_xp)))
        p.clear()
        p.send_keys(account_data["phone"])
    except Exception:
        print("Phone input not found via common XPATH; skipping.")

    fill_by_placeholder(driver, "Enter Your Password", account_data["password"])  # if placeholder differs this may fail
    # many sites put password inputs with placeholder 'Password' - fallback:
    if not safe_find(driver, By.XPATH, "//input[@placeholder='Enter Your Password']", timeout=2):
        try:
            pw = driver.find_element(By.XPATH, "//input[@type='password' and (contains(@placeholder,'Password') or contains(@name,'password'))]")
            pw.clear()
            pw.send_keys(account_data["password"])
        except Exception:
            pass

    # confirm password
    try:
        cp = driver.find_element(By.XPATH, "//input[@type='password' and contains(@placeholder,'Confirm') or contains(@aria-label,'Confirm')]")
        cp.clear()
        cp.send_keys(account_data["password"])
    except Exception:
        # fallback: second password input
        try:
            pws = driver.find_elements(By.XPATH, "//input[@type='password']")
            if len(pws) >= 2:
                pws[1].clear()
                pws[1].send_keys(account_data["password"])
        except Exception:
            pass

    # Ensure terms checkbox if present in same flow (some flows re-check)
    try:
        # finally click 'Next'
        click_button_with_text(driver, "Next")
        return True
    except Exception:
        return False

def enter_email_verification_code(driver, code):
    try:
        otp_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[autocomplete='one-time-code']"))
        )
        otp_input.clear()
        otp_input.send_keys(code)
        print(f"OTP {code} entered successfully.")
        verify_btn = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Verify Code')]"))
        )
        verify_btn.click()
        print("Clicked Verify button.")
        # Check for success or error with minimal wait
        WebDriverWait(driver, 3).until(
            lambda d: "success" in d.page_source.lower() or "invalid" in d.page_source.lower() or "expired" in d.page_source.lower()
        )
        if "invalid" in driver.page_source.lower() or "expired" in driver.page_source.lower():
            print("OTP verification failed: Code invalid or expired.")
            return False
        print("OTP verification appears successful.")
        return True
    except Exception as e:
        print(f"Error entering OTP: {e}")
        return False


def fill_step2_agency_details(driver, data):
    fill_by_placeholder(driver, "Enter Agency Name", data["agency_name"])
    fill_by_placeholder(driver, "Enter Your Role in Agency", data["role"])
    fill_by_placeholder(driver, "Enter Your Agency Email Address", data["agency_email"])
    try:
        site = driver.find_element(By.XPATH, "//input[contains(@placeholder,'Enter Your Agency Website') or contains(@aria-label,'Website') or contains(@name,'website')]")
        site.clear()
        site.send_keys(data["website"])
    except Exception:
        pass
    fill_by_placeholder(driver, "Enter Your Agency Address", data["address"])
    # Region of operation: select by clicking labels or associated inputs
    for region in data.get("regions", []):
        xp_label = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{region.lower()}')]"
        xp_input = f"//input[contains(@id, 'region') or contains(@name, 'region') and following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{region.lower()}')]]"
        try:
            el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_label)))
            el.click()
        except Exception:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_input)))
                el.click()
            except Exception:
                print(f"Region option not found or clickable: {region}")
    click_button_with_text(driver, "Next")
    return True

def fill_step3_professional(driver, data):
    try:
        el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, "//select[contains(@name,'experience') or contains(@aria-label,'Experience')]")))
        for opt in el.find_elements(By.TAG_NAME, "option"):
            if data["experience"] in opt.text:
                opt.click()
                break
    except Exception:
        xp = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{data['experience'].lower()}')]/input"
        try:
            driver.find_element(By.XPATH, xp).click()
        except Exception:
            pass
    fill_by_placeholder(driver, "Enter an approximate number", str(data["num_students"]))
    fill_by_placeholder(driver, "Please enter your focus area", data["focus_area"] if data.get("focus_area") else "General")
    fill_by_placeholder(driver, "Please enter a number", str(data["success_metrics"]))
    for svc in data.get("services", []):
        xp_label = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{svc.lower()}')]"
        xp_input = f"//input[contains(@id, 'service') or contains(@name, 'service') and following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{svc.lower()}')]]"
        try:
            el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_label)))
            el.click()
        except Exception:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_input)))
                el.click()
            except Exception:
                print(f"Service option not found: {svc}")
    click_button_with_text(driver, "Next")
    return True

def fill_step4_verification_and_submit(driver, data):
    fill_by_placeholder(driver, "Enter your registration number", data.get("business_reg", "00"))
    for country in data.get("preferred_countries", []):
        xp_label = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{country.lower()}')]"
        xp_input = f"//input[contains(@id, 'country') or contains(@name, 'country') and following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{country.lower()}')]]"
        try:
            el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_label)))
            el.click()
        except Exception:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_input)))
                el.click()
            except Exception:
                print(f"Preferred country not found: {country}")
    for itype in data.get("institution_types", []):
        xp_label = f"//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{itype.lower()}')]"
        xp_input = f"//input[contains(@id, 'institution') or contains(@name, 'institution') and following-sibling::label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{itype.lower()}')]]"
        try:
            el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_label)))
            el.click()
        except Exception:
            try:
                el = WebDriverWait(driver, SHORT_WAIT).until(EC.element_to_be_clickable((By.XPATH, xp_input)))
                el.click()
            except Exception:
                print(f"Institution type not found: {itype}")
    try:
        file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
        if file_inputs:
            file_inputs[0].send_keys(TEST_FILE)
            if len(file_inputs) > 1:
                file_inputs[1].send_keys(TEST_FILE)
    except Exception as e:
        print("File upload failed:", e)
    click_button_with_text(driver, "Submit")
    return True

# ---------------- MAIN FLOW ----------------
def run_full_flow():
    account_data = {
        "first_name": "TestFirst",
        "last_name": "TestLast",
        "email": unique_local_part("nirmal.test"),
        "phone": "98" + str(random.randint(10000000, 99999999)),
        "password": "Test@12345"
    }
    agency_data = {
        "agency_name": "NK Agency",
        "role": "Manager",
        "agency_email": unique_local_part("agency.test"),
        "website": "https://google.com",
        "address": "Kathmandu",
        "regions": ["Nepal", "Bahrain"]
    }
    prof_data = {
        "experience": "2 years",
        "num_students": 1,
        "focus_area": "Undergraduate admissions",
        "success_metrics": 1,
        "services": ["Career Counseling", "Admission Applications"]
    }
    verify_data = {
        "business_reg": "00",
        "preferred_countries": ["Australia"],
        "institution_types": ["Universities", "Colleges"]
    }

    driver = setup_driver(headless=HEADLESS)
    os.makedirs("screenshots", exist_ok=True)
    try:
        driver.get(URL)
        WebDriverWait(driver, MID_WAIT).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(1)

        # 1) goto signup
        if not goto_signup_from_login(driver):
            print("Could not find Sign Up link/button automatically. Inspect and update selectors.")
            driver.save_screenshot("screenshots/no_signup.png")
            return False
        time.sleep(1)

        # 2) Terms page: check checkbox and Continue
        if not accept_terms_and_continue(driver):
            print("Could not accept terms or click Continue")
            driver.save_screenshot("screenshots/terms_fail.png")
            return False
        time.sleep(1)

        # 3) Step 1: fill account and submit
        fill_step1_account_and_submit(driver, account_data)
        # Wait to see if email verification screen appears
        WebDriverWait(driver, MID_WAIT).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(1)

        # Wait for verification UI presence (try to detect presence text)
        if "verification" in driver.page_source.lower() or "verification code" in driver.page_source.lower() or "verify" in driver.page_source.lower():
            print("Verification step detected, fetching code from email...")
            code = fetch_6_digit_code_from_gmail(TEST_EMAIL, TEST_EMAIL_APP_PASSWORD, timeout=180)
            if not code:
                print("Could not fetch verification code from email.")
                driver.save_screenshot("screenshots/no_code.png")
                return False
            print("Fetched code:", code)
            if not enter_email_verification_code(driver, code):
                print("Failed to enter code automatically.")
                driver.save_screenshot("screenshots/code_entry_fail.png")
                return False
        else:
            print("No email verification step detected — continuing.")

        time.sleep(2)
        # 4) Step 2: Agency details
        fill_step2_agency_details(driver, agency_data)
        time.sleep(2)
        # 5) Step 3: Professional Experience
        fill_step3_professional(driver, prof_data)
        time.sleep(2)
        # 6) Step 4: Verification and Preferences
        fill_step4_verification_and_submit(driver, verify_data)
        time.sleep(3)

        # Final check: success / dashboard loaded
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
import json
import os
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# -----------------------------------
# CONFIG
# -----------------------------------
URL = "https://tsec.gov.in/knowPRUrban.se"
YEAR = "2026"
ELECTION_FOR = "190"

OUT_DATA = "output/elections_2026_raw.json"
OUT_PROGRESS = "output/scrape_progress.json"

# -----------------------------------
# HELPERS
# -----------------------------------
def clean_int(text):
    try:
        return int(re.sub(r"[^\d]", "", text))
    except:
        return None

def extract_ward_metadata(text):
    text = " ".join(text.split())
    def grab(p):
        m = re.search(p, text, re.I)
        return m.group(1).strip() if m else None

    return {
        "ward_name": grab(r"WARD\s*Name\s*:\s*([^\s,]+)"),
        "reserved_for": grab(r"Reserved\s*for\s*:\s*([^,]+)"),
        "total_voters": clean_int(grab(r"Total\s+Voters[^\d]*:\s*([\d,]+)")),
        "total_valid_votes": clean_int(grab(r"Total\s+Vaild\s+Votes\s*:\s*([\d,]+)"))
                              or clean_int(grab(r"Total\s+Valid\s+Votes\s*:\s*([\d,]+)")),
        "rejected_votes": clean_int(grab(r"Rejected\s+Votes\s*:\s*([\d,]+)")),
        "nota_votes": clean_int(grab(r"NOTA\s+Votes\s*:\s*([\d,]+)"))
    }

# -----------------------------------
# SELENIUM SETUP
# -----------------------------------
def setup_driver(headless=False):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    driver = webdriver.Chrome(
        ChromeDriverManager().install(),
        options=options
    )
    return driver

# -----------------------------------
# CORE SCRAPER (NO REQUESTS)
# -----------------------------------
def scrape_results(driver, wait, district, ulb, ward):
    # Select ward
    Select(driver.find_element(By.ID, "ward")).select_by_value(ward["ward_id"])

    Select(driver.find_element(By.ID, "year")).select_by_value(YEAR)
    Select(driver.find_element(By.ID, "electionFor")).select_by_value(ELECTION_FOR)

    driver.find_element(By.ID, "submit").click()

    try:
        wait.until(EC.presence_of_element_located((By.ID, "GridView1")))
    except:
        return None

    soup = BeautifulSoup(driver.page_source, "html.parser")
    table = soup.find("table", id="GridView1")
    if not table:
        return None

    ward_meta = None
    candidates = []

    for r in table.find_all("tr"):
        tds = r.find_all("td")

        if len(tds) == 1 and "WARD" in tds[0].text.upper():
            ward_meta = extract_ward_metadata(tds[0].text)
            continue

        if len(tds) >= 4 and tds[0].text.strip().isdigit():
            status = tds[4].text if len(tds) > 4 else ""
            candidates.append({
                "candidate_no": tds[0].text.strip(),
                "candidate_name": tds[1].text.strip().upper(),
                "party": tds[2].text.strip().upper(),
                "votes": clean_int(tds[3].text),
                "elected": "ELECTED" in status.upper()
            })

    if not ward_meta or not candidates:
        return None

    return {
        "district_id": district["district_id"],
        "district_name": district["district_name"],
        "ulb_id": ulb["ulb_id"],
        "ulb_name": ulb["ulb_name"],
        "ward_id": ward["ward_id"],
        "ward_name": ward_meta["ward_name"],
        "reserved_for": ward_meta["reserved_for"],
        "total_voters": ward_meta["total_voters"],
        "total_valid_votes": ward_meta["total_valid_votes"],
        "rejected_votes": ward_meta["rejected_votes"],
        "nota_votes": ward_meta["nota_votes"],
        "year": YEAR,
        "electionFor": ELECTION_FOR,
        "candidates": candidates
    }

# -----------------------------------
# MAIN LOOP WITH PROGRESS
# -----------------------------------
def main(districts, ulbs, wards):
    os.makedirs("output", exist_ok=True)

    results = json.load(open(OUT_DATA)) if os.path.exists(OUT_DATA) else []
    completed = set(json.load(open(OUT_PROGRESS))) if os.path.exists(OUT_PROGRESS) else set()

    driver = setup_driver(headless=False)
    wait = WebDriverWait(driver, 25)
    driver.get(URL)

    wait.until(EC.presence_of_element_located((By.ID, "district")))

    for d in districts:
        Select(driver.find_element(By.ID, "district")).select_by_value(d["district_id"])
        time.sleep(1)

        for u in [x for x in ulbs if x["district_id"] == d["district_id"]]:
            Select(driver.find_element(By.ID, "ulb")).select_by_value(u["ulb_id"])
            time.sleep(1)

            for w in [x for x in wards if x["ulb_id"] == u["ulb_id"]]:
                key = f"{d['district_id']}|{u['ulb_id']}|{w['ward_id']}"

                if key in completed:
                    print("SKIP", key)
                    continue

                print("SCRAPING", key)

                try:
                    rec = scrape_results(driver, wait, d, u, w)
                except Exception as e:
                    print("ERROR", key, e)
                    time.sleep(5)
                    continue

                if rec:
                    results.append(rec)
                    completed.add(key)

                    json.dump(results, open(OUT_DATA, "w", encoding="utf-8"), indent=2)
                    json.dump(list(completed), open(OUT_PROGRESS, "w"), indent=2)

                    print("SAVED", key)

                time.sleep(2)

    driver.quit()
    print("DONE")

# -----------------------------------
# ENTRY
# -----------------------------------
if __name__ == "__main__":
    districts = json.load(open("output/districts.json"))
    ulbs = json.load(open("output/ulbs.json"))
    wards = json.load(open("output/wards.json"))

    main(districts, ulbs, wards)

import time, re, random, urllib.parse, logging
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import usaddress

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_REGEX = re.compile(r'(\+?\d[\d\s\-\(\)]{7,})')

def find_emails(html):
    raw = set(EMAIL_REGEX.findall(html or ""))
    blacklist = {"sentry.io", "example.com", "test.com", "google.com", "facebook.com"}
    return [e for e in raw if e.split("@")[1] not in blacklist]

def extract_phone(driver):
    selectors = ['button[data-item-id^="phone"]', '//button[contains(@aria-label, "Call")]', '//a[contains(@href, "tel:")]']
    for sel in selectors:
        try:
            els = driver.find_elements(By.XPATH, sel) if sel.startswith('//') else driver.find_elements(By.CSS_SELECTOR, sel)
            for el in els:
                text = el.get_attribute("href") if el.tag_name == 'a' else (el.text or el.get_attribute("aria-label"))
                if text:
                    m = PHONE_REGEX.search(text)
                    if m: return m.group(1).strip()
        except: pass
    return ""

def collect_gmaps_links(general_search_term, categories, zipcodes, scroll_pause, max_scrolls, headless_mode, driver_builder, progress_ph, status_ph):
    collected = []
    driver = None
    try:
        driver = driver_builder(headless_mode)
        queries = []
        for cat in (categories if categories else [""]):
            for zipc in zipcodes:
                parts = [p for p in [general_search_term, cat, zipc] if p]
                if parts: queries.append((" ".join(parts), zipc))
        
        seen = set()
        for idx, (query, zipc) in enumerate(queries):
            status_ph.info(f"🔗 Searching '{query}' ({idx+1}/{len(queries)})...")
            url = f"https://www.google.com/maps/search/{urllib.parse.quote(query)}"
            driver.get(url)
            time.sleep(random.uniform(3, 5))
            
            try:
                feed = WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.XPATH, '//div[@role="feed"]')))
            except TimeoutException:
                continue
            
            for scroll in range(max_scrolls):
                driver.execute_script("arguments[0].scrollBy(0, 5000);", feed)
                time.sleep(scroll_pause)
                cards = driver.find_elements(By.CSS_SELECTOR, 'a.hfpxzc')
                for card in cards:
                    href = card.get_attribute("href")
                    if href and "/maps/place/" in href and href not in seen:
                        seen.add(href)
                        collected.append((href, query, zipc))
                progress_ph.progress((idx + (scroll+1)/max_scrolls) / len(queries) * 0.5)
        
        status_ph.success(f"✅ Collected {len(collected)} links")
        return collected
    finally:
        if driver: driver.quit()

def scrape_business(url, query, zipc, timeout, headless, driver_builder):
    driver = None
    try:
        driver = driver_builder(headless)
        driver.get(url)
        time.sleep(random.uniform(3, 6))
        
        name = driver.find_element(By.CSS_SELECTOR, 'h1.DUwDvf').text.strip() if driver.find_elements(By.CSS_SELECTOR, 'h1.DUwDvf') else ""
        address = driver.find_element(By.CSS_SELECTOR, 'button[data-item-id="address"]').text.strip() if driver.find_elements(By.CSS_SELECTOR, 'button[data-item-id="address"]') else ""
        phone = extract_phone(driver)
        
        website_els = driver.find_elements(By.CSS_SELECTOR, 'a[data-item-id="authority"]')
        website = website_els[0].get_attribute("href") if website_els else ""
        
        city = state = ""
        if address:
            try:
                parsed, _ = usaddress.tag(address)
                city = parsed.get("PlaceName", "")
                state = parsed.get("StateName", "")
            except: pass
        
        email = ""
        if website:
            try:
                driver.get(website)
                time.sleep(3)
                emails = find_emails(driver.page_source)
                if emails: email = emails[0]
            except: pass
        
        rating = driver.find_element(By.CSS_SELECTOR, 'div.fontDisplayLarge').text.split()[0] if driver.find_elements(By.CSS_SELECTOR, 'div.fontDisplayLarge') else ""
        
        return {
            "Name": name, "Address": address, "City": city, "State": state, "Phone": phone,
            "Website": website, "Final Email": email, "Maps URL": url, "Rating": rating,
            "Search Query": query, "Zipcode": zipc.split()[0]
        }
    except Exception as e:
        logging.error(f"Error scraping {url}: {e}")
        return {"Name": "Error", "Maps URL": url, "Search Query": query}
    finally:
        if driver: driver.quit()

def scrape_selected_range(links, timeout, headless, workers, driver_builder, progress_ph, status_ph):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    results = []
    status_ph.info(f"🔍 Scraping {len(links)} businesses...")
    
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(scrape_business, url, query, zipc, timeout, headless, driver_builder) for url, query, zipc in links]
        for idx, fut in enumerate(as_completed(futures)):
            results.append(fut.result())
            progress_ph.progress(0.5 + (idx+1)/len(links) * 0.5)
            status_ph.info(f"🔍 Scraped {idx+1}/{len(links)} businesses...")
    
    status_ph.success(f"✅ Scraped {len(results)} businesses")
    return results

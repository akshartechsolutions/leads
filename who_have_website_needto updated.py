
import os
import re
import time
import requests
import pandas as pd
import phonenumbers

from bs4 import BeautifulSoup
from dotenv import load_dotenv
from datetime import datetime, timezone
from urllib.parse import urlparse, urljoin

# ==================================================
# CONFIGURATION
# ==================================================

load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in .env file")

API_URL = "https://places.googleapis.com/v1/places:searchText"

OUTPUT_DIR = "output"

PAGE_SIZE = 20
MAX_GOOGLE_PAGES = 3
MAX_WEBSITE_PAGES = 5

REQUEST_TIMEOUT = 15
DEFAULT_PHONE_REGION = "IN"

os.makedirs(OUTPUT_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; BusinessResearchBot/1.0)"
    )
}

# ==================================================
# SEARCH SETTINGS
# ==================================================

SEARCHES = [
    {
        "keyword": "Mental health service",
        "location": "Bandra West, Mumbai, Maharashtra 400050"
    },
    
]

# ==================================================
# GOOGLE PLACES SEARCH
# ==================================================

def search_places(keyword, location):

    query = f"{keyword} in {location}"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "places.id,"
            "places.displayName,"
            "places.formattedAddress,"
            "places.nationalPhoneNumber,"
            "places.internationalPhoneNumber,"
            "places.websiteUri,"
            "places.rating,"
            "places.userRatingCount,"
            "places.googleMapsUri,"
            "places.primaryType,"
            "nextPageToken"
        )
    }

    all_places = []
    page_token = None

    for page in range(MAX_GOOGLE_PAGES):

        payload = {
            "textQuery": query,
            "pageSize": PAGE_SIZE
        }

        if page_token:
            payload["pageToken"] = page_token

        try:

            response = requests.post(
                API_URL,
                headers=headers,
                json=payload,
                timeout=30
            )

            if response.status_code != 200:

                print("Google API Error:", response.status_code)
                print(response.text)
                break

            data = response.json()

            places = data.get("places", [])

            all_places.extend(places)

            print(
                f"Page {page + 1}: {len(places)} businesses"
            )

            page_token = data.get("nextPageToken")

            if not page_token:
                break

            time.sleep(2)

        except requests.exceptions.RequestException as e:

            print("Google request error:", e)
            break

    return all_places


# ==================================================
# PHONE NUMBER EXTRACTION
# ==================================================

def extract_phone_numbers(text):

    mobile_numbers = set()
    landline_numbers = set()
    uncertain_numbers = set()

    if not text:
        return mobile_numbers, landline_numbers, uncertain_numbers

    try:

        matches = phonenumbers.PhoneNumberMatcher(
            str(text),
            DEFAULT_PHONE_REGION
        )

        for match in matches:

            number = match.number

            if not phonenumbers.is_valid_number(number):
                continue

            formatted = phonenumbers.format_number(
                number,
                phonenumbers.PhoneNumberFormat.INTERNATIONAL
            )

            number_type = phonenumbers.number_type(number)

            if number_type == phonenumbers.PhoneNumberType.MOBILE:

                mobile_numbers.add(formatted)

            elif number_type == phonenumbers.PhoneNumberType.FIXED_LINE:

                landline_numbers.add(formatted)

            else:

                uncertain_numbers.add(formatted)

    except Exception as e:

        print("Phone extraction error:", e)

    return mobile_numbers, landline_numbers, uncertain_numbers


# ==================================================
# WEBSITE EMAIL AND PHONE DISCOVERY
# ==================================================

EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
)

CONTACT_KEYWORDS = [
    "contact",
    "about",
    "reach",
    "support",
    "location"
]


def normalize_website(url):

    if not url:
        return ""

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    return url


def scan_website(website):

    emails = set()
    mobile_numbers = set()
    landline_numbers = set()
    uncertain_numbers = set()
    visited_urls = set()

    result = {
        "Website": website,
        "Website Status": "Not checked",
        "Email": "",
        "Mobile Numbers": "",
        "Landline Numbers": "",
        "Unclassified Numbers": "",
        "SSL": "Unknown",
        "Mobile Friendly": "Unknown",
        "SEO Title": "",
        "Meta Description": "",
        "H1 Heading": "",
        "Technologies": "",
        "Contact Pages": "",
        "Website Pages Scanned": 0
    }

    if not website:
        result["Website Status"] = "No website"
        return result

    website = normalize_website(website)

    try:

        response = requests.get(
            website,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True
        )

        response.raise_for_status()

        result["Website Status"] = "Online"

        final_url = response.url
        result["Website"] = final_url

        parsed = urlparse(final_url)

        base_domain = parsed.netloc.lower()

        # SSL check
        if parsed.scheme == "https":
            result["SSL"] = "Valid connection"
        else:
            result["SSL"] = "Not using HTTPS"

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        # Detect website technologies
        html = response.text.lower()

        technologies = set()

        if "wp-content" in html or "wp-includes" in html:
            technologies.add("WordPress")

        if "shopify" in html:
            technologies.add("Shopify")

        if "wix.com" in html:
            technologies.add("Wix")

        if "squarespace" in html:
            technologies.add("Squarespace")

        if "drupal" in html:
            technologies.add("Drupal")

        if "joomla" in html:
            technologies.add("Joomla")

        if "react" in html:
            technologies.add("React")

        if "next.js" in html or "__next" in html:
            technologies.add("Next.js")

        if "laravel" in html:
            technologies.add("Laravel")

        if ".php" in html or "php" in response.headers.get(
            "Server", ""
        ).lower():
            technologies.add("PHP")

        result["Technologies"] = ", ".join(
            sorted(technologies)
        )

        # Mobile responsive check
        viewport = soup.find(
            "meta",
            attrs={"name": re.compile("^viewport$", re.I)}
        )

        result["Mobile Friendly"] = (
            "Yes" if viewport else "No viewport detected"
        )

        # SEO title
        if soup.title:
            result["SEO Title"] = soup.title.get_text(
                strip=True
            )

        # Meta description
        description = soup.find(
            "meta",
            attrs={"name": re.compile("^description$", re.I)}
        )

        if description:
            result["Meta Description"] = description.get(
                "content", ""
            )

        # H1
        h1 = soup.find("h1")

        if h1:
            result["H1 Heading"] = h1.get_text(
                strip=True
            )

        # Pages to scan
        queue = [final_url]

        for link in soup.find_all("a", href=True):

            href = urljoin(final_url, link["href"])

            parsed_link = urlparse(href)

            if parsed_link.netloc.lower() != base_domain:
                continue

            if any(
                keyword in href.lower()
                for keyword in CONTACT_KEYWORDS
            ):

                queue.append(href)

        queue = list(dict.fromkeys(queue))[
            :MAX_WEBSITE_PAGES
        ]

        # Scan homepage and contact-related pages
        for page_url in queue:

            if page_url in visited_urls:
                continue

            visited_urls.add(page_url)

            try:

                page_response = requests.get(
                    page_url,
                    headers=HEADERS,
                    timeout=REQUEST_TIMEOUT
                )

                page_response.raise_for_status()

                page_soup = BeautifulSoup(
                    page_response.text,
                    "html.parser"
                )

                result["Website Pages Scanned"] += 1

                # Extract visible text
                text_content = page_soup.get_text(
                    " ",
                    strip=True
                )

                # Extract email addresses
                found_emails = EMAIL_PATTERN.findall(
                    page_response.text
                )

                for email in found_emails:

                    email = email.lower().strip()

                    if not any(
                        email.endswith(ext)
                        for ext in [
                            ".png", ".jpg", ".jpeg",
                            ".webp", ".svg"
                        ]
                    ):
                        emails.add(email)

                # Extract mailto links
                for link in page_soup.find_all(
                    "a",
                    href=True
                ):

                    href = link["href"]

                    if href.lower().startswith("mailto:"):

                        email = href[7:].split("?")[0]

                        if EMAIL_PATTERN.fullmatch(email):
                            emails.add(email.lower())

                # Extract phone numbers from text
                m, l, u = extract_phone_numbers(
                    text_content
                )

                mobile_numbers.update(m)
                landline_numbers.update(l)
                uncertain_numbers.update(u)

                # Extract tel links
                for link in page_soup.find_all(
                    "a",
                    href=True
                ):

                    href = link["href"]

                    if href.lower().startswith("tel:"):

                        phone_text = href[4:]

                        m, l, u = extract_phone_numbers(
                            phone_text
                        )

                        mobile_numbers.update(m)
                        landline_numbers.update(l)
                        uncertain_numbers.update(u)

                time.sleep(0.3)

            except requests.exceptions.RequestException:
                continue

        result["Email"] = ", ".join(sorted(emails))

        result["Mobile Numbers"] = ", ".join(
            sorted(mobile_numbers)
        )

        result["Landline Numbers"] = ", ".join(
            sorted(landline_numbers)
        )

        result["Unclassified Numbers"] = ", ".join(
            sorted(uncertain_numbers)
        )

        result["Contact Pages"] = ", ".join(
            visited_urls
        )

    except requests.exceptions.SSLError:

        result["Website Status"] = "SSL Error"
        result["SSL"] = "Certificate error"

    except requests.exceptions.RequestException as e:

        result["Website Status"] = "Unreachable"
        print("Website error:", website, e)

    except Exception as e:

        result["Website Status"] = "Analysis error"
        print("Analysis error:", website, e)

    return result


# ==================================================
# DOMAIN AGE USING RDAP
# ==================================================

def get_domain_age(website):

    if not website:
        return "", "", "No website"

    try:

        domain = urlparse(
            normalize_website(website)
        ).hostname

        if not domain:
            return "", "", "Invalid domain"

        domain = domain.lower().split(":")[0]

        # RDAP lookup
        response = requests.get(
            f"https://rdap.org/domain/{domain}",
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code != 200:
            return "", "", "RDAP unavailable"

        data = response.json()

        registration_date = ""

        for event in data.get("events", []):

            if event.get("eventAction") in [
                "registration",
                "registered"
            ]:

                registration_date = event.get(
                    "eventDate", ""
                )

                break

        if not registration_date:

            return "", "", "Registration date unavailable"

        registered = datetime.fromisoformat(
            registration_date.replace("Z", "+00:00")
        )

        if registered.tzinfo is None:
            registered = registered.replace(
                tzinfo=timezone.utc
            )

        now = datetime.now(timezone.utc)

        age_days = (now - registered).days

        age_years = round(age_days / 365.25, 1)

        return (
            registration_date,
            age_years,
            "Available"
        )

    except Exception as e:

        print("RDAP error:", website, e)

        return "", "", "Lookup failed"


# ==================================================
# BUSINESS LEAD SCORING
# ==================================================

def calculate_lead_score(row):

    score = 0

    if row.get("Phone"):
        score += 15

    if row.get("Mobile Numbers"):
        score += 20

    if row.get("Email"):
        score += 20

    if row.get("Website"):
        score += 10

    if row.get("SSL") == "Not using HTTPS":
        score += 10

    if row.get("Mobile Friendly") == "No viewport detected":
        score += 10

    if row.get("SEO Title") == "":
        score += 5

    if row.get("Meta Description") == "":
        score += 5

    try:

        rating = float(row.get("Rating", 0))

        if rating >= 4:
            score += 5

    except (ValueError, TypeError):
        pass

    return min(score, 100)


def get_opportunity(score):

    if score >= 65:
        return "High"

    elif score >= 40:
        return "Medium"

    return "Low"


# ==================================================
# CONVERT GOOGLE RESULT TO LEAD
# ==================================================

def convert_to_lead(place, keyword, location):

    name = place.get(
        "displayName", {}
    ).get("text", "")

    return {

        "Business Name": name,

        "Search Keyword": keyword,

        "Search Location": location,

        "Address": place.get(
            "formattedAddress", ""
        ),

        "Phone": place.get(
            "nationalPhoneNumber", ""
        ),

        "International Phone": place.get(
            "internationalPhoneNumber", ""
        ),

        "Website": place.get(
            "websiteUri", ""
        ),

        "Google Maps": place.get(
            "googleMapsUri", ""
        ),

        "Rating": place.get(
            "rating", ""
        ),

        "Reviews": place.get(
            "userRatingCount", ""
        ),

        "Business Type": place.get(
            "primaryType", ""
        ),

        "Place ID": place.get(
            "id", ""
        )
    }


# ==================================================
# MAIN PROGRAM
# ==================================================

def main():

    all_leads = []

    print("\n========================================")
    print(" AKSHAR BUSINESS INTELLIGENCE SYSTEM")
    print("========================================\n")

    # ----------------------------------------------
    # STEP 1: SEARCH BUSINESSES
    # ----------------------------------------------

    for search in SEARCHES:

        keyword = search["keyword"]
        location = search["location"]

        print(
            f"\nSearching: {keyword} | {location}"
        )

        places = search_places(
            keyword,
            location
        )

        print(
            f"Total found: {len(places)}"
        )

        for place in places:

            lead = convert_to_lead(
                place,
                keyword,
                location
            )

            all_leads.append(lead)

        time.sleep(1)

    if not all_leads:

        print("\nNo businesses found.")
        return

    # ----------------------------------------------
    # STEP 2: REMOVE DUPLICATES
    # ----------------------------------------------

    df = pd.DataFrame(all_leads)

    df.drop_duplicates(
        subset=["Place ID"],
        inplace=True
    )

    print("\nUnique businesses:", len(df))

    # ----------------------------------------------
    # STEP 3: WEBSITE ANALYSIS
    # ----------------------------------------------

    website_results = []

    for index, row in df.iterrows():

        website = row["Website"]

        print("\n----------------------------------")
        print("Business:", row["Business Name"])
        print("Website:", website)
        print("----------------------------------")

        if website:

            website_data = scan_website(
                website
            )

            # Domain registration information
            registered, age, rdap_status = (
                get_domain_age(website)
            )

            website_data["Domain Registration Date"] = (
                registered
            )

            website_data["Domain Age (Years)"] = age

            website_data["RDAP Status"] = rdap_status

        else:

            website_data = {
                "Website Status": "No website",
                "Email": "",
                "Mobile Numbers": "",
                "Landline Numbers": "",
                "Unclassified Numbers": "",
                "SSL": "Unknown",
                "Mobile Friendly": "Unknown",
                "SEO Title": "",
                "Meta Description": "",
                "H1 Heading": "",
                "Technologies": "",
                "Contact Pages": "",
                "Website Pages Scanned": 0,
                "Domain Registration Date": "",
                "Domain Age (Years)": "",
                "RDAP Status": "No website"
            }

        website_results.append(website_data)

        print("Email:", website_data["Email"])
        print("Mobile:", website_data["Mobile Numbers"])
        print("Landline:", website_data["Landline Numbers"])
        print("Domain age:", website_data["Domain Age (Years)"])

        time.sleep(1)

    # ----------------------------------------------
    # STEP 4: MERGE DATA
    # ----------------------------------------------

    website_df = pd.DataFrame(website_results)

    df.reset_index(drop=True, inplace=True)

    final_df = pd.concat(
        [df, website_df],
        axis=1
    )

    # ----------------------------------------------
    # STEP 5: PHONE CLASSIFICATION
    # ----------------------------------------------

    def classify_google_phone(phone):

        mobile, landline, uncertain = (
            extract_phone_numbers(phone)
        )

        return (
            ", ".join(sorted(mobile)),
            ", ".join(sorted(landline)),
            ", ".join(sorted(uncertain))
        )

    classifications = final_df["Phone"].apply(
        classify_google_phone
    )

    final_df["Google Mobile"] = classifications.apply(
        lambda x: x[0]
    )

    final_df["Google Landline"] = classifications.apply(
        lambda x: x[1]
    )

    final_df["Google Unclassified Phone"] = (
        classifications.apply(lambda x: x[2])
    )

    # ----------------------------------------------
    # STEP 6: LEAD SCORING
    # ----------------------------------------------

    final_df["Lead Score"] = final_df.apply(
        calculate_lead_score,
        axis=1
    )

    final_df["Redesign Opportunity"] = (
        final_df["Lead Score"].apply(get_opportunity)
    )

    final_df.sort_values(
        by="Lead Score",
        ascending=False,
        inplace=True
    )

    # ----------------------------------------------
    # STEP 7: EXPORT EXCEL
    # ----------------------------------------------

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    filename = (
        f"{OUTPUT_DIR}/business_leads_{timestamp}.xlsx"
    )

    final_df.to_excel(
        filename,
        index=False,
        engine="openpyxl"
    )

    # ----------------------------------------------
    # SUMMARY
    # ----------------------------------------------

    print("\n========================================")
    print("           FINAL REPORT")
    print("========================================")

    print("Total businesses:", len(final_df))

    print(
        "Businesses with websites:",
        final_df["Website"].ne("").sum()
    )

    print(
        "Businesses with emails:",
        final_df["Email"].ne("").sum()
    )

    print(
        "Businesses with mobile numbers:",
        final_df["Mobile Numbers"].ne("").sum()
    )

    print(
        "Businesses with landlines:",
        final_df["Landline Numbers"].ne("").sum()
    )

    print(
        "High opportunities:",
        (final_df["Redesign Opportunity"] == "High").sum()
    )

    print("\nExcel file created:", filename)

    print("========================================\n")


# ==================================================
# RUN
# ==================================================

if __name__ == "__main__":
    main()

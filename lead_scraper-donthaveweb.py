import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv
from datetime import datetime

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    raise ValueError(
        "GOOGLE_API_KEY not found. Please create a .env file."
    )

API_URL = "https://places.googleapis.com/v1/places:searchText"

# --------------------------------------------------
# SEARCH SETTINGS
# --------------------------------------------------

SEARCHES = [
    {
        "keyword": "Manufacturer",
        "location": "Vasai-Virar, Maharashtra"
    },
     
     {
            "keyword": "Chemical Manufacturer",
            "location": "vapi, Gujarat" 
        },
    
    
]

# --------------------------------------------------
# GOOGLE PLACES SEARCH
# --------------------------------------------------

def search_places(keyword, location):

    query = f"{keyword} in {location}"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,

        # Fields we want from Google
        "X-Goog-FieldMask": (
            "places.id,"
            "places.displayName,"
            "places.formattedAddress,"
            "places.location,"
            "places.nationalPhoneNumber,"
            "places.internationalPhoneNumber,"
            "places.websiteUri,"
            "places.rating,"
            "places.userRatingCount,"
            "places.googleMapsUri,"
            "places.primaryType"
        )
    }

    payload = {
        "textQuery": query,
        "pageSize": 50
    }

    try:

        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code != 200:

            print("\nGoogle API Error:")
            print(response.status_code)
            print(response.text)

            return []

        data = response.json()

        return data.get("places", [])

    except requests.exceptions.RequestException as e:

        print("Request error:", e)

        return []


# --------------------------------------------------
# CONVERT GOOGLE RESULT TO LEAD
# --------------------------------------------------

def convert_to_lead(place, keyword, location):

    display_name = place.get("displayName", {})
    name = display_name.get("text", "")

    lead = {

        "Business Name": name,

        "Search Keyword": keyword,

        "Search Location": location,

        "Address": place.get(
            "formattedAddress",
            ""
        ),

        "Phone": place.get(
            "nationalPhoneNumber",
            ""
        ),

        "International Phone": place.get(
            "internationalPhoneNumber",
            ""
        ),

        "Website": place.get(
            "websiteUri",
            ""
        ),

        "Google Maps": place.get(
            "googleMapsUri",
            ""
        ),

        "Rating": place.get(
            "rating",
            ""
        ),

        "Reviews": place.get(
            "userRatingCount",
            ""
        ),

        "Business Type": place.get(
            "primaryType",
            ""
        ),

        "Place ID": place.get(
            "id",
            ""
        )
    }

    return lead


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    all_leads = []

    print("\n===================================")
    print(" GOOGLE BUSINESS LEAD SCRAPER")
    print("===================================\n")

    for search in SEARCHES:

        keyword = search["keyword"]
        location = search["location"]

        print(
            f"Searching: {keyword} | {location}"
        )

        places = search_places(
            keyword,
            location
        )

        print(
            f"Found {len(places)} businesses"
        )

        for place in places:

            lead = convert_to_lead(
                place,
                keyword,
                location
            )

            # FILTER: Only add businesses WITHOUT websites
            if not lead["Website"] or str(lead["Website"]).strip() == "":
                all_leads.append(lead)
            else:
                # Optional: Print skipped businesses with websites
                print(f"   ⊘ Skipped (has website): {lead['Business Name']}")

        # Small delay between requests
        time.sleep(1)

    # --------------------------------------------------
    # REMOVE DUPLICATES
    # --------------------------------------------------

    df = pd.DataFrame(all_leads)

    if df.empty:

        print("\n✓ All businesses found have websites! No leads to save.")

        return

    df.drop_duplicates(
        subset=["Place ID"],
        inplace=True
    )

    # --------------------------------------------------
    # ADD LEAD QUALITY FIELDS
    # --------------------------------------------------

    df["Has Phone"] = df["Phone"].apply(
        lambda x: "Yes" if str(x).strip() else "No"
    )

    df["Lead Score"] = df.apply(
        calculate_lead_score,
        axis=1
    )

    # Sort best leads first (by rating and reviews)
    df.sort_values(
        by=["Rating", "Reviews", "Lead Score"],
        ascending=[False, False, False],
        inplace=True
    )

    # --------------------------------------------------
    # EXPORT NO-WEBSITE BUSINESSES
    # --------------------------------------------------

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Export ONLY businesses WITHOUT websites (your target leads!)
    filename_no_web = f"🎯_NO_WEBSITE_LEADS_{timestamp}.xlsx"
    df.to_excel(
        filename_no_web,
        index=False
    )

    # Print report
    print_no_website_report(df)

    print("\n" + "="*70)
    print(" ✓ EXPORT COMPLETE")
    print("="*70)
    print(f"Found {len(df)} businesses WITHOUT websites")
    print(f"Saved to: {filename_no_web}")
    print("="*70 + "\n")


# --------------------------------------------------
# PRINT NO-WEBSITE BUSINESSES REPORT
# --------------------------------------------------

def print_no_website_report(df_no_website):
    """Print a detailed report of businesses without websites"""
    
    if df_no_website.empty:
        print("\n✓ All businesses have websites!")
        return
    
    print("\n" + "="*70)
    print(" 🎯 BUSINESSES WITHOUT WEBSITES - YOUR TARGET LEADS!")
    print("="*70)
    
    for idx, (_, row) in enumerate(df_no_website.iterrows(), 1):
        rating_display = f"{row['Rating']} ⭐" if row['Rating'] else "No rating"
        reviews_display = f"{int(row['Reviews'])} reviews" if row['Reviews'] else "0 reviews"
        
        print(f"\n#{idx} | {row['Business Name']}")
        print(f"    📍 {row['Address']}")
        print(f"    📞 {row['Phone']}")
        print(f"    ⭐ {rating_display} | {reviews_display}")
        print(f"    🗺️  {row['Google Maps']}")
    
    print("\n" + "="*70)
    print(f"Total No-Website Businesses: {len(df_no_website)}")
    print("="*70 + "\n")



# --------------------------------------------------
# LEAD SCORING
# --------------------------------------------------

def calculate_lead_score(row):

    score = 0

    # Phone available
    if row["Has Phone"] == "Yes":
        score += 40  # Increased since website is always empty

    # Rating
    try:

        rating = float(row["Rating"])

        if rating >= 4.5:
            score += 30

        elif rating >= 4.0:
            score += 20

        elif rating >= 3.5:
            score += 10

    except:

        pass

    # Reviews
    try:

        reviews = int(row["Reviews"])

        if reviews >= 100:
            score += 20

        elif reviews >= 50:
            score += 15

        elif reviews >= 10:
            score += 10

    except:

        pass

    return score


# --------------------------------------------------
# RUN
# --------------------------------------------------

if __name__ == "__main__":
    main()
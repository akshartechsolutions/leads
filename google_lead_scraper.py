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
           "keyword": "Mental health service",
           "location": "maharashtra India" 
       },
        {
               "keyword": "Mental health service",
               "location": "gujarat India" 
           },
       {
                      "keyword": "Mental health service",
                      "location": "Bangalore India" 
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

            all_leads.append(lead)

        # Small delay between requests
        time.sleep(1)

    # --------------------------------------------------
    # REMOVE DUPLICATES
    # --------------------------------------------------

    df = pd.DataFrame(all_leads)

    if df.empty:

        print("\nNo leads found.")

        return

    df.drop_duplicates(
        subset=["Place ID"],
        inplace=True
    )

    # --------------------------------------------------
    # ADD LEAD QUALITY FIELDS
    # --------------------------------------------------

    df["Has Website"] = df["Website"].apply(
        lambda x: "Yes" if str(x).strip() else "No"
    )

    df["Has Phone"] = df["Phone"].apply(
        lambda x: "Yes" if str(x).strip() else "No"
    )

    df["Lead Score"] = df.apply(
        calculate_lead_score,
        axis=1
    )

    # Sort best leads first
    df.sort_values(
        by="Lead Score",
        ascending=False,
        inplace=True
    )

    # --------------------------------------------------
    # EXPORT
    # --------------------------------------------------

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"google_business_leads_{timestamp}.xlsx"

    df.to_excel(
        filename,
        index=False
    )

    print("\n===================================")
    print(f"Total unique leads: {len(df)}")
    print(f"Excel created: {filename}")
    print("===================================\n")


# --------------------------------------------------
# LEAD SCORING
# --------------------------------------------------

def calculate_lead_score(row):

    score = 0

    # Phone available
    if row["Has Phone"] == "Yes":
        score += 30

    # Website available
    if row["Has Website"] == "Yes":
        score += 20

    # Rating
    try:

        rating = float(row["Rating"])

        if rating >= 4.5:
            score += 20

        elif rating >= 4.0:
            score += 15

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
import json
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
import feedparser

# 1. Gratis RSS-källor (inklusive Google News-sök för Sportbladet & Expressen)
RSS_FEEDS = {
    "Fotbollskanalen": "https://www.fotbollskanalen.se/rss/allsvenskan/",
    "FotbollDirekt": "https://fotbolldirekt.se/feed",
    "Sportbladet": "https://news.google.com/rss/search?q=allsvenskan+avsl%C3%B6jar+OR+silly+OR+klar+site:aftonbladet.se&hl=sv&gl=SE&ceid=SE:sv",
    "Expressen": "https://news.google.com/rss/search?q=allsvenskan+avsl%C3%B6jar+OR+silly+OR+klar+site:expressen.se&hl=sv&gl=SE&ceid=SE:sv"
}

# 2. Nyckelord för att filtrera fram Silly Season-artiklar
SILLY_KEYWORDS = [
    "silly", "klar för", "officiellt", "lämnar", "värvar", "ryktas", 
    "bud", "förhandlar", "övergång", "kontrakt", "avslöjar", "uppges", 
    "läkarundersök", "lånas ut", "lånar", "överens"
]

# 3. Nyckelord för status-etiketter
STATUS_DONE = ["officiellt", "klar för", "presenterad", "skriver på", "lämnar", "klart:"]
STATUS_BID = ["bud", "förhandlar", "överens", "läkarundersök", "nära"]

# 4. Allsvenska lag och smeknamn
TEAMS = {
    "AIK": ["aik", "gnaget"],
    "BK Häcken": ["häcken", "bk häcken"],
    "Djurgården": ["djurgården", "dif", "blåränderna"],
    "GAIS": ["gais"],
    "Halmstads BK": ["halmstad", "halmstads bk", "hbk"],
    "Hammarby": ["hammarby", "bajen"],
    "IF Brommapojkarna": ["brommapojkarna", "bp"],
    "IF Elfsborg": ["elfsborg", "if elfsborg"],
    "IFK Göteborg": ["ifk göteborg", "blåvitt"],
    "IFK Norrköping": ["ifk norrköping", "peking"],
    "IK Sirius": ["sirius", "ik sirius"],
    "Kalmar FF": ["kalmar ff", "kff"],
    "Malmö FF": ["malmö ff", "mff"],
    "Mjällby AIF": ["mjällby", "maif"],
    "Västerås SK": ["västerås sk", "vsk"],
    "Östers IF": ["öster", "östers if"]
}

def detect_teams(text):
    text_lower = text.lower()
    matched = []
    for team, aliases in TEAMS.items():
        if any(re.search(rf'\b{re.escape(alias)}\b', text_lower) for alias in aliases):
            matched.append(team)
    return matched if matched else ["Allsvenskan"]

def detect_status(text):
    text_lower = text.lower()
    if any(kw in text_lower for kw in STATUS_DONE):
        return "DONE"
    if any(kw in text_lower for kw in STATUS_BID):
        return "BID"
    return "RUMOR"

def clean_title(title, source):
    # Google News lägger ofta till " - Aftonbladet" i slutet av rubriken
    if source in ["Sportbladet", "Expressen"] and " - " in title:
        return title.rsplit(" - ", 1)[0].strip()
    return title.strip()

def format_date(published_str):
    try:
        dt = parsedate_to_datetime(published_str)
        return dt.strftime("%Y-%m-%d %H:%M"), dt.timestamp()
    except Exception:
        now = datetime.now()
        return now.strftime("%Y-%m-%d %H:%M"), now.timestamp()

def main():
    # Läs in befintlig data om den finns för att bygga historik
    existing_items = {}
    try:
        with open("silly.json", "r", encoding="utf-8") as f:
            old_data = json.load(f)
            for item in old_data.get("items", []):
                existing_items[item["title"]] = item
    except FileNotFoundError:
        pass

    for source, url in RSS_FEEDS.items():
        feed = feedparser.parse(url)
        for entry in feed.entries:
            raw_title = entry.get("title", "")
            title = clean_title(raw_title, source)
            summary = entry.get("summary", "")
            full_text = f"{title} {summary}"

            # Hoppa över om det inte handlar om övergångar/rykten
            if not any(kw in full_text.lower() for kw in SILLY_KEYWORDS):
                continue

            # Hoppa över dubbletter baserat på rubrik
            if title in existing_items:
                continue

            formatted_date, timestamp = format_date(entry.get("published", ""))
            
            # Kolla om "Disco" nämns i texten för extra tydlig källtagg
            display_source = source
            if "disco" in full_text.lower() or "kristoffersson" in full_text.lower():
                display_source = f"{source} (Disco)"

            existing_items[title] = {
                "id": entry.get("link", title),
                "source": display_source,
                "title": title,
                "link": entry.get("link", "#"),
                "status": detect_status(title),
                "teams": detect_teams(full_text),
                "published": formatted_date,
                "timestamp": timestamp
            }

    # Sortera nyast först och spara max 100 nyheter
    sorted_items = sorted(
        existing_items.values(), 
        key=lambda x: x.get("timestamp", 0), 
        reverse=True
    )[:100]

    output = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "count": len(sorted_items),
        "items": sorted_items
    }

    with open("silly.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()

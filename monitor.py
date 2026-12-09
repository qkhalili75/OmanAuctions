import os, re, json, html, datetime
import requests
from bs4 import BeautifulSoup

BOT = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT = os.environ["TELEGRAM_CHAT_ID"]
HEADERS = {"User-Agent": "Mozilla/5.0 (personal auction monitor)"}
SEEN_FILE = "seen.json"
PAGE_URL = os.environ.get("PAGE_URL", "")

def get(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def ebid_vehicles():
    items = []
    soup = get("https://ebid.om/vehicle-list")
    for a in soup.select('a[href*="/vehicle-profile/"]'):
        title = a.get_text(" ", strip=True)
        href = a["href"]
        if not title or title.startswith("عرض") or title.startswith("معاينة"):
            continue
        card = a.find_parent("div")
        text = card.get_text(" ", strip=True) if card else title
        m = re.search(r"([\d,]+)\s*ر\.ع", text)
        price = m.group(1) if m else "?"
        items.append({"site": "ebid.om", "cat": "cars", "id": href, "title": title, "price": price, "url": href})
    return items

def ebid_properties():
    items = []
    soup = get("https://ebid.om/property-list")
    for a in soup.select('a[href*="/property-profile/"]'):
        title = a.get_text(" ", strip=True)
        href = a["href"]
        if not title:
            continue
        card = a.find_parent("div")
        text = card.get_text(" ", strip=True) if card else title
        m = re.search(r"([\d,]+)\s*ر\.ع", text)
        price = m.group(1) if m else "?"
        items.append({"site": "ebid.om", "cat": "land", "id": href, "title": title, "price": price, "url": href})
    return items

SOURCES = [ebid_vehicles, ebid_properties]

def load_seen():
    if os.path.exists(SEEN_FILE):
        return json.load(open(SEEN_FILE))
    return {}

def main():
    seen = load_seen()
    all_items, errors = [], []
    for fn in SOURCES:
        try:
            all_items += fn()
        except Exception as e:
            errors.append(f"{fn.__name__}: {e}")
    uniq = {}
    for it in all_items:
        uniq[it["id"]] = it
    all_items = list(uniq.values())

    new = [i for i in all_items if i["id"] not in seen]
    changed = [i for i in all_items if i["id"] in seen and seen[i["id"]] != i["price"]]
    for i in all_items:
        seen[i["id"]] = i["price"]
    json.dump(seen, open(SEEN_FILE, "w"), ensure_ascii=False)

    order = [("cars", "Cars and vehicles"), ("land", "Land and property"), ("other", "Everything else")]
    today = datetime.date.today().isoformat()
    lines = [f"Auction report {today}", f"{len(all_items)} listings, {len(new)} new, {len(changed)} price changes"]
    for key, label in order:
        n = [i for i in new if i["cat"] == key]
        c = [i for i in changed if i["cat"] == key]
        if not n and not c:
            continue
        lines.append(f"\n{label}")
        for i in n[:8]:
            lines.append(f"NEW {i['title']} - {i['price']} OMR\n{i['url']}")
        for i in c[:5]:
            lines.append(f"PRICE {i['title']} - now {i['price']} OMR\n{i['url']}")
    if errors:
        lines.append("\nProblems: " + "; ".join(errors))
    if PAGE_URL:
        lines.append(f"\nFull report: {PAGE_URL}")
    msg = "\n".join(lines)[:4000]
    r = requests.post(f"https://api.telegram.org/bot{BOT}/sendMessage", data={"chat_id": CHAT, "text": msg, "disable_web_page_preview": True}, timeout=30)
print(r.status_code, r.text[:300])
r.raise_for_status(), data={"chat_id": CHAT, "text": msg, "disable_web_page_preview": True}, timeout=30)

    rows = "".join(
        f"<tr><td>{html.escape(i['cat'])}</td><td><a href='{html.escape(i['url'])}'>{html.escape(i['title'])}</a></td><td>{html.escape(i['price'])}</td></tr>"
        for i in sorted(all_items, key=lambda x: ["cars", "land", "other"].index(x["cat"]))
    )
    os.makedirs("docs", exist_ok=True)
    open("docs/index.html", "w", encoding="utf-8").write(
        f"<html dir='rtl'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Auctions {today}</title></head><body><h2>Auctions {today}</h2><table border='1' cellpadding='6'>{rows}</table></body></html>"
    )

main()

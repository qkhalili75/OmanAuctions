import os, re, json, datetime
import requests
from playwright.sync_api import sync_playwright

BOT = os.environ['TELEGRAM_BOT_TOKEN']
CHAT = os.environ['TELEGRAM_CHAT_ID']
SEEN_FILE = 'seen_mazad.json'
CATEGORIES = [
    ('Cars', 'https://mazad.om/auctions?cat=Cars&view=1', ''),
    ('Real estate', 'https://mazad.om/auctions?cat=Real%20Estate&view=1', 'RE|'),
]


def fetch_texts():
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for label, url, prefix in CATEGORIES:
            text = ''
            try:
                page = browser.new_page(locale='ar-OM')
                page.goto(url, wait_until='domcontentloaded', timeout=90000)
                page.wait_for_timeout(15000)
                for _ in range(8):
                    page.mouse.wheel(0, 4000)
                    page.wait_for_timeout(1000)
                text = page.inner_text('body')
                page.close()
            except Exception as e:
                print(label, 'failed:', e)
            out.append((label, url, prefix, text))
        browser.close()
    return out


def parse(text):
    items = []
    for block in text.split('الرقم')[1:]:
        lines = [l.strip() for l in block.split('\n') if l.strip()]
        if not lines:
            continue
        title = ''
        for l in lines:
            t = re.sub(r'^[\s:\d]+', '', l).strip()
            if t:
                title = t
                break
        flat = ' '.join(lines)
        inst = re.search(r'المؤسسة\s*:?\s*(.+?)\s+عدد المزايدات', flat)
        bids = re.search(r'عدد المزايدات\s*(\d+)', flat)
        price = re.search(r'السعر الحالي\s*([\d,\.]+)', flat)
        items.append({
            'title': title,
            'inst': inst.group(1) if inst else '',
            'bids': bids.group(1) if bids else '?',
            'price': price.group(1) if price else '?',
        })
    return items


def main():
    seen = {}
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, encoding='utf-8') as f:
            seen = json.load(f)
    today = datetime.date.today().isoformat()
    lines = ['Mazad report ' + today]
    for label, url, prefix, text in fetch_texts():
        items = parse(text)
        lines.append('')
        if not items:
            lines.append(label + ': nothing found')
            lines.append(text[:300] if text else 'page did not load')
            continue
        lines.append(label + ' (' + str(len(items)) + ' listings)')
        for it in items:
            key = prefix + it['title'] + '|' + it['inst']
            old = seen.get(key)
            if old is None:
                lines.append('NEW ' + it['title'] + ' - ' + it['price'] + ' OMR, ' + it['bids'] + ' bids')
            elif old != it['price']:
                lines.append('PRICE ' + it['title'] + ' - ' + old + ' to ' + it['price'] + ' OMR, ' + it['bids'] + ' bids')
            seen[key] = it['price']
        lines.append(url)
    with open(SEEN_FILE, 'w', encoding='utf-8') as f:
        json.dump(seen, f, ensure_ascii=False)
    msg = '\n'.join(lines)[:4000]
    r = requests.post('https://api.telegram.org/bot' + BOT + '/sendMessage', data={'chat_id': CHAT, 'text': msg, 'disable_web_page_preview': True}, timeout=30)
    print(r.status_code, r.text[:300])
    r.raise_for_status()


main()

import os
import json
import random
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHANNEL = os.environ["TELEGRAM_CHANNEL"].strip()

FEEDS = {
    "🎬 CINÉ & SÉRIES": "https://www.ecranlarge.com/feed",
    "🎌 ANIMES & MANGAS": "https://adala-news.fr/feed/",
    "🍿 ACTU ANIME": "https://animeland.fr/feed/"
}

MAX_ITEMS = 3
MAX_PER_FEED = 1
STATE_FILE = "seen.json"
MEDIA_NS = "{http://search.yahoo.com/mrss/}"

def load_seen():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()

def save_seen(seen):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(list(seen), file, ensure_ascii=False)

def extract_image(item):
    enclosure = item.find("enclosure")
    if enclosure is not None:
        img_url = enclosure.attrib.get("url", "").strip()
        mime = enclosure.attrib.get("type", "")
        if img_url and ("image" in mime or img_url.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))):
            return img_url

    for tag in ("content", "thumbnail"):
        node = item.find(f"{MEDIA_NS}{tag}")
        if node is not None:
            img_url = node.attrib.get("url", "").strip()
            if img_url:
                return img_url

    return None

def get_news(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "CineFilmSerieBot/1.0"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        root = ET.fromstring(response.read())

    articles = []
    for item in root.findall(".//item"):
        title = item.findtext("title", "").strip()
        link = item.findtext("link", "").strip()
        image = extract_image(item)
        if title and link:
            articles.append((title, link, image))
    return articles

def send_telegram(method, payload):
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    data = urllib.parse.urlencode(payload).encode()
    request = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read())
        if not result.get("ok"):
            raise RuntimeError("Telegram a refusé la publication")

def publish(message, image_url=None):
    if image_url:
        try:
            send_telegram("sendPhoto", {
                "chat_id": CHANNEL,
                "photo": image_url,
                "caption": message[:1024]
            })
            return
        except Exception as error:
            print(f"Image refusée, envoi en texte : {error}")

    send_telegram("sendMessage", {
        "chat_id": CHANNEL,
        "text": message,
        "disable_web_page_preview": "false"
    })

def main():
    seen = load_seen()
    new_seen = set(seen)
    items = list(FEEDS.items())
    random.shuffle(items)
    count = 0

    for label, feed_url in items:
        if count >= MAX_ITEMS:
            break
        try:
            articles = get_news(feed_url)
            fresh = [a for a in articles if a[1] not in seen and a[1] not in new_seen]
            for title, link, image in fresh[:MAX_PER_FEED]:
                if count >= MAX_ITEMS:
                    break
                message = (
                    f"{label}\n\n"
                    f"✨ {title}\n\n"
                    f"🔗 Lire l'article :\n{link}\n\n"
                    "📢 @cinefilmserieanimesfr"
                )
                publish(message, image_url=image)
                new_seen.add(link)
                count += 1
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            print(f"Erreur pour {label}: HTTP {error.code} -> {details}")
        except Exception as error:
            print(f"Erreur pour {label}: {error}")

    save_seen(new_seen)
    print(f"Publications effectuées : {count}")

if __name__ == "__main__":
    main()

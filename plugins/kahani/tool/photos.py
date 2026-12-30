"""Asli tasveerein, muft license ke saath (CC0, public domain, CC BY), Wikimedia Commons se. Koi key nahi chahiye."""
import html, io, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "kahani-tool"}
FI_TALASH = 6
# Sirf yeh license chalte hain. SA, NC aur ND nahi. "Apni tasveer": user ne khud kheenchi. "Original diagram": khud banayi.
MUFT = re.compile(r"CC0.*|Public domain|CC BY \d\.\d( [a-z]{2,4})?|Apni tasveer|Original diagram", re.I)
# License muft ho tab bhi in par kisi company, film ya shakhs ka haq ho sakta hai
KHATRA = re.compile(r"\b(logos?|wordmark|trademark|posters?|trailer|screenshots?|screen capture|album cover|book cover|movie still|film still|box art|advertisement)\b", re.I)


def lao(url):
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read(30_000_000)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == 3:
                raise
            time.sleep(3 * (n + 1))


def commons(q):
    """Wikimedia Commons: sirf woh tasveerein jo YouTube video mein istemal ho sakti hain."""
    for n in range(4):
        r = json.loads(lao("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(
        action="query", format="json", formatversion=2, generator="search", gsrnamespace=6, gsrsearch=q + " filetype:bitmap",
        gsrlimit=50, prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1920,
        iiextmetadatafilter="LicenseShortName|Artist|ObjectName|Restrictions"))))
        if "error" not in r:
            break
        time.sleep(3 * (n + 1))
    else:
        raise ValueError(r["error"].get("info"))
    out, saf = [], lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())
    for p in sorted(r.get("query", {}).get("pages", []), key=lambda p: p.get("index", 99)):
        i = (p.get("imageinfo") or [{}])[0]
        m = {k: saf(str(v.get("value"))) for k, v in i.get("extmetadata", {}).items()}
        lic = m.get("LicenseShortName", "")
        if i.get("width", 0) < 1400 or i.get("height", 0) < 1000 or not i.get("thumburl"):
            continue
        if re.search("trademark|personality", m.get("Restrictions", ""), re.I) or KHATRA.search(p["title"].replace("_", " ")):
            continue
        if MUFT.fullmatch(lic) and (m.get("Artist") or not lic.upper().startswith("CC BY")):
            out.append({"url": i["thumburl"].split("?")[0], "width": i["width"], "height": i["height"], "title": re.sub(r"^File:|\.\w+$", "", p["title"]), "creator": m.get("Artist", "")[:60],
                        "license": lic, "page": i["descriptionurl"]})
    return out


def openverse(q):
    """Jab Wikimedia busy ho: Openverse par CC0 aur CC BY wali bari tasveerein. "Public domain" ka nishaan yahan koi bhi laga sakta hai, is liye nahi."""
    r = json.loads(lao("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(dict(
        q=q, license="cc0,by", size="large", page_size=20))))
    naam = {"cc0": "CC0", "by": "CC BY"}
    return [{"url": x["url"], "width": x["width"], "height": x["height"], "title": x.get("title") or q, "creator": (x.get("creator") or "")[:60],
             "license": f"{naam[x['license']]} {x.get('license_version') or ''}".strip() if x["license"] == "by" else naam[x["license"]],
             "page": x["foreign_landing_url"]} for x in r.get("results", [])
            if x.get("license") in naam and (x.get("creator") or x["license"] == "cc0") and not KHATRA.search(x.get("title") or "") and (x.get("width") or 0) >= 1000 and (x.get("height") or 0) >= 1000]


def tasveer(d, talash):
    from PIL import Image, ImageDraw
    ph = d / "photos"
    (ph / "chhoti").mkdir(parents=True, exist_ok=True)
    f = ph / "credits.json"
    led = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    pehle, naye = {v["url"] for v in led.values()}, []
    for q in talash:
        try:
            r = commons(q)
        except (OSError, ValueError) as e:
            try:
                r = openverse(q)
            except (OSError, ValueError, KeyError):
                print(f"'{q}' nahi chali: {e}")
                continue
        r = [x for x in r if x["url"] not in pehle]
        if not r:
            print(f"'{q}' par kuch nahi mila")
        for x in r[:FI_TALASH]:
            pehle.add(x["url"])
            naye.append((q, x))

    def ek(j):
        q, x = j
        try:
            im = Image.open(io.BytesIO(lao(x["url"].replace("/1920px-", "/500px-")))).convert("RGB")
            return q, x, im
        except Exception as e:
            print(f"   chhor di: {x['title'][:40]} ({e})")

    n = len(led)
    with ThreadPoolExecutor(3) as ex:
        for z in ex.map(ek, naye):
            if not z:
                continue
            q, x, im = z
            n += 1
            naam = f"P{n}.jpg"
            im.save(ph / "chhoti" / naam, quality=90)
            title = re.sub(r"<[^>]+>|^File:", "", x["title"] or "").strip()
            led[naam] = {"talash": q, "title": title, "by": x.get("creator") or "", "license": x["license"],
                         "page": x["page"], "url": x["url"], "size": [x["width"], x["height"]]}
            f.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    if not led:
        sys.exit("Koi tasveer nahi mili. Doosre English lafz azmayein.")
    c, h = 6, 250
    sheet = Image.new("RGB", (c * 300, (len(led) + c - 1) // c * h), "#111")
    dr = ImageDraw.Draw(sheet)
    for i, (naam, v) in enumerate(led.items()):
        im = Image.open(ph / "chhoti" / naam)
        im.thumbnail((290, 215))
        sheet.paste(im, (i % c * 300 + 5, i // c * h + 24))
        dr.text((i % c * 300 + 6, i // c * h + 6), f"{naam} {v['size'][0]}x{v['size'][1]} {v['title'][:30]}".encode("ascii", "replace").decode(), fill="yellow")
    sheet.save(ph / "sab.jpg", quality=88)
    for naam, v in led.items():
        print(f"{naam} | {v['size'][0]}x{v['size'][1]} | {v['license']} | {v['title'][:70]} | {v['by'][:30]}")
    print(f"\nSab ek saath dekhein: {ph / 'sab.jpg'}")


def poori(d, scenes):
    """Script mein chuni hui tasveerein HD mein lata hai. Jo na aa sakein un ke naam wapas deta hai."""
    from PIL import Image
    f = d / "photos" / "credits.json"
    led = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    gum = []
    for naam in dict.fromkeys(s["photo"]["file"] for s in scenes if s.get("photo")):
        out = d / "photos" / naam
        if out.exists():
            continue
        try:
            Image.open(io.BytesIO(lao(led[naam]["url"]))).convert("RGB").save(out, quality=93)
        except (KeyError, OSError) as e:
            gum.append(f"{naam}: {e}")
    return gum


def janch(d, scenes):
    """Har tasveer ka license pakka hai? (galat, khabardar) wapas deta hai: galat par video nahi banti."""
    f = d / "photos" / "credits.json"
    led = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    galat, khabardar = [], []
    for naam in dict.fromkeys(s["photo"]["file"] for s in scenes if s.get("photo")):
        v = led.get(naam) or {}
        lic = v.get("license") or ""
        if not v:
            galat.append(f"{naam}: license ka record nahi. 'tasveer' command se lein")
        elif not MUFT.fullmatch(lic):
            galat.append(f"{naam}: license '{lic}' nahi chalta")
        elif lic.upper().startswith("CC BY") and not (v.get("by") and v.get("page")):
            galat.append(f"{naam}: {lic} mein banane wale ka naam aur link zaroori hai")
        elif KHATRA.search(v.get("title") or ""):
            khabardar.append(f"{naam}: '{v['title'][:50]}' mein logo, poster ya screenshot ho sakta hai, badal dein")
    return galat, khabardar


def license_link(lic):
    m = re.fullmatch(r"CC BY (\d\.\d)( [a-z]{2,4})?", lic, re.I)
    return f" https://creativecommons.org/licenses/by/{m[1]}/{m[2].strip().lower() + '/' if m[2] else ''}" if m else ""


def credit(d, scenes):
    """CC BY tasveer ka naam dena zaroori hai: description ke liye satrein."""
    f = d / "photos" / "credits.json"
    led = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    out = []
    for s in scenes:
        v = led.get((s.get("photo") or {}).get("file"))
        if v:
            l = f"{v['title'][:60]} - {v['by'] or 'unknown'} ({v['license']}, edited) {v['page'].split('?')[0]}{license_link(v['license'])}"
            if l not in out:
                out.append(l)
    return out

"""Asli tasveerein, muft license ke saath (CC0, public domain, CC BY), Wikimedia Commons se. Koi key nahi chahiye."""
import html, io, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "kahani-tool"}
FI_TALASH = 6


def lao(url):
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read(30_000_000)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == 3:
                raise
            time.sleep(4 * (n + 1))


def commons(q):
    """Wikimedia Commons: sirf woh tasveerein jo YouTube video mein istemal ho sakti hain."""
    for n in range(4):
        r = json.loads(lao("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(
        action="query", format="json", formatversion=2, generator="search", gsrnamespace=6, gsrsearch=q + " filetype:bitmap",
        gsrlimit=50, prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1920,
        iiextmetadatafilter="LicenseShortName|Artist|ObjectName"))))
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
        if re.fullmatch(r"(CC0.*|Public domain|CC BY \d\.\d.*)", lic, re.I):       # SA, NC aur ND nahi
            out.append({"url": i["thumburl"].split("?")[0], "width": i["width"], "height": i["height"], "title": re.sub(r"^File:|\.\w+$", "", p["title"]), "creator": m.get("Artist", "")[:60],
                        "license": lic, "page": i["descriptionurl"]})
    return out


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


def credit(d, scenes):
    """CC BY tasveer ka naam dena zaroori hai: description ke liye satrein."""
    f = d / "photos" / "credits.json"
    led = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    out = []
    for s in scenes:
        v = led.get((s.get("photo") or {}).get("file"))
        if v:
            l = f"{v['title'][:60]} - {v['by'] or 'unknown'} ({v['license']}, edited) {v['page'].split('?')[0]}"
            if l not in out:
                out.append(l)
    return out

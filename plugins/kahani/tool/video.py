"""Script (.json) se awaaz, music aur video banata hai."""
import base64, hashlib, json, os, subprocess, sys, tarfile, urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
FPS, R = 30, 48000
AWAAZ = {"ur": 33, "en": 16}      # Hindi/Urdu: 33, 34 mard; 31, 32 aurat. English: 16 mard, 3 aurat
GHAR = Path(os.environ.get("KAHANI_HOME") or Path.home() / "Kahani")
MODEL = GHAR / "awaaz-model" / "kokoro-multi-lang-v1_0"
MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_0.tar.bz2"
MERI = (".wav", ".mp3", ".m4a", ".ogg")
_tts = {}


def ffmpeg(*args, **kw):
    import imageio_ffmpeg
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", *map(str, args)], check=True, **kw)


def model():
    if (MODEL / "model.onnx").exists():
        return
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    tar = MODEL.parent / "model.tar.bz2"
    print("Awaaz ka model utar raha hun (350 MB, sirf pehli dafa)...")
    urllib.request.urlretrieve(MODEL_URL, tar, lambda n, b, t: print(f"\r   {min(100, n * b * 100 // max(t, 1))}%", end=""))
    print()
    with tarfile.open(tar) as t:
        t.extractall(MODEL.parent, filter="data")
    tar.unlink()


def bolo(text, lang):
    import numpy as np, sherpa_onnx as so
    if lang not in _tts:
        model()
        m = str(MODEL) + "/"
        k = so.OfflineTtsKokoroModelConfig(model=m + "model.onnx", voices=m + "voices.bin", tokens=m + "tokens.txt",
                                           data_dir=m + "espeak-ng-data", lang="hi" if lang == "ur" else "en-us")
        _tts[lang] = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
            kokoro=k, num_threads=max(1, (os.cpu_count() or 2) // 2))))
    a = _tts[lang].generate(text, sid=AWAAZ[lang], speed=1.0)
    x = np.array(a.samples, dtype=np.float32)
    if not len(x):
        sys.exit(f"Is jumle ki awaaz nahi bani: {text}")
    n = int(len(x) * R / a.sample_rate)
    return np.interp(np.arange(n) * a.sample_rate / R, np.arange(len(x)), x)


def meri_awaaz(d, i):
    """Aapki recording: <script ka naam>-awaaz/001.wav, 002.m4a ..."""
    import numpy as np
    for e in MERI:
        f = d / f"{i:03d}{e}"
        if f.exists():
            raw = ffmpeg("-i", f, "-ac", 1, "-ar", R, "-f", "f32le", "-", stdout=subprocess.PIPE).stdout
            return np.frombuffer(raw, dtype=np.float32).astype(float)


def awaaz(k, d, tmp):
    import numpy as np
    parts = []
    for i, s in enumerate(k["scenes"], 1):
        print(f"\r   awaaz {i}/{len(k['scenes'])}", end="", flush=True)
        x = meri_awaaz(d, i)
        if x is None:
            c = tmp / ("a" + hashlib.sha1(f"{s['say']}|{k['lang']}|{AWAAZ[k['lang']]}".encode()).hexdigest()[:16] + ".npy")
            if not c.exists():
                np.save(c, bolo(s["say"], k["lang"]))
            x = np.load(c)
        loud = np.where(np.abs(x) > .01)[0]
        if len(loud):
            x = x[max(0, loud[0] - 800):loud[-1] + 3000]
        s["dur"] = max(60, int(np.ceil((len(x) / R + .65) * FPS)))
        o = np.zeros(s["dur"] * R // FPS)
        h = int(.2 * R)
        o[h:h + len(x)] = x[:len(o) - h]
        parts.append(o)
    print()
    v = np.concatenate(parts)
    return v / max(np.abs(v).max(), 1e-6) * .8


def asar(naam, rng):
    """Topic ki awaz (brake, train, engine...), code se bani hui: kisi ka copyright nahi."""
    import numpy as np
    L = {"phuss": 1.1, "train": 2.2, "engine": 1.8, "horn": 1.1, "thak": .7, "pani": 1.8, "hawa": 1.3, "bijli": .9, "tootna": 1.0}[naam]
    N = int(L * R); x = np.arange(N) / R; f = np.fft.rfftfreq(N, 1 / R)

    def shor(cut, w=.6):
        y = np.fft.irfft(np.fft.rfft(rng.standard_normal(N)) * np.exp(-((np.log(f + 1) - np.log(cut)) / w) ** 2), N)
        return y / np.abs(y).max()

    if naam == "phuss":
        y = (shor(5200, .55) + .5 * shor(2300, .5)) * np.minimum(1, x * 90) * np.exp(-3.4 * x) + .5 * shor(180) * np.exp(-30 * x)
    elif naam == "train":
        y = .22 * shor(110)
        for a in (.05, .22, 1.0, 1.17):
            z = np.clip(x - a, 0, None) * (x >= a)
            y += (x >= a) * np.exp(-26 * z) * (np.sin(2 * np.pi * 190 * z) + .7 * np.sin(2 * np.pi * 1130 * z) * np.exp(-30 * z)) * .8
    elif naam == "engine":
        p = 2 * np.pi * np.cumsum(46 + 26 * np.minimum(1, x / 1.1)) / R
        y = sum(np.sin(p * q) / q for q in (1, 2, 3, 4, 5)) * (.7 + .3 * np.sin(p / 2)) * .5 + .12 * shor(700)
    elif naam == "horn":
        y = sum(np.sin(2 * np.pi * q * x) + .4 * np.sin(4 * np.pi * q * x) for q in (311, 370, 466)) / 3 * np.minimum(1, x * 25)
    elif naam == "thak":
        y = sum(np.sin(2 * np.pi * q * x) * np.exp(-e * x) for q, e in ((410, 9), (1090, 13), (2350, 20))) / 2 + .5 * shor(1500) * np.exp(-60 * x)
    elif naam == "pani":
        y = shor(850, .7) * (.65 + .35 * np.sin(2 * np.pi * 7 * x + 2 * np.sin(2 * np.pi * 1.7 * x))) * np.minimum(1, x * 8)
    elif naam == "hawa":
        y = shor(700, .7) * np.sin(np.pi * x / L) ** 2
    elif naam == "bijli":
        y = np.sign(np.sin(2 * np.pi * 100 * x)) * .25 + shor(5000) * (rng.random(N // 480 + 1).repeat(480)[:N] > .72) * .8
    else:
        y = shor(1700, .8) * np.exp(-14 * x) + .8 * np.sin(2 * np.pi * 70 * x) * np.exp(-7 * x) + .4 * shor(3200) * np.exp(-9 * np.abs(x - .22))
    y = y * np.minimum(1, (L - x) / .15)
    return y / np.abs(y).max() * (1.15 if naam in ("train", "engine", "hawa") else .85)          # phone ke chhote speaker par bhi sunai de


def music(k, vo):
    """Halka music aur awaazen, code se bani hui: kisi ka copyright nahi."""
    import numpy as np
    n = len(vo); m = np.zeros(n); rng = np.random.default_rng(3); t = n / R
    st, a = [], 0
    for s in k["scenes"]:
        st.append(a); a += s["dur"] / FPS

    def add(at, x):
        i = max(0, int(at * R)); j = min(n, i + len(x))
        if j > i:
            m[i:j] += x[:j - i]

    def note(f, at, L, amp):
        x = np.arange(int(L * R)) / R
        e = np.minimum(1, x / 1.2) * np.minimum(1, (L - x) / 1.5).clip(0)
        add(at, amp * e * sum(np.sin(2 * np.pi * f * q * (1 + dt) * x + q) / q ** 2.6 for q in (1, 2, 3) for dt in (-.0018, .0021)))

    def hit(at, f, amp, dec, sw):
        x = np.arange(int(1.2 * R)) / R
        add(at, amp * np.exp(-x * dec) * np.sin(2 * np.pi * (f * x + sw / 18 * (1 - np.exp(-x * 18)))))

    def noise(at, L, amp, cut, shape):
        N = int(L * R); f = np.fft.rfftfreq(N, 1 / R)
        x = np.fft.irfft(np.fft.rfft(rng.standard_normal(N)) * np.exp(-((np.log(f + 1) - np.log(cut)) / .8) ** 2), N)
        add(at, amp * x / np.abs(x).max() * shape(np.linspace(0, 1, N)))

    dark = [(55, 220, 261.6, 329.6), (43.65, 174.6, 220, 261.6), (49, 196, 246.9, 293.7), (41.2, 164.8, 196, 246.9)]
    light = [(65.4, 261.6, 329.6, 392), (49, 196, 246.9, 293.7), (55, 220, 261.6, 329.6), (43.65, 174.6, 220, 261.6)]
    mood = lambda at: next(s["mood"] for s, b in reversed(list(zip(k["scenes"], st))) if b <= at)
    for c, at in enumerate(np.arange(0, t, 6)):
        for q, f in enumerate((light if mood(at) in ("shaam", "subah") else dark)[c % 4]):
            note(f, at, 7.2, .05 if q == 0 else .017)
    at = 0
    while at < t:
        md = mood(at)
        if md != "subah":
            hit(at, 48, .09, 9, 30)
        at += .75 if md == "raat" else 1.5
    for i, (s, b) in enumerate(zip(k["scenes"], st)):
        if i:
            noise(b - .25, .7, .1, 900, lambda u: np.sin(np.pi * u ** .7) ** 2)
            if k["scenes"][i - 1]["mood"] != s["mood"]:
                hit(b, 42, .4, 3.5, 40)
        if s["visual"]["type"] == "stamp":
            hit(b + min(s["dur"] / FPS * .42, 2.6), 70, .3, 8, 60)
        if s["tower"] == "girna":
            noise(b + 1.4, 5, .5, 85, lambda u: np.minimum(1, u * 9) * (1 - u) ** 1.6)
            noise(b + 1.4, 4, .16, 500, lambda u: np.minimum(1, u * 6) * (1 - u) ** 2)
    for i, (s, b) in enumerate(zip(k["scenes"], st)):
        if s.get("sfx"):
            add(b + (.12 if i else 0), asar(s["sfx"], rng))
        if (s.get("anim") or {}).get("type") == "brake":
            add(b + s["dur"] / FPS * .5, asar("phuss", rng))
    T = np.arange(n) / R
    m *= ((t - T) / 1.5).clip(0, 1)
    env = np.convolve(np.abs(vo[::480]), np.ones(25) / 25, "same")
    m *= 1 - .45 * np.clip(np.interp(np.arange(n) / 480, np.arange(len(env)), env) / .05, 0, 1)
    d = int(.013 * R)
    o = np.stack([vo + m * .9, vo + np.concatenate([np.zeros(d), m[:-d]]) * .9], 1)
    return np.tanh(o * 1.1) * .9


def foto(g, d, s, i):
    p = (s.get("photo") or {}).get("file")
    if p:
        g.evaluate("a=>photo(...a)", [i, "data:image/jpeg;base64," + base64.b64encode((Path(d) / "photos" / p).read_bytes()).decode()])


def tukra(job):
    """Kuch scenes render karta hai. Har scene alag file, taake rukne par dobara wahin se chale."""
    import imageio_ffmpeg
    from playwright.sync_api import sync_playwright
    scenes, todo, w, h, d = job
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        errors = []
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto((HERE / "studio.html").as_uri())
        g.evaluate("ready.then(()=>1)")
        g.evaluate("a=>init(...a)", [w, h])
        g.evaluate("s=>{window.ST=s}", scenes)
        for i, gt, out in todo:
            foto(g, d, scenes[i], i)
            tmp = out[:-4] + ".tmp.mp4"
            f = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg",
                                  "-framerate", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                                  "-pix_fmt", "yuv420p", "-r", str(FPS), tmp], stdin=subprocess.PIPE)
            for n in range(scenes[i]["dur"]):
                f.stdin.write(base64.b64decode(g.evaluate("a=>frame(window.ST,...a)", [i, n, gt])[23:]))
            f.stdin.close()
            if f.wait() or errors:
                raise RuntimeError(f"scene {i + 1} nahi bana: {errors[:1]}")
            os.replace(tmp, out)
        b.close()
    return len(todo)


def banao(path):
    import numpy as np, wave
    path = Path(path)
    k = json.loads(path.read_text(encoding="utf-8"))
    khari = path.stem.startswith("short")
    w, h = (1080, 1920) if khari else (1920, 1080)
    tmp = path.parent / ".kaam"
    tmp.mkdir(exist_ok=True)
    print(f"\n{path.stem}: {k['title']}")

    vo = awaaz(k, path.parent / f"{path.stem}-awaaz", tmp)
    wav = tmp / f"{path.stem}.wav"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(R)
        f.writeframes((music(k, vo) * 32767).astype("<i2").tobytes())

    page = hashlib.sha1((HERE / "studio.html").read_bytes()).hexdigest()
    for s in k["scenes"]:                       # tasveer badle to scene dobara bane
        p = (s.get("photo") or {}).get("file")
        if p:
            s["photo"]["sha"] = hashlib.sha1((path.parent / "photos" / p).read_bytes()).hexdigest()[:12]
    files, todo, gt = [], [], 0
    for i, s in enumerate(k["scenes"]):
        key = json.dumps([page, w, i, round(gt, 3), i == len(k["scenes"]) - 1, k["scenes"][max(0, i - 1):i + 1]], sort_keys=True)
        out = str(tmp / ("v" + hashlib.sha1(key.encode()).hexdigest()[:20] + ".mp4"))
        files.append(out)
        if not os.path.exists(out):
            todo.append((i, gt, out))
        gt += s["dur"] / FPS
    print(f"   {gt / 60:.1f} minute ki video, {len(todo)} scene banane hain. Is mein waqt lagta hai.")
    if todo:
        workers = min(max(1, (os.cpu_count() or 2) // 2), 6, len(todo))
        if (os.cpu_count() or 2) <= 2:
            workers = min(2, len(todo))
        done = 0
        with ProcessPoolExecutor(workers) as ex:      # har dafa chand scenes, taake % nazar aaye
            for n in ex.map(tukra, [(k["scenes"], todo[j:j + 3], w, h, str(path.parent)) for j in range(0, len(todo), 3)]):
                done += n
                print(f"\r   scene {done}/{len(todo)}", end="", flush=True)
        print()

    lst = tmp / f"{path.stem}.txt"
    lst.write_text("\n".join(f"file '{Path(f).name}'" for f in files), encoding="utf-8")
    out = path.with_suffix(".mp4")
    ffmpeg("-f", "concat", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-15:TP=-1.5",
           "-ar", R, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out)
    if not khari:
        thumbnail(k, path.with_name(path.stem + "-thumbnail.jpg"))
    return out


def jhalak(path):
    """Har scene ki ek tasveer, ek saath: poori video banane se pehle jaanch."""
    import io
    from PIL import Image
    from playwright.sync_api import sync_playwright
    path = Path(path)
    k = json.loads(path.read_text(encoding="utf-8"))
    khari = path.stem.startswith("short")
    for s in k["scenes"]:
        s["dur"] = 165
    ims = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        g.goto((HERE / "studio.html").as_uri())
        g.evaluate("ready.then(()=>1)")
        g.evaluate("a=>init(...a)", [1080, 1920] if khari else [1920, 1080])
        g.evaluate("s=>{window.ST=s}", k["scenes"])
        for i, s in enumerate(k["scenes"]):
            foto(g, path.parent, s, i)
            im = Image.open(io.BytesIO(base64.b64decode(g.evaluate("a=>frame(window.ST,...a)", [i, 0 if i == 0 else 135, i * 5.5])[23:])))
            im.thumbnail((400, 711) if khari else (640, 360))
            ims.append(im)
        b.close()
    c, (w, h) = 4 if khari else 3, ims[0].size
    sheet = Image.new("RGB", (c * w, (len(ims) + c - 1) // c * h))
    for i, im in enumerate(ims):
        sheet.paste(im, (i % c * w, i // c * h))
    out = path.with_name(path.stem + "-jhalak.jpg")
    sheet.save(out, quality=90)
    return out


def thumbnail(k, out):
    from playwright.sync_api import sync_playwright
    s = next((s for s in k["scenes"] if s["tower"] in ("khokhla", "malba", "thos")), k["scenes"][0])
    s = next((x for x in k["scenes"] if x.get("photo")), s)
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        g.goto((HERE / "studio.html").as_uri())
        g.evaluate("ready.then(()=>1)")
        foto(g, out.parent, s, 0)
        out.write_bytes(base64.b64decode(g.evaluate("a=>thumb(...a)", [k["thumbnail"] or k["title"], s])[23:]))
        b.close()

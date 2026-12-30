# Kahani

Claude Code ka plugin: topic dein, YouTube video lein. 10 videos ki research, naya script (Urdu, English), awaaz, asli tasveerein (muft license), "yeh kaise kaam karta hai" wali chalti animation, topic ki awazein, captions, music, lambi video aur Shorts.

## Install

Claude Code mein:

    /plugin marketplace add Tahirkazmi72/kahani-tool
    /plugin install kahani@tahir-kahani
    /reload-plugins

Phir:

    /kahani:banao Builder.ai collapse

Topic na ho to:

    /kahani:topic

Yeh pichle 5 din ki 1 lakh se zyada views wali videos dekh kar khud topic chunta hai, script likhta hai aur 2 Shorts banata hai. Upload se pehle video khud dekhein.

Pehli dafa Claude khud setup karega. Python 3.10 ya naya chahiye, aur ek muft YouTube API key.

Plugin aapke apne computer par chalta hai. Cloud par YouTube aksar transcript nahi deta.

## Aapki files

Home folder mein `Kahani`: `.env` (keys), `kahaniyan` (scripts aur videos), `awaaz-model`. Yeh is repo mein nahi aatin. Keys kabhi GitHub par na daalein.

## Claude Code ke bina

    cd plugins/kahani/tool
    python -m pip install -r requirements.txt
    python -m playwright install chromium
    python kahani.py demo
    python kahani.py topic --din 5 --views 100000
    python kahani.py naya "topic" --minute 10 --shorts 3
    python kahani.py video "folder ka naam"

`naya` ke liye `.env` mein Claude API key bhi chahiye.

## Upload command (zaroori nahi)

1. console.cloud.google.com mein "YouTube Data API v3" on karein.
2. OAuth consent screen banayein aur apna account test user mein daalein.
3. Credentials, OAuth client ID, "Desktop app". JSON file `Kahani` folder mein `client_secret.json` naam se rakhein.
4. `python kahani.py upload "folder ka naam"`. Video hamesha private jati hai.

## Copyright

Tasveerein sirf CC0, public domain aur CC BY. Jis tasveer ka license record na ho, us se video nahi banti. Music aur awazein code se banti hain. Photo credits description mein zaroor rakhein. Yeh khatra kam karta hai, guarantee nahi: koi bhi claim bhej sakta hai.

## Shukriya

Fonts Anton aur Inter (SIL Open Font License). Awaaz: Kokoro (Apache 2.0), sherpa-onnx.

"""Video YouTube par bhejta hai, hamesha PRIVATE. Public aap khud YouTube Studio se karein."""
import os, sys
from pathlib import Path

GHAR = Path(os.environ.get("KAHANI_HOME") or Path.home() / "Kahani")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def login():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    token, secret, c = GHAR / "token.json", GHAR / "client_secret.json", None
    if token.exists():
        c = Credentials.from_authorized_user_file(str(token), SCOPES)
        if not c.valid and c.refresh_token:
            try:
                c.refresh(Request())
            except RefreshError:
                c = None
    if not c or not c.valid:
        if not secret.exists():
            sys.exit(f"{secret} nahi mili. README ka 'Upload' hissa dekhein.")
        print("Browser khulega: apne YouTube channel wala Google account chunein.")
        c = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
    token.write_text(c.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=c)


def body(k):
    """YouTube < aur > qabool nahi karta; title 100 huroof, description 5000 bytes, tags 500 huroof."""
    ok = lambda s: s.replace("<", "").replace(">", "")
    d = ok(k["description"])
    if k.get("photo_credits"):       # pehle: description lambi ho to credits na katein, CC BY mein zaroori hain
        d += "\n\nPhotos:\n" + "\n".join(k["photo_credits"])
    if k.get("sources"):
        d += "\n\nSources:\n" + "\n".join(k["sources"])
    tags, total = [], 0
    for t in k.get("tags", []):
        t = ok(t).replace(",", " ").strip()
        total += len(t) + 3
        if t and total < 480:
            tags.append(t)
    return {"snippet": {"title": ok(k["title"])[:100], "description": d.encode()[:4900].decode(errors="ignore"),
                        "tags": tags, "categoryId": "27", "defaultLanguage": k["lang"]},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}


def bhejo(video, k, yt=None):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    yt = yt or login()
    req = yt.videos().insert(part="snippet,status", body=body(k),
                             media_body=MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
    r = None
    try:
        while r is None:
            st, r = req.next_chunk(num_retries=5)
            if st:
                print(f"\r   {int(st.progress() * 100)}%", end="", flush=True)
    except HttpError as e:
        sys.exit(f"YouTube ne mana kiya: {e}")
    print(f"\r   Upload ho gayi, private: https://studio.youtube.com/video/{r['id']}/edit")
    t = Path(video).with_name(Path(video).stem + "-thumbnail.jpg")
    if t.exists():
        try:
            yt.thumbnails().set(videoId=r["id"], media_body=MediaFileUpload(str(t), mimetype="image/jpeg")).execute()
        except HttpError:
            print("   Thumbnail nahi laga (channel phone se verify hona chahiye). Studio se khud laga dein.")
    return r["id"]

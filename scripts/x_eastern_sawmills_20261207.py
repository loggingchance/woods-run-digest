"""One owner-directed historical map X thread."""
import hashlib
import json
import re
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import buffer_queue as b

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-07"
CHANNEL = "6843193ed6d25b49a145ff6e"
ASSET = "assets/social/2026-12-07-eastern-canada-sawmills.png"
BLOB = "5de9497921b2f8db9e2d23b2bedf67c59a665a1c"
JOURNAL = ROOT / "data/x-oneoffs/2026-12-07-eastern-sawmills.json"
URL = "https://raw.githubusercontent.com/loggingchance/woods-run-digest/main/" + ASSET
CAPTION = "1958 Map of Sawmills in Eastern Canada."
REPLY = "https://www.davidrumsey.com/luna/servlet/detail/RUMSEY~8~1~323268~90092451%3A-62--Sawmills-"

def checkpoint(record):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    args = ["git", "-C", str(ROOT)]
    subprocess.run(args + ["add", str(JOURNAL)], check=True)
    diff = subprocess.run(args + ["diff", "--cached", "--quiet"]).returncode
    if diff == 1:
        subprocess.run(args + ["commit", "-m", "Record authorized Eastern Canada sawmill map publication"], check=True)
        subprocess.run(args + ["pull", "--rebase", "origin", "main"], check=True)
        subprocess.run(args + ["push", "origin", "HEAD:main"], check=True)
    elif diff != 0:
        raise RuntimeError("Unable to verify the journal staged state")

def main():
    now = datetime.now(timezone.utc)
    assert now.date().isoformat() == DATE, "One-time instruction expired"
    assert not JOURNAL.exists(), "Previous attempt exists; check provider, never retry blindly"
    data = (ROOT / ASSET).read_bytes()
    assert data.startswith(bytes.fromhex("89504e470d0a1a0a")) and 10000 < len(data) < 5000000
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + bytes([0]) + data).hexdigest() == BLOB
    for attempt in range(5):
        try:
            with urllib.request.urlopen(URL, timeout=15) as res:
                assert res.status == 200 and res.headers.get_content_type() == "image/png" and res.read() == data
            break
        except Exception:
            if attempt == 4:
                raise
            time.sleep(5)
    org, channels = b.get_channels()
    matched = [c for c in channels if c["id"] == CHANNEL and c["service"] == "twitter"
               and c["name"].casefold() == "forestbizschool"]
    assert len(matched) == 1 and not any(matched[0][k] for k in ("isDisconnected", "isLocked", "isQueuePaused"))
    def history():
        return b.recent(org, CHANNEL, b.X_TRIAL_FIELDS)
    def matches(p):
        msgs = (p.get("metadata") or {}).get("thread") or []
        return (CAPTION.rstrip(".").casefold() in (p.get("text") or "").casefold()
                or any(a.get("source") == URL for a in p.get("assets") or [])
                or any(CAPTION.rstrip(".").casefold() in (part.get("text") or "").casefold()
                       for part in msgs))
    posts = history()
    assert not any(matches(p) for p in posts), "Possible duplicate; no submission"
    r = {"date": DATE, "channel_id": CHANNEL, "asset": ASSET, "caption": CAPTION, "reply": REPLY,
         "sha256": hashlib.sha256(data).hexdigest(), "history_checked": len(posts),
         "attempt_started_at": now.isoformat(), "state": "attempting"}
    checkpoint(r)
    assert not any(matches(p) for p in history()), "Possible duplicate; no submission"
    media = [{"image": {"url": URL}}]
    thread = [{"text": CAPTION, "assets": media}, {"text": REPLY, "assets": []}]
    payload = {"channelId": CHANNEL, "text": CAPTION, "assets": media,
               "metadata": {"twitter": {"thread": thread}},
               "schedulingType": "automatic", "mode": "shareNow", "source": "fbs-owner-approved-x-oneoff",
               "saveToDraft": False, "needsApproval": False}
    query = "mutation Publish($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{" + b.X_TRIAL_FIELDS + "}} ... on MutationError{message}}}"
    answer = b.gql(query, {"input": payload})["createPost"]
    if answer.get("message"):
        r.update(state="rejected", error=answer["message"])
        checkpoint(r)
        raise RuntimeError(answer["message"])
    r.update(state="accepted", post_id=answer["post"]["id"])
    checkpoint(r)
    for _ in range(15):
        p = next((p for p in history() if p["id"] == r["post_id"]), None)
        if p:
            msgs = (p.get("metadata") or {}).get("thread") or []
            aligned = [part.get("text") for part in msgs] in ([CAPTION, REPLY], [REPLY])
            a = (p.get("assets") or []) + ([a for a in (msgs[0].get("assets") or [])]
                 if msgs and msgs[0].get("text") == CAPTION else [])
            media_ok = any(x.get("source") == URL for x in a)
            assert p["channelId"] == CHANNEL and p["text"] == CAPTION
            r.update(thread_config_verified=bool(aligned and not (msgs[-1].get("assets") or [])),
                     image_verified=media_ok, provider_status=p["status"])
            if p["status"] == "sent" and p.get("externalLink"):
                assert re.fullmatch(r"https://(?:www\.)?(?:x|twitter)\.com/(?:1487833905197637637|ForestBizSchool)/status/[0-9]+", p["externalLink"], re.I)
                probe = b.probe(p["externalLink"], ["1958 Map of Sawmills in Eastern Canada"])
                r.update(state="sent", external_url=p["externalLink"], public_probe=probe,
                         verified_at=datetime.now(timezone.utc).isoformat())
                checkpoint(r)
                assert r["thread_config_verified"] and r["image_verified"], "Sent but thread or media configuration unverified; no retry"
                print("MAP_THREAD_SENT", p["externalLink"])
                return
            if p["status"] not in b.BLOCKING:
                r["state"] = "not_sent"
                checkpoint(r)
                raise RuntimeError("Provider reported " + p["status"])
        time.sleep(10)
    checkpoint(r)
    raise RuntimeError("Submission accepted; URL not yet confirmed. Do not retry.")

if __name__ == "__main__":
    main()

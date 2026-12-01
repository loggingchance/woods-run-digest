"""Single owner-directed testimonial card on ForestBizSchool X."""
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
DATE = "2026-12-01"
CHANNEL = "6843193ed6d25b49a145ff6e"
ASSET = "assets/social/coeli-hoover-wrd-testimonial-20261201.jpg"
BLOB = "b92fd49e38602122d23f6f9d556ac6d47c1fcceb"
JOURNAL = ROOT / "data/x-oneoffs/2026-12-01-coeli-hoover.json"
URL = "https://raw.githubusercontent.com/loggingchance/woods-run-digest/main/" + ASSET
CAPTION = ("“It’s one of the few things that I look forward to seeing in my inbox!”\n\n"
           "Coeli Hoover, research ecologist\n\n"
           "Subscribe free to The Woods Run Digest: https://woodsrun.forestenterprise.org/subscribe/")

def checkpoint(record):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    args = ["git", "-C", str(ROOT)]
    subprocess.run(args + ["add", str(JOURNAL)], check=True)
    diff = subprocess.run(args + ["diff", "--cached", "--quiet"]).returncode
    if diff == 1:
        subprocess.run(args + ["commit", "-m", "Record authorized Woods Run testimonial publication"], check=True)
        subprocess.run(args + ["pull", "--rebase", "origin", "main"], check=True)
        subprocess.run(args + ["push", "origin", "HEAD:main"], check=True)
    elif diff != 0:
        raise RuntimeError("Unable to verify the journal staged state")

def main():
    now = datetime.now(timezone.utc)
    assert now.date().isoformat() == DATE, "One-time instruction expired"
    assert not JOURNAL.exists(), "Previous attempt exists; check provider, never retry blindly"
    assert len(CAPTION) <= 280
    data = (ROOT / ASSET).read_bytes()
    assert 10000 < len(data) < 500000 and data[:2] == b"\xff\xd8"
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest() == BLOB
    for attempt in range(5):
        try:
            with urllib.request.urlopen(URL, timeout=20) as res:
                assert res.status == 200 and res.headers.get_content_type() == "image/jpeg" and res.read() == data
            break
        except Exception:
            if attempt == 4:
                raise
            time.sleep(6)
    org, channels = b.get_channels()
    channel = next(c for c in channels if c["id"] == CHANNEL)
    assert channel["service"] == "twitter" and channel["name"].casefold() == "forestbizschool"
    assert not any(channel[k] for k in ("isDisconnected", "isLocked", "isQueuePaused"))
    def history():
        return b.recent(org, CHANNEL)
    def matches(post):
        t = (post.get("text") or "").casefold()
        return ("coeli hoover" in t or "seeing in my inbox" in t or
                any(a.get("source") == URL for a in post.get("assets") or []))
    posts = history()
    assert not any(matches(p) for p in posts), "Possible existing testimonial; blocked duplicate"
    r = {"date": DATE, "channel_id": CHANNEL, "asset": ASSET, "caption": CAPTION,
         "sha256": hashlib.sha256(data).hexdigest(), "history_checked": len(posts),
         "attempt_started_at": now.isoformat(), "state": "attempting"}
    checkpoint(r)
    assert not any(matches(p) for p in history()), "Possible existing testimonial; blocked duplicate"
    payload = {"channelId": CHANNEL, "text": CAPTION, "assets": [{"image": {"url": URL}}],
               "schedulingType": "automatic", "mode": "shareNow", "source": "wrd-owner-approved-x-oneoff",
               "saveToDraft": False, "needsApproval": False}
    query = "mutation Publish($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{" + b.POST_FIELDS + "}} ... on MutationError{message}}}"
    answer = b.gql(query, {"input": payload})["createPost"]
    if answer.get("message"):
        r.update(state="rejected", error=answer["message"])
        checkpoint(r)
        raise RuntimeError(answer["message"])
    r.update(state="accepted", post_id=answer["post"]["id"])
    checkpoint(r)
    for _ in range(12):
        p = next((p for p in history() if p["id"] == r["post_id"]), None)
        if p:
            assert p["channelId"] == CHANNEL and p["text"] == CAPTION
            assert len(p.get("assets") or []) == 1 and p["assets"][0]["source"] == URL
            r["provider_status"] = p["status"]
            if p["status"] == "sent" and p.get("externalLink"):
                assert re.fullmatch(r"https://(?:www\.)?(?:x|twitter)\.com/(?:1487833905197637637|ForestBizSchool)/status/[0-9]+", p["externalLink"], re.I)
                r.update(state="sent", external_url=p["externalLink"], verified_at=datetime.now(timezone.utc).isoformat())
                checkpoint(r)
                print("TESTIMONIAL_SENT", p["externalLink"])
                return
            if p["status"] not in b.BLOCKING:
                r["state"] = "not_sent"
                checkpoint(r)
                raise RuntimeError("Provider reported " + p["status"])
        time.sleep(12)
    checkpoint(r)
    raise RuntimeError("Submission accepted; public URL not yet confirmed. Do not retry.")

if __name__ == "__main__":
    main()

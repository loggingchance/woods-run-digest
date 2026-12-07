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

from datetime import timedelta
OLD = CAPTION
NEW = "1958 Map of Sawmills in Quebec and beyond."
POST_ID = "6b16badb9ebe2030043c5990"

def main():
    now = b.now()
    assert now.date().isoformat() == DATE
    record = json.loads(JOURNAL.read_text())
    assert record["post_id"] == POST_ID and record["state"] == "not_sent"
    assert record.get("provider_status") == "error" and not record.get("retry_started_at")
    org, channels = b.get_channels()
    assert any(c["id"] == CHANNEL and c["name"] == "ForestBizSchool" and c["service"] == "twitter"
               and not any(c[k] for k in ("isDisconnected", "isQueuePaused", "isLocked")) for c in channels)
    fields = b.X_TRIAL_FIELDS + " error { message } sentAt allowedActions"
    def own():
        return b.recent(org, CHANNEL, fields)
    def target():
        ps = own()
        assert not any(p["id"] != POST_ID and "1958 map of sawmills" in (p.get("text") or "").lower() for p in ps)
        return next(p for p in ps if p["id"] == POST_ID)
    prev = target()
    assert prev["status"] == "error" and not prev.get("externalLink") and not prev.get("sentAt")
    assert prev["text"] == OLD and "updatePost" in prev.get("allowedActions", [])
    record.update(retry_started_at=b.iso(now), updated_caption=NEW, state="retry_attempting",
                  old_provider_error=(prev.get("error") or {}).get("message"))
    checkpoint(record)
    assets = [{"image": {"url": URL}}]
    thread = [{"text": NEW, "assets": assets}, {"text": REPLY, "assets": []}]
    due = b.now() + timedelta(seconds=105)
    obj = {"id": POST_ID, "text": NEW, "assets": assets, "metadata": {"twitter": {"thread": thread}},
           "mode":"customScheduled", "dueAt":b.iso(due), "saveToDraft":False}
    q = "mutation Edit($input: EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{" + fields + "}} ... on MutationError{message}}}"
    a = b.gql(q, {"input":obj})["editPost"]
    if a.get("message"):
        record.update(state="retry_rejected", error=a["message"])
        checkpoint(record)
        raise RuntimeError(a["message"])
    assert a["post"]["id"] == POST_ID
    def verify(p):
        parts = (p.get("metadata") or {}).get("thread") or []
        assert p["text"] == NEW and [x["text"] for x in parts] == [NEW, REPLY]
        assert [z["source"] for z in parts[0]["assets"]] == [URL] and not parts[1]["assets"]
    p = a["post"]
    verify(p)
    record.update(state="retry_accepted", provider_status=p["status"], retry_due_at=p.get("dueAt"),
                  thread_config_verified=True, image_verified=True)
    checkpoint(record)
    for _ in range(29):
        p = target()
        verify(p)
        if p["status"] == "sent" and p.get("externalLink"):
            probe = b.probe(p["externalLink"], [NEW.rstrip(".")])
            record.update(state="sent", provider_status="sent", external_url=p["externalLink"],
                          public_probe=probe, verified_at=b.iso(b.now()))
            checkpoint(record)
            return
        if p["status"] == "error":
            record.update(state="retry_failed", provider_status="error", error=(p.get("error") or {}).get("message"))
            checkpoint(record)
            raise RuntimeError(record["error"] or "Provider reported error")
        time.sleep(8)
    raise RuntimeError("Retry accepted, publication unconfirmed; do not submit again")

if __name__ == "__main__":
    main()

import hashlib, json, re, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from instagram_recruitment import CHANNEL, RAW, checkpoint
import buffer_queue as buffer

ROOT = Path(__file__).resolve().parents[1]
SLOT = "2026-12-01"
ORIGINAL_ID = "6af5f2ac225faf55250b390e"
ORIGINAL_ASSET = "assets/instagram-recruitment/2026-12-01-nursery.jpg"
ASSET = "assets/instagram-recruitment/2026-12-01-nursery-recovery.jpg"
JOURNAL = ROOT / "data/instagram-recruitment-receipts/2026-12-01-media-recovery.json"
ORIGINAL_RECEIPT = ROOT / "data/instagram-recruitment-receipts/2026-12-01.json"

def reconcile(posts, caption):
    matches = [p for p in posts
               if p["id"] == ORIGINAL_ID or p.get("text", "").strip() == caption.strip()
               or any(a.get("source") in {RAW+ORIGINAL_ASSET, RAW+ASSET} for a in p.get("assets", []))]
    assert all(p.get("channelId") == CHANNEL for p in matches), "Wrong provider channel"
    assert len(matches) == 1 and matches[0]["id"] == ORIGINAL_ID, "Post missing or another matching attempt exists"
    post = matches[0]
    assert post.get("text") == caption and post.get("dueAt") == "2026-12-01T15:00:00.000Z", "Original content differs"
    return post

def main():
    assert datetime.now(ZoneInfo("America/Denver")).date().isoformat() == SLOT, "One-time recovery window ended"
    assert not JOURNAL.exists(), "Prior recovery attempt exists; no automatic retry"
    prior = json.loads(ORIGINAL_RECEIPT.read_text())
    req = prior["request"]
    assert prior["post_id"] == ORIGINAL_ID and req["asset"] == ORIGINAL_ASSET
    caption = req["caption"]
    assert caption.startswith("Follow forestry from the next generation of trees onward.")
    assert hashlib.sha256((ROOT / ORIGINAL_ASSET).read_bytes()).hexdigest() == req["sha256"]
    org, channels = buffer.get_channels()
    channel = next(c for c in channels if c["id"] == CHANNEL)
    assert channel["name"] == "northeastforests" and channel["service"] == "instagram"
    assert not any(channel[k] for k in ("isDisconnected", "isLocked", "isQueuePaused"))
    media_url = RAW + ASSET
    data = (ROOT / ASSET).read_bytes()
    assert data.startswith(b"\xff\xd8") and 0 < len(data) < 1_000_000
    with urllib.request.urlopen(media_url, timeout=25) as response:
        assert response.status == 200 and response.headers.get_content_type() == "image/jpeg" and response.read() == data
    orig = reconcile(buffer.recent(org, CHANNEL), caption)
    if orig.get("status") == "sent" and orig.get("externalLink"):
        print("ORIGINAL_ALREADY_SENT " + orig["externalLink"])
        return
    assert orig.get("status") in {"failed", "error"} and not orig.get("externalLink"), "Original is not confirmed failed"
    log = {"slot": SLOT, "request": {"asset": ASSET, "sha256": hashlib.sha256(data).hexdigest(), "caption": caption},
           "original_post": orig, "attempt_started_at": datetime.now(timezone.utc).isoformat()}
    checkpoint(JOURNAL, log)
    # Reconcile again after writing the durable attempt marker. Do not make a second attempt if this fails.
    orig = reconcile(buffer.recent(org, CHANNEL), caption)
    assert orig.get("status") in {"failed", "error"} and not orig.get("externalLink")
    payload = {"channelId": CHANNEL, "text": caption, "assets": [{"image": {"url": media_url}}],
               "metadata": {"instagram": {"type": "post", "shouldShareToFeed": True}},
               "schedulingType": "automatic", "mode": "shareNow", "saveToDraft": False,
               "needsApproval": False, "source": "woods-run-instagram-recruitment"}
    q = "mutation Recovery($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{"+buffer.POST_FIELDS+"}} ... on MutationError{message}}}"
    r = buffer.gql(q, {"input": payload})["createPost"]
    if r.get("message"):
        log["provider_error"] = r["message"]
        checkpoint(JOURNAL, log)
        raise RuntimeError(r["message"])
    new = r["post"]
    assert new.get("id") and new["id"] != ORIGINAL_ID
    log["post_id"] = new["id"]
    log["provider_post"] = new
    checkpoint(JOURNAL, log)
    # Query exactly this post in the same authorized provider history; no second mutation.
    for _ in range(8):
        post = next((p for p in buffer.recent(org, CHANNEL) if p["id"] == new["id"]), None)
        if post:
            assert post.get("channelId") == CHANNEL and post.get("text") == caption
            assert len(post.get("assets", [])) == 1 and post["assets"][0]["source"] == media_url
            log["provider_post"] = post
            if post.get("status") == "sent" and post.get("externalLink"):
                checkpoint(JOURNAL, log)
                print("RECOVERY_SENT " + post["externalLink"])
                return
            if post.get("status") not in buffer.BLOCKING:
                checkpoint(JOURNAL, log)
                raise RuntimeError("Recovery reached provider status " + str(post.get("status")))
        time.sleep(12)
    checkpoint(JOURNAL, log)
    raise RuntimeError("Recovery accepted but terminal publication not verified")

if __name__ == "__main__":
    main()

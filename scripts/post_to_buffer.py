#!/usr/bin/env python3
"""Publish Woods Run to X and Instagram through Buffer.

Daily YouTube is handled by Metricool. Buffer remains the X and Instagram
publishing and recovery route. The generated dated card and vertical MP4
remain authoritative media assets.
"""

from __future__ import annotations

import json
from html.parser import HTMLParser
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from video_featured_resource import featured_resource_caption

BUFFER_API = "https://api.buffer.com"
SITE_ROOT = "https://woodsrun.forestenterprise.org"
MAX_X_TEXT = 280

TARGETS = (
    {"service": "twitter", "name": "ForestBizSchool", "label": "X", "required": True},
    {"service": "instagram", "name": "northeastforests", "label": "Instagram", "required": True},
    {"service": "youtube", "name": "Logging Chance", "label": "YouTube", "required": False},
)


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def graphql(query: str, variables: dict | None = None) -> dict:
    api_key = os.environ.get("BUFFER_API_KEY", "").strip()
    if not api_key:
        fail("BUFFER_API_KEY is not set")

    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    request = urllib.request.Request(
        BUFFER_API,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "WoodsRunDigest/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        fail(f"Buffer HTTP {exc.code}: {body}")
    except Exception as exc:
        fail(f"Buffer request failed: {exc}")

    if result.get("errors"):
        fail(f"Buffer GraphQL error: {json.dumps(result['errors'])}")
    return result.get("data", {})


def get_organization_id() -> str:
    data = graphql("query GetOrganizations { account { organizations { id name } } }")
    organizations = data.get("account", {}).get("organizations", [])
    if not organizations:
        fail("No Buffer organization found")
    organization = organizations[0]
    print(f"Buffer organization: {organization.get('name', '(unnamed)')}")
    return organization["id"]


def get_channels(organization_id: str) -> list[dict]:
    query = """
    query GetChannels($organizationId: OrganizationId!) {
      channels(input: { organizationId: $organizationId }) {
        id
        name
        service
      }
    }
    """
    data = graphql(query, {"organizationId": organization_id})
    return data.get("channels", [])


def select_channel(all_channels: list[dict], service: str, name: str, label: str) -> dict:
    matching = [c for c in all_channels if c.get("service") == service]
    exact = [c for c in matching if (c.get("name") or "").casefold() == name.casefold()]
    if len(exact) == 1:
        channel = exact[0]
    elif len(matching) == 1:
        fail(f"{label}: connected channel {matching[0].get('name')!r} does not match required account {name!r}; refusing wrong-account publication")
    elif not matching:
        fail(f"No {label} channel is connected in Buffer")
    else:
        names = ", ".join(c.get("name", "(unnamed)") for c in matching)
        fail(f"Multiple {label} channels found and none uniquely matched {name}: {names}")
    print(f"Target {label} channel: {channel.get('name')} [{channel.get('id')}]")
    return channel


def load_latest_issue() -> dict:
    path = Path("data/issues.json")
    if not path.exists():
        fail("data/issues.json is missing")
    issues = json.loads(path.read_text(encoding="utf-8"))
    if not issues:
        fail("data/issues.json contains no issues")
    issue = issues[0]
    for field in ("date", "displayDate", "url", "summary"):
        if not issue.get(field):
            fail(f"Latest issue is missing required field: {field}")
    return issue


def issue_urls(issue: dict) -> tuple[str, str, str]:
    page_url = SITE_ROOT + issue["url"]
    card_url = f"{SITE_ROOT}/assets/cards/{issue['date']}.png"
    reel_url = f"{SITE_ROOT}/assets/videos/{issue['date']}.mp4"
    return page_url, card_url, reel_url


def fetch_public(url: str) -> tuple[int, bytes, str]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WoodsRunDigest/1.0 (+site-publish-check)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, b"", exc.headers.get("Content-Type", "")
    except Exception:
        return 0, b"", ""


class CardMetaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta':
            key = attrs.get('name') or attrs.get('property')
            if key: self.meta[key] = attrs.get('content', '')


def verify_x_link_card(page_url: str, card_url: str) -> dict:
    """Verify the dated artwork X will crawl; never upload it as a photo."""
    status, body, kind = fetch_public(page_url)
    if status != 200 or 'text/html' not in kind:
        raise ValueError('X link-card page is not public HTML')
    parsed = CardMetaParser()
    parsed.feed(body.decode('utf-8'))
    meta = parsed.meta
    image = meta.get('twitter:image') or meta.get('og:image')
    if meta.get('twitter:card') != 'summary_large_image' or image != card_url:
        raise ValueError('X link card metadata must select the dated 1200x630 artwork')
    if not (meta.get('twitter:title') or meta.get('og:title')):
        raise ValueError('X link-card title missing')
    status, body, kind = fetch_public(card_url)
    if status != 200 or not body.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('X link-card artwork is not a public PNG')
    if len(body) > 5_000_000:
        raise ValueError('X link-card artwork exceeds 5 MB')
    return {'page_url': page_url, 'image_url': card_url, 'card': 'summary_large_image',
            'image_bytes': len(body), 'metadata_verified': True}


def recent_post_exists(
    organization_id: str,
    channel_id: str,
    service: str,
    page_url: str,
    card_url: str,
    reel_url: str,
) -> bool:
    query = """
    query RecentPosts($organizationId: OrganizationId!, $channelId: ChannelId!) {
      posts(
        first: 50
        input: {
          organizationId: $organizationId
          filter: { status: [sent, scheduled, sending], channelIds: [$channelId] }
          sort: [{ field: createdAt, direction: desc }]
        }
      ) {
        edges {
          node {
            id text status createdAt channelId externalLink
            assets { source mimeType }
          }
        }
      }
    }
    """
    data = graphql(query, {"organizationId": organization_id, "channelId": channel_id})
    reel_name = reel_url.rsplit("/", 1)[-1]
    page_aliases = (page_url, page_url.replace(SITE_ROOT, "https://woods-run-digest.steve760060.chatgpt.site", 1))
    for edge in data.get("posts", {}).get("edges", []):
        post = edge.get("node", {})
        text = post.get("text") or ""
        assets = post.get("assets") or []
        sources = {(asset.get("source") or "").strip() for asset in assets}
        if service == "twitter" and any(url in text for url in page_aliases):
            print(f"X already contains this issue ({post.get('status')}): {post.get('id')} public_url={post.get('externalLink') or '(unverified)'}")
            return True
        if service in ("instagram", "youtube") and any(
            src == reel_url or src.endswith("/" + reel_name) for src in sources
        ):
            label = "Instagram" if service == "instagram" else "YouTube"
            print(f"{label} already contains this issue reel ({post.get('status')}): {post.get('id')} public_url={post.get('externalLink') or '(unverified)'}")
            return True
        if service == "youtube" and any(url in text for url in page_aliases):
            print(f"YouTube already contains this issue ({post.get('status')}): {post.get('id')} public_url={post.get('externalLink') or '(unverified)'}")
            return True
    return False

def shorten_at_word(text: str, max_chars: int) -> str:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    candidate = text[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return candidate + "…"


def compose_x_post(issue: dict, page_url: str) -> str:
    teaser = (issue.get("socialText") or issue.get("summary") or "").strip()
    allowance = MAX_X_TEXT - len(page_url) - 2
    teaser = shorten_at_word(teaser, allowance)
    text = f"{teaser}\n\n{page_url}"
    if len(text) > MAX_X_TEXT:
        fail(f"Composed X post is too long ({len(text)} characters)")
    return text


def compose_instagram_post(issue: dict) -> str:
    return (
        f"Woods Run Digest — {issue['displayDate']}\n\n"
        "Daily North American forestry & forest-products intelligence from The Forest Business School.\n\n"
        f"Read today’s edition: {SITE_ROOT}{issue['url']}"
    ) + featured_resource_caption(issue, Path(__file__).resolve().parents[1])


def compose_youtube_title(issue: dict) -> str:
    title = (
        issue.get("cardTeaser")
        or issue.get("socialText")
        or issue.get("summary")
        or f"Woods Run Digest — {issue['displayDate']}"
    )
    return shorten_at_word(title, 100)


def compose_youtube_post(issue: dict, page_url: str) -> str:
    summary = " ".join((issue.get("summary") or "").split())
    return (
        f"Woods Run Digest — {issue['displayDate']}\n\n"
        f"{summary}\n\n"
        f"Read the full edition: {page_url}\n\n"
        "Daily forestry & forest-products intelligence from The Forest Business School."
    ) + featured_resource_caption(issue, Path(__file__).resolve().parents[1])


def publish(
    channel_id: str,
    text: str,
    asset_url: str,
    service: str,
    youtube_title: str | None = None,
    link_card: bool = False,
) -> dict:
    mutation = """
    mutation PublishWoodsRun($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess {
          post { id text status dueAt externalLink assets { source mimeType } }
        }
        ... on MutationError { message }
      }
    }
    """
    if service == "youtube":
        fail("Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled")
    if service == "instagram":
        assets = [{"video": {"url": asset_url, "metadata": {"thumbnailOffset": 1500}}}]
        metadata = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
    elif service == "youtube":
        if not youtube_title:
            fail("YouTube title is missing")
        assets = [{"video": {"url": asset_url}}]
        metadata = {
            "youtube": {
                "title": youtube_title,
                "categoryId": "27",
                "privacy": "public",
                "madeForKids": False,
                "notifySubscribers": True,
                "embeddable": True,
                "license": "youtube",
            }
        }
    else:
        # X crawls the URL metadata itself. Attached photos suppress clickable cards.
        assets = [] if link_card else ([{"image": {"url": asset_url}}] if asset_url else [])
        metadata = None

    post_input = {
        "text": text,
        "channelId": channel_id,
        "schedulingType": "automatic",
        "mode": "shareNow",
        "source": "woods-run-digest",
        "assets": assets,
    }
    if metadata:
        post_input["metadata"] = metadata

    data = graphql(mutation, {"input": post_input})
    payload = data.get("createPost") or {}
    if payload.get("message"):
        fail(f"Buffer rejected the {service} post: {payload['message']}")
    post = payload.get("post")
    if not post:
        fail(f"Unexpected Buffer createPost response for {service}: {json.dumps(payload)}")
    if asset_url and not link_card and not (post.get("assets") or []):
        fail(f"Buffer accepted the {service} post but did not attach the requested media asset")
    return post


def striking_post_exists(organization_id: str, channel_id: str, text: str) -> bool:
    query = """
    query RecentPosts($organizationId: OrganizationId!, $channelId: ChannelId!) {
      posts(first: 50, input: {organizationId: $organizationId, filter: {status: [sent, scheduled, sending], channelIds: [$channelId]}, sort: [{field: createdAt, direction: desc}]}) {
        edges { node { id text status externalLink } }
      }
    }
    """
    data = graphql(query, {"organizationId": organization_id, "channelId": channel_id})
    for edge in data.get("posts", {}).get("edges", []):
        post = edge.get("node", {})
        if (post.get("text") or "").strip() == text.strip():
            print(f"X already contains today's striking post ({post.get('status')}): {post.get('id')}")
            return True
    return False


def publish_striking(issue: dict, organization_id: str, channel: dict) -> None:
    if issue.get("date", "") >= "2026-11-12":
        fail("Use the native striking_queue handoff with its distinct verified image, not legacy shareNow")
    text = (issue.get("strikingText") or "").strip()
    if not text:
        fail("Latest issue has no strikingText")
    if len(text) > MAX_X_TEXT:
        fail(f"Striking post is too long ({len(text)} characters)")
    if striking_post_exists(organization_id, channel["id"], text):
        return
    post = publish(channel["id"], text, "", "twitter")
    print(f"Striking X post accepted: {post.get('id')} status={post.get('status')} external={post.get('externalLink') or '(pending)'}")

def main() -> None:
    issue = load_latest_issue()
    page_url, card_url, reel_url = issue_urls(issue)
    print(f"Latest Woods Run issue: {issue['displayDate']}")

    organization_id = get_organization_id()
    all_channels = get_channels(organization_id)
    selected = {}
    for target in TARGETS:
        service = target["service"]
        matching = [c for c in all_channels if c.get("service") == service]
        if not matching and not target.get("required", True):
            print(f"{target['label']}: not connected in Buffer; skipping this optional channel.")
            continue
        selected[service] = select_channel(
            all_channels, service, target["name"], target["label"]
        )

    # Publishing is driven exclusively by repository assets generated in the
    # upstream workflow. GitHub Pages availability is deliberately not checked
    # here, so a slow/404 Pages deployment cannot delay X, Instagram, or YouTube.
    local_card = Path("assets/cards") / f"{issue['date']}.png"
    local_reel = Path("assets/videos") / f"{issue['date']}.mp4"
    if not local_card.exists() or local_card.stat().st_size == 0:
        fail(f"Repository social card is missing: {local_card}")

    raw_root = "https://raw.githubusercontent.com/loggingchance/woods-run-digest/main"
    publish_card_url = f"{raw_root}/assets/cards/{issue['date']}.png"
    publish_reel_url = f"{raw_root}/assets/videos/{issue['date']}.mp4"

    texts = {
        "twitter": compose_x_post(issue, page_url),
        "instagram": compose_instagram_post(issue),
        "youtube": compose_youtube_post(issue, page_url),
    }
    youtube_title = compose_youtube_title(issue)

    mode = os.environ.get("WRD_SOCIAL_MODE", "daily").strip().lower()
    if mode == "striking":
        if "twitter" not in selected:
            fail("X channel is unavailable")
        publish_striking(issue, organization_id, selected["twitter"])
        return

    verify_only = mode == "verify"
    missing = []
    for target in TARGETS:
        service = target["service"]
        label = target["label"]
        if service not in selected:
            continue
        channel = selected[service]

        if service == "youtube":
            print("YouTube: externally handled by Metricool; Buffer daily scheduling and retries are disabled.")
            continue

        if recent_post_exists(organization_id, channel["id"], service, page_url, card_url, reel_url):
            print(f"No {label} action needed; this dated issue is already present.")
            continue

        if verify_only:
            missing.append(label)
            print(f"VERIFY_MISSING {label}: no matching sent/scheduled/sending Buffer post")
            continue

        if service == "twitter":
            verify_x_link_card(page_url, card_url)
        print(f"Publishing Woods Run to {label} through Buffer:")
        print(texts[service])
        asset_url = publish_reel_url if service in ("instagram", "youtube") else publish_card_url
        post = publish(
            channel["id"],
            texts[service],
            asset_url,
            service,
            youtube_title=youtube_title if service == "youtube" else None,
            link_card=service == "twitter",
        )
        print(
            f"{label}: Buffer accepted post {post.get('id')} with status {post.get('status')} and "
            f"{len(post.get('assets') or [])} attached asset(s). "
            f"External link: {post.get('externalLink') or '(pending)'}"
        )

    if verify_only and missing:
        fail("Buffer social verification incomplete: " + ", ".join(missing))



if __name__ == "__main__":
    main()



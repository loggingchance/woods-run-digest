#!/usr/bin/env python3
"""Native Buffer scheduling with run-specific receipts; never sends email."""
from __future__ import annotations
import argparse
import json
import re
import struct
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import post_to_buffer as adapter
from delivery_policy import daily_buffer_channels, youtube_external_receipt

ROOT = Path(__file__).resolve().parents[1]
DENVER = ZoneInfo('America/Denver')
TARGETS = {
    'x': ('twitter', 'ForestBizSchool', '6843193ed6d25b49a145ff6e'),
    'instagram': ('instagram', 'northeastforests', '6844cc71d6d25b49a1de682e'),
    'youtube': ('youtube', 'Logging Chance', '6ab14319ea19ca0bdea627e2'),
}
DAILY_BUFFER_CHANNELS = ['x', 'instagram']
BLOCKING = {'sent', 'scheduled', 'sending', 'processing', 'buffer', 'pending'}
POST_FIELDS = 'id text status createdAt dueAt channelId externalLink assets { source mimeType }'
X_TRIAL_FIELDS = POST_FIELDS + ' metadata { ... on TwitterPostMetadata { thread { text assets { source mimeType } } } }'
X_TRIAL_START, X_TRIAL_END = '2026-11-29', '2026-12-12'
LINK_LIKE = re.compile(r'(?:https?://|www\.|\b[a-z0-9-]+\.(?:com|org|net|gov|edu|ca|io|xyz)\b)', re.I)


def x_trial(date, action):
    return action in ('schedule_daily', 'audit') and X_TRIAL_START <= date <= X_TRIAL_END


def morning_thread(issue):
    """One editorial hook and one dated link, using Buffer's X thread input."""
    for key in ('xMorningHook', 'socialText', 'summary', 'cardTeaser'):
        value = issue.get(key)
        root = ' '.join(value.split()) if isinstance(value, str) else ''
        if not root or LINK_LIKE.search(root):
            continue
        # The optional hand-authored hook is never silently shortened.
        if len(root) > 240 and key == 'xMorningHook':
            continue
        root = adapter.shorten_at_word(root, 240)
        break
    else:
        raise ValueError('No link-free editorial hook available for the morning X trial')
    return [{'text': root}, {'text': "Today’s Woods Run Digest: " + adapter.SITE_ROOT + issue['url']}]


def x_thread_matches_format(post, issue):
    expected = [item['text'] for item in morning_thread(issue)]
    metadata = post.get('metadata') or {}
    thread = metadata.get('thread') or []
    return (post.get('text') == expected[0] and not post.get('assets')
            and all(not part.get('assets') for part in thread)
            # The root is also exposed as top-level text; allow read interfaces
            # that return only replies or the complete ordered thread.
            and [part.get('text') for part in thread] in (expected, expected[1:]))


def x_trial_candidates(posts, issue, receipt, due, target_due):
    saved = receipt.get('post_id') or receipt.get('unresolved_provider_post_id')
    root, reply = [item['text'] for item in morning_thread(issue)]
    accepted_due = [parse_time(t) for t in (due, target_due) if t]
    found = []
    for post in posts:
        if post.get('id') == saved:
            found.append(post)
            continue
        text = post.get('text') or ''
        if '[WR TEST ' in text:
            continue
        thread = (post.get('metadata') or {}).get('thread') or []
        same_reply = any(part.get('text') == reply for part in thread)
        if same_reply and text == root:
            found.append(post)
            continue
        at = post.get('dueAt')
        near_target = bool(at and any(abs((parse_time(at)-t).total_seconds()) <= 2 for t in accepted_due))
        if near_target and (text == root or same_reply or matches(post, issue, None, key='x')):
            found.append(post)
    return found

def now():
    return datetime.now(timezone.utc)

def iso(value):
    return value.isoformat().replace('+00:00', 'Z')

def parse_time(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('A delivery time must include its UTC offset')
    return result.astimezone(timezone.utc)

def gql(query, variables=None):
    try:
        return adapter.graphql(query, variables)
    except SystemExit as exc:
        raise RuntimeError('Buffer request failed; see preceding provider error') from exc

def probe(url, required=(), media_type=None):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'WoodsRunVerification/2.0'})
        with urllib.request.urlopen(req, timeout=20) as response:
            body = response.read(2_000_000)
            text = body.decode('utf-8', errors='replace')
            binary_ok = (media_type is None or
                         (media_type == 'png' and body.startswith(b'\x89PNG\r\n\x1a\n')) or
                         (media_type == 'mp4' and body[4:8] == b'ftyp'))
            return {'url': url, 'final_url': response.url, 'http_status': response.status,
                    'content_type': response.headers.get('Content-Type', ''),
                    'content_verified': response.status == 200 and binary_ok and all(s in text for s in required)}
    except Exception as exc:
        return {'url': url, 'content_verified': False, 'error': str(exc)[:350]}

def mp4_dimensions(data):
    dimensions = []
    def boxes(start, end):
        pos = start
        while pos + 8 <= end:
            size, kind = struct.unpack_from('>I4s', data, pos)
            header = 8
            if size == 1:
                if pos + 16 > end: break
                size = struct.unpack_from('>Q', data, pos + 8)[0]
                header = 16
            elif size == 0: size = end - pos
            if size < header or pos + size > end: break
            if kind in (b'moov', b'trak'):
                boxes(pos + header, pos + size)
            elif kind == b'tkhd' and size >= header + 8:
                w, h = struct.unpack_from('>II', data, pos + size - 8)
                if w and h: dimensions.append((w >> 16, h >> 16))
            pos += size
    boxes(0, len(data))
    return dimensions

def load_issue(date):
    items = json.loads((ROOT / 'data/issues.json').read_text())
    issue = next((item for item in items if item.get('date') == date), None)
    if not issue: raise ValueError('No matching dated issue')
    if date != now().astimezone(DENVER).date().isoformat():
        raise ValueError('Refusing to schedule a stale issue')
    return issue

def preflight(issue, channels):
    result = {'page': probe(adapter.SITE_ROOT + issue['url'], [issue['displayDate']])}
    if not result['page']['content_verified']:
        raise ValueError('Public dated issue not verified: ' + json.dumps(result))
    if 'x' in channels:
        result['link_card'] = adapter.verify_x_link_card(
            adapter.SITE_ROOT + issue['url'],
            adapter.SITE_ROOT + '/assets/cards/' + issue['date'] + '.png')
    raw = 'https://raw.githubusercontent.com/loggingchance/woods-run-digest/main'
    for key, folder, extension in [('card', 'cards', 'png'), ('video', 'videos', 'mp4')]:
        if key == 'card' and 'x' not in channels: continue
        if key == 'video' and not set(channels).intersection({'instagram', 'youtube'}): continue
        path = ROOT / 'assets' / folder / (issue['date'] + '.' + extension)
        data = path.read_bytes()
        if key == 'card':
            if data[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('Invalid PNG')
            dims = struct.unpack_from('>II', data, 16)
            if dims != (1200, 630): raise ValueError('X card must be 1200x630')
        else:
            dims = mp4_dimensions(data)
            if (1080, 1920) not in dims: raise ValueError('Vertical MP4 must contain a 1080x1920 video track')
        url = f'{raw}/assets/{folder}/{issue["date"]}.{extension}'
        public = probe(url, media_type=extension)
        if not public['content_verified']:
            raise ValueError('Public asset unavailable or wrong media type: ' + json.dumps(public))
        result[key] = {'url': url, 'dimensions': dims, 'bytes': len(data), 'public': public}
    return result

def get_channels():
    organization = adapter.get_organization_id()
    query = '''query Channels($organizationId: OrganizationId!) {
      channels(input: {organizationId: $organizationId}) {
        id name service serviceId externalLink isDisconnected isLocked isQueuePaused timezone
      }
    }'''
    return organization, gql(query, {'organizationId': organization}).get('channels', [])

def recent(organization, channel, fields=POST_FIELDS):
    query = '''query Posts($org: OrganizationId!, $channel: ChannelId!, $after: String) {
      posts(first: 100, after: $after, input: {organizationId: $org, filter: {channelIds: [$channel]},
        sort: [{field: createdAt, direction: desc}]}) {
        edges { node { ''' + fields + ''' } }
        pageInfo { hasNextPage endCursor }
      }
    }'''
    posts, seen_cursors, after = {}, set(), None
    for _ in range(100):
        connection = gql(query, {'org': organization, 'channel': channel, 'after': after}).get('posts', {})
        info = connection.get('pageInfo', {})
        if not isinstance(info.get('hasNextPage'), bool):
            raise ValueError('Missing Buffer pagination evidence; duplicate search is incomplete')
        for edge in connection.get('edges', []):
            post = edge['node']
            posts[post['id']] = post
        if not info['hasNextPage']:
            return list(posts.values())
        after = info.get('endCursor')
        if not after or after in seen_cursors:
            raise ValueError('Buffer pagination did not advance; duplicate search is incomplete')
        seen_cursors.add(after)
    raise ValueError('Buffer history exceeds bounded pagination; duplicate search is incomplete')

def instagram_daily_identity(post, issue):
    """A daily reel is its canonical video, never a date-shaped image name."""
    sources = {
        f'https://raw.githubusercontent.com/loggingchance/woods-run-digest/main/assets/videos/{issue["date"]}.mp4',
        f'{adapter.SITE_ROOT}/assets/videos/{issue["date"]}.mp4',
    }
    return (post.get('channelId') == TARGETS['instagram'][2]
            and '[WR TEST ' not in (post.get('text') or '')
            and any(a.get('source') in sources and a.get('mimeType') == 'video/mp4'
                    for a in (post.get('assets') or [])))

def matches(post, issue, marker, saved_id=None, key=None):
    if key == 'instagram' and not marker:
        return instagram_daily_identity(post, issue)
    if saved_id: return post.get('id') == saved_id
    text = post.get('text') or ''
    if marker: return marker in text
    if '[WR TEST ' in text: return False
    if issue['url'] in text or ('Woods Run Digest' in text and issue['displayDate'] in text): return True
    return any(issue['date'] in (a.get('source') or '') for a in post.get('assets', []))

def instagram_candidates(posts, issue, result, request, selected, action, test):
    """Validate persisted identity; explicit recovery never clears an uncertain send."""
    saved_id = result.get('post_id')
    replacement = request.get('replace_mismatched_instagram_post_id')
    saved = next((p for p in posts if p.get('id') == saved_id), None) if saved_id else None
    if replacement and (test or action != 'schedule_daily' or selected != ['instagram']):
        raise ValueError('Instagram identity recovery requires Instagram-only production schedule_daily')
    # A verified recovery receipt can be read again with its original request.
    if (replacement and saved and instagram_daily_identity(saved, issue)
            and any(e.get('post_id') == replacement for e in result.get('rejected_identity_evidence', []))):
        replacement = None
    if replacement and (replacement != saved_id or result.get('attempt_started_at')):
        raise ValueError('Instagram identity recovery ID mismatch or prior submission outcome unresolved')
    if replacement and (not saved or instagram_daily_identity(saved, issue)):
        raise ValueError('Instagram recovery requires a present, demonstrably mismatched saved post')
    if saved_id and (not saved or not instagram_daily_identity(saved, issue)):
        if not replacement:
            raise ValueError('Stored Instagram post identity does not match the daily reel; explicit recovery required')
        evidence = result.setdefault('rejected_identity_evidence', [])
        if not any(e.get('post_id') == saved_id for e in evidence):
            evidence.append({'post_id': saved_id, 'provider_post': saved,
                             'reason': 'not the canonical daily Instagram reel', 'checked_at': iso(now())})
    return [p for p in posts if instagram_daily_identity(p, issue)]

def make_input(key, channel, issue, assets, due, marker, trial=False):
    if key == 'x':
        media = []
        if trial and not marker:
            thread = morning_thread(issue)
            text = thread[0]['text']
            metadata = {'twitter': {'thread': thread}}
        else:
            # Standard format outside the bounded trial.
            text = adapter.compose_x_post(issue, adapter.SITE_ROOT + issue['url'])
            metadata = None
    elif key == 'instagram':
        text = adapter.compose_instagram_post(issue)
        media = [{'video': {'url': assets['video']['url'], 'metadata': {'thumbnailOffset': 1500}}}]
        metadata = {'instagram': {'type': 'reel', 'shouldShareToFeed': True}}
    else:
        text = adapter.compose_youtube_post(issue, adapter.SITE_ROOT + issue['url'])
        media = [{'video': {'url': assets['video']['url']}}]
        metadata = {'youtube': {'title': adapter.compose_youtube_title(issue), 'categoryId': '27',
                    'privacy': 'public', 'madeForKids': False, 'notifySubscribers': True,
                    'embeddable': True, 'license': 'youtube'}}
    if marker:
        if key == 'x':
            page = adapter.SITE_ROOT + issue['url']
            allowance = 280 - len(page) - len(marker) - 4
            text = adapter.shorten_at_word(text.split('\n\n')[0], allowance) + '\n\n' + page
        text += '\n\n' + marker
    result = {'channelId': channel['id'], 'text': text, 'assets': media,
              'mode': 'customScheduled', 'schedulingType': 'automatic', 'dueAt': due,
              'source': 'woods-run-native-scheduler', 'saveToDraft': False, 'needsApproval': False}
    if metadata: result['metadata'] = metadata
    return result

def save(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')

def run(request, verify=False):
    action = request.get('action', 'schedule_daily')
    date = request.get('date', now().astimezone(DENVER).date().isoformat())
    test = action == 'schedule_test'
    if action not in ('audit', 'schedule_test', 'schedule_daily'):
        raise ValueError('Unsupported action')
    run_id = request.get('test_run_id') if test else ('audit-' if action == 'audit' else 'daily-') + date
    if not run_id or not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', run_id): raise ValueError('Invalid delivery ID')
    daily_channels = daily_buffer_channels()
    if action == 'schedule_daily':
        requested = list(request.get('channels') or daily_channels)
        if any(k not in TARGETS for k in requested): raise ValueError('Invalid channels')
        selected = [k for k in requested if k != 'youtube']
        if any(k not in daily_channels for k in selected): raise ValueError('Invalid channels')
        if not selected and 'youtube' not in requested: raise ValueError('Invalid channels')
    else:
        selected = request.get('channels', ['x', 'instagram', 'youtube'])
        if not selected or any(k not in TARGETS for k in selected): raise ValueError('Invalid channels')
    if request.get('replace_mismatched_instagram_post_id') and (test or action != 'schedule_daily' or selected != ['instagram']):
        raise ValueError('Instagram identity recovery requires Instagram-only production schedule_daily')
    marker = '[WR TEST ' + run_id + ']' if test else None
    issue = load_issue(date)
    path = ROOT / 'data/buffer-delivery' / (run_id + '.json')
    record = json.loads(path.read_text()) if path.exists() else {'run_id': run_id, 'date': date, 'channels': {}}
    record['checked_at'] = iso(now())
    record['requested_action'] = action
    record['requested_channels'] = selected
    record['required_daily_channels'] = list(daily_channels)
    record['youtube_external'] = youtube_external_receipt()
    target_due = datetime.combine(datetime.fromisoformat(date).date(), datetime.min.time(), DENVER).replace(hour=4).astimezone(timezone.utc)
    record['daily_target_due_at'] = iso(target_due)
    if action == 'schedule_daily' and not selected:
        record['channels']['youtube'] = youtube_external_receipt()
        record['all_scheduled'] = False
        record['daily_idempotent'] = False
        record['all_provider_sent'] = False
        record['youtube_success'] = False
        record['youtube_failed'] = False
        record['email_verified'] = False
        record['complete'] = False
        save(path, record)
        print('BUFFER_RECEIPT ' + json.dumps(record, ensure_ascii=False))
        print('YOUTUBE_EXTERNAL: daily YouTube is handled by Metricool; Buffer created nothing')
        return 0
    organization, channels = get_channels()
    record['channel_identity'] = channels
    # Explicit authorized recovery due time overrides a prior partial receipt.
    due = request.get('due_at') or record.get('due_at')
    if not due and not verify and action != 'audit':
        due = iso(now() + timedelta(minutes=5)) if test else iso(datetime.combine(now().astimezone(DENVER).date(), datetime.min.time(), DENVER).replace(hour=4).astimezone(timezone.utc))
    if due: record['due_at'] = due
    if action == 'audit':
        try:
            record['preflight'] = preflight(issue, selected)
        except Exception as exc:
            record['preflight_error'] = str(exc)[:1600]
    assets = {}
    for key in selected:
        result = record['channels'].setdefault(key, {})
        trial = key == 'x' and x_trial(date, action)
        if trial:
            result.update({'format':'morning_x_thread_trial', 'thread_config_verified':False,
                           'provider_sent':False, 'existing_delivery':False,
                           'schedule_verified':False, 'public_visibility':'not_independently_verified'})
        if key == 'instagram' and not test:
            result.update({'schedule_verified': False, 'provider_sent': False,
                           'existing_delivery': False, 'public_visibility': 'not_independently_verified',
                           'delivery_state': 'unverified'})
        try:
            service, name, channel_id = TARGETS[key]
            channel = next((c for c in channels if c['id'] == channel_id), None)
            if not channel or channel['service'] != service or channel['name'].casefold() != name.casefold():
                raise ValueError('Configured account identity mismatch')
            posts = recent(organization, channel_id, X_TRIAL_FIELDS) if trial else recent(organization, channel_id)
            result['duplicate_search'] = {'complete': True, 'posts_checked': len(posts)}
            if key == 'instagram' and not test:
                found = instagram_candidates(posts, issue, result, request, selected, action, test)
            elif trial:
                found = x_trial_candidates(posts, issue, result, due, iso(target_due))
            else:
                found = [p for p in posts if matches(p, issue, marker, result.get('post_id'), key)]
            if len(found) > 1:
                result['matching_posts'] = found
                raise ValueError('Multiple matching items; refusing another submission')
            if found:
                post = found[0]
            elif verify or action == 'audit':
                result.update({'status': 'absent', 'error': 'No matching delivery for this run ID'})
                continue
            else:
                if action == 'schedule_daily' and key == 'youtube':
                    raise ValueError('Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled')
                if result.get('attempt_started_at'):
                    failed_at = request.get('recover_x_502_attempt_at')
                    eligible = (
                        trial and selected == ['x'] and action == 'schedule_daily'
                        and date == '2026-12-07'
                        and failed_at == '2026-12-07T09:50:34.456101Z'
                        and result['attempt_started_at'] == failed_at
                        and not result.get('x_recovery_started_at')
                        and not result.get('post_id') and not result.get('unresolved_provider_post_id')
                        and now() >= parse_time(failed_at) + timedelta(hours=2)
                    )
                    if not eligible:
                        raise ValueError('Previous submission outcome unresolved; no automatic duplicate retry')
                    # The original 502 is preserved. Require a fresh full-channel read
                    # and also reject standalone or partial editions outside exact slots.
                    hook, reply = [part['text'] for part in morning_thread(issue)]
                    if any(
                        p.get('text') in (hook, reply)
                        or matches(p, issue, None, key='x')
                        or any(part.get('text') == reply for part in (p.get('metadata') or {}).get('thread') or [])
                        for p in posts
                    ):
                        raise ValueError('Existing or partial December 7 X post; not submitting another')
                    pending_recovery = failed_at
                else:
                    pending_recovery = None
                if any(channel.get(k) for k in ('isDisconnected', 'isLocked', 'isQueuePaused')):
                    raise ValueError('Channel disconnected, locked, or queue paused')
                if not due or parse_time(due) < now() + timedelta(seconds=60):
                    raise ValueError('Delivery time missed; will not silently share immediately')
                if key not in assets:
                    assets[key] = preflight(issue, [key])
                    record.setdefault('preflight_by_channel', {})[key] = assets[key]
                if action == 'schedule_daily' and key == 'youtube':
                    raise ValueError('Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled')
                payload = make_input(key, channel, issue, assets[key], due, marker, trial=trial)
                if pending_recovery:
                    result['original_x_attempt_started_at'] = pending_recovery
                    result['x_recovery_started_at'] = iso(now())
                result['attempt_started_at'] = iso(now())
                if trial:
                    result['expected_thread'] = payload['metadata']['twitter']['thread']
                save(path, record)
                query = 'mutation Schedule($input: CreatePostInput!) { createPost(input: $input) { ... on PostActionSuccess { post { ' + (X_TRIAL_FIELDS if trial else POST_FIELDS) + ' } } ... on MutationError { message } } }'
                response = gql(query, {'input': payload}).get('createPost', {})
                if response.get('message'): raise ValueError('Buffer rejected scheduling: ' + response['message'])
                post = response.get('post')
                if not post or not post.get('id'): raise ValueError('No Buffer receipt returned')
                result['newly_created'] = True
                if key == 'instagram' and not test and not instagram_daily_identity(post, issue):
                    result['unresolved_provider_post_id'] = post['id']
                    result['unverified_create_response'] = post
                    raise ValueError('Buffer create receipt does not verify the canonical Instagram reel; submission outcome unresolved')
            result.update({'post_id': post['id'], 'status': post.get('status'), 'due_at': post.get('dueAt'),
                           'created_at': post.get('createdAt'), 'external_url': post.get('externalLink'),
                           'assets': post.get('assets', []), 'provider_text': post.get('text'), 'error': None})
            if trial:
                result['expected_thread'] = morning_thread(issue)
                result['thread_config_verified'] = x_thread_matches_format(post, issue)
                if not result['thread_config_verified']:
                    raise ValueError('Existing X post does not verify the requested two-part thread; no duplicate submission')
            result['schedule_verified'] = bool(due and post.get('dueAt') and abs((parse_time(due) - parse_time(post['dueAt'])).total_seconds()) <= 2 and post.get('status') in BLOCKING)
            result['provider_sent'] = post.get('status') == 'sent'
            result['delivery_state'] = {'buffer': 'queued', 'pending': 'queued',
                                        'scheduled': 'scheduled', 'processing': 'sending',
                                        'sending': 'sending', 'sent': 'sent',
                                        'error': 'failed', 'failed': 'failed'}.get(post.get('status'), 'unknown')
            result['existing_delivery'] = not test and post.get('status') in BLOCKING
            if post.get('status') not in BLOCKING:
                result['error'] = 'Buffer status is not scheduled or delivered: ' + str(post.get('status'))
            result['public_visibility'] = 'not_independently_verified'
            if post.get('externalLink'):
                # Production X copy identifies the edition by its dated link,
                # rather than spelling out the display date used by reels.
                required_public = ([morning_thread(issue)[0]['text'][:44]] if trial else
                                   [marker] if marker else [issue['url'] if key == 'x' else issue['displayDate']])
                result['public_probe'] = probe(post['externalLink'], required_public)
                if trial:
                    result['public_verification_scope'] = 'root_only; child publication not independently verified by this receipt'
                if result['public_probe']['content_verified']: result['public_visibility'] = 'verified'
        except Exception as exc:
            result['error'] = str(exc)[:1200]
        save(path, record)
    if action == 'schedule_daily':
        record['channels']['youtube'] = youtube_external_receipt()
        coverage = selected or daily_channels
    else:
        coverage = selected
    record['all_scheduled'] = bool(coverage) and all(record['channels'][k].get('schedule_verified') and not record['channels'][k].get('error') for k in coverage)
    record['daily_idempotent'] = bool(coverage) and not test and all(record['channels'][k].get('existing_delivery') and not record['channels'][k].get('error') for k in coverage)
    record['all_provider_sent'] = bool(coverage) and all(record['channels'][k].get('provider_sent') and not record['channels'][k].get('error') for k in coverage)
    record['all_public_verified'] = bool(coverage) and all(record['channels'][k].get('public_visibility') == 'verified' for k in coverage)
    record['all_daily_channels_provider_sent'] = all(record['channels'].get(k, {}).get('provider_sent') and not record['channels'].get(k, {}).get('error') for k in daily_channels)
    record['all_daily_channels_scheduled'] = all(
        (entry := record['channels'].get(k, {})).get('schedule_verified')
        and not entry.get('error') and entry.get('due_at')
        and parse_time(entry['due_at']) == target_due for k in daily_channels)
    youtube_receipt = record['channels'].get('youtube') or {}
    record['youtube_success'] = bool(youtube_receipt.get('metricool_receipt') and youtube_receipt.get('provider_sent'))
    record['youtube_failed'] = False
    record['email_verified'] = False
    record['complete'] = False
    save(path, record)
    print('BUFFER_RECEIPT ' + json.dumps(record, ensure_ascii=False))
    if action == 'audit': return 0
    if action == 'schedule_daily' and not selected:
        return 0
    return 0 if (record['all_provider_sent'] if verify else (record['all_scheduled'] or record['daily_idempotent'])) else 1

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    try:
        request = json.loads((ROOT / 'data/social-trigger.json').read_text())
        raise SystemExit(run(request, args.verify))
    except Exception as exc:
        print('BUFFER_ERROR ' + str(exc), file=sys.stderr)
        raise SystemExit(1)



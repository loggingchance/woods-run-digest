import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_queue as q
from delivery_policy import daily_buffer_channels, load_policy, resolve, youtube_external_receipt

ROOT = Path(__file__).resolve().parents[1]
ISSUE = {
    'date': '2026-12-30',
    'displayDate': 'December 30, 2026',
    'url': '/2026/12/30/',
    'socialText': 'Daily news',
}
DUE = '2026-12-30T11:00:00Z'
X_CHANNEL = {'id': q.TARGETS['x'][2], 'service': 'twitter', 'name': 'ForestBizSchool'}
IG_CHANNEL = {'id': q.TARGETS['instagram'][2], 'service': 'instagram', 'name': 'northeastforests'}
YT_CHANNEL = {'id': q.TARGETS['youtube'][2], 'service': 'youtube', 'name': 'Logging Chance'}
POLICY = json.loads((ROOT / 'data/delivery-policy.json').read_text())


def scheduled_x():
    return {
        'id': 'x-daily',
        'text': 'Daily news\n\nhttps://woodsrun.forestenterprise.org/2026/12/30/',
        'status': 'scheduled',
        'dueAt': DUE,
        'createdAt': '2026-12-30T09:55:23.434Z',
        'channelId': X_CHANNEL['id'],
        'assets': [],
    }


def scheduled_ig():
    return {
        'id': 'ig-daily',
        'text': 'Woods Run Digest — December 30, 2026',
        'status': 'scheduled',
        'dueAt': DUE,
        'createdAt': '2026-12-30T09:55:26.304Z',
        'channelId': IG_CHANNEL['id'],
        'assets': [{
            'source': 'https://raw.githubusercontent.com/loggingchance/woods-run-digest/main/assets/videos/2026-12-30.mp4',
            'mimeType': 'video/mp4',
        }],
    }


class DailyMetricoolYoutubeTests(unittest.TestCase):
    def test_computed_daily_channels_are_exactly_x_and_instagram(self):
        self.assertEqual(daily_buffer_channels(), ['x', 'instagram'])
        request = resolve(POLICY, datetime.fromisoformat('2026-12-30T03:30:00-07:00'))
        self.assertEqual(request['action'], 'schedule_daily')
        self.assertEqual(request['channels'], ['x', 'instagram'])
        self.assertEqual(request['due_at'], '2026-12-30T11:00:00Z')

    def test_deadlines_remain_six_am_eastern(self):
        config = json.loads((ROOT / 'config/publisher.json').read_text())
        self.assertEqual(config['normal_target'], '06:00')
        self.assertEqual(config['recovery_targets'], ['06:10', '06:30'])
        self.assertEqual(config['schedule_timezone'], 'America/New_York')
        self.assertEqual(POLICY['daily']['time'], '04:00:00')
        self.assertEqual(config['buffer_daily_channels'], ['x', 'instagram'])

    def test_non_daily_test_channels_still_include_youtube(self):
        request = resolve(POLICY, datetime.fromisoformat('2026-10-08T15:35:00-06:00'))
        self.assertEqual(request['action'], 'schedule_test')
        self.assertEqual(request['channels'], ['x', 'instagram', 'youtube'])

    def test_youtube_is_external_and_not_successful_without_receipt(self):
        receipt = youtube_external_receipt()
        self.assertEqual(receipt['handler'], 'metricool')
        self.assertEqual(receipt['owner'], 'Mac Super')
        self.assertEqual(receipt['status'], 'externally_handled')
        self.assertIsNone(receipt['error'])
        self.assertFalse(receipt['provider_sent'])
        self.assertTrue(receipt['receipt_required_for_success'])

    def test_daily_request_with_youtube_creates_nothing_for_youtube(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / 'data/buffer-delivery/daily-2026-12-30.json'
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps({
                'channels': {
                    'youtube': {
                        'error': 'Buffer rejected scheduling: Automatic publishing to YouTube is not available on the Free plan right now.',
                        'attempt_started_at': '2026-12-30T09:55:27.362231Z',
                    }
                }
            }))
            request = {
                'action': 'schedule_daily',
                'date': ISSUE['date'],
                'due_at': DUE,
                'channels': ['x', 'instagram', 'youtube'],
            }
            posts = {
                X_CHANNEL['id']: [scheduled_x()],
                IG_CHANNEL['id']: [scheduled_ig()],
            }
            with patch.object(q, 'ROOT', root), patch.object(q, 'load_issue', return_value=ISSUE), \
                 patch.object(q, 'now', return_value=datetime(2026, 12, 30, 10, tzinfo=timezone.utc)), \
                 patch.object(q, 'get_channels', return_value=('org', [X_CHANNEL, IG_CHANNEL, YT_CHANNEL])), \
                 patch.object(q, 'recent', side_effect=lambda org, channel, fields=q.POST_FIELDS: posts[channel]), \
                 patch.object(q, 'gql') as mutate, redirect_stdout(io.StringIO()):
                self.assertEqual(q.run(request), 0)
                self.assertFalse(mutate.called)
            record = json.loads(receipt.read_text())
            self.assertEqual(record['requested_channels'], ['x', 'instagram'])
            self.assertEqual(record['required_daily_channels'], ['x', 'instagram'])
            self.assertEqual(record['channels']['youtube']['status'], 'externally_handled')
            self.assertIsNone(record['channels']['youtube']['error'])
            self.assertFalse(record['youtube_failed'])
            self.assertFalse(record['youtube_success'])
            self.assertTrue(record['daily_idempotent'])
            self.assertNotIn('youtube', [call.args[1]['input']['channelId'] for call in mutate.call_args_list if call.args])

    def test_rerun_for_already_scheduled_date_creates_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / 'data/buffer-delivery/daily-2026-12-30.json'
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps({'channels': {
                'x': {'post_id': 'x-daily'},
                'instagram': {'post_id': 'ig-daily'},
            }}))
            request = {'action': 'schedule_daily', 'date': ISSUE['date'], 'due_at': DUE}
            posts = {
                X_CHANNEL['id']: [scheduled_x()],
                IG_CHANNEL['id']: [scheduled_ig()],
            }
            with patch.object(q, 'ROOT', root), patch.object(q, 'load_issue', return_value=ISSUE), \
                 patch.object(q, 'now', return_value=datetime(2026, 12, 30, 10, tzinfo=timezone.utc)), \
                 patch.object(q, 'get_channels', return_value=('org', [X_CHANNEL, IG_CHANNEL, YT_CHANNEL])), \
                 patch.object(q, 'recent', side_effect=lambda org, channel, fields=q.POST_FIELDS: posts[channel]), \
                 patch.object(q, 'gql') as mutate, redirect_stdout(io.StringIO()):
                self.assertEqual(q.run(request), 0)
                self.assertEqual(q.run(request), 0)
                self.assertFalse(mutate.called)
            record = json.loads(receipt.read_text())
            self.assertEqual(record['channels']['x']['post_id'], 'x-daily')
            self.assertEqual(record['channels']['instagram']['post_id'], 'ig-daily')
            self.assertTrue(record['channels']['x']['existing_delivery'])
            self.assertTrue(record['channels']['instagram']['existing_delivery'])
            self.assertEqual(record['channels']['youtube']['handler'], 'metricool')

    def test_youtube_only_daily_recovery_does_not_contact_buffer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / 'data/buffer-delivery/daily-2026-12-30.json'
            receipt.parent.mkdir(parents=True)
            request = {
                'action': 'schedule_daily',
                'date': ISSUE['date'],
                'due_at': DUE,
                'channels': ['youtube'],
            }
            with patch.object(q, 'ROOT', root), patch.object(q, 'load_issue', return_value=ISSUE), \
                 patch.object(q, 'get_channels') as channels, patch.object(q, 'gql') as mutate, \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(q.run(request), 0)
                self.assertFalse(channels.called)
                self.assertFalse(mutate.called)
            record = json.loads(receipt.read_text())
            self.assertEqual(record['requested_channels'], [])
            self.assertEqual(record['channels']['youtube']['status'], 'externally_handled')
            self.assertFalse(record['youtube_success'])

    def test_daily_source_cannot_schedule_youtube_through_buffer(self):
        queue = (ROOT / 'scripts/buffer_queue.py').read_text()
        policy = (ROOT / 'scripts/delivery_policy.py').read_text()
        handoff = (ROOT / 'scripts/delivery_after_prepare.py').read_text()
        legacy = (ROOT / 'scripts/post_to_buffer.py').read_text()
        adapter = (ROOT / 'scripts/buffer_adapter.py').read_text()
        self.assertIn("selected = [k for k in requested if k != 'youtube']", queue)
        self.assertIn('Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled', queue)
        self.assertIn("DAILY_CHANNELS = ['x', 'instagram']", policy)
        self.assertIn("request['channels'] = [key for key in requested if key != 'youtube']", handoff)
        self.assertIn('Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled', legacy)
        self.assertIn('Daily WRD YouTube is handled by Metricool; Buffer scheduling and retries are disabled', adapter)

    def test_no_send_dry_run(self):
        env = dict(**{k: v for k, v in __import__('os').environ.items() if k != 'BUFFER_API_KEY'})
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/delivery_after_prepare.py'), '--dry-run'],
            cwd=ROOT, text=True, capture_output=True, env=env, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('DRY_RUN no-send', proc.stdout)
        self.assertIn('DAILY_BUFFER_CHANNELS ["x", "instagram"]', proc.stdout)
        self.assertIn('"handler": "metricool"', proc.stdout)
        self.assertNotIn('createPost', proc.stdout)
        self.assertNotIn('HANDOFF_FAILURE', proc.stderr)


if __name__ == '__main__':
    unittest.main()

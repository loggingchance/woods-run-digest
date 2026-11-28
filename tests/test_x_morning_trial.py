import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_queue as q


ISSUE = {
    'date':'2026-11-29', 'displayDate':'November 29, 2026', 'url':'/2026/11/29/',
    'socialText':'One useful point from the edition.',
    'xMorningHook':'One useful point from the edition. How does your crew handle it?',
}
DUE = '2026-11-29T11:00:00Z'
CHANNEL = {'id':q.TARGETS['x'][2]}


class XMorningTrialTests(unittest.TestCase):
    def payload(self):
        return q.make_input('x', CHANNEL, ISSUE, {}, DUE, None, trial=True)

    def test_bounded_dates_and_no_test_changes(self):
        self.assertFalse(q.x_trial('2026-11-28','schedule_daily'))
        self.assertTrue(q.x_trial('2026-11-29','schedule_daily'))
        self.assertTrue(q.x_trial('2026-12-12','schedule_daily'))
        self.assertFalse(q.x_trial('2026-12-13','schedule_daily'))
        self.assertFalse(q.x_trial('2026-11-29','schedule_test'))

    def test_exact_root_reply_and_slot(self):
        p = self.payload()
        parts = p['metadata']['twitter']['thread']
        self.assertEqual(len(parts),2)
        self.assertEqual(p['text'],ISSUE['xMorningHook'])
        self.assertEqual(p['text'],parts[0]['text'])
        self.assertNotIn('http',p['text'])
        self.assertEqual(parts[1]['text'],'Today’s Woods Run Digest: https://woodsrun.forestenterprise.org/2026/11/29/')
        self.assertEqual(p['assets'],[])
        self.assertEqual(p['mode'],'customScheduled')
        self.assertEqual(p['dueAt'],DUE)

    def test_no_shared_caption_changes_and_safe_fallback(self):
        issue = {**ISSUE,'xMorningHook':'Read https://other.org/'}
        p = q.make_input('x',CHANNEL,issue,{},DUE,None,trial=True)
        self.assertEqual(p['text'],ISSUE['socialText'])
        p = q.make_input('x',CHANNEL,ISSUE,{},DUE,None)
        self.assertNotIn('metadata',p)
        self.assertIn(ISSUE['url'],p['text'])
        media = {'video':{'url':'https://example.org/clip.mp4'}}
        for key in ('instagram','youtube'):
            self.assertEqual(q.make_input(key,CHANNEL,ISSUE,media,DUE,None),
                             q.make_input(key,CHANNEL,ISSUE,media,DUE,None,trial=True))

    def test_readback_and_duplicate_detection(self):
        p = self.payload()
        exact = {'id':'morning','text':p['text'],'metadata':p['metadata']['twitter'],'assets':[],'dueAt':DUE}
        self.assertTrue(q.x_thread_matches_format(exact,ISSUE))
        incomplete = {**exact,'metadata':{}}
        self.assertFalse(q.x_thread_matches_format(incomplete,ISSUE))
        self.assertEqual(q.x_trial_candidates([incomplete],ISSUE,{},DUE,DUE),[incomplete])
        copied = copy.deepcopy(exact)
        copied['metadata']['thread'][1]['text'] = 'Wrong reply'
        self.assertFalse(q.x_thread_matches_format(copied,ISSUE))
        old = {'id':'old','text':q.make_input('x',CHANNEL,ISSUE,{},DUE,None)['text'],'dueAt':DUE}
        noon = {**old,'id':'noon','dueAt':'2026-11-29T17:00:00Z'}
        self.assertEqual(q.x_trial_candidates([exact,old,noon],ISSUE,{},DUE,DUE),[exact,old])
        self.assertEqual(q.x_trial_candidates([noon],ISSUE,{'post_id':'noon'},DUE,DUE),[noon])

    def test_run_creates_once_and_verifies_separately(self):
        p = self.payload()
        post = {'id':'morning','text':p['text'],'metadata':p['metadata']['twitter'],
                'assets':[],'dueAt':DUE,'status':'scheduled'}
        sent = {**post,'status':'sent','externalLink':'https://x.com/ForestBizSchool/status/123'}
        request = {'action':'schedule_daily','date':ISSUE['date'],'due_at':DUE,'channels':['x']}
        channel = {'id':CHANNEL['id'],'service':'twitter','name':'ForestBizSchool'}
        with tempfile.TemporaryDirectory() as tmp, patch.object(q,'ROOT',Path(tmp)), \
             patch.object(q,'load_issue',return_value=ISSUE), \
             patch.object(q,'now',return_value=datetime(2026,11,29,10,tzinfo=timezone.utc)), \
             patch.object(q,'get_channels',return_value=('org',[channel])), \
             patch.object(q,'recent',side_effect=[[],[sent]]), patch.object(q,'preflight',return_value={}), \
             patch.object(q,'gql',return_value={'createPost':{'post':post}}) as mutation, \
             patch.object(q,'probe',return_value={'content_verified':True}), redirect_stdout(io.StringIO()):
            self.assertEqual(q.run(request),0)
            self.assertEqual(q.run(request,verify=True),0)
            self.assertEqual(mutation.call_count,1)
            delivery = json.loads((Path(tmp)/'data/buffer-delivery/daily-2026-11-29.json').read_text())['channels']['x']
            self.assertTrue(delivery['thread_config_verified'])
            self.assertTrue(delivery['provider_sent'])
            self.assertIn('root_only',delivery['public_verification_scope'])


if __name__=='__main__':
    unittest.main()

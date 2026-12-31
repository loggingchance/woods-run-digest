import copy, json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import pareto_card_queue as p
class TestCard(unittest.TestCase):
    def setUp(self):
        self.r=json.loads((ROOT/'data/fbs-pareto-trigger.json').read_text())
    def test_validation(self):
        p.validate(self.r,self.r['date'])
        publish=copy.deepcopy(self.r);publish['action']='publish'
        with self.assertRaises(AssertionError): p.validate(publish,'2000-01-01')
        r=copy.deepcopy(self.r);r['asset']='assets/cards/bad.jpg'
        with self.assertRaises(AssertionError): p.validate(r,r['date'])
    def test_duplicate(self):
        self.assertTrue(p.match({'id':'old','text':self.r['captions']['x']},self.r,'x',{}))
        self.assertTrue(p.match({'id':'old','text':'Oregon Christmas tree data: 85.9% vs 7.9%'},self.r,'instagram',{}))
        self.assertTrue(p.match({'id':'old','assets':[{'source':p.RAW+self.r['asset']}]},self.r,'x',{}))
        self.assertFalse(p.match({'id':'other','text':'Woods Run Digest','assets':[{'source':'daily.mp4'}]},self.r,'x',{}))
    def test_payload(self):
        for key,service in p.CHANNELS.items():
            x=p.payload(self.r,key)
            self.assertEqual(x['mode'],'shareNow')
            self.assertEqual(x['channelId'],service[2])
            self.assertEqual(x['assets'],[{'image':{'url':p.RAW+self.r['asset']}}])
        self.assertEqual(p.payload(self.r,'instagram')['metadata']['instagram']['type'],'post')
if __name__=='__main__': unittest.main()

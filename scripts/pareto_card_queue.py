#!/usr/bin/env python3
"""Dedicated FBS 80/20 card publisher. Never touches WRD issue or recruitment queues."""
import hashlib, json, re, subprocess, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import buffer_queue as b

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = {'x': ('twitter','ForestBizSchool','6843193ed6d25b49a145ff6e'),
            'instagram': ('instagram','northeastforests','6844cc71d6d25b49a1de682e')}
RAW = 'https://raw.githubusercontent.com/loggingchance/woods-run-digest/main/'
ET = ZoneInfo('America/New_York')
MUTATION = 'mutation ParetoCard($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{'+b.POST_FIELDS+'}} ... on MutationError{message}}}'
def utc(): return datetime.now(timezone.utc).isoformat()
def norm(s): return ' '.join((s or '').casefold().split())
def validate(req, current=None):
    assert req['action'] in ('publish','audit','verify')
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2}',req['date'])
    if req['action']=='publish':
        assert req['date']==(current or datetime.now(ET).date().isoformat()),'Refusing stale/future publication'
    assert req['asset']==f"assets/fbs-pareto/{req['date']}.jpg"
    assert re.fullmatch(r'[0-9a-f]{64}',req['sha256'])
    assert req['source_url'].startswith('https://')
    assert set(req['captions'])==set(CHANNELS)
    assert all(req['source_url'] in text and len(text)>30 for text in req['captions'].values())
    assert len(re.sub(r'https://\S+', 'x'*23, req['captions']['x']))<=280
    assert len(req['captions']['instagram'])<=2200
    assert len(req['match_terms'])>=3 and all(isinstance(t,str) and len(t)>=3 for t in req['match_terms'])
def match(post, req, key, receipt):
    text=norm(post.get('text'))
    asset=RAW+req['asset']
    return bool(post.get('id')==receipt.get('post_id') and receipt.get('post_id')) or text==norm(req['captions'][key]) or all(norm(term) in text for term in req['match_terms']) or any(a.get('source')==asset for a in (post.get('assets') or []))
def payload(req, key):
    p={'channelId':CHANNELS[key][2],'text':req['captions'][key],
       'assets':[{'image':{'url':RAW+req['asset']}}],
       'schedulingType':'automatic','mode':'shareNow','source':'fbs-pareto-fact-cards',
       'saveToDraft':False,'needsApproval':False}
    if key=='instagram':
        p['metadata']={'instagram':{'type':'post','shouldShareToFeed':True}}
    return p
def checkpoint(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
    subprocess.run(['git','add',str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    if subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode:
        subprocess.run(['git','commit','-m','Record FBS 80/20 card provider receipt'],cwd=ROOT,check=True)
        subprocess.run(['git','pull','--rebase','origin','main'],cwd=ROOT,check=True)
        subprocess.run(['git','push','origin','HEAD:main'],cwd=ROOT,check=True)
def asset_preflight(req):
    data=(ROOT/req['asset']).read_bytes()
    assert data[:2]==b'\xff\xd8' and len(data)<5_000_000 and hashlib.sha256(data).hexdigest()==req['sha256']
    for _ in range(6):
        try:
            with urllib.request.urlopen(RAW+req['asset'],timeout=20) as resp:
                if resp.status==200 and hashlib.sha256(resp.read()).hexdigest()==req['sha256']: return
        except Exception: pass
        time.sleep(5)
    raise RuntimeError('Public asset hash not verified; no mutation')
def get_matching(org,key,req,record):
    posts=b.recent(org,CHANNELS[key][2])
    found=[p for p in posts if match(p,req,key,record)]
    print('DUPLICATE_SCAN '+json.dumps({'channel':key,'posts_checked':len(posts),'matches':[{k:p.get(k) for k in ('id','status','externalLink')} for p in found]}),flush=True)
    assert len(found)<=1,'Multiple matching posts; no mutation'
    return found[0] if found else None
def validate_post(post,key,req):
    assert post['channelId']==CHANNELS[key][2]
    assert post.get('status') in b.BLOCKING,'Provider post failed or unknown; no retry'
    assert post.get('assets'),'Matching post has no image; reconcile manually'
    assert any(a.get('mimeType')=='image/jpeg' or (a.get('source') or '').lower().endswith(('.jpg','.jpeg')) for a in post['assets']),'Matching post lacks JPEG; reconcile manually'
def run():
    req=json.loads((ROOT/'data/fbs-pareto-trigger.json').read_text())
    validate(req)
    if req['action']=='publish': asset_preflight(req)
    org,channels=b.get_channels()
    failed=[]
    for key,(service,name,cid) in CHANNELS.items():
        try:
            ch=[c for c in channels if c['id']==cid and c['service']==service and c['name'].casefold()==name.casefold()]
            assert len(ch)==1 and not ch[0]['isDisconnected'] and not ch[0]['isLocked'] and not ch[0]['isQueuePaused'],'Target unavailable'
            path=ROOT/'data/fbs-pareto-receipts'/f"{req['date']}-{key}.json"
            immutable={k:v for k,v in req.items() if k!='action'}
            record=json.loads(path.read_text()) if path.exists() else {'request':immutable,'channel':key}
            assert record['request']==immutable and record['channel']==key,'Receipt already bound to different request'
            existing=get_matching(org,key,req,record)
            if existing:
                validate_post(existing,key,req)
                record['post_id']=existing['id'];record['provider_post']=existing
                if req['action']!='audit': checkpoint(path,record)
            elif req['action']=='publish':
                assert not record.get('attempt_started_at'),'Unresolved previous attempt; no retry'
                record['attempt_started_at']=utc(); checkpoint(path,record)
                # Recheck after durable reservation before the sole mutation.
                existing=get_matching(org,key,req,record)
                if not existing:
                    result=b.gql(MUTATION,{'input':payload(req,key)})['createPost']
                    if result.get('message'): raise RuntimeError(result['message'])
                    existing=result.get('post')
                    assert existing and existing.get('id'),'Missing receipt; no retry'
                record['post_id']=existing['id'];record['provider_post']=existing;checkpoint(path,record)
                validate_post(existing,key,req)
            print('PARETO_RECEIPT '+json.dumps(record,ensure_ascii=False),flush=True)
            if req['action']=='verify': assert existing,'No matching post'
        except Exception as e:
            failed.append(key);print(f'CHANNEL_BLOCKED {key}: {e}',flush=True)
    # Independently read back each accepted post; never submit a second post.
    if req['action'] in ('publish','verify'):
        for key in CHANNELS:
            path=ROOT/'data/fbs-pareto-receipts'/f"{req['date']}-{key}.json"
            if not path.exists(): continue
            record=json.loads(path.read_text())
            if not record.get('post_id'): continue
            try:
                for _ in range(16 if req['action']=='publish' else 1):
                    post=get_matching(org,key,req,record)
                    assert post and post['id']==record['post_id'],'Provider receipt missing'
                    validate_post(post,key,req)
                    if post.get('status')=='sent' and post.get('externalLink'): break
                    if req['action']=='publish': time.sleep(10)
                record['provider_post']=post; record['checked_at']=utc();checkpoint(path,record)
                print('PARETO_READBACK '+json.dumps({'channel':key,'post':post},ensure_ascii=False),flush=True)
                if post.get('status')!='sent' or not post.get('externalLink'): failed.append(key)
            except Exception as e:
                failed.append(key);print(f'VERIFICATION_BLOCKED {key}: {e}',flush=True)
    if failed: raise RuntimeError('Unconfirmed channels: '+','.join(sorted(set(failed))))
if __name__=='__main__': run()

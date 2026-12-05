"""One-time owner-approved Dec 8 Harvest Fuel posts; not the morning Digest."""
from pathlib import Path
from datetime import timedelta
import hashlib
import json
import os
import sys
import urllib.request
import buffer_queue as b

DUE = '2026-12-08T14:00:00Z'
ASSET = 'assets/promos/2026-12-08-harvest-fuel.jpg'
X = 'USDA wants harvest fuel data by Dec. 10. This is a request for industry evidence, not an application deadline. Timber eligibility is still open. Woods to Wheels separates fuel in the woods from trucking.\n\nhttps://fuel.vtfbs.com/\nhttps://www.fsa.usda.gov/hfr'
IG = 'USDA wants harvest fuel data by Dec. 10. The Farm Service Agency is asking for representative on-farm equipment fuel use per treated acre, by harvest practice, with road trucking reported separately.\n\nThis is a request for industry evidence, not an application deadline. USDA has not announced whether timber qualifies.\n\nThe Forest Business School’s Woods to Wheels briefing separates harvesting from road haul and links to regional field studies: fuel.vtfbs.com\n\nOfficial instructions: fsa.usda.gov/hfr'
TARGETS = [('instagram','northeastforests',IG)] # X already verified; do not touch.
RECEIPT = Path('harvest-fuel-buffer-receipt.json')
MARK = 'USDA wants harvest fuel data by Dec. 10.'

def save(records):
    RECEIPT.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')

def main():
    due=b.parse_time(DUE)
    if not b.now()+timedelta(minutes=2) < due:
        raise ValueError('Scheduled time passed; do not publish immediately')
    if os.environ.get('GITHUB_RUN_ATTEMPT') != '1':
        raise ValueError('Not a first run; reconcile prior provider intent before retrying')
    commit=os.environ.get('GITHUB_SHA','')
    if len(commit)!=40 or any(c not in '0123456789abcdef' for c in commit):
        raise ValueError('Missing immutable media revision')
    url=f'https://raw.githubusercontent.com/loggingchance/woods-run-digest/{commit}/{ASSET}'
    local=Path(ASSET).read_bytes()
    with urllib.request.urlopen(url,timeout=20) as r:
        if r.status!=200 or hashlib.sha256(r.read()).digest()!=hashlib.sha256(local).digest():
            raise ValueError('Instagram public media missing or different')
    org,channels=b.get_channels()
    records={}
    for service,account,caption in TARGETS:
        try:
            exact=[c for c in channels if c.get('service')==service and c.get('name','').lstrip('@').casefold()==account.casefold()]
            if len(exact)!=1 or any(exact[0].get(k) for k in ('isDisconnected','isLocked','isQueuePaused')):
                raise ValueError('Expected connected account is not available')
            channel=exact[0]['id']
            found=[x for x in b.recent(org,channel) if MARK in (x.get('text') or '')
                   and ('fuel.vtfbs.com' in (x.get('text') or ''))]
            if len(found)>1: raise ValueError('Multiple similar existing posts; never duplicate')
            if found:
                post=found[0]
            else:
                records[service]={'state':'attempt_started','account':account,'due_at':DUE};save(records)
                print('BUFFER_ATTEMPT '+service,flush=True)
                payload={'channelId':channel,'text':caption,'assets':[],'mode':'customScheduled',
                         'schedulingType':'automatic','dueAt':DUE,'source':'fbs-harvest-fuel-standalone',
                         'saveToDraft':False,'needsApproval':False}
                if service=='instagram':
                    payload['assets']=[{'image':{'url':url}}]
                    payload['metadata']={'instagram':{'type':'post','shouldShareToFeed':True}}
                q=('mutation M($input: CreatePostInput!) { createPost(input:$input) { '
                   '... on PostActionSuccess { post { '+b.POST_FIELDS+' } } ... on MutationError { message } } }')
                result=b.gql(q,{'input':payload}).get('createPost',{})
                if result.get('message'): raise ValueError(result['message'])
                post=result.get('post') or {}
            if not post.get('id'):
                raise ValueError('Provider outcome uncertain; do not retry')
            records[service]={'state':'accepted','account':account,'id':post['id'],'status':post.get('status'),
                              'due_at':post.get('dueAt'),'assets':post.get('assets',[])}
            save(records)
            verified=(post.get('text')==caption and post.get('status') in ('scheduled','buffer','sent')
                      and post.get('dueAt') and abs((b.parse_time(post['dueAt'])-due).total_seconds())<=2
                      and (service!='instagram' or any((i.get('source','').endswith('/'+ASSET) or i.get('mimeType','').startswith('image/')) for i in post.get('assets',[]))))
            if not verified:
                raise ValueError('Provider accepted, but text, time, state or image could not be verified; do not retry')
            records[service]['state']='verified'
        except Exception as exc:
            records.setdefault(service,{})['error']=str(exc)[:800]
        save(records)
    print('HARVEST_FUEL_RECEIPT '+json.dumps(records,ensure_ascii=False),flush=True)
    return 0 if all(records.get(s,{}).get('state')=='verified' for s,_,_ in TARGETS) else 1
if __name__=='__main__':
    sys.exit(main())

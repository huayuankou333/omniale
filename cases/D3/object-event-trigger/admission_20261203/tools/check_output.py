"""Check the public output contract. Does not judge acoustic event correctness."""
import argparse,json,math,subprocess,re
from pathlib import Path
def check(root):
    root=Path(root);data=json.loads((root/'events.json').read_text());errors=[]
    assert isinstance(data['query_id'],str) and isinstance(data['events'],list)
    duration=data['duration_seconds'];assert duration>0
    ids=set()
    for p in data['events']:
        assert isinstance(p['event_id'],str) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}',p['event_id'])
        assert p['event_id'] not in ids;ids.add(p['event_id'])
        assert p['class'] in ['impact','friction']
        assert all(isinstance(p[k],(int,float)) and math.isfinite(p[k]) for k in ['start','end','confidence'])
        assert 0<=p['start']<p['end']<=duration+.02 and 0<=p['confidence']<=1
        media=root/'review'/(p['event_id']+'.mp4');thumb=root/'review'/(p['event_id']+'.jpg')
        if not media.is_file() or not thumb.is_file():errors.append('missing review for '+p['event_id']);continue
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(media)]))
        if {s['codec_type'] for s in probe['streams']}!={'video','audio'}:errors.append('review missing video/audio '+p['event_id'])
        expected=min(duration,p['end']+1)-max(0,p['start']-1)
        if abs(float(probe['format']['duration'])-expected)>.15:errors.append('review context duration differs '+p['event_id'])
    lines=[json.loads(s) for s in (root/'triggers.jsonl').read_text().splitlines() if s.strip()]
    if len(lines)!=len(data['events']):errors.append('trigger count differs')
    elif any(any(a.get(k)!=b.get(k) for k in ['event_id','class','start','end']) for a,b in zip(lines,data['events'])):errors.append('trigger fields differ')
    if not (root/'index.html').is_file():errors.append('missing review index')
    if not (root/'target.png').is_file():errors.append('missing target preview')
    return {'contract_passed':not errors,'event_count':len(ids),'errors':errors,'content_scored':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');a=p.parse_args();print(json.dumps(check(a.output),ensure_ascii=False,indent=2))

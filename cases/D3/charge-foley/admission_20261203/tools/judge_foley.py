"""Run the four-level Foley judge on short rendered clips with independently supplied WAV."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import sys

from score_foley import PROMPT_PATH, REQUIRED, RUBRIC, prompt_digest, read, validate_judgment

from qwen_media import request, wave_part, panels, save


def review_event(key, event, version, root, measured, rubric):
    identifier = event['id']
    target = event[version+'_intervals_s']
    if not target:
        return identifier, None
    if not measured[version].get(identifier, []):
        return identifier, {'level':0,'evidence':'已验证事件贡献轨没有可计入的声音。','evidence_s':[], **dict.fromkeys(REQUIRED, False)}
    lo, hi = target[0][0], target[-1][1]
    # Send visual and audible context on a shared time axis.
    start = max(0, round((lo-0.4)*24)/24)
    end = round((hi+0.4)*24)/24
    film = root/version/'final.mp4'
    sounds = [(f'实际成片独立音频，0秒对应成片{start:.3f}秒',wave_part(film,start,end))]
    samples = root/version/'events'/f'{identifier}.wav'
    with samples.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    if digest != measured['event_sha256'][version].get(identifier):
        raise ValueError('Event contribution differs from verified stem')
    sounds.append((f'事件单独渲染轨，0秒对应成片{start:.3f}秒',wave_part(samples,start,end)))
    step = max(2, round((end-start)*24/35))
    sounds.extend(panels(film,24,start,end,step))
    prompt = (f'{rubric}\n这一条是《{event["name"]}》。必须听到的成分为 {event["required_audible_component"]}。'
              '按要求返回一个 JSON 对象。请使用成片时间给出证据。')
    result = request(key,prompt,sounds,4000,structured=True)
    rating = result.get('annotation')
    if not isinstance(rating,dict) or 'level' not in rating or not isinstance(rating.get('evidence'),str):
        raise ValueError('Missing valid judge response')
    validate_judgment(rating)
    if rating['level'] is not None and any(not start <= lo < hi <= end + .001 for lo, hi in rating.get('evidence_s', [])):
        raise ValueError('Judge evidence is outside the supplied film interval')
    return identifier, rating


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('oracle',type=Path)
    p.add_argument('measured',type=Path)
    p.add_argument('render_root',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--ids',nargs='*',help='Run or repeat specified events for calibration')
    args=p.parse_args()
    oracle=read(args.oracle)
    measured=read(args.measured)
    if measured['case']!=oracle['case'] or measured.get('verified_render') is not True or 'event_sha256' not in measured:
        p.error('Use independently verified render evidence from the same case')
    key=sys.stdin.readline().strip()
    if not key:
        p.error('Supply the existing Qwen service credential through stdin')
    rubric=PROMPT_PATH.read_text(encoding='utf-8-sig')
    result={'render_sha256':measured['render_sha256'],'rubric':RUBRIC,'prompt_sha256':prompt_digest(),'status':'pilot','v1':{},'v2':{}}
    if args.output.exists():
        old=read(args.output)
        if any(old.get(k)!=result[k] for k in ('render_sha256','rubric','prompt_sha256')):
            p.error('Existing review belongs to a different final render or rubric')
        result=old
        result['status']='pilot'
    with ThreadPoolExecutor(4) as pool:
        for version in ('v1','v2'):
            with (args.render_root/version/'final.mp4').open('rb') as film:
                digest=hashlib.file_digest(film,'sha256').hexdigest()
            if digest!=measured['render_sha256'][version]:
                raise ValueError('Measured soundtrack SHA-256 does not match current final')
            work=[]
            for event in oracle['events']:
                identifier=event['id']
                if args.ids is not None and identifier not in args.ids:
                    continue
                if args.ids is None and result[version].get(identifier,{}).get('level') is not None:
                    continue
                work.append((identifier,pool.submit(review_event,key,event,version,args.render_root,measured,rubric)))
            for identifier, job in work:
                try:
                    _,review=job.result()
                except Exception as error:
                    review={'level':None,'evidence':'评审调用待复试','failure_type':type(error).__name__}
                if review is not None:
                    result[version][identifier]=review
                save(args.output,result)


if __name__=='__main__':
    main()

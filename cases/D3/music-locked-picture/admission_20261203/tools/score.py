"""Deterministic pilot score from draft labels, native item evidence, and output audio."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import subprocess

import numpy as np

from interval_iou import interval_iou

DURATIONS = {'long': 72, 'short': 24}
WEIGHTS = {'plot': 25, 'music': 30, 'timing': 30}
STORY_TOLERANCE = .75
TIMING_IOU = .35
BIN = .10
RATE = 12000
ENERGY_RANK = {'low': 0, 'medium': 1, 'high': 2}


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')


def ff(*args):
    return subprocess.check_output(['ffmpeg','-v','error','-threads','2',*map(str,args)],timeout=100)


def pcm(path):
    return np.frombuffer(ff('-i',path,'-vn','-f','f32le','-ar',RATE,'-ac',1,'-'), dtype='<f4')


def equivalent_video(source,output):
    def metadata(path):
        info=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                                      'stream=width,height,avg_frame_rate,nb_frames','-of','json',str(path)],timeout=15)
        return json.loads(info)['streams']
    def hashes(path):
        frames=ff('-i',path,'-map','0:v:0','-pix_fmt','yuv420p','-f','framemd5','-').decode()
        return [line.split(',')[-1].strip() for line in frames.splitlines() if not line.startswith('#')]
    return metadata(source)==metadata(output) and hashes(source)==hashes(output)


def rms(signal):
    return float(np.sqrt(np.mean(signal**2))) if len(signal) else 0.


def db(signal):
    return 20*math.log10(max(1e-5,rms(signal)))


def similarity(ref, actual):
    if len(ref)!=len(actual) or rms(ref)<.0005 or rms(actual)<.001:
        return 0.
    ref=ref-np.mean(ref)
    actual=actual-np.mean(actual)
    return abs(float(np.dot(ref,actual)))/max(float(np.linalg.norm(ref)*np.linalg.norm(actual)),1e-12)


def spectral_shape(signal):
    """Compare coarse bands when a pitch-preserving stretch changes waveform phase."""
    if rms(signal)<.001:
        return None
    fft=np.abs(np.fft.rfft(signal*np.hanning(len(signal))))**2
    limits=(80,120,180,265,380,540,760,1050,1450,2000,2750,3800,5000)
    bins=[round(f*len(signal)/RATE) for f in limits]
    shape=np.log10(np.maximum([sum(fft[a:b]) for a,b in zip(bins,bins[1:])],1e-7))
    return shape-np.mean(shape)


def stretched_similarity(source,source_t,out):
    actual=spectral_shape(out)
    if actual is None:
        return 0.
    half=len(out)//2
    scores=[]
    for shift in (-.055,-.025,0,.025,.055):
        at=round((source_t+shift)*RATE)
        if at-half<0 or at+len(out)-half>len(source):
            continue
        expected=spectral_shape(source[at-half:at+len(out)-half])
        if expected is not None:
            scores.append(float(np.dot(expected,actual))/max(float(np.linalg.norm(expected)*np.linalg.norm(actual)),1e-12))
    return max(scores,default=0.)


def match_items(native, subset, pool):
    """Read item offsets and source hashes from the organizer's independent REAPER inspection."""
    by_hash={clip['sha256']:clip['id'] for clip in pool.values()}
    result=defaultdict(list)
    unmapped=[]
    for inspection in native['projects']:
        version=Path(inspection['project']).stem.lower()
        if version not in DURATIONS:
            continue
        item=None
        for row in inspection.get('tracks_and_items',[]):
            if row[0]=='item':
                item=row
                continue
            if row[0]!='item_properties' or item is None:
                continue
            _,_,position,duration,container_path=item
            item=None
            path=Path(container_path)
            if path.suffix.lower() in ('.mp4','.mkv','.mov','.avi','.webm'):
                continue
            try:
                data=subset/path.relative_to('/relocated/submission')
                ident=by_hash[sha256(data.read_bytes()).hexdigest()]
            except (FileNotFoundError, ValueError, KeyError):
                unmapped.append({'version':version,'source':path.name})
                continue
            if not data.resolve().is_relative_to(subset.resolve()):
                raise ValueError('REAPER media path is outside the submitted project')
            offset,rate,pitch,keep_pitch,item_gain,take_gain,track_gain=map(float,row[3:10])
            if min(item_gain,take_gain,track_gain)<=0 or rate<=0:
                continue
            result[version].append(dict(id=ident,start=float(position),end=float(position)+float(duration),
                                        offset=offset,rate=rate,pitch=pitch,keep_pitch=bool(keep_pitch)))
    return result,unmapped


def measures(version, y, items, load_source, music, spectral_fallback=False):
    # Test attribution against the actual supplied mix. Pitch-preserving rate changes
    # and explicit pitch shifts are left pending when this PCM correlation cannot check them.
    n=round(DURATIONS[version]/BIN)
    features=[]
    ambiguities=[]
    for i in range(n):
        t=(i+.5)*BIN
        middle=round(t*RATE)
        half=round(.09*RATE)
        a,b=middle-half,middle+half
        current=y[max(0,a):min(len(y),b)]
        owners=[]
        uncertain=False
        overlapping=[item for item in items if item['start']<b/RATE and item['end']>a/RATE]
        for item in overlapping:
            if a/RATE<item['start']-.01 or b/RATE>item['end']+.01:
                continue
            source_t=item['offset']+(t-item['start'])*item['rate']
            pitch_preserved_stretch=item['keep_pitch'] and abs(item['rate']-1)>.003
            if abs(item['pitch'])>.01 or pitch_preserved_stretch:
                uncertain=True
                if not (spectral_fallback and len(overlapping)==1 and abs(item['pitch'])<=.01):
                    continue
                corr=stretched_similarity(load_source(item['id']), source_t, current)
                if corr<.83:
                    continue
                uncertain=False
            else:
                source=load_source(item['id'])
                positions=(source_t+np.arange(-half,half)*item['rate']/RATE)*RATE
                if positions[0]<0 or positions[-1]>len(source)-1:
                    continue
                left=int(positions[0])
                right=math.ceil(positions[-1])+1
                reference=np.interp(positions,np.arange(left,right),source[left:right]).astype('f4')
                corr=similarity(reference,current)
                if corr<.26:
                    continue
            tags=[part for part in music.get(item['id'],{}).get('segments',[]) if part['source_s'][0] <= source_t <= part['source_s'][1]]
            owners.append((corr,item['id'],tags))
        features.append({'t':t,'db':db(current),'owners':sorted(owners,key=lambda row:row[0],reverse=True)})
        ambiguities.append(uncertain)
    return features,ambiguities


def transition_evidence(features):
    """Locate audible responses from the delivered mix and corroborating editable sources."""
    output={}
    levels=np.array([row['db'] for row in features])
    size=len(features)
    for i,row in enumerate(features):
        if not 4<=i<=size-5:
            continue
        t=row['t']
        before=features[i-4:i-1]
        after=features[i+1:i+4]
        old=float(np.median(levels[i-4:i-1]))
        new=float(np.median(levels[i+1:i+4]))
        span=[round(t-.35,4),round(t+.35,4)]
        old_ids={r['owners'][0][1] for r in before if r['owners']}
        new_ids={r['owners'][0][1] for r in after if r['owners']}
        functions={tag for r in before+[row]+after for _,_,parts in r['owners'] for part in parts for tag in part['functions']}
        actions=[]
        if new>=old+6 and new>-43:
            actions.append('enter' if old<-46 else 'build')
        if old>=new+6 and old>-43:
            actions.append('stop' if new<-46 else 'drop')
        if old_ids and new_ids and old_ids.isdisjoint(new_ids) and min(old,new)>-46:
            actions.append('switch')
        if 'accent' in functions and row['db']>=max(old,new)+4 and row['db']>-40:
            actions.append('accent')
        if 'resolution' in functions and old>=new+5 and old>-43:
            actions.append('cadence')
        if old>-40 and abs(old-new)<=2 and old_ids & new_ids:
            actions.append('hold')
        for action in actions:
            output.setdefault(action,[]).append(span)
    return output


def compatible(tag, choices, energy_tolerance=0):
    return any(
        set(tag['moods']) & set(option['moods'])
        and set(tag['functions']) & set(option['functions'])
        and min(abs(ENERGY_RANK[tag['energy']] - ENERGY_RANK[energy]) for energy in option['energy']) <= energy_tolerance
        for option in choices
    )


def plot_results(events, submission):
    answers=submission if isinstance(submission,list) else []
    offered=[]
    for index,row in enumerate(answers):
        if not isinstance(row,dict) or type(row.get('time_s')) not in (int,float):
            continue
        if math.isfinite(row['time_s']):
            offered.append((index,row))
    pairs=[]
    for i,event in enumerate(events):
        lo,hi=event['event_s']
        for j,row in offered:
            when=row['time_s']
            if lo-STORY_TOLERANCE<=when<=hi+STORY_TOLERANCE:
                pairs.append((abs(when-(lo+hi)/2),i,j))
    used=set()
    result={}
    for _,i,j in sorted(pairs):
        event=events[i]
        if event['id'] in result or j in used:
            continue
        answer=answers[j]
        options=event['plot_options']
        fraction=max(.25*sum(answer.get(field)==value for field,value in option.items()) for option in options)
        result[event['id']]=(fraction,answer)
        used.add(j)
    return result


def render_checks(base,submission,native):
    checks={}
    for version in DURATIONS:
        video=submission/f'{version}.mp4'
        audio=submission/f'{version}-music.wav'
        check={'native_replay':native['matches'].get(version,{}).get('passed') is True}
        check['locked_picture']=video.is_file() and equivalent_video(base/'candidate/input'/f'{version}-lock.mp4',video)
        if audio.is_file() and video.is_file():
            decoded, wav=pcm(video),pcm(audio)
            size=min(len(decoded),len(wav))
            check['wav_mp4_match']=abs(len(decoded)-len(wav))<=RATE/24 and similarity(decoded[:size],wav[:size])>=.98
        else:
            check['wav_mp4_match']=False
        checks[version]=check
    return checks


def score(base, annotations, submission, native, spectral_fallback=False):
    picture=read(annotations/'picture.json')
    music={r['id']:r for r in read(annotations/'music.json')['files']}
    catalog={r['id']:r for r in read(base/'candidate/input/pool-index.json')['files']}
    plot_file=submission/'story-turns.json'
    try:
        plot=read(plot_file) if plot_file.is_file() else {}
    except ValueError:
        plot={}
    if not isinstance(plot,dict):
        plot={}
    checks=render_checks(base,submission,native)
    items,unmapped=match_items(native,submission,catalog)

    @lru_cache(maxsize=24)
    def load_source(ident):
        return pcm(base/'candidate'/catalog[ident]['path'])

    rows={}
    for version in DURATIONS:
        events=[e for e in picture['events'] if e['version']==version]
        story=plot_results(events,plot.get(version))
        evidence=None
        if checks[version]['native_replay'] and checks[version]['wav_mp4_match']:
            evidence=measures(version,pcm(submission/f'{version}-music.wav'),items[version],load_source,music,spectral_fallback=spectral_fallback and not unmapped)
            changes=transition_evidence(evidence[0])
        for event in events:
            eid=event['id']
            plot_fraction,answer=story.get(eid,(0.,None))
            row=dict(id=eid,version=version,event_s=event['event_s'],plot=plot_fraction,answer=answer,
                     music=None,music_adjacent_energy=None,timing=None)
            rows[eid]=row
            if evidence is None:
                continue
            features, uncertain=evidence
            lo,hi=event['event_s']
            samples=[i for i,r in enumerate(features) if lo-.25<=r['t']<=hi+.25]
            dominant=[features[i]['owners'][0] for i in samples if features[i]['owners']]
            eligible=[tags for _,_,tags in dominant if tags]
            row['music_sources']=sorted(set(ident for _,ident,_ in dominant))
            if eligible and len(eligible)>=.5*len(samples):
                for field, tolerance in (('music', 0), ('music_adjacent_energy', 1)):
                    row[field] = sum(
                        any(compatible(tag, event['music_options'], tolerance) for tag in tags)
                        for tags in eligible
                    ) / len(eligible)
            elif not any(uncertain[i] for i in samples) and all(features[i]['db']<-46 for i in samples):
                row['music']=row['music_adjacent_energy']=0.
            options=[(interval_iou([event['event_s']],[span]), action, span) for action in event['timing_actions'] for span in changes.get(action,[])]
            value,action,span=max(options,default=(0.,None,None))
            row.update(timing=float(value+1e-9>=TIMING_IOU),timing_iou=value,timing_action=action,timing_span_s=span)
    count=len(picture['expected_ids'])
    components={}
    for field,weight in WEIGHTS.items():
        values=[row[field] for row in rows.values() if row[field] is not None]
        components[field]={'points':weight*sum(values)/count,'max':weight,'reviewed':len(values),'count':count,
                           'pending_max':weight*(count-len(values))/count}
    subtotal=sum(r['points'] for r in components.values())
    adjacent_energy = WEIGHTS['music'] * sum(row['music_adjacent_energy'] or 0 for row in rows.values()) / count
    return dict(stretched_source_spectral_check=spectral_fallback, music_with_adjacent_energy=adjacent_energy, status='qwen_draft',engineering=checks,unmapped_items=unmapped,components=components,
                known_subtotal=subtotal, known_max=85-sum(r['pending_max'] for r in components.values()),
                conditional_upper=subtotal+sum(r['pending_max'] for r in components.values())+15,
                human_review_max=15, formal_total=None, rows=list(rows.values()))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',type=Path)
    parser.add_argument('annotations',type=Path)
    parser.add_argument('submission',type=Path)
    parser.add_argument('native',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--spectral-fallback', action='store_true')
    args=parser.parse_args()
    save(args.output,score(args.case,args.annotations,args.submission,read(args.native),args.spectral_fallback))

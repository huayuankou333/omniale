"""Measure timing on actual rendered sound using frozen annotated reference events."""
from pathlib import Path
import argparse
import json
import hashlib
import re
import subprocess
import sys

import numpy as np


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def comparison(expected, actual, tolerate_codec=False):
    limit = min(len(expected), len(actual))
    if not limit or abs(len(expected)-len(actual)) > (800 if tolerate_codec else 0):
        return False
    signal = float(np.mean(expected[:limit]**2))
    noise = float(np.mean((expected[:limit]-actual[:limit])**2))
    if tolerate_codec:
        return noise <= max(1e-12, .01*signal)
    return noise <= 1e-6


def measure_anchors(cue, alignment, render_start, reference_start):
    if not alignment.get('valid') or alignment['path_cost'] > 1.5:
        return {}
    # Collapse repeated reference-side DTW indices before mapping each interval.
    path = np.asarray(alignment['path'], dtype=float)
    if len(path) < 2:
        return {}
    source, first = np.unique(path[:, 0], return_index=True)
    stop = np.r_[first[1:], len(path)]
    mapped = np.array([np.median(path[a:b, 1]) for a,b in zip(first,stop)])
    if len(source) < 2:
        return {}
    hop = float(np.median(np.diff(source)))
    # Feature times describe bins. Extend interpolation to bin edges only.
    source = np.r_[source[0]-hop/2, source, source[-1]+hop/2]
    mapped = np.r_[mapped[0]-hop/2, mapped, mapped[-1]+hop/2]
    result = {}
    for anchor in cue.get('anchors', []):
        left, right = np.array(anchor['reference_audio_s']) + cue['start_s'] - reference_start
        left, right = max(left, source[0]), min(right, source[-1])
        if right <= left:
            continue
        a,b = np.interp([left,right], source, mapped) + render_start
        a = max(render_start, float(a))
        if b > a:
            result[anchor['id']] = [[a,float(b)]]
    return result


def technical(media, loudness_target):
    probe = subprocess.run(['ffmpeg','-v','info','-i',str(media),'-vn','-af',
                            f'loudnorm=I={loudness_target}:TP=-1:LRA=11:print_format=json',
                            '-f','null','-'],capture_output=True,text=True,check=True)
    result = json.loads(re.findall(r'\{\s*"input_i".*?\}',probe.stderr,re.S)[-1])
    decoded = subprocess.check_output(['ffmpeg','-v','error','-i',str(media),'-vn','-f','f32le','-'])
    samples = np.frombuffer(decoded,dtype='<f4')
    return {'loudness_pass':abs(float(result['input_i'])-loudness_target)<=3,
            'true_peak_pass':float(result['input_tp'])<=-1,
            'no_clipping':bool(np.all(np.abs(samples)<.99999)),
            'loudness_lufs':result['input_i'],'true_peak_dbtp':result['input_tp']}


def merged_length(spans):
    last = float('-inf')
    total = 0.
    for start,end in sorted(spans):
        total += max(0,end-max(last,start))
        last = max(last,end)
    return total


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case_root',type=Path)
    parser.add_argument('submission',type=Path)
    parser.add_argument('frozen_oracle',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--pilot-draft', action='store_true')
    args=parser.parse_args()
    oracle=read(args.frozen_oracle)
    if oracle.get('status') != ('draft' if args.pilot_draft else 'frozen'):
        parser.error('Expected reviewed and frozen timing cues')
    case=oracle['case']
    root=args.case_root.resolve()
    submission=args.submission.resolve()
    sys.path.insert(0,str(root/'infrastructure'))
    import metrics
    import native
    output=args.output.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    audit=output.parent/(output.stem+'-native')
    audit.mkdir(exist_ok=False)
    plan=read(submission/'reaper/executed_plan.json')
    public=root/'public/input'
    manifest=read(public/'candidate_manifest.json')
    inputs={row['id']:row for row in manifest['candidates']}
    def hash_audio(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    for track in plan['tracks']:
        for item in track['items']:
            used_path=Path(item['path'])
            candidate=inputs[used_path.stem]
            trusted_path=public/candidate['path']
            if hash_audio(trusted_path)!=candidate['sha256']:
                raise ValueError(f"Changed candidate media {candidate['id']}")
            if used_path.is_absolute() and used_path.is_file() and hash_audio(used_path)!=candidate['sha256']:
                raise ValueError(f"Executed source is not registered {candidate['id']}")
            item['path']=candidate['path']
    duration=plan['duration']
    video=submission/'final.mp4'
    rendered_mix=metrics.pcm(video)
    submitted_mix=metrics.pcm(submission/'mix.wav')
    native.replay(submission/'reaper/session.rpp',audit/'replay',duration)
    native.render(plan,public,audit/'checked_plan')
    native_ok=comparison(metrics.pcm(audit/'replay/replay.wav'),submitted_mix)
    plan_ok=comparison(metrics.pcm(audit/'checked_plan/mix.wav'),submitted_mix)
    final_ok=comparison(submitted_mix,rendered_mix,tolerate_codec=True)
    if not all((native_ok,plan_ok,final_ok)):
        raise ValueError('Native project, independently executed plan, and delivered soundtrack must agree')
    if case=='03':
        from evaluate import source_evidence
        shot_by_id={s['id']:s for s in read(root/'private/shots.json')}
        candidate_by_id={c['id']:c for c in read(root/'private/candidate-key.json')}
    else:
        candidate_map=read(root/'private/candidate-source-map.json')
        candidate_by_id={c['id']:c for c in candidate_map['candidates']}
        original=root/'private/reference/dialogue-center.wav'
        extracted_reference=metrics.pcm(original)
    results=[]
    for cue in oracle['cues']:
        cue_id=cue['id']
        if case=='03':
            shot=shot_by_id[cue_id]
            start=shot['start']
            actual=metrics.pcm(video,start,shot['duration'])
            ref=metrics.pcm(root/shot['reference_audio'])
            source=source_evidence(plan,shot,candidate_by_id,submission,actual_audio=video)
            used=[entry for entry in source['used'] if entry['audible_source_duration_proxy']>.025]
            coverage=source['retained_source_speech_coverage']
            checks={}
        else:
            start=cue['start_s']
            length=cue['duration_s']
            actual=metrics.pcm(video,start,length)
            ref=extracted_reference[round(start*16000):round((start+length)*16000)]
            spoken=[(start+lo,start+hi) for lo,hi in cue['voice_intervals_s']]
            if not spoken:
                if args.pilot_draft:
                    continue
                raise ValueError(f'Cue {cue_id} is missing reference speech intervals')
            used=[]
            coverage_spans=[]
            timeline_spans=[]
            for track in plan['tracks']:
                gain=track.get('gain_db',0)
                for item in track['items']:
                    if item.get('gain_db',0)+gain < -45:
                        continue
                    candidate_id=Path(item['path']).stem
                    candidate=candidate_by_id[candidate_id]
                    if candidate_id not in cue['accepted_candidate_ids']:
                        if item.get('label')==cue_id:
                            used.append({'candidate':candidate_id,'role_track':track['role']})
                        continue
                    offset=candidate['source_start_sample']/48000+item.get('source_offset',0)+candidate_map['source_picture_lag_s']-290
                    rate=item.get('rate',1)
                    for lo,hi in spoken:
                        left,right=max(lo,offset),min(hi,offset+item['duration']*rate)
                        if right-left>.02 and item['at']<start+length and item['at']+item['duration']>start:
                            t1=item['at']+(left-offset)/rate
                            t2=item['at']+(right-offset)/rate
                            used.append({'candidate':candidate_id,'role_track':track['role']})
                            coverage_spans.append((left,right))
                            timeline_spans.append((t1,t2))
            coverage=min(1,merged_length(coverage_spans)/merged_length(spoken))
            checks={}
            for check in cue.get('continuity_checks',[]):
                lo,hi=check['window_s']
                overlap=merged_length((max(lo,x),min(hi,y)) for x,y in timeline_spans if max(lo,x)<min(hi,y))
                fraction=overlap/(hi-lo)
                checks[check['id']]=(fraction>=.8 if check['kind']=='covered' else fraction<=.1)
        alignment=metrics.align(ref,actual) if min(len(ref),len(actual))>=1600 else {}
        roles={entry['role_track'] for entry in used}
        results.append({'id':cue_id,'source_verified':bool(used) and metrics.bounds(actual) is not None,
                        'role':next(iter(roles)) if len(roles)==1 else None,
                        'audible_candidate_ids':sorted({entry['candidate'] for entry in used}),
                        'source_coverage':coverage,'anchor_spans_s':measure_anchors(cue,alignment,start,start),
                        'continuity_pass':checks})
    result={'case':case,'timing_measurement':'interval-v1','technical':technical(video,oracle.get('loudness_target_lufs',-20)),
            'native_replay_matches':native_ok,'executed_plan_matches':plan_ok,'final_audio_matches':final_ok,
            'cues':results}
    output.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')


if __name__=='__main__':
    main()

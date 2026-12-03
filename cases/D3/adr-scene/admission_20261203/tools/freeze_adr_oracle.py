"""Build a private scoring oracle from reviewer-checked Gemini annotation files."""
from pathlib import Path
import argparse
import hashlib
import json


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def freeze(case, root, reviews):
    if case=='03':
        private=root/'private'
        source=read(private/'shots.json')
        revision={change['shot']:change['intensity'] for change in read(private/'revision.json')['changes']}
        candidates=read(private/'candidate-key.json')
    else:
        private=root/'private'
        source=read(private/'target-cues.json')
        candidates=read(private/'candidate-source-map.json')['candidates']
    cues=[]
    for source_cue in source:
        cue_id=source_cue['id']
        review_file=reviews/f'{cue_id}.json'
        review=read(review_file)
        if review.get('status')!='reviewed' or review['annotation']['cue_id']!=cue_id:
            raise ValueError(f'{cue_id} must have a checked annotation')
        metadata=review['source']
        draft=review['annotation']
        anchors=[]
        for index, anchor in enumerate(draft['anchors'],1):
            if not anchor.get('eligible',False):
                continue
            audio=anchor['reference_audio_s']
            visible=anchor['lip_frame_range']
            if not 0<=audio[0]<audio[1]<=metadata['duration_s']+.04 or audio[1]-audio[0]>.15:
                raise ValueError(f'{cue_id}: imprecise or out-of-range audio anchor')
            if visible and (visible[1]-visible[0]>3 or not 0<=visible[0]<=visible[1]<round(metadata['duration_s']*metadata['fps'])):
                raise ValueError(f'{cue_id}: imprecise or out-of-range visual anchor')
            anchors.append({'id':f'{cue_id}-A{index:02d}','reference_audio_s':audio,'lip_frame_range':visible,
                            'event':anchor['phonetic_event']})
        cue={k:metadata[k] for k in ('id','start_s','duration_s','fps')}
        cue['anchors']=anchors
        cue['review_sha256']=hashlib.sha256(review_file.read_bytes()).hexdigest()
        if case=='03':
            group=[take for take in candidates if take['actor']==source_cue['actor'] and take['statement']==source_cue['statement']]
            emotion=[take for take in group if take['emotion']==source_cue['emotion']]
            expected_intensity=revision.get(cue_id,source_cue['intensity'])
            cue.update(accepted_roles=[source_cue['role']], identity_statement_ids=[c['id'] for c in group],
                       emotion_ids=[c['id'] for c in emotion], emotion_intensity_ids=[c['id'] for c in emotion if c['intensity']==expected_intensity])
            if not anchors:
                raise ValueError(f'{cue_id} needs at least one reliable anchor')
        else:
            voice_ranges=draft['voice_intervals_s']
            if not voice_ranges or not all(0<=lo<hi<=metadata['duration_s']+.04 for lo,hi in voice_ranges):
                raise ValueError(f'{cue_id} needs checked speech intervals')
            cue['voice_intervals_s']=voice_ranges
            cue['accepted_roles']=draft['accepted_roles']
            if not cue['accepted_roles']:
                raise ValueError(f'{cue_id} needs checked role assignment')
            family_ids=set(draft.get('accepted_source_cues',[source_cue['source_cue']]))
            cue['accepted_candidate_ids']=[c['id'] for c in candidates if c['source_cue'] in family_ids]
            cue['continuity_checks']=draft['continuity_checks']
            for check in cue['continuity_checks']:
                lo,hi=check['window_s']
                if check['kind'] not in ('covered','quiet') or not 0<=lo<hi<=142:
                    raise ValueError(f'{cue_id} has invalid continuity criteria')
        cues.append(cue)
    return {'case':case,'status':'frozen','cues':cues}


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('case',choices=['03','05'])
    args.add_argument('case_root',type=Path)
    args.add_argument('reviews',type=Path)
    args.add_argument('out',type=Path)
    a=args.parse_args()
    result=freeze(a.case,a.case_root,a.reviews)
    a.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()

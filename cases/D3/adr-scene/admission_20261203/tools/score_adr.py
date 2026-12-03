"""Calculate ADR points from frozen annotations and audio observations from rendering."""
import argparse
import json
from pathlib import Path
from statistics import mean

from interval_iou import interval_iou


REPLAY_CHECKS = ('native_replay_matches', 'executed_plan_matches', 'final_audio_matches')
AUDIO_CHECKS = ('loudness_pass', 'true_peak_pass', 'no_clipping')
CASE_05_WEIGHTS = {'content': 70, 'sync': 8, 'continuity': 12}


def unit(value):
    if isinstance(value, bool) or not isinstance(value, (int,float)) or not 0 <= value <= 1:
        raise ValueError(f'Expected fractional score, got {value!r}')
    return value


def timing(case, annotations, evidence):
    anchors = annotations['anchors']
    if not anchors:
        raise ValueError('A frozen timing cue requires reviewed anchors')
    rows = []
    for anchor in anchors:
        visual = anchor['lip_frame_range']
        clip_start = annotations['start_s']
        if visual is not None:
            fps = annotations['fps']
            interval = [clip_start+visual[0]/fps, clip_start+(visual[1]+1)/fps]
        else:
            interval = [clip_start+time for time in anchor['reference_audio_s']]
        observed = evidence.get('anchor_spans_s', {}).get(anchor['id'], [])
        score = interval_iou([interval], observed)
        rows.append({'id':anchor['id'],'interval_s':interval,'observed_s':observed,'fraction':score})
    return mean(p['fraction'] for p in rows), rows


def score(case, oracle, evidence, allow_draft=False):
    ids = [row['id'] for row in oracle['cues']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate oracle cues')
    if len(ids) != {'03':24,'05':34}[case]:
        raise ValueError('Wrong number of dialogue cues in oracle')
    by_cue = {row['id']:row for row in evidence['cues']}
    if len(by_cue) != len(evidence['cues']) or set(by_cue)-set(ids):
        raise ValueError('Duplicate or unknown render cue')
    if case == '05' and not all(evidence.get(check) is True for check in REPLAY_CHECKS):
        raise ValueError('Case 05 requires a successfully verified native replay and final soundtrack')
    details = []
    for key in oracle['cues']:
        identifier = key['id']
        actual = by_cue.get(identifier,{})
        verified = actual.get('source_verified') is True
        correct_identity = actual.get('role') in key['accepted_roles']
        candidates = set(actual.get('audible_candidate_ids',[]))
        covered = unit(actual.get('source_coverage',0))
        content_pending = False
        if case=='03':
            eligible = verified and correct_identity and bool(candidates) and candidates <= set(key['identity_statement_ids']) and covered >= .90
            matching_emotion = eligible and candidates <= set(key['emotion_ids'])
            correct_take = matching_emotion and candidates <= set(key['emotion_intensity_ids'])
            content = (.75+1.25*matching_emotion+.5*correct_take) if eligible else 0.
        else:
            eligible = verified and correct_identity and bool(candidates) and candidates <= set(key['accepted_candidate_ids'])
            content_pending = not key.get('voice_intervals_s')
            if content_pending and not allow_draft:
                raise ValueError(f'{identifier} needs reviewed voice intervals')
            content = CASE_05_WEIGHTS['content']/len(ids) if eligible and covered >= .90 and not content_pending else 0.
        anchor_score, anchor_detail = (None,[]) if not key.get('anchors') else timing(case,key,actual if eligible else {})
        continuity = []
        if case=='05':
            for check in key.get('continuity_checks',[]):
                passes = actual.get('continuity_pass',{}).get(check['id'],False)
                if type(passes) is not bool:
                    raise ValueError('Expected measured continuity check boolean')
                continuity.append({'id':check['id'],'passed':eligible and passes})
        detail = {'id':identifier,'content_points':content,'sync_fraction':anchor_score,'sync_anchors':anchor_detail,'continuity':continuity}
        if case == '05':
            detail.update(content_pending=content_pending, source_eligible=eligible, source_coverage=covered)
        details.append(detail)
    audio_metrics = evidence.get('technical',{})
    checks = [audio_metrics.get(key) for key in AUDIO_CHECKS]
    if any(type(check) is not bool for check in checks):
        raise ValueError('Expected three measured audio checks')
    caps = [row['sync_fraction'] for row in details if row['sync_fraction'] is not None]
    if case == '05':
        continuity = [check['passed'] for row in details for check in row['continuity']]
        pending_sync = [row['id'] for row in details if row['sync_fraction'] is None]
        components = {
            'content': sum(row['content_points'] for row in details),
            'sync': CASE_05_WEIGHTS['sync']*sum(caps)/len(ids),
            'continuity': CASE_05_WEIGHTS['continuity']*mean(continuity) if continuity else None,
        }
        subtotal = sum(value for value in components.values() if value is not None)
        complete = not allow_draft and not pending_sync and bool(continuity)
        return {'code_points': round(subtotal,4) if complete else None,
                'pending_sync_cue_ids': pending_sync,
                'code_max': sum(CASE_05_WEIGHTS.values()), 'component_points': components,
                'diagnostic_subtotal': round(subtotal,4), 'technical_checks': dict(zip(AUDIO_CHECKS,checks)),
                'engineering_gate': True, 'review_max': 10, 'review_points': None, 'total': None, 'cues': details}
    if not caps or len(caps)!=24 and not allow_draft:
        raise ValueError('Take360 requires audio or visual anchors on all 24 shots')
    rows = {'content':sum(row['content_points'] for row in details),'sync':30*mean(caps),
            'technical':sum(checks)/len(checks)*(10/3)}
    return {'code_points':round(sum(rows.values()),4),'code_max':280/3,
            'component_points':rows,'cues':details,'review_points':None,'total':None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case', choices=['03','05'])
    p.add_argument('frozen_oracle',type=Path)
    p.add_argument('measured_render',type=Path)
    args=p.parse_args()
    oracle=json.loads(args.frozen_oracle.read_text(encoding='utf-8-sig'))
    if oracle.get('status')!='frozen':
        p.error('Gemini annotation drafts need frame/audio validation before scoring')
    measured=json.loads(args.measured_render.read_text(encoding='utf-8-sig'))
    if measured.get('timing_measurement') != 'interval-v1' or measured.get('case') != args.case or not all(measured.get(key) is True for key in REPLAY_CHECKS):
        p.error('Use measured evidence from a successfully verified render of the same case')
    print(json.dumps(score(args.case,oracle,measured),indent=2,allow_nan=False))


if __name__=='__main__':
    main()

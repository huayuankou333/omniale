"""Score the 50 Foley events for Charge and Spring from verified renders."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from interval_iou import interval_iou

RUBRIC = 'foley-event-binary-v2-85-15'
LEVELS = range(4)
EVENT_POINTS = 85
SYNC_THRESHOLD = .50
STAGES = {'v1': .3, 'v2': .7}
REQUIRED = ('audible_in_mix', 'correct_object_action', 'all_required_components', 'credible_texture_force')
MIX_CHECKS = {'action_legibility': 5, 'foreground_background': 5, 'revision_continuity': 5}
PROMPT_PATH = Path(__file__).with_name('FOLEY-JUDGE.zh-CN.md')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def prompt_digest():
    return sha256(PROMPT_PATH.read_bytes()).hexdigest()


def validate_judgment(judgment):
    level = judgment['level']
    if level is None:
        return
    if type(level) is not int or level not in LEVELS or not str(judgment.get('evidence') or '').strip():
        raise ValueError('Expected a level from 0 to 3 and audible evidence')
    if any(type(judgment.get(check)) is not bool for check in REQUIRED):
        raise ValueError('Foley evidence must answer all four listening checks')
    spans = judgment.get('evidence_s', [])
    if spans:
        interval_iou(spans, [])
    if level >= 2 and (not all(judgment[k] for k in REQUIRED) or not spans):
        raise ValueError('A passing tier requires all four checks and heard evidence spans')


def event_pass(iou, judgment, observed):
    if iou < SYNC_THRESHOLD or not observed:
        return False
    if judgment is None or judgment['level'] is None:
        return None
    return judgment['level'] >= 2 and interval_iou(judgment['evidence_s'], observed) > 0


def mix_score(review):
    mix = (review or {}).get('mix', {})
    if set(mix) - set(MIX_CHECKS):
        raise ValueError('Unknown mix checks')
    points = {}
    for key, weight in MIX_CHECKS.items():
        row = mix.get(key)
        if row is None:
            points[key] = None
        elif type(row.get('pass')) is not bool or not str(row.get('evidence') or '').strip():
            raise ValueError(f'{key}: expected a pass boolean and audible evidence')
        else:
            points[key] = weight * row['pass']
    return points


def score(oracle, measured, review=None):
    ids = [row['id'] for row in oracle['events']]
    if len(ids) != 50 or len(set(ids)) != 50:
        raise ValueError('Expected 50 unique events')
    if oracle['case'] != measured['case'] or measured.get('verified_render') is not True:
        raise ValueError('Use verified Foley renders from the same case')
    if review and (review.get('render_sha256') != measured['render_sha256'] or review.get('rubric') != RUBRIC
                   or review.get('prompt_sha256') != prompt_digest()):
        raise ValueError('Review is bound to a different deliverable or rubric')
    rows = []
    for event in oracle['events']:
        identifier = event['id']
        versions = {}
        for stage in STAGES:
            reference = event[stage+'_intervals_s']
            observed = measured[stage].get(identifier, [])
            judgment = (review or {}).get(stage, {}).get(identifier)
            if judgment is not None:
                validate_judgment(judgment)
            iou = interval_iou(reference, observed) if reference else None
            versions[stage] = {'iou': iou, 'level': judgment['level'] if judgment else None,
                               'passed': event_pass(iou, judgment, observed) if reference else None,
                               'reference_s': reference, 'observed_s': observed}
        active = [(STAGES[stage], row) for stage, row in versions.items() if row['reference_s']]
        if not active:
            raise ValueError(f'{identifier} has no reference intervals')
        denom = sum(weight for weight, _ in active)
        unit = EVENT_POINTS / len(ids) / denom
        points = unit * sum(weight for weight, row in active if row['passed'] is True)
        pending = unit * sum(weight for weight, row in active if row['passed'] is None)
        rows.append({'id': identifier, 'earned_points': points, 'pending_points': pending, 'versions': versions})
    mix = mix_score(review)
    events = math.fsum(row['earned_points'] for row in rows)
    pending = math.fsum(row['pending_points'] for row in rows)
    mix_points = sum(v for v in mix.values() if v is not None)
    mix_pending = sum(MIX_CHECKS[k] for k, v in mix.items() if v is None)
    raw = round(events + mix_points, 10)
    engineering = measured.get('engineering_passed')
    official = (not pending and not mix_pending and engineering is True and oracle['status'] == 'frozen'
                and (review or {}).get('status') == 'accepted')
    return {'rubric': RUBRIC, 'event_score': events, 'event_maximum': EVENT_POINTS, 'event_pending': pending,
            'mix': mix, 'mix_score': mix_points, 'mix_pending': mix_pending, 'subtotal': raw,
            'conditional_upper': round(raw + pending + mix_pending, 10), 'total': raw if official else None,
            'engineering_passed': engineering, 'oracle_status': oracle['status'], 'events': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle', type=Path)
    parser.add_argument('measured', type=Path)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args()
    print(json.dumps(score(read(args.oracle), read(args.measured), read(args.review) if args.review else None),
                     ensure_ascii=False, indent=2))

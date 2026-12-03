"""Produce a bound, blind Case 04 listening review from short WAV excerpts."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import secrets
import sys

from score_singing import CHECKS, PROMPTS, RATINGS, judge_binding, scored_voice

from qwen_media import request, save, wave_part

WINDOWS = ((0, 10), (10, 20), (20, 30))


def parse_checks(payload, dimension, candidate_label):
    checks = payload.get('checks')
    if not isinstance(checks, dict) or set(checks) != set(CHECKS[dimension]):
        raise ValueError('Incorrect list of listening checks')
    rows = {}
    for check, row in checks.items():
        if row is None:
            rows[check] = None
            continue
        if not isinstance(row, dict):
            raise ValueError(f'{check}: expected a listening result object')
        evidence = row.get('evidence')
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f'{check}: missing listening evidence')
        if dimension == 'timbre_similarity':
            winner, match = row.get('winner'), row.get('match')
            if winner not in ('A', 'B', 'tie') or match not in RATINGS:
                raise ValueError(f'{check}: invalid blind comparison')
            references = sum(f'R{i}' in evidence.upper() for i in range(1, 4))
            if winner == candidate_label and match != 'fail' and (references < 2 or candidate_label not in evidence):
                raise ValueError(f'{check}: insufficient comparison evidence')
            rows[check] = dict(rating=match if winner == candidate_label else 'fail', evidence=evidence)
        else:
            if row.get('rating') not in RATINGS:
                raise ValueError(f'{check}: invalid listening rating')
            rows[check] = dict(rating=row['rating'], evidence=evidence)
    return rows


def evaluate(key, sample, guide, references, output, windows=WINDOWS, dimensions=tuple(CHECKS)):
    review = dict(judge_binding(sample, references, guide), status='pilot', dimensions={}, runs={}, windows=windows)
    for dimension, weights in CHECKS.items():
        review['dimensions'][dimension] = {check: [None, None, None] for check in weights}
    refs = [(f'R{i}', wave_part(path, 2, 8)) for i, path in enumerate(references, 1)]

    def listen(dimension, index, bounds):
        start, end = bounds
        clip = wave_part(sample, start, end)
        candidate_label = None
        if dimension == 'timbre_similarity':
            clips = [('candidate', clip), ('guide', wave_part(guide, start, end))]
            if secrets.randbelow(2):
                clips.reverse()
            candidate_label = 'AB'[[name for name, _ in clips].index('candidate')]
            media = [(label, sound) for label, (_, sound) in zip('AB', clips)] + refs
        else:
            media = [('X', clip)]
        prompt = PROMPTS[dimension].read_text(encoding='utf-8-sig')
        try:
            response = request(key, prompt, media, 3500, structured=True)
            payload = response.get('annotation')
            if not payload:
                raise ValueError('Incomplete JSON response')
            return parse_checks(payload, dimension, candidate_label), dict(candidate=candidate_label, response=response)
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
            return {}, dict(error=str(error).replace(key, '[REDACTED]'))

    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(listen, dimension, i, window): (dimension, i)
                for dimension in dimensions for i, window in enumerate(windows)}
        for job in as_completed(jobs):
            dimension, index = jobs[job]
            rows, run = job.result()
            review['runs'][f'{dimension}-{index+1}'] = run
            for check, row in rows.items():
                review['dimensions'][dimension][check][index] = row
            save(output, review)
    print(f'{output.name}: {scored_voice(review["dimensions"])}', flush=True)
    return review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=Path)
    parser.add_argument('references', type=Path, nargs=3)
    parser.add_argument('output', type=Path)
    parser.add_argument('--guide', type=Path, required=True)
    args = parser.parse_args()
    key = sys.stdin.readline().strip()
    if not key:
        parser.error('Provide the Qwen API key on stdin')
    evaluate(key, args.sample, args.guide, args.references, args.output)


if __name__ == '__main__':
    main()

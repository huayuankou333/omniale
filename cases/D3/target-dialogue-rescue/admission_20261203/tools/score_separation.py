"""Score lossless separation output against aligned, independently reviewed references."""
from pathlib import Path
import argparse
import json
import math

import numpy as np
from scipy.io import wavfile


BINARY_PROFILE = {
    "overlap_min_gain_db": 10.0,
    "solo_max_loss_db": 1.0,
    "silence_attenuation_db": 20.0,
    "min_output_relative_db": -30.0,
}


def read_mono(path, rate):
    actual_rate, audio = wavfile.read(path)
    if actual_rate != rate or audio.ndim != 1:
        raise ValueError(f'{path}: expected mono at {rate} Hz')
    if audio.dtype == np.uint8:
        audio = (audio.astype(float) - 128) / 128
    elif np.issubdtype(audio.dtype, np.signedinteger):
        audio = audio.astype(float) / (-np.iinfo(audio.dtype).min)
    audio = audio.astype(float)
    if not np.all(np.isfinite(audio)):
        raise ValueError(f'{path}: non-finite sample')
    return audio


def power(audio):
    return float(np.mean(np.square(audio)))


def si_sdr(output, target):
    output = output - output.mean()
    target = target - target.mean()
    target_power = power(target)
    if target_power <= 1e-12:
        raise ValueError('A scored target interval has no valid reference signal')
    projection = np.mean(output * target) / target_power * target
    if power(projection) <= 1e-16:
        return -80.0
    return float(np.clip(10 * math.log10(power(projection) / max(power(output - projection), 1e-16)), -80, 80))


def score_record(record, wavs, config):
    ref, mixture, output = wavs
    if not len(ref) == len(mixture) == len(output):
        raise ValueError(f"{record['id']}: unequal lengths")
    rate = config['sample_rate']
    offset = record['reference_offset_samples']
    rows = []
    for item in record['windows']:
        kind = item['kind']
        start, end = (round(item[key] * rate) for key in ('start_s', 'end_s'))
        if not 0 <= start < end <= len(output) or not 0 <= start+offset < end+offset <= len(ref):
            raise ValueError(f"{item['id']}: scoring window outside tracks")
        guess, base = output[start:end], mixture[start:end]
        active = power(guess) >= power(base) * 10**(BINARY_PROFILE['min_output_relative_db'] / 10) and power(guess) > 1e-12
        if kind == 'N':
            if power(base) <= 1e-12:
                raise ValueError('A negative interval must contain interference in the input')
            db = 10 * math.log10(power(base) / max(power(guess), 1e-16))
            evidence = {'attenuation_db': db}
        elif kind in ('O', 'P'):
            oracle = ref[start+offset:end+offset]
            evidence = {
                'si_sdr_db': si_sdr(guess, oracle),
                'mixture_si_sdr_db': si_sdr(base, oracle),
                'active': bool(active),
            }
        else:
            raise ValueError(f'Unknown window kind {kind}')
        rows.append({'id': item['id'], 'kind': kind, **evidence})
    return grade_windows(record['id'], rows)


def grade_windows(record_id, measurements):
    """Apply the same fixed rules to fresh measurements and archived window evidence."""
    scores = {'O': [], 'P': [], 'N': []}
    rows = []
    for row in measurements:
        kind = row['kind']
        if kind == 'N':
            passed = row['attenuation_db'] >= BINARY_PROFILE['silence_attenuation_db']
        else:
            minimum = (BINARY_PROFILE['overlap_min_gain_db'] if kind == 'O'
                       else -BINARY_PROFILE['solo_max_loss_db'])
            delta = row['si_sdr_db'] - row['mixture_si_sdr_db']
            passed = row['active'] and delta >= minimum
        scores[kind].append(passed)
        rows.append({**row, 'fraction': int(passed), 'passed': bool(passed)})
    if any(not values for values in scores.values()):
        raise ValueError('Each record must contain overlapping, solo and negative windows')
    overlap, solo, silence = (float(np.mean(scores[k])) for k in ('O', 'P', 'N'))
    points = {'overlap':55*overlap, 'solo':15*solo, 'leakage':5*silence*overlap}
    return {'id':record_id, 'points':points, 'automatic_score':sum(points.values()), 'windows':rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('oracle', type=Path)
    cli.add_argument('submission', type=Path)
    cli.add_argument('--development', action='store_true')
    args = cli.parse_args()
    config = json.loads(args.oracle.read_text(encoding='utf-8-sig'))
    if not args.development and config.get('status') != 'frozen_after_calibration':
        cli.error('Scoring profile and reference need calibration before formal scoring')
    records = []
    for record in config['records']:
        rate = config['sample_rate']
        paths = (args.oracle.parent / record['reference'], args.oracle.parent / record['mixture'], args.submission / record['id'] / 'target.wav')
        records.append(score_record(record, [read_mono(p, rate) for p in paths], config))
    if not records or len({r['id'] for r in records}) != len(records):
        cli.error('Expected unique oracle records')
    print(json.dumps({'status':'development' if args.development else 'automatic', 'max':75, 'profile':BINARY_PROFILE,
                      'automatic_score':float(np.mean([r['automatic_score'] for r in records])), 'records':records}, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()

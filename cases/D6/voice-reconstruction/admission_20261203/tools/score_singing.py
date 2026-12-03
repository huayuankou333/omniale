"""Score Case 04 from a verified project, independent listening and source-frame IoU."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import numpy as np

from interval_iou import interval_iou

RUBRIC = 'singing-v3-62-30-8'
CHECKS = {
    'timbre_similarity': {'resonance': 14, 'spectral_color': 14, 'phonation': 12,
                          'vowel_shape': 12, 'register_consistency': 10},
    'vocal_quality': {'no_mechanical_artifacts': 10, 'note_transitions': 7, 'syllable_integrity': 6,
                      'natural_dynamics': 4, 'clean_signal': 3},
}
DIMENSIONS = {dimension: sum(checks.values()) for dimension, checks in CHECKS.items()}
RATINGS = {'fail': 0, 'partial': .5, 'pass': 1}
PROMPTS = {
    'timbre_similarity': Path(__file__).with_name('singing-similarity-prompt.md'),
    'vocal_quality': Path(__file__).with_name('singing-quality-prompt.md'),
}
PICTURE_WEIGHT = 8
SAMPLE_RATE = 24000


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    checksum = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def grade_picture(result, answer):
    if result.get('status') != 'automatic_contiguous_match':
        return None
    start = result['actual_source_in_frame']
    end = result['actual_source_out_frame_exclusive']
    expected = [answer['correct_source_in_frame'], answer['correct_source_out_frame_exclusive']]
    overlap = interval_iou([expected], [[start, end]])
    return {'points': PICTURE_WEIGHT * overlap, 'iou': overlap, 'source_in': start,
            'source_out_exclusive': end,
            'boundary_error_frames': [abs(start - expected[0]), abs(end - expected[1])]}


def decode_voice(path):
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-vn', '-ac', '1',
               '-ar', str(SAMPLE_RATE), '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1']
    signal = np.frombuffer(subprocess.check_output(command, timeout=45), dtype='<f4').astype(float)
    if not np.isfinite(signal).all():
        raise ValueError(f'Invalid audio samples: {path.name}')
    return signal


def compare_guide(sample, guide):
    """Compare the waveform after allowing gain, polarity and small encoding delays."""
    if len(sample) < SAMPLE_RATE or np.max(np.abs(sample)) < 1e-5:
        return {'no_change': False, 'unusable': True, 'reason': 'missing or silent vocal audio'}
    nfft = 1 << (len(sample) + len(guide) - 1).bit_length()
    correlation = np.fft.irfft(np.fft.rfft(sample, nfft) * np.fft.rfft(guide, nfft).conj())
    max_delay = SAMPLE_RATE // 10
    lags = np.arange(-max_delay, max_delay + 1)
    lag = int(lags[np.abs(correlation[lags]).argmax()])
    audio = np.pad(sample, (max(0, -lag), max(0, len(guide) + lag - len(sample))))
    audio = audio[max(0, lag):]
    size = max(len(audio), len(guide))
    audio = np.pad(audio, (0, size - len(audio)))
    reference = np.pad(guide, (0, size - len(guide)))
    denominator = np.linalg.norm(audio) * np.linalg.norm(reference)
    dot = float(np.dot(audio, reference))
    corr = min(1.0, abs(dot) / denominator) if denominator else 0.0
    gain = dot / max(float(np.dot(reference, reference)), 1e-12)
    window = SAMPLE_RATE // 2

    def rms(signal):
        padded = np.pad(signal, (0, (-len(signal)) % window))
        return np.sqrt((padded.reshape(-1, window) ** 2).mean(axis=1))

    fitted = gain * reference
    level = rms(fitted)
    error = rms(audio - fitted)
    active = np.maximum(level, rms(audio)) >= max(level.max() * .01, 1e-6)
    good_fraction = float((error[active] <= level[active] * .05).mean()) if active.any() else 0.0
    return {'no_change': bool(corr >= .995 and good_fraction >= .95), 'correlation': float(corr),
            'good_window_fraction': good_fraction, 'lag_samples': lag, 'gain': gain}


def check_guide(sample_path, guide_path):
    if digest(sample_path) == digest(guide_path):
        return {'no_change': True, 'reason': 'file matches guide'}
    return compare_guide(decode_voice(sample_path), decode_voice(guide_path))


def judge_binding(sample_path, references, guide_path):
    return {'rubric': RUBRIC, 'sample_sha256': digest(sample_path),
            'reference_sha256': [digest(path) for path in references], 'guide_sha256': digest(guide_path),
            'prompt_sha256': {key: digest(path) for key, path in PROMPTS.items()}}


def voice_check_points(rows):
    if set(rows) - set(CHECKS):
        raise ValueError('Unexpected voice rubric dimensions')
    points = {}
    for dimension, weights in CHECKS.items():
        checks = rows.get(dimension, {})
        if set(checks) - set(weights):
            raise ValueError(f'Unexpected {dimension} check')
        points[dimension] = {}
        for check, weight in weights.items():
            anchors = checks.get(check)
            if anchors is None:
                points[dimension][check] = None
                continue
            if not isinstance(anchors, list) or len(anchors) != 3:
                raise ValueError(f'{check}: expected ratings for the three fixed windows')
            ratings = []
            for row in anchors:
                if row is None:
                    ratings.append(None)
                    continue
                if row.get('rating') not in RATINGS or not str(row.get('evidence') or '').strip():
                    raise ValueError(f'{check}: expected a valid rating and listening evidence')
                ratings.append(RATINGS[row['rating']])
            if None in ratings:
                points[dimension][check] = None
            elif check == 'no_mechanical_artifacts' and 0 in ratings:
                # A severe artifact in a sung passage fails the whole clean-tone check.
                points[dimension][check] = 0
            else:
                points[dimension][check] = weight * sum(ratings) / len(ratings)
    return points


def scored_voice(rows):
    return {dimension: None if None in checks.values() else sum(checks.values())
            for dimension, checks in voice_check_points(rows).items()}


def grade_case(picture, engineering_passed, gate, review=None):
    result = {'rubric': RUBRIC, 'picture': picture, 'voice': None,
              'engineering_passed': engineering_passed, 'guide_check': gate, 'total': None}
    if gate['no_change'] or gate.get('unusable'):
        # Disqualify the whole submission even when the rendered interval is perfect.
        return dict(result, status='zero_unmodified_guide' if gate['no_change'] else 'zero_unusable_voice',
                    picture=None if picture is None else dict(picture, points=0),
                    voice=dict.fromkeys(DIMENSIONS, 0), total=0)
    if review:
        result['voice_checks'] = voice_check_points(review['dimensions'])
        result['voice'] = scored_voice(review['dimensions'])
        result['review_status'] = review['status']
    if not engineering_passed:
        result['status'] = 'engineering_pending_or_failed'
    elif picture is None:
        result['status'] = 'picture_pending'
    elif result['voice'] is None or None in result['voice'].values():
        result['status'] = 'listening_pending'
    else:
        total = picture['points'] + sum(result['voice'].values())
        if review['status'] == 'accepted':
            result.update(status='scored', total=total)
        else:
            result.update(status='pilot_listening', provisional_total=total)
    return result


def case_paths(root):
    if (root / 'organizer/answer.json').is_file():
        candidate = root / 'candidate'
        return (root / 'control/score_retrieval.py', root / 'organizer', root / 'reports', candidate)
    return (root / 'score_retrieval.py', root / 'private/organizer', root / 'private/reports',
            root / 'candidate-copy')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--existing-case', type=Path, required=True, help='Case workspace containing score_retrieval.py')
    parser.add_argument('--submission', type=Path, required=True)
    parser.add_argument('--engineering', type=Path, required=True, help='JSON from existing project verification')
    parser.add_argument('--voice-review', type=Path)
    args = parser.parse_args()
    scorer, organizer, reports, candidate = case_paths(args.existing_case)
    stage1 = candidate / 'stage1'
    voice_path = args.submission / 'Voice.wav'
    gate = check_guide(voice_path, stage1 / 'guide.wav')
    engineering = read(args.engineering)
    if type(engineering.get('pass')) is not bool:
        raise ValueError('Expected existing project checker output with pass boolean')
    if gate['no_change'] or gate.get('unusable'):
        print(json.dumps(grade_case(None, engineering['pass'], gate), indent=2))
        return
    spec = importlib.util.spec_from_file_location('old_retrieval', scorer)
    retrieval = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(retrieval)
    answer = read(organizer / 'answer.json')
    threshold = read(reports / 'calibration.json')['max_frame_mae']
    source = retrieval.decode(candidate / 'stage2/Footage.mp4')
    final = retrieval.decode(args.submission / 'Final.mp4', canvas=True)
    picture = grade_picture(retrieval.score_picture(source, final, {}, answer, threshold), answer)
    review = None
    if args.voice_review:
        review = read(args.voice_review)
        refs = sorted((stage1 / 'references').glob('target_*.wav'))
        if any(review.get(key) != value for key, value in judge_binding(voice_path, refs, stage1 / 'guide.wav').items()):
            raise ValueError('Voice review does not match current rubric, prompts or audio')
        if review.get('status') not in ('pilot', 'accepted'):
            raise ValueError('Unexpected listening review status')
    print(json.dumps(grade_case(picture, engineering['pass'], gate, review), indent=2))


if __name__ == '__main__':
    main()

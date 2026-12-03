"""Deterministic checks for the weaving PDF (09/13) and Resolve brief (10)."""
import argparse
import json
from pathlib import Path
import re
import unicodedata

from score_foley import read
from interval_iou import interval_iou

PDF_MAX = {'09':{'steps':30,'cards':20,'topology':15,'evidence':10},
           '13':{'rounds':30,'anchors':20,'cards':20,'evidence':5}}
RESOLVE_MAX = {'facts':45, 'speaker_audio':23, 'visual':17}
RESOLVE_DELIVERY_CHECKS = ('native_replay', 'duration', 'loudness_and_peak', 'captions_locatable')
RESOLVE_MIN_IOU = .50


def normalized(text):
    # Strip layout and whitespace only. Minus signs, decimal points, and slash values are meaningful.
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC',text).casefold())


def entries(rows):
    result={row['id']:row for row in rows}
    if len(result) != len(rows):
        raise ValueError('Duplicate answer IDs')
    return result


def accepted(item, answer):
    return isinstance(answer,str) and normalized(answer) in {normalized(s) for s in item['accepted']}


def pdf_pages(path):
    import fitz
    with fitz.open(path) as document:
        return [pg.get_text(sort=True) for pg in document]


def score_pdf(oracle, rows, pages):
    lookup=entries(rows)
    groups=PDF_MAX[oracle['case']]
    results=[]
    for item in oracle['checks']:
        value=lookup.get(item['id'],{})
        answer=value.get('answer')
        page=value.get('page')
        # The visible PDF line is bound to the checkpoint ID. A correct sidecar alone earns zero.
        tag=f"{item['id']}｜{answer}"
        visible=False
        if type(page) is int and 1 <= page <= len(pages) and isinstance(answer,str):
            visible=any(normalized(line).rstrip('。') == normalized(tag) for line in pages[page-1].splitlines())
        fraction=float(visible and accepted(item,answer))
        if item['group']=='evidence' and item['id'].endswith('-TS') and visible:
            match=re.fullmatch(r'(\d+(?:\.\d+)?)[–—-](\d+(?:\.\d+)?)秒?', normalized(answer))
            if match and float(match[1]) < float(match[2]) <= 798:
                fraction=interval_iou([item['source_s']], [[float(match[1]),float(match[2])]])
        results.append(dict(id=item['id'], group=item['group'], fraction=fraction))
    return tally(groups, results, oracle['status'])


def tally(groups, results, status):
    points={}
    for group,maximum in groups.items():
        values=[r['fraction'] for r in results if r['group']==group]
        if not values:
            points[group]=None
        else:
            points[group]=maximum*sum(values)/len(values)
    return dict(code_max=sum(groups.values()), component_points=points,
                code_points=(sum(points.values()) if all(x is not None for x in points.values()) and status=='frozen' else None),
                status=status, details=results)


def score_resolve(oracle, rows, evidence):
    if evidence.get('method') != 'source-verified-render-v1' or evidence.get('case') != '10':
        raise ValueError('Expected measured ES2002d source/render evidence')
    result=[]
    answers=entries(rows)
    observed=entries(evidence['checks'])
    for item in oracle['checks']:
        key=item['id']
        ans=answers.get(key,{})
        measured=observed.get(key,{})
        audio = measured.get('audio',{})
        picture = measured.get('picture',{})
        ref_audio = item.get('audio_source_s',[])
        ref_picture = item.get('picture_source_s',[])
        caption_ok = accepted(item,ans.get('answer')) and measured.get('caption_visible') is True
        same_speaker = audio.get('verified_speaker') == item.get('speaker') and bool(ref_audio)
        audio_iou = interval_iou(ref_audio, audio.get('matched_source_s', [])) if same_speaker else 0.
        audio_pass = same_speaker and audio_iou >= RESOLVE_MIN_IOU
        if ref_audio:
            result.append(dict(id=key, group='speaker_audio', fraction=int(audio_pass), source_iou=audio_iou))
        if item['group']=='facts':
            result.append(dict(id=key, group='facts', fraction=int(caption_ok and audio_pass), caption_ok=caption_ok))
        if ref_picture:
            matches = picture.get('cam') in item['cameras'] and picture.get('source_verified') is True
            source_iou = interval_iou(ref_picture, picture.get('matched_source_s', [])) if matches else 0.
            output_iou = interval_iou(picture.get('output_s', []), measured.get('caption_output_s', []))
            # Check the picture on the source timeline and alongside the right caption in the final cut.
            visual_pass = caption_ok and matches and source_iou * output_iou >= RESOLVE_MIN_IOU
            result.append(dict(id=key, group='visual', fraction=int(visual_pass), source_iou=source_iou, output_iou=output_iou))
    report = tally(RESOLVE_MAX, result, oracle['status'])
    technical = evidence.get('technical', {})
    checks = {name:technical.get(name) for name in RESOLVE_DELIVERY_CHECKS}
    if any(value is not None and type(value) is not bool for value in checks.values()):
        raise ValueError('Technical checks must be booleans or pending')
    gate = False if False in checks.values() else None if None in checks.values() else True
    report.update(technical_checks=checks, engineering_gate=gate, review_max=15, review_points=None)
    if gate is not True:
        report['code_points'] = None
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle',type=Path)
    parser.add_argument('answers',type=Path)
    parser.add_argument('artifact',type=Path,help='The submitted PDF, or organization-side Resolve evidence JSON')
    args=parser.parse_args()
    key=read(args.oracle)
    answer=read(args.answers)
    if key['case']=='10':
        evidence = read(args.artifact)
        scored = score_resolve(key, answer, evidence.get('evidence', evidence))
    else:
        scored = score_pdf(key, answer, pdf_pages(args.artifact))
    print(json.dumps(scored,ensure_ascii=False,indent=2,allow_nan=False))


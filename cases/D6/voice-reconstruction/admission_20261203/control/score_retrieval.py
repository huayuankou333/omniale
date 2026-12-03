"""Independent diagnostic for actual rendered frames. Source is not inferred from timeline.json."""
from pathlib import Path
import argparse
import json
import math
import subprocess
import numpy as np

SIZE = 48
FPS = 25
COUNT = 750


def decode(path, canvas=False):
    filters = ("crop=720:720:280:0," if canvas else "") + f"scale={SIZE}:{SIZE}:flags=area,format=gray"
    raw = subprocess.check_output(['ffmpeg','-v','error','-threads','2','-i',str(path),'-an','-vf',filters,'-f','rawvideo','-pix_fmt','gray','-threads','2','pipe:1'])
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1,SIZE,SIZE).astype(np.float32)


def score_picture(source, film, declared, answer, threshold):
    if len(film) != COUNT:
        return {'status':'needs_review','reason':'render must have exactly 750 frames','actual_frame_count':len(film)}
    if len(source) < COUNT:
        raise ValueError('Source too short')
    # Fit a single contiguous source offset against actual frames sampled across the full clip.
    # The full-resolution output is separately inspected for framing/visibility.
    sample = np.arange(4, COUNT, 19)
    starts = np.arange(len(source)-COUNT+1)
    costs = np.zeros(len(starts),dtype=np.float64)
    for idx in sample:
        costs += np.abs(source[starts+idx]-film[idx]).mean(axis=(1,2))
    costs /= len(sample)
    start = int(costs.argmin())
    end = start+COUNT
    errors = np.abs(source[start:end]-film).mean(axis=(1,2))
    frame_pass = errors<=threshold
    coverage = float(np.mean(frame_pass))
    if coverage<0.98:
        return {'status':'needs_review','reason':'actual picture not reliably contiguous; review frame sequence',
                'best_source_in_frame':start,'matched_frame_fraction':coverage,
                'median_frame_mae':float(np.median(errors))}
    expected = answer['correct_source_in_frame']
    expected_end = answer['correct_source_out_frame_exclusive']
    overlap = max(0,min(end,expected_end)-max(start,expected))
    iou = overlap/(2*COUNT-overlap)
    def boundary(error):
        return float(np.clip((10-error)/9,0,1))
    e1,e2=abs(start-expected),abs(end-expected_end)
    agreement = (declared.get('source')=='Footage.mp4' and declared.get('fps')==25
                 and declared.get('duration')==30 and declared.get('speed')==1
                 and declared.get('source_in_frame')==start and declared.get('source_out_frame_exclusive')==end
                 and declared.get('output_in_frame')==0 and declared.get('output_out_frame_exclusive')==COUNT)
    points={'in_point':7.5*boundary(e1),'out_point':7.5*boundary(e2),'coverage_iou':6*iou,
            'declared_consistency':4*int(agreement)}
    # A correct contiguous window also provides the video offset for anchor timing.
    return {'status':'automatic_contiguous_match','L':sum(points.values()),'L_points':points,
            'actual_source_in_frame':start,'actual_source_out_frame_exclusive':end,
            'in_error_frames':e1,'out_error_frames':e2,'temporal_iou':iou,
            'matched_frame_fraction':coverage,'median_frame_mae':float(np.median(errors)),
            'max_frame_mae':float(errors.max()),'picture_offset_seconds':(start-expected)/FPS,
            'actual_anchor_source_frames':[start+round(a['guide_time']*FPS) for a in answer['anchors']]}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--submission',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    answer=json.loads((args.root/'organizer/answer.json').read_text())
    calibration=json.loads((args.root/'reports/calibration.json').read_text())
    source=decode(args.root/'candidate/stage2/Footage.mp4')
    film=decode(args.submission/'Final.mp4',canvas=True)
    declared=json.loads((args.submission/'timeline.json').read_text())
    result=score_picture(source,film,declared,answer,calibration['max_frame_mae'])
    args.out.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

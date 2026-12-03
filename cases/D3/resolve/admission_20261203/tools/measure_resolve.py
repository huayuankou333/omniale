"""Measure ES2002d evidence from actual export, speaker tracks, source cameras and native replay."""
import argparse
from hashlib import file_digest
import math
import re
from pathlib import Path
import json
import subprocess
import wave

import numpy as np
from scipy.signal import correlate, resample_poly

from score_foley import read
from score_structured import normalized, entries
from interval_iou import merged

RATE=8000


def ff(*args):
    return subprocess.check_output(['ffmpeg','-nostdin','-v','error',*map(str,args),'-'],timeout=360)


def samples(path, start, length):
    data=ff('-ss',start,'-i',path,'-t',length,'-vn','-ar',RATE,'-ac',1,'-f','f32le')
    return np.frombuffer(data,dtype='<f4')



def reference_samples(path, start, duration):
    # The AMI inputs are PCM16. Slice by sample to avoid packet-quantized seeks.
    with wave.open(str(path), 'rb') as source:
        if source.getsampwidth() != 2:
            raise ValueError(f'Expected a PCM16 AMI track: {path.name}')
        rate = source.getframerate()
        first_sample = min(source.getnframes(), round(start*rate))
        source.setpos(first_sample)
        data = source.readframes(round(duration*rate))
        pcm = np.frombuffer(data,dtype='<i2').reshape(-1,source.getnchannels()).mean(axis=1)/32768
    if not len(pcm) or rate == RATE:
        return pcm
    common = math.gcd(RATE,rate)
    return resample_poly(pcm,RATE//common,rate//common)


def similarity(a,b):
    n=min(len(a),len(b))
    if n<2:
        return 0.
    a=a[:n].astype(np.float64); b=b[:n].astype(np.float64)
    a-=a.mean(); b-=b.mean()
    denom=np.linalg.norm(a)*np.linalg.norm(b)
    return float(np.dot(a,b)/denom) if denom>1e-5 else 0.



def best_shifted_similarity(signal, reference):
    length = len(signal)
    if length < 2 or len(reference) < length:
        return 0.
    signal = signal.astype(np.float64)
    reference = reference.astype(np.float64)
    signal -= signal.mean()
    signal_energy = np.linalg.norm(signal)
    if signal_energy < 1e-5:
        return 0.
    sum_x = np.r_[0., np.cumsum(reference)]
    sum_x2 = np.r_[0., np.cumsum(reference**2)]
    x_sum = sum_x[length:] - sum_x[:-length]
    x_energy = sum_x2[length:] - sum_x2[:-length] - x_sum**2/length
    denominator = signal_energy * np.sqrt(np.maximum(x_energy, 0))
    cross = correlate(reference,signal,mode='valid',method='fft')
    correlations = np.divide(cross,denominator,out=np.zeros_like(cross),where=denominator>1e-5)
    return float(np.clip(correlations.max(), 0, 1))


def evidence_windows(start,end,step=.5):
    return [(float(a),min(float(a)+step,end)) for a in np.arange(start,end,step) if end-a>=.15]


def valid_claim(claim, duration):
    if claim is None:
        return None
    out,source,length=(claim.get(k) for k in ('out','source','length'))
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (out,source,length)):
        return None
    if min(out,source)<0 or length<.15 or length>120 or out+length>duration+.04:
        return None
    return out,source,length


def measure_audio(clip, claim, manifest, duration):
    if (values:=valid_claim(claim,duration)) is None:
        return {}
    agent=claim.get('speaker')
    if agent not in manifest:
        return {}
    out,source,length=values
    actual=samples(clip,out,length)
    codec_tolerance = 0.08
    padding = min(source, codec_tolerance)
    references = {speaker:reference_samples(path,source-padding,length+padding+codec_tolerance) for speaker,path in manifest.items()}
    pad_samples = round((padding+codec_tolerance)*RATE)
    kept=[]
    for a,b in evidence_windows(0,length):
        sa,sb=round(a*RATE),round(b*RATE)
        signal=actual[sa:sb]
        # A small sample-alignment correction covers resampling and AAC priming.
        scores = {speaker:best_shifted_similarity(signal,reference[sa:sb+pad_samples])
                  for speaker,reference in references.items()}
        # Check the proposed headset against the other synchronized microphones.
        if scores[agent]>=.45 and scores[agent]>=max(v for s,v in scores.items() if s!=agent)+.04:
            kept.append((source+a,source+b))
    verified_duration = sum(b-a for a,b in kept)
    if verified_duration < .30*length:
        return {'verified_speaker':None,'matched_source_s':[]}
    return {'verified_speaker':agent,'matched_source_s':merged(kept)}


def frame(path, t):
    data=ff('-ss',t,'-i',path,'-frames:v',1,'-an','-vf','scale=80:46,format=gray','-c:v','rawvideo','-threads',1,'-f','rawvideo')
    if len(data)!=80*46:
        return np.array([])
    # The lower portion commonly contains translated dialogue.
    return np.frombuffer(data,dtype='u1').reshape(46,80)[5:31,5:75].flatten()


def measure_picture(clip, claim, cameras, duration):
    if (values:=valid_claim(claim,duration)) is None or claim.get('cam') not in cameras:
        return {}
    out,source,length=values
    camera=claim['cam']
    matched=[]
    for a,b in evidence_windows(0,length,.4):
        middle=(a+b)/2
        one=frame(clip,out+middle); two=frame(cameras[camera],source+middle)
        if similarity(one,two)>=.90:
            matched.append((a,b))
    return {'cam':camera,'source_verified':bool(matched),'matched_source_s':merged((source+a,source+b) for a,b in matched),
            'output_s':merged((out+a,out+b) for a,b in matched)}


def srt_time(value):
    h,m,s=value.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)


def captions(clip):
    try:
        text=ff('-i',clip,'-map','0:s:0','-f','srt').decode('utf-8-sig')
    except subprocess.CalledProcessError:
        return []
    rows=[]
    for block in re.split(r'\n\s*\n',text):
        lines=block.splitlines()
        if len(lines)>=3 and ' --> ' in lines[1]:
            start,end=lines[1].split(' --> ')
            rows.append(([srt_time(start),srt_time(end)],' '.join(lines[2:])))
    return rows


def format_info(clip):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(clip)]))


def replay_pass(video,replay,duration):
    if replay is None:
        return None
    other=float(format_info(replay)['format']['duration'])
    if abs(other-duration)>.1:
        return False
    for t in np.linspace(1,duration-1,21):
        if similarity(frame(video,t),frame(replay,t))<.99 or similarity(samples(video,t-.5,1),samples(replay,t-.5,1))<.98:
            return False
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle',type=Path)
    parser.add_argument('claims',type=Path)
    parser.add_argument('final',type=Path)
    parser.add_argument('trusted_source_media',type=Path,help='Original ES2002d media directory in frozen case')
    parser.add_argument('--native-replay',type=Path,help='Organizer-generated independent native project render')
    args=parser.parse_args()
    metadata=format_info(args.final)
    duration=float(metadata['format']['duration'])
    turns=captions(args.final)
    claims=entries(read(args.claims))
    rows=[]
    audio_root=args.trusted_source_media/'audio'
    metadata_path=args.trusted_source_media.parents[1]/'private/reference/meeting_metadata.json'
    audio_map={row['nxt_agent']:audio_root/f"ES2002d.Headset-{row['channel']}.wav" for row in read(metadata_path)['speaker_mapping']}
    camera_map={p.stem.split('.')[-1]:p for p in (args.trusted_source_media/'resolve').glob('ES2002d.*.mp4')}
    for item in read(args.oracle)['checks']:
        key=item['id']
        claim=claims.get(key,{})
        label=normalized(f"{key}｜{claim.get('answer','')}")
        matching=[timing for timing,text in turns if normalized(text).rstrip('。')==label and 0<=timing[0]<timing[1]<=duration+.04]
        audio=measure_audio(args.final,claim.get('audio'),audio_map,duration)
        picture=measure_picture(args.final,claim.get('picture'),camera_map,duration) if item.get('picture_source_s') else {}
        audio_position=claim.get('audio') or {}
        # The claim and caption must refer to the same edited passage.
        claim_start=audio_position.get('out',0)
        claim_end=claim_start+audio_position.get('length',0) if type(claim_start) in (int,float) and type(audio_position.get('length',0)) in (int,float) else 0
        visible=bool(len(matching)==1 and audio and max(claim_start,matching[0][0])<min(claim_end,matching[0][1]))
        if item.get('picture_source_s'):
            visible=bool(len(matching)==1 and picture.get('source_verified'))
        rows.append({'id':key,'caption_visible':visible,'caption_output_s':matching,'audio':audio,'picture':picture})
    log=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-i',str(args.final),'-vn','-af','loudnorm=print_format=json','-f','null','-'],capture_output=True,text=True,check=True).stderr
    health=json.loads(re.findall(r'\{\s*"input_i".*?\}',log,re.S)[-1])
    tech={'duration':300<=duration<=360,'captions_locatable':bool(turns) and all(0<=a<b<=duration+.04 for (a,b),_ in turns),
          'loudness_and_peak':-23<=float(health['input_i'])<=-17 and float(health['input_tp'])<=-1.,
          'native_replay':replay_pass(args.final,args.native_replay,duration)}
    with args.final.open('rb') as media:
        digest=file_digest(media,'sha256').hexdigest()
    print(json.dumps({'case':'10','method':'source-verified-render-v1','render_sha256':digest,'checks':rows,'technical':tech},indent=2,allow_nan=False))


if __name__=='__main__':
    main()

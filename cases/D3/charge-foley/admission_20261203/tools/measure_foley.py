"""Measure actual per-event audio presence in additive render exports."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from score_foley import read

RATE=24000
HOP=240


def pcm(path):
    data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-vn','-ac','2','-ar',str(RATE),'-f','f32le','-'])
    return np.frombuffer(data,dtype='<f4').reshape(-1,2)


def spans(signal, floor_db=-53):
    pixels=np.pad(signal, ((0,-len(signal)%HOP),(0,0))).reshape(-1,HOP,2)
    energy=np.sqrt((pixels**2).mean(axis=(1,2)))
    limit=max(10**(floor_db/20),float(energy.max(initial=0))*10**(-28/20))
    idx=np.flatnonzero(np.diff(np.r_[False,energy>=limit,False]))
    return [[a*HOP/RATE,min(b*HOP,len(signal))/RATE] for a,b in zip(idx[::2],idx[1::2])]


def comparable(signal,reference, codec=False):
    offset = abs(len(signal)-len(reference))
    if offset > (1024 if codec else 0):
        return False
    n=min(len(signal),len(reference))
    return n>0 and np.mean((signal[:n]-reference[:n])**2) <= max(1e-10, (0.02 if codec else 1e-5)*np.mean(reference[:n]**2))


def stage(root, released):
    # Expected files come from organizer's controlled solo/replay job for this final.
    tracks=root/'events'
    reference=pcm(root/'mix.wav')
    final=root/'final.mp4'
    album=pcm(root/'other.wav')
    events={}
    event_digests={}
    allowed=set(released)
    for file in sorted(tracks.glob('*.wav')):
        if file.stem not in allowed:
            raise ValueError(f'Unexpected event {file.stem}')
        data=pcm(file)
        if len(data)!=len(reference):
            raise ValueError(f'Wrong length for {file.name}')
        album=album+data
        events[file.stem]=spans(data)
        with file.open('rb') as handle:
            event_digests[file.stem]=hashlib.file_digest(handle,'sha256').hexdigest()
    if not comparable(album,reference) or not comparable(pcm(final),reference,codec=True):
        raise ValueError('Event contributions and bed do not reconstruct the delivered audio')
    with final.open('rb') as handle:
        return events,hashlib.file_digest(handle,'sha256').hexdigest(),event_digests


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle',type=Path)
    parser.add_argument('verified_replay_root',type=Path)
    parser.add_argument('--engineering',type=Path,help='Organizer delivery-check JSON with a boolean pass field')
    args=parser.parse_args()
    oracle=read(args.oracle)
    ids=[x['id'] for x in oracle['events']]
    result={'case':oracle['case'],'verified_render':True,'render_sha256':{},'event_sha256':{}}
    if args.engineering:
        engineering=read(args.engineering)['pass']
        if type(engineering) is not bool:
            raise ValueError('Engineering result must provide a boolean pass field')
        result['engineering_passed']=engineering
    for version in ('v1','v2'):
        result[version],result['render_sha256'][version],result['event_sha256'][version]=stage(args.verified_replay_root/version,ids)
    print(json.dumps(result,indent=2))

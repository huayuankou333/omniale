"""Media transport for the optional Qwen listening review."""

import base64

from concurrent.futures import ThreadPoolExecutor, as_completed

from hashlib import sha256

from io import BytesIO

import json

import math

from pathlib import Path

import subprocess

import sys

import time

import wave

import numpy as np

from PIL import Image, ImageDraw

import requests

MODEL='qwen3.8-omni-flash'

URL='https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions'

SR=24000

def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
    tmp.replace(path)

def ff(*args):
    return subprocess.check_output(['ffmpeg','-v','error','-threads','2',*map(str,args),'-'],timeout=45)

def wave_part(path=None, start=0, end=None, signal=None):
    if signal is None:
        duration=[] if end is None else ['-t',end-start]
        signal=ff('-ss',start,'-i',path,*duration,'-vn','-ar',SR,'-ac',1,'-f','s16le')
    buf=BytesIO()
    with wave.open(buf,'wb') as result:
        result.setparams((1,2,SR,0,'NONE','not compressed'))
        result.writeframes(signal)
    return 'audio/wav',buf.getvalue()

def jpeg(image):
    buf=BytesIO()
    image.save(buf,format='JPEG',quality=86)
    return 'image/jpeg',buf.getvalue()

def panels(path, fps, start=0, end=None, step=2):
    w,h=208,120
    duration=[] if end is None else ['-t',end-start]
    filt=f'select=not(mod(n\\,{step})),scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2'
    raw=ff('-ss',start,'-i',path,*duration,'-an','-vf',filt,'-vsync','vfr','-pix_fmt','rgb24','-c:v','rawvideo','-threads',1,'-f','rawvideo')
    length=w*h*3
    count=len(raw)//length
    for first in range(0,count,24):
        last=min(first+24,count)
        canvas=Image.new('RGB',(w*6,(h+19)*math.ceil((last-first)/6)))
        draw=ImageDraw.Draw(canvas)
        for i in range(first,last):
            x=(i-first)%6*w
            y=(i-first)//6*(h+19)
            canvas.paste(Image.frombytes('RGB',(w,h),raw[i*length:(i+1)*length]),(x,y))
            frame=round(start*fps)+i*step
            draw.text((x+3,y+h+2),f'{frame:04d} / {frame/fps:.3f} s',fill='white')
        yield f'Chronological frames with printed frame number and seconds. Panel {first//24+1}.',jpeg(canvas)

def request(key,prompt,media,limit,structured=False):
    content=[{'type':'text','text':prompt}]
    digests=[]
    for label,(mime,raw) in media:
        encoded='data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')
        content.append({'type':'text','text':label})
        if mime=='audio/wav':
            content.append({'type':'input_audio','input_audio':{'data':encoded,'format':'wav'}})
        else:
            content.append({'type':'image_url','image_url':{'url':encoded}})
        digests.append({'label':label,'mime':mime,'bytes':len(raw),'sha256':sha256(raw).hexdigest()})
    body={'model':MODEL,'messages':[{'role':'user','content':content}],'modalities':['text'],'stream':True,
          'temperature':0,'max_tokens':limit,'use_multichannel':True}
    if structured:
        body['response_format']={'type':'json_object'}
    with requests.post(URL,json=body,headers={'Authorization':'Bearer '+key},stream=True,timeout=(15,55)) as res:
        if not res.ok:
            error=RuntimeError(f'HTTP {res.status_code}: {res.text[:500]}')
            error.retryable=res.status_code in (429,500,502,503,504)
            raise error
        parts=[]
        summary={}
        for line in res.iter_lines():
            if not line.startswith(b'data:') or line[5:].strip()==b'[DONE]':
                continue
            data=json.loads(line[5:])
            if data.get('error'):
                raise RuntimeError(str(data['error']))
            for field in ('id','model','usage'):
                if data.get(field):
                    summary[field]=data[field]
            for choice in data.get('choices',[]):
                content=choice.get('delta',{}).get('content') or ''
                if isinstance(content,str): parts.append(content)
                if choice.get('finish_reason'): summary['finish']=choice['finish_reason']
    reply=''.join(parts).strip()
    result=dict(summary,reply=reply,media=digests)
    start,end=reply.find('{'),reply.rfind('}')
    if summary.get('finish') in ('stop','end_turn') and 0<=start<end:
        try:
            result['annotation']=json.loads(reply[start:end+1])
        except ValueError as error:
            result['parse_error']=str(error)
    return result

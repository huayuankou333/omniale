"""Observable acoustic landmarks, not a claim of exact phoneme/lip truth."""
from common import *
import numpy as np
from scipy.signal import stft
from scipy.fft import dct
from scipy.spatial.distance import cdist

def pcm(p,start=None,duration=None,sr=16000):
    args=[FF,'-v','error']
    if start is not None:args+=['-ss',str(start)]
    args+=['-i',p]
    if duration is not None:args+=['-t',str(duration)]
    return np.frombuffer(cmd(args+['-vn','-ar',str(sr),'-ac','1','-f','f32le','-']),dtype='<f4').copy()

def bounds(a,sr=16000):
    n=round(sr*.01);a=np.asarray(a);r=np.sqrt(np.mean(a[:len(a)//n*n].reshape(-1,n)**2,axis=1)+1e-15)
    active=np.flatnonzero(r>max(float(r.max())*.06,.001))
    if len(active)==0:return None
    return max(0,(int(active[0])-.5)*.01),min(len(a)/sr,(int(active[-1])+1.5)*.01)

def mfcc(a):
    f,t,z=stft(a,fs=16000,nperseg=400,noverlap=240,nfft=512,boundary=None)
    power=np.abs(z)**2+1e-12
    mel=lambda hz:2595*np.log10(1+hz/700)
    hz=lambda m:700*(10**(m/2595)-1)
    edges=hz(np.linspace(mel(80),mel(7600),34));filters=[]
    for i in range(32):filters.append(np.maximum(0,np.minimum((f-edges[i])/(edges[i+1]-edges[i]),(edges[i+2]-f)/(edges[i+2]-edges[i+1]))))
    log=np.log(np.asarray(filters)@power+1e-12)
    c=dct(log,axis=0,norm='ortho')[1:14].T
    return (c-c.mean(axis=0))/(c.std(axis=0)+.5),t

def align(a,b):
    ba,bb=bounds(a),bounds(b)
    if ba is None or bb is None:return {'valid':False,'reason':'silence'}
    x,tx=mfcc(a[round(ba[0]*16000):round(ba[1]*16000)]);y,ty=mfcc(b[round(bb[0]*16000):round(bb[1]*16000)])
    tx+=ba[0];ty+=bb[0];cost=cdist(x,y,'euclidean')/np.sqrt(x.shape[1])
    n,m=cost.shape;dp=np.full((n+1,m+1),np.inf);dp[0,0]=0;back=np.zeros((n,m),np.uint8)
    for i in range(n):
        for j in range(m):
            choices=[dp[i,j],dp[i,j+1]+.12,dp[i+1,j]+.12];k=int(np.argmin(choices));dp[i+1,j+1]=cost[i,j]+choices[k];back[i,j]=k
    i,j=n-1,m-1;path=[]
    while i>=0 and j>=0:
        path.append((i,j));k=back[i,j]
        if k==0:i-=1;j-=1
        elif k==1:i-=1
        else:j-=1
    path.reverse();pairs=np.array([(tx[i],ty[j]) for i,j in path]);anchors=[]
    for q in [.15,.30,.45,.60,.75,.90]:
        target=ba[0]+q*(ba[1]-ba[0]);idx=np.argmin(np.abs(pairs[:,0]-target));near=pairs[np.abs(pairs[:,0]-pairs[idx,0])<.006,1]
        val=float(np.median(near));anchors.append({'reference':float(pairs[idx,0]),'candidate':val,'error_s':val-float(pairs[idx,0])})
    return {'valid':True,'reference_bounds':list(ba),'candidate_bounds':list(bb),'onset_error_s':bb[0]-ba[0],'end_error_s':bb[1]-ba[1],'internal_median_abs_error_s':float(np.median([abs(x['error_s']) for x in anchors])),'path_cost':float(dp[n,m]/len(path)),'anchors':anchors,'path':pairs.tolist(),'kind':'MFCC DTW acoustic timing proxy; not verified phoneme or lip alignment'}

def band(error):
    # Floating point at an exact80/160ms boundary must not lose the lower band.
    return 1 if abs(error)<=.08+1e-9 else .5 if abs(error)<=.16+1e-9 else 0

def summary(p,start=0,duration=None):
    a=pcm(p,start,duration);b=bounds(a);hop=160
    r=np.sqrt(np.mean(a[:len(a)//hop*hop].reshape(-1,hop)**2,axis=1)+1e-15)
    return {'speech_bounds_proxy':b,'peak_dbfs':float(20*np.log10(max(np.max(np.abs(a)),1e-12))),'rms_dbfs':float(20*np.log10(max(np.sqrt(np.mean(a*a)),1e-12))),'envelope_hop_s':.01,'rms_envelope':np.round(r,5).tolist(),'warning':'Energy threshold gives acoustic activity, not word labels or exact speech truth.'}

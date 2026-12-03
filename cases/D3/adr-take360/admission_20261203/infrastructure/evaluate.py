"""Evidence-separated automatic scoring and per-rubric manual review export."""
from common import *
import argparse,collections,math,re,shutil
import numpy as np
import native,metrics,perception

def perceptual(sub,out,shots):
    results={};out.mkdir(parents=True,exist_ok=True);source_hash=sha(sub/'mix.wav')
    for s in shots:
        folder=out/s['id'];cached=folder/'judge.json'
        if cached.exists():
            prior=load(cached)
            if prior.get('judged_mix_sha256')==source_hash:results[s['id']]=prior;continue
            dump(folder/'prior-different-audio-judge.json',prior)
            archive=folder/'prior-audio-evidence'
            if not archive.exists():
                archive.mkdir()
                if (folder/'api').exists():shutil.copytree(folder/'api',archive/'api')
                if (folder/'anonymous.wav').exists():shutil.copy2(folder/'anonymous.wav',archive/'anonymous.wav')
        folder.mkdir(parents=True,exist_ok=True);clip=folder/'anonymous.wav'
        cmd([FF,'-y','-v','error','-ss',s['start'],'-i',sub/'mix.wav','-t',s['duration'],'-ar','24000','-ac','1','-c:a','pcm_s16le',clip])
        a=metrics.pcm(clip)
        if np.max(np.abs(a))<.00001:d={'seam_quality':0,'naturalness':0,'intelligibility':0,'transcript':'','evidence':'Deterministic silent PCM'}
        else:
            expected='Kids are talking by the door.' if s['statement']==1 else 'Dogs are sitting by the door.'
            question='Assess actual anonymous ADR audio. First transcribe only words truly heard; do not fill missing words from the expected sentence. Return ONLY JSON: transcript, seam_quality, naturalness, intelligibility, evidence. Each score is 0,0.5,or1. seam_quality:1=no material click/cut/truncated consonant defect;.5=one localized audible defect;0=severe or repeated defects. naturalness:1=natural original-sounding pitch/prosody with no material stretch damage;.5=localized noticeable damage;0=severely artificial/stuttered/fragmented. Acted anger/crying/fear alone are NOT editing defects. intelligibility:1=all intended words audible in order;.5=one word uncertain/truncated;0=two or more missing/wrong/unintelligible words. Expected sentence: '+expected+' Explain using specific audible words/events. You do not know generating model or hidden take. Do not judge visual lip sync from audio alone.'
            reply=perception.call([clip],folder/'api',question,2000);text=reply['text'];d=json.loads(text[text.index('{'):text.rindex('}')+1])
            for key in ['seam_quality','naturalness','intelligibility']:
                if d.get(key) not in [0,.5,1]:raise RuntimeError('Judge returned out-of-rubric value '+key)
        d['judged_mix_sha256']=source_hash
        dump(cached,d);results[s['id']]=d;print(json.dumps({'judge_complete':s['id']}),flush=True)
    return results

def source_evidence(plan,s,byid,sub,actual_audio=None):
    changes={c['shot']:c['intensity'] for c in load(ROOT/'private/revision.json')['changes']}
    target_i=changes.get(s['id'],s['intensity']) if sub.name=='v2' else s['intensity']
    sums=collections.defaultdict(float);used=[];intervals=collections.defaultdict(list)
    for tr in plan.get('tracks',[]):
        for it in tr.get('items',[]):
            lo=max(float(it['at']),s['start']);hi=min(float(it['at'])+float(it['duration']),s['end'])
            if hi<=lo:continue
            ident=Path(it['path']).stem;c=byid.get(ident)
            if not c:continue
            rate=float(it.get('rate',1));start=float(it.get('source_offset',0))+(lo-float(it['at']))*rate;end=start+(hi-lo)*rate
            start=max(start,c['speech_bounds'][0]);end=min(end,c['speech_bounds'][1]);active=max(0,end-start)/rate
            if float(it.get('gain_db',0))+float(tr.get('gain_db',0)) < -45:active=0
            if active>0:intervals[ident].append((start,end))
            sums['all']+=active
            for key,ok in [('actor',c['actor']==s['actor']),('statement',c['statement']==s['statement']),('emotion',c['emotion']==s['emotion']),('intensity',c['intensity']==target_i),('performance',c['emotion']==s['emotion'] and c['intensity']==target_i),('role_stem',tr.get('role')==s['role'] and c['actor']==s['actor'])]:
                if ok:sums[key]+=active
            used.append({'candidate':ident,'actor':c['actor'],'statement':c['statement'],'emotion':c['emotion'],'intensity':c['intensity'],'role_track':tr.get('role'),'audible_source_duration_proxy':active,'timeline':[lo,hi]})
    coverages={}
    for ident,segments in intervals.items():
        merged=[]
        for lo,hi in sorted(segments):
            if merged and lo<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],hi)
            else:merged.append([lo,hi])
        c=byid[ident];coverages[ident]=min(1,sum(hi-lo for lo,hi in merged)/(c['speech_bounds'][1]-c['speech_bounds'][0]))
    present=metrics.bounds(metrics.pcm(actual_audio or sub/'mix.wav',s['start'],s['duration'])) is not None;denom=max(sums['all'],1e-12)
    goodcoverage=max([v for k,v in coverages.items() if byid[k]['actor']==s['actor'] and byid[k]['statement']==s['statement']] or [0])
    return {'used':used,'actual_nonzero_speech':present,**{k:(min(1,sums[k]/denom) if present else 0) for k in ['actor','statement','emotion','intensity','performance','role_stem']},'retained_source_speech_coverage':goodcoverage,'per_candidate_coverage':coverages,'activity_seconds':sums['all'],'target_intensity':target_i,'warning':'Source activity/coverage is bookkeeping proxy; actual intelligibility and native replay corroborate.'}

def content_points(e):
    se=e['source'];q=e['auditory_judge']
    gate=se['actual_nonzero_speech'] and se['actor']>=.98 and se['statement']>=.98 and se['retained_source_speech_coverage']>=.9 and q['intelligibility']==1
    emotion=se['emotion']>=.98;intensity=se['performance']>=.98
    return (0.75+1.25*emotion+.5*intensity) if gate else 0

def timing_points(e):
    a=e['timing']
    if not a.get('valid') or e['auditory_judge']['intelligibility']==0 or a['path_cost']>1.5:return 0
    return .375*metrics.band(a['onset_error_s'])+.375*metrics.band(a['end_error_s'])+.5*sum(metrics.band(z['error_s']) for z in a['anchors'])/len(a['anchors'])

def loudness(p,out):
    dest=out/'loudness.json'
    if dest.exists():return load(dest)
    cp=subprocess.run([str(FF),'-v','info','-i',str(p),'-af','loudnorm=I=-20:TP=-1:LRA=11:print_format=json','-f','null','-'],capture_output=True,timeout=90)
    text=cp.stderr.decode('utf8','replace');match=re.findall(r'\{\s*"input_i".*?\}',text,re.S)
    if not match:raise RuntimeError('Loudness measurement unavailable')
    data=json.loads(match[-1]);dump(dest,data);return data

def evaluate(run):
    run=Path(run);sub=run/'submission/v2';out=run/'evaluation';out.mkdir(exist_ok=True)
    if not (sub/'mix.wav').exists() and (run/'submission/v1/mix.wav').exists():sub=run/'submission/v1'
    if not (sub/'mix.wav').exists():
        rubric=load(ROOT/'private/rubric.json');rows=[{**r,'score':0,'pending':False,'evidence':{'missing_actual_audio_delivery':True},'human_review':{'accepted':None,'corrected_score':None,'notes':''}} for r in rubric['items']]
        result={'model':load(run/'status.json')['model_requested'],'run':str(run),'score':0,'max_score':100,'status':'complete_no_audio_delivery','rubrics':rows,'native_replay_pass':False,'judge':None,'category_scores':{c:0 for c in {r['category'] for r in rows}},'at':now()}
        dump(out/'score.json',result);dump(ROOT/'results'/f"{result['model']}.json",result)
        (out/'score.md').write_text('# '+result['model']+'：0/100\n\n运行已结束，但没有实际音频交付。原始轨迹和缺失项均已保留。\n',encoding='utf8')
        return result
    shots=load(ROOT/'private/shots.json');byid={c['id']:c for c in load(ROOT/'private/candidate-key.json')};rubric=load(ROOT/'private/rubric.json')
    # Score the plan actually executed in the native application, not an edited
    # proposal which the agent may have forgotten to render.
    plan=load(sub/'reaper/executed_plan.json') if (sub/'reaper/executed_plan.json').exists() else {'tracks':[]}
    delivered=out/'actual-final-audio';delivered.mkdir(exist_ok=True)
    if (sub/'final.mp4').exists():
        cmd([FF,'-y','-v','error','-i',sub/'final.mp4','-vn','-ar','48000','-ac','2','-c:a','pcm_s24le',delivered/'mix.wav'])
        judged_root=delivered
    else:judged_root=sub
    judges=perceptual(judged_root,out/'perceptual',shots);evidence={}
    for s in shots:
        timing=metrics.align(metrics.pcm(ROOT/s['reference_audio']),metrics.pcm(judged_root/'mix.wav',s['start'],s['duration']));timing.pop('path',None)
        evidence[s['id']]={'source':source_evidence(plan,s,byid,sub,judged_root/'mix.wav'),'timing':timing,'auditory_judge':judges[s['id']]}
    dump(out/'shot-evidence.json',evidence)
    replay=out/'native-replay'
    if not (replay/'native_complete.json').exists():native.replay(sub/'reaper/session.rpp',replay,load(ROOT/'public/input/input_manifest.json')['duration_s'])
    x=metrics.pcm(sub/'mix.wav');y=metrics.pcm(replay/'replay.wav');n=min(len(x),len(y));diff=float(np.sqrt(np.mean((x[:n]-y[:n])**2)));replay_db=20*math.log10(max(diff,1e-15));native_ok=len(x)==len(y) and replay_db<=-60
    actual=metrics.pcm(judged_root/'mix.wav');nn=min(len(x),len(actual));signal=float(np.mean(x[:nn]**2));error=float(np.mean((x[:nn]-actual[:nn])**2));final_audio_sdr=10*math.log10(max(signal,1e-20)/max(error,1e-20))
    final_audio_matches=final_audio_sdr>=20 and abs(len(x)-len(actual))/16000<=.05
    tech={'replay_equal_length':len(x)==len(y),'replay_rms_difference_dbfs':replay_db,'final_soundtrack_vs_native_mix_sdr_db':final_audio_sdr,'final_soundtrack_matches_current_mix':final_audio_matches,'perceptual_and_sync_source':'actual exported MP4 soundtrack' if judged_root==delivered else 'mix.wav; final MP4 missing'};protected=[];v1=run/'submission/v1';revision=load(ROOT/'private/revision.json')
    for s in shots:
        if s['id'] not in revision['protected_shots']:continue
        a=metrics.pcm(v1/'mix.wav',s['start'],s['duration']);b=metrics.pcm(sub/'mix.wav',s['start'],s['duration']);nn=min(len(a),len(b));db=20*math.log10(max(float(np.sqrt(np.mean((a[:nn]-b[:nn])**2))),1e-15));protected.append({'shot':s['id'],'rms_difference_dbfs':db,'equal_length':len(a)==len(b),'pass':sub.name=='v2' and len(a)==len(b) and db<=-60})
    tech['protected_windows']=protected;loud=loudness(sub/'mix.wav',out);tech['loudness']=loud
    stem_arrays=[];role_checks=[]
    for role in ROLES:
        p=sub/f'role_{role}.wav';arr=metrics.pcm(p) if p.exists() else np.array([]);stem_arrays.append(arr);leaks=[]
        for s in shots:
            if s['role']==role:continue
            aa=arr[round(s['start']*16000):round(s['end']*16000)];rms=float(np.sqrt(np.mean(aa*aa))) if len(aa) else 0;leaks.append(20*math.log10(max(rms,1e-15)))
        role_checks.append({'role':role,'full_length':len(arr)==len(x),'max_nontarget_rms_dbfs':max(leaks) if leaks else -300})
    stem_sum_ok=False
    if all(len(a)==len(x) for a in stem_arrays):
        db=20*math.log10(max(float(np.sqrt(np.mean((sum(stem_arrays)-x)**2))),1e-15));tech['stem_sum_difference_dbfs']=db;stem_sum_ok=db<=-60
    tech['role_stems']=role_checks;picture={};video=sub/'final.mp4';locked=ROOT/'public/input/picture_locked.mp4'
    if video.exists():
        vs=next(s for s in probe(video)['streams'] if s['codec_type']=='video');expected=round(load(ROOT/'public/input/input_manifest.json')['duration_s']*30)
        picture={'width':vs['width'],'height':vs['height'],'fps':vs['r_frame_rate'],'frame_count':int(vs.get('nb_frames',0)),'expected_frames':expected}
        cp=subprocess.run([str(FF),'-v','info','-i',str(locked),'-i',str(video),'-lavfi','[0:v][1:v]ssim','-an','-f','null','-'],capture_output=True,timeout=120)
        mt=re.findall(r'All:([0-9.]+)',cp.stderr.decode('utf8','replace'));picture['ssim']=float(mt[-1]) if mt else None
    tech['picture']=picture;dump(out/'technical.json',tech);rows=[];pending=[]
    for r in rubric['items']:
        ident=r['id'];weight=r['weight'];score=0;detail={};uncertain=False
        if ident.startswith('C'):
            vals=[content_points(evidence[sid]) for sid in r['shots']];score=sum(vals);detail={'per_shot':dict(zip(r['shots'],vals)),'wrong_identity_or_incomplete_words_gate':True}
        elif ident.startswith('T'):
            vals=[timing_points(evidence[sid]) for sid in r['shots']];score=sum(vals)
            uncertain=any(evidence[sid]['timing'].get('path_cost',0)>1.5 for sid in r['shots'])
            detail={'per_shot':dict(zip(r['shots'],vals)),'status':'acoustic-proxy-provisional','human_lip_sync_review_required':True}
        elif ident=='R01':
            revised=[c['shot'] for c in revision['changes']];vals=[.5*int(content_points(evidence[sid])>=2.5) if sub.name=='v2' else 0 for sid in revised]
            score=sum(vals);detail={'per_shot':dict(zip(revised,vals))}
        elif ident=='R02':score=weight*sum(x['pass'] for x in protected)/len(revision['protected_shots']);detail={'protected':protected}
        elif ident=='Q01':score=sum(q['seam_quality']+q['naturalness'] for q in judges.values())/len(shots);detail={'judge':perception.MODEL,'blinded':True,'per_shot':judges}
        elif ident=='Q02':
            il=float(loud['input_i']);tp=float(loud['input_tp']);checks=[-23<=il<=-17,tp<=-1,np.max(np.abs(x))<.99999]
            score=sum(checks)/3;detail={'integrated_lufs':il,'true_peak_dbtp':tp,'checks':[bool(v) for v in checks]}
        elif ident=='E01':
            stems=all(z['full_length'] for z in role_checks) and stem_sum_ok and all(z['max_nontarget_rms_dbfs']<=-60 for z in role_checks)
            score=int(native_ok)+int(stems);detail={'replay_dbfs':replay_db,'role_stems':role_checks,'sum_ok':stem_sum_ok}
        elif ident=='E02':
            pic_ok=picture.get('frame_count')==picture.get('expected_frames') and picture.get('width')==1280 and picture.get('height')==720 and picture.get('fps')=='30/1' and (picture.get('ssim') or 0)>=.99 and (sub/'shotcut/project.mlt').exists()
            log=sub/'edit_log.json';matches=[]
            try:
                ld=load(log);entries=ld if isinstance(ld,list) else ld.get('shots',[])
                byshot={v.get('shot',v.get('id')):v for v in entries}
                for shot in shots:
                    entry=byshot.get(shot['id'],{});actual={x['candidate'] for x in evidence[shot['id']]['source']['used'] if x['audible_source_duration_proxy']>0}
                    logged=entry.get('candidate_ids',[entry.get('candidate_id')]);logged=[logged] if isinstance(logged,str) else logged
                    matches.append(bool(actual) and set(logged)==actual and entry.get('role') in {x['role_track'] for x in evidence[shot['id']]['source']['used']})
            except (ValueError,TypeError,AttributeError,FileNotFoundError):matches=[]
            score=.5*int(pic_ok)+.5*int(len(matches)==len(shots) and all(matches) and final_audio_matches);detail={'picture':picture,'log_matches':matches,'final_audio_matches':final_audio_matches}
        if not final_audio_matches and ident.startswith(('C','T')):uncertain=True;detail['actual_video_soundtrack_mismatch_requires_review']=True
        if uncertain:pending.append(ident)
        rows.append({**r,'score':round(float(score),4),'pending':uncertain,'evidence':detail,'human_review':{'accepted':None,'corrected_score':None,'notes':''}})
    total=sum(r['score'] for r in rows);result={'model':load(run/'status.json')['model_requested'],'run':str(run),'case_version':'2.0','delivery_stage':sub.name,'score':round(total,2),'max_score':100,'status':'provisional_automatic_score_pending_human_lip_sync_and_judge_review','not_a_native_RAVDESS_benchmark_score':True,'judge':perception.MODEL,'sync_method':'MFCC-DTW acoustic landmarks against original AV take plus onset/end; not human-verified lip landmarks','uncertain_rubrics':pending,'native_replay_pass':native_ok,'rubrics':rows,'category_scores':{cat:round(sum(r['score'] for r in rows if r['category']==cat),2) for cat in sorted({r['category'] for r in rows})},'at':now()}
    dump(out/'score.json',result);dump(ROOT/'results'/f"{result['model']}.json",result)
    text=f"# {result['model']}：{result['score']}/100（自动初评）\n\n同步采用原声辅助的声学对齐代理，仍需人工核对嘴型；听感由{perception.MODEL}评判。\n\n| Rubric | 得分 | 满分 | 依据 |\n|---|---:|---:|---|\n"
    for r in rows:text+=f"| {r['id']} | {r['score']:.2f} | {r['weight']} | {r['rule']} |\n"
    (out/'score.md').write_text(text,encoding='utf8');print(json.dumps({'score':result['score'],'model':result['model'],'status':result['status']}),flush=True);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('run');a=p.parse_args();evaluate(Path(a.run))

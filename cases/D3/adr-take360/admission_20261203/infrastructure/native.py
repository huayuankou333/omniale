"""Execute agent-authored ADR cuts in native REAPER and Shotcut/MLT."""
from common import *
import math,shutil,time,xml.etree.ElementTree as ET

def lua(v):
    if v is None:return 'nil'
    if isinstance(v,bool):return 'true' if v else 'false'
    if isinstance(v,(float,int)):
        if not math.isfinite(v):raise ValueError('Non-finite Lua number')
        return repr(v)
    if isinstance(v,str):return json.dumps(v.replace(chr(92),'/'),ensure_ascii=False)
    if isinstance(v,list):return '{'+','.join(lua(x) for x in v)+'}'
    if isinstance(v,dict):return '{'+','.join('['+lua(k)+']='+lua(x) for k,x in v.items())+'}'
    raise TypeError(type(v))

SCRIPT=r'''
local function write(p,t) local f=assert(io.open(p,"w"));f:write(t);f:close() end
local ok,err=xpcall(function()
reaper.PreventUIRefresh(1)
for i=reaper.CountTracks(0)-1,0,-1 do reaper.DeleteTrack(reaper.GetTrack(0,i)) end
reaper.GetSetProjectInfo(0,"PROJECT_SRATE",48000,true)
reaper.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true)
reaper.GetSetProjectInfo(0,"RENDER_SRATE",48000,true)
reaper.GetSetProjectInfo(0,"RENDER_CHANNELS",2,true)
reaper.GetSetProjectInfo(0,"RENDER_SETTINGS",0,true)
reaper.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true)
reaper.GetSetProjectInfo(0,"RENDER_STARTPOS",0,true)
reaper.GetSetProjectInfo(0,"RENDER_ENDPOS",plan.duration,true)
reaper.GetSetProjectInfo(0,"RENDER_TAILFLAG",0,true)
reaper.GetSetProjectInfo(0,"RENDER_NORMALIZE",0,true)
reaper.GetSetProjectInfo_String(0,"RENDER_FORMAT","evaw",true)
reaper.GetSetProjectInfo_String(0,"RENDER_FILE",output.."/",true)
reaper.GetSetProjectInfo_String(0,"RENDER_PATTERN","mix",true)
local tracks={}
for i,record in ipairs(plan.tracks) do
 reaper.InsertTrackAtIndex(i-1,false);local tr=reaper.GetTrack(0,i-1);tracks[i]=tr
 reaper.GetSetMediaTrackInfo_String(tr,"P_NAME",record.name,true)
 reaper.SetMediaTrackInfo_Value(tr,"D_VOL",10^((record.gain_db or 0)/20))
 reaper.SetMediaTrackInfo_Value(tr,"D_PAN",record.pan or 0)
 for _,event in ipairs(record.items) do
  local src=assert(reaper.PCM_Source_CreateFromFile(event.path))
  local item=reaper.AddMediaItemToTrack(tr);local take=reaper.AddTakeToMediaItem(item)
  reaper.SetMediaItemTake_Source(take,src)
  reaper.SetMediaItemInfo_Value(item,"D_POSITION",event.at)
  reaper.SetMediaItemInfo_Value(item,"D_LENGTH",event.duration)
  reaper.SetMediaItemInfo_Value(item,"D_VOL",10^((event.gain_db or 0)/20))
  reaper.SetMediaItemInfo_Value(item,"D_FADEINLEN",event.fade_in or 0.008)
  reaper.SetMediaItemInfo_Value(item,"D_FADEOUTLEN",event.fade_out or 0.015)
  reaper.SetMediaItemInfo_Value(item,"B_LOOPSRC",0)
  reaper.SetMediaItemTakeInfo_Value(take,"D_STARTOFFS",event.source_offset or 0)
  reaper.SetMediaItemTakeInfo_Value(take,"D_PLAYRATE",event.rate or 1)
  reaper.SetMediaItemTakeInfo_Value(take,"D_PITCH",0)
  reaper.SetMediaItemTakeInfo_Value(take,"B_PPITCH",1)
  reaper.GetSetMediaItemTakeInfo_String(take,"P_NAME",event.label or event.shot or record.name,true)
 end
 for _,fx in ipairs(record.fx or {}) do
  local index=reaper.TrackFX_AddByName(tr,fx.name,false,-1);assert(index>=0,"Missing FX "..fx.name)
  for p,v in pairs(fx.parameters or {}) do reaper.TrackFX_SetParamNormalized(tr,index,tonumber(p),v) end
 end
end
reaper.UpdateArrange();reaper.Main_SaveProjectEx(0,output.."/session.rpp",0)
reaper.Main_OnCommand(41824,0)
for _,role in ipairs({"A","B","C","D","E","F","G","H"}) do
 for j,tr in ipairs(tracks) do reaper.SetMediaTrackInfo_Value(tr,"B_MUTE",plan.tracks[j].role==role and 0 or 1) end
 reaper.GetSetProjectInfo_String(0,"RENDER_PATTERN","role_"..role,true);reaper.Main_OnCommand(41824,0)
end
for _,tr in ipairs(tracks) do reaper.SetMediaTrackInfo_Value(tr,"B_MUTE",0) end
reaper.GetSetProjectInfo_String(0,"RENDER_PATTERN","mix",true)
reaper.Main_SaveProjectEx(0,output.."/session.rpp",0);reaper.PreventUIRefresh(-1)
write(output.."/native_complete.json",'{"application":"REAPER","version":"'..reaper.GetAppVersion()..'"}')
end,debug.traceback)
if not ok then write(output.."/native_error.txt",tostring(err)) end
reaper.Main_OnCommand(40004,0)
'''

def _run_lua(text,out,timeout=420):
    out.mkdir(parents=True,exist_ok=True);script=out/'operation.lua';script.write_text(text,encoding='utf8')
    if (out/'native_complete.json').exists():raise ValueError('Use a fresh render folder')
    cfg=Path(os.environ.get('REAPER_CFG',str(ROOT/'infrastructure/reaper.ini')))
    if not cfg.exists():
        raise FileNotFoundError('Set REAPER_CFG to an existing REAPER configuration file')
    args=[REAPER,'-newinst','-nosplash','-noactivate','-cfgfile',cfg,script]
    opts={}
    if os.name=='nt':
        si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0;opts['startupinfo']=si
    with (out/'process.log').open('w',encoding='utf8') as log:
        proc=subprocess.Popen([str(x) for x in args],stdout=log,stderr=log,**opts)
        dump(out/'process.json',{'pid':proc.pid,'application':str(REAPER),'script_sha256':sha(script),'started_at':now()})
        start=time.monotonic()
        try:
            while not (out/'native_complete.json').exists():
                if (out/'native_error.txt').exists():raise RuntimeError((out/'native_error.txt').read_text(encoding='utf8'))
                if proc.poll() is not None:raise RuntimeError('Native REAPER exited without completion')
                if time.monotonic()-start>timeout:raise TimeoutError('Native REAPER timed out')
                time.sleep(.2)
            try:proc.wait(timeout=8)
            except subprocess.TimeoutExpired:proc.terminate()
        finally:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
    return load(out/'native_complete.json')

def render(plan,inp,out):
    plan=json.loads(json.dumps(plan));duration=float(plan['duration'])
    if abs(duration-load(inp/'input_manifest.json')['duration_s'])>.001:raise ValueError('Keep locked duration')
    if not 1<=len(plan['tracks'])<=24:raise ValueError('Need 1..24 editable tracks')
    out.mkdir(parents=True,exist_ok=True);media=out/'media';media.mkdir(exist_ok=True)
    admitted={x['id']:x for x in load(inp/'candidate_manifest.json')['candidates']};items=0
    for tr in plan['tracks']:
        if tr.get('role') not in list(ROLES):raise ValueError('Each track needs role A/B/C/D/E/F/G/H')
        tr.setdefault('name','Role '+tr['role']);tr.setdefault('gain_db',0)
        for item in tr['items']:
            items+=1;ident=Path(item['path']).stem
            if ident not in admitted:raise ValueError('Use provided real candidate audio only')
            src=inp/admitted[ident]['path'];dest=media/src.name
            if not dest.exists():shutil.copy2(src,dest)
            if sha(dest)!=admitted[ident]['sha256']:raise ValueError('Candidate audio checksum changed')
            item['path']=str(dest.resolve())
            for k,d in [('at',None),('duration',None),('source_offset',0),('rate',1),('gain_db',0),('fade_in',.008),('fade_out',.015)]:
                if k not in item and d is not None:item[k]=d
                item[k]=float(item[k])
                if not math.isfinite(item[k]):raise ValueError('Non-finite item value')
            if item['at']<0 or item['duration']<=0 or item['at']+item['duration']>duration+.003:raise ValueError('Item outside picture')
            if not .5<=item['rate']<=2:raise ValueError('Rate must be 0.5..2, preserving pitch')
            if item['source_offset']<0 or item['source_offset']+item['duration']*item['rate']>admitted[ident]['duration_s']+.003:raise ValueError('Item reads beyond source')
            if item.get('pitch',0)!=0:raise ValueError('Preserve original actor pitch')
    if items>240:raise ValueError('At most 240 pieces')
    dump(out/'executed_plan.json',plan)
    result=run_lua('local plan='+lua(plan)+'\nlocal output='+lua(str(out))+'\n'+SCRIPT,out)
    if not all((out/f).exists() for f in ['mix.wav','session.rpp',*[f'role_{r}.wav' for r in ROLES]]):raise RuntimeError('Incomplete native outputs')
    text=(out/'session.rpp').read_text(encoding='utf8')
    for p in media.glob('*'):text=text.replace(str(p).replace(chr(92),'/'),'media/'+p.name).replace(str(p),'media/'+p.name)
    (out/'session.rpp').write_text(text,encoding='utf8');return result

def shotcut(video,audio,project,final,duration):
    last=round(duration*30)-1
    m=ET.Element('mlt',{'producer':'tractor0','version':'7.41.0','LC_NUMERIC':'C','shotcut':'1'})
    ET.SubElement(m,'profile',{'description':'ADR 1280x720 30fps','width':'1280','height':'720','progressive':'1','sample_aspect_num':'1','sample_aspect_den':'1','display_aspect_num':'16','display_aspect_den':'9','frame_rate_num':'30','frame_rate_den':'1','colorspace':'709'})
    def prop(n,k,v):ET.SubElement(n,'property',{'name':k}).text=str(v)
    ET.SubElement(m,'playlist',{'id':'main_bin'})
    for i,p in enumerate([video,audio]):
        pr=ET.SubElement(m,'producer',{'id':f'p{i}','in':'0','out':str(last)})
        prop(pr,'resource',os.path.relpath(p,project.parent).replace(chr(92),'/'));prop(pr,'mlt_service','avformat');prop(pr,'eof','pause')
        prop(pr,'audio_index' if i==0 else 'video_index',-1)
        pl=ET.SubElement(m,'playlist',{'id':f'l{i}'});prop(pl,'shotcut:name','Locked picture' if i==0 else 'ADR master')
        if i:prop(pl,'shotcut:trackAudio',1)
        ET.SubElement(pl,'entry',{'producer':f'p{i}','in':'0','out':str(last)})
    tr=ET.SubElement(m,'tractor',{'id':'tractor0','shotcut':'1','in':'0','out':str(last)});prop(tr,'shotcut',1)
    ET.SubElement(tr,'track',{'producer':'l0','hide':'audio'});ET.SubElement(tr,'track',{'producer':'l1','hide':'video'})
    t=ET.SubElement(tr,'transition',{'in':'0','out':str(last)})
    for k,v in [('a_track',0),('b_track',1),('mlt_service','mix'),('always_active',1),('sum',1)]:prop(t,k,v)
    project.parent.mkdir(parents=True,exist_ok=True);ET.indent(m);ET.ElementTree(m).write(project,encoding='utf8',xml_declaration=True)
    with final.with_suffix('.render.log').open('w') as log:
        p=subprocess.run([str(MELT),str(project),'-consumer','avformat:'+str(final),'vcodec=libx264','crf=18','preset=fast','acodec=aac','ar=48000','ab=192k','threads=2','f=mp4'],stdout=log,stderr=subprocess.STDOUT,cwd=project.parent,timeout=300)
    if p.returncode or not final.exists():raise RuntimeError('Shotcut/MLT render failed')
    dump(project.with_suffix('.provenance.json'),{'application':'Shotcut/MLT','executable':str(MELT),'picture_sha256':sha(video),'audio_sha256':sha(audio),'output_sha256':sha(final),'frames':last+1,'at':now()})
    return probe(final)

def replay(project,out,duration):
    script='local project='+lua(str(project))+'\nlocal output='+lua(str(out))+'\nlocal duration='+str(duration)+r'''
local function write(p,t) local f=assert(io.open(p,"w"));f:write(t);f:close() end
local ok,err=xpcall(function()
reaper.Main_openProject(project)
reaper.GetSetProjectInfo_String(0,"RENDER_FILE",output.."/",true)
reaper.GetSetProjectInfo_String(0,"RENDER_PATTERN","replay",true)
reaper.GetSetProjectInfo(0,"RENDER_STARTPOS",0,true)
reaper.GetSetProjectInfo(0,"RENDER_ENDPOS",duration,true)
reaper.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true)
reaper.Main_OnCommand(41824,0)
write(output.."/native_complete.json",'{"application":"REAPER","operation":"reopen_and_render"}')
end,debug.traceback)
if not ok then write(output.."/native_error.txt",tostring(err)) end
reaper.Main_OnCommand(40004,0)
'''
    return run_lua(script,out)

def run_lua(text,out,timeout=420):
    import fcntl
    began=time.monotonic()
    with (ROOT/'infrastructure/native-render.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        delay=time.monotonic()-began
        result=_run_lua(text,out,timeout);result['lock_wait_seconds']=delay
        return result

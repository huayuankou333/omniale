from pathlib import Path
import datetime,hashlib,io,json,os,re,subprocess
ROOT=Path(__file__).resolve().parents[1]
FF=os.environ.get('FFMPEG_PATH', 'ffmpeg')
PROBE=os.environ.get('FFPROBE_PATH', 'ffprobe')
REAPER=os.environ.get('REAPER_PATH', 'reaper')
MELT=os.environ.get('MELT_PATH', 'melt')
BASE=os.environ.get('OMNIALE_BASE_URL', '').rstrip('/')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def dump(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cmd(args,timeout=240):
    p=subprocess.run([str(x) for x in args],capture_output=True,timeout=timeout)
    if p.returncode:raise RuntimeError(p.stderr.decode('utf8','replace')[-4000:])
    return p.stdout
def probe(p):return json.loads(cmd([PROBE,'-v','error','-show_streams','-show_format','-of','json',p]))
def candidate_key():
    key=os.environ.get('OMNIALE_API_KEY')
    if not key:raise RuntimeError('OMNIALE_API_KEY is required')
    return key
def audio_key():
    key=os.environ.get('QWEN_API_KEY')
    if not key:raise RuntimeError('QWEN_API_KEY is required')
    return key
ROLES='ABCDEFGH'

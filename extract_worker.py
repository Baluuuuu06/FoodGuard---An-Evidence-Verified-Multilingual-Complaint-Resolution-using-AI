import os,sys,json
from pathlib import Path
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
 os.environ[key]='1'
# Each evidence type runs in its own process; no unsafe duplicate-runtime override.
def main():
 p=Path(sys.argv[1]); ext=p.suffix.lower()
 if ext=='.pdf':
  from pypdf import PdfReader
  text='\n'.join(x.extract_text() or '' for x in PdfReader(p).pages)[:12000]
 elif ext in ('.wav','.mp3','.m4a','.ogg'):
  from faster_whisper import WhisperModel
  m=WhisperModel('tiny',device='cpu',compute_type='int8',cpu_threads=2); segments,_=m.transcribe(str(p)); text=' '.join(x.text for x in segments)
 else:
  from rapidocr_onnxruntime import RapidOCR
  result,_=RapidOCR()(str(p)); text='\n'.join(x[1] for x in (result or []))
 print(json.dumps({'text':text},ensure_ascii=True))
if __name__=='__main__': main()

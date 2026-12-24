import json, os, soundfile as sf
from kokoro_onnx import Kokoro
k=Kokoro('/Users/jrag/.agentic-demo-maker/models/kokoro/kokoro-v1.0.onnx','/Users/jrag/.agentic-demo-maker/models/kokoro/voices-v1.0.bin')
for c in json.load(open('narration.json')):
    p=f"audio/{c['id']}.wav"
    if os.path.exists(p): continue
    t=c["say"].replace("FinOps","Fin-Ops").replace("Cortex","Kortex")
    a,sr=k.create(t,voice='af_heart',speed=0.97,lang='en-us')
    sf.write(p,a,sr); print(c['id'],round(len(a)/sr,1),flush=True)

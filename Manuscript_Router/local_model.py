"""Offline Hugging Face sentence embeddings with a small, inspectable intent bank."""
import hashlib, os, re, threading
from functools import lru_cache
from pathlib import Path
MODEL='sentence-transformers/all-MiniLM-L6-v2'
REVISION='c9745ed1d9f207416be6d2e6f8de32d1f16199bf'
SHA='53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db'
DIR=Path(__file__).resolve().parent/'models'/'all-MiniLM-L6-v2'
EXAMPLES={
    'Safety':['warn drivers of a danger ahead','imminent collision warning','vehicle safety alert','a car is braking suddenly','road hazard warning','a pedestrian is crossing the road','black ice and slippery pavement','debris obstructing the lane'],
    'Emergency':['emergency ambulance dispatch','call for medical assistance','notify first responders','send an SOS','rescue a person injured in an accident','fire brigade needed immediately','request urgent help','emergency services'],
    'Infotainment':['stream video to passengers','play music in the car','watch a movie','listen to an audio podcast','online gaming','passenger entertainment','watch a live sports broadcast','play songs or a playlist'],
    'Telemetry':['transmit sensor readings','upload engine diagnostic measurements','battery charge and temperature logs','report tire pressure','periodic GPS coordinates','track vehicle speed and position','monitor fuel level','send telemetry data']}
lock=threading.Lock()
@lru_cache(maxsize=1)
def load():
    with (DIR/'model.safetensors').open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise RuntimeError('MiniLM checkpoint mismatch')
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='1'
    import torch
    torch.set_num_threads(2)
    from transformers import AutoTokenizer, AutoModel
    tok=AutoTokenizer.from_pretrained(str(DIR),local_files_only=True)
    net=AutoModel.from_pretrained(str(DIR),local_files_only=True,use_safetensors=True).eval()
    @torch.inference_mode()
    def encode(items):
        tokens=tok(items,return_tensors='pt',padding=True,truncation=True,max_length=256)
        out=net(**tokens).last_hidden_state
        mask=tokens.attention_mask.unsqueeze(-1)
        mean=(out*mask).sum(1)/mask.sum(1)
        return torch.nn.functional.normalize(mean,dim=1)
    refs=encode([s for bank in EXAMPLES.values() for s in bank])
    return encode,refs
def classify(text):
    # Exclude endpoint IDs and budget values from semantic matching.
    text=re.sub(r'\b(?:from|to|via|through|between)?\s*[uv]\d+\b',' ',text.lower())
    text=re.sub(r'\b(?:low|light|high|heavy|medium|moderate) (?:traffic|congestion|load)\b|\d+(?:\.\d+)?\s*(?:ms|seconds?|mbps|%|hops?)',' ',text)
    with lock:
        encode,refs=load()
        scores=(refs@encode([text])[0]).reshape(len(EXAMPLES),-1).max(dim=1).values
        values,indices=scores.topk(2)
        score=round(values[0].item(),4)
        if score<0.34 or values[0]-values[1]<0.045:return 'Unknown',score
        return list(EXAMPLES)[int(indices[0])],score

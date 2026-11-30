"""Provider adapters with environment-only credentials and bounded requests."""
from __future__ import annotations
import json, os, urllib.error, urllib.request

def _post(url, headers, payload, timeout=12.0):
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers,method="POST")
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response: data=json.loads(response.read(2_000_000).decode("utf-8"))
    except (urllib.error.URLError,TimeoutError,ValueError,OSError) as exc: raise RuntimeError("provider_unavailable") from exc
    if not isinstance(data,dict): raise RuntimeError("invalid_provider_response")
    return data

def openai_compatible(name, *, endpoint_env, key_env, model_env):
    endpoint,key,model=(os.getenv(endpoint_env,"").strip(),os.getenv(key_env,"").strip(),os.getenv(model_env,"").strip())
    if not(endpoint and key and model): return None
    def call(question):
        data=_post(endpoint,{"Authorization":"Bearer "+key,"Content-Type":"application/json"},{"model":model,"messages":[{"role":"system","content":"You are an Iraqi sixth-scientific educational assistant. State uncertainty and never invent textbook citations."},{"role":"user","content":question}],"temperature":0.1})
        return str(data.get("choices",[{}])[0].get("message",{}).get("content",""))
    return call

def anthropic(key_env="ANTHROPIC_API_KEY",model_env="ANTHROPIC_MODEL"):
    key,model=os.getenv(key_env,"").strip(),os.getenv(model_env,"").strip()
    if not(key and model): return None
    def call(question):
        data=_post("https://api.anthropic.com/v1/messages",{"x-api-key":key,"anthropic-version":"2023-06-01","content-type":"application/json"},{"model":model,"max_tokens":1800,"temperature":0.1,"system":"You are an Iraqi sixth-scientific educational assistant. State uncertainty and never invent textbook citations.","messages":[{"role":"user","content":question}]})
        return "\\n".join(str(x.get("text","")) for x in data.get("content",[]) if isinstance(x,dict))
    return call

def gemini(key_env="GEMINI_API_KEY",model_env="GEMINI_MODEL"):
    key,model=os.getenv(key_env,"").strip(),os.getenv(model_env,"").strip()
    if not(key and model): return None
    def call(question):
        from urllib.parse import quote
        url="https://generativelanguage.googleapis.com/v1beta/models/"+quote(model,safe="")+":generateContent?key="+quote(key,safe="")
        data=_post(url,{"Content-Type":"application/json"},{"systemInstruction":{"parts":[{"text":"You are an Iraqi sixth-scientific educational assistant. State uncertainty and never invent textbook citations."}]},"contents":[{"parts":[{"text":question}]}],"generationConfig":{"temperature":0.1}})
        return "\\n".join(str(p.get("text","")) for p in data.get("candidates",[{}])[0].get("content",{}).get("parts",[]) if isinstance(p,dict))
    return call

def configured_providers():
    providers=[]
    for name,fn in (("openai",openai_compatible("openai",endpoint_env="OPENAI_BASE_URL",key_env="OPENAI_API_KEY",model_env="OPENAI_MODEL")),("anthropic",anthropic()),("gemini",gemini())):
        if fn: providers.append((name,fn))
    return providers

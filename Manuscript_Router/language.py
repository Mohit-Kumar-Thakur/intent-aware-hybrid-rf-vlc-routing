"""Local natural language routing request interpreter."""
import re, logging
import local_model
from constraints import parse_limits
INTENTS={'Safety':r'safety|collision|crash|brak(?:e|ing)|hazard|lane departure|warning|accident prevention|avoidance',
'Emergency':r'emergency|ambulance|rescue|fire truck|paramedic|distress|first responder|sos|hospital|disaster',
'Infotainment':r'infotainment|video|movie|stream(?:ing)?|music|entertainment|multimedia|gaming|youtube|netflix',
'Telemetry':r'telemetry|sensors?|diagnostics?|battery|temperature|status|gps|readings?|coordinates|speed report|location updates?'}
def parse(text,default='High',online=False):
    s=' '.join(text.lower().replace('→',' to ').replace('->',' to ').split())
    if not s or len(s)>500:raise ValueError('Enter one request of up to 500 characters.')
    s=re.sub(r'\b(vehicle|car|drone|uav|v|u)[ #\-]*(\d+)\b',lambda m:('u' if m[1] in ('u','uav','drone') else 'v')+str(int(m[2])),s)
    original=s
    if re.search(r'\b(?:jitter|energy|power|distance|cost)\b.{0,18}\d+\s*(?:ms|s|mw|w|m|km|j)\b',s):
        raise ValueError('Supported limits are delay, rate, BER, packet delivery or loss, and hops.')
    if re.search(r'\b(?:no|exclude|avoid|without)\s+(?:vehicle |uav )?[uv]\d+\b',s):
        raise ValueError('Excluding a specific node is unsupported. Use ground only to avoid all UAVs.')
    if re.search(r"\b(?:not|except|never|don't|exclude|excluding|instead of|rather than|exactly|avoid [uv]\d+|without [uv]\d+)\b",s):
        raise ValueError('Please state positive requirements, RF only, VLC only or ground only.')
    if re.search(r'\b(?:via|through) (?:a |an |any )?(?:uav|drone|relay)\b(?! [uv]\d)',s):
        raise ValueError('Name the required relay, such as via U2.')
    wp=re.search(r'\b(?:via|through|using|relay(?:ed)? by|with)\s+(?:uav |drone |relay |waypoint )*(u\d+)\b',s)
    via=wp[1].upper() if wp else None
    main=s[:wp.start()]+' '+s[wp.end():] if wp else s
    nodes=re.findall(r'\b[uv]\d+\b',main)
    if len(nodes)!=2:raise ValueError('Specify two endpoints, e.g. V3 to V47. You can add “via U2”.')
    a,b=[x.upper() for x in nodes]
    if re.search(r'\bto\s+(?:vehicle |uav )?'+nodes[0]+r'\b.*\bfrom\b',main):a,b=b,a
    if not all(1<=int(x[1:])<=(100 if x[0]=='V' else 3) for x in [a,b]+([via] if via else [])):raise ValueError('Available nodes are V1 to V100 and U1 to U3.')
    if len(set([a,b]+([via] if via else [])))!=2+bool(via):raise ValueError('Choose distinct endpoints and relay.')
    scen=set(re.findall(r'\b(low|light|medium|moderate|high|heavy|severe)\s+(?:network |road |traffic )?(?:congestion|load|traffic)\b',s))
    scen.update(re.findall(r'\b(?:traffic|congestion|load)(?: is| of|:)? (low|light|medium|moderate|high|heavy|severe)\b',s))
    if len(scen)>1:raise ValueError('Choose one congestion level.')
    level=next(iter(scen),default.lower())
    level={'light':'low','heavy':'high','moderate':'medium','severe':'high'}.get(level,level).title()
    if level not in ['High','Medium','Low']:raise ValueError('Invalid congestion level.')
    hits=[i for i,v in INTENTS.items() if re.search(r'\b(?:'+v+r')\b',s)]
    explicit=[i for i in INTENTS if re.search(r'\b'+i.lower()+r'\b',s)]
    selective_mode=online in ('selective','direct')
    if selective_mode:
        import selective
        selective.guard(s,explicit,hits)
    if len(explicit)>1:raise ValueError('Choose one service class per request.')
    if len(explicit)==1:hits=explicit
    if len(hits)>1:raise ValueError('Several traffic types detected. Specify one explicit traffic class.')
    limits,operators,phrases=parse_limits(original)
    backend='Local rules'
    model=None
    if selective_mode:
        hits,backend,model=selective.resolve(s,hits,explicit,phrases,online=='selective')
    elif online:
        model=dict(name=local_model.MODEL,revision=local_model.REVISION,fallback=False)
        try:
            guess,score=local_model.classify(s)
            model.update(prediction=guess,cosine_similarity=score)
        except Exception:
            logging.exception('Local intent model unavailable')
            guess,score=None,0
        if guess not in INTENTS or score<0.34:
            model['fallback']=True
            backend='Rules · MiniLM unavailable' if guess is None else 'Rules · MiniLM uncertain'
        elif hits and guess!=hits[0]:
            if not explicit:
                raise ValueError('MiniLM suggests '+guess+' while the wording suggests '+hits[0]+'. Add the intended class or select local rules.')
            backend='Explicit class · MiniLM suggested '+guess
            model['fallback']=True
        else:
            backend='MiniLM · checked locally' if hits else 'MiniLM · inferred class'
            if not hits and (score<0.40 or not re.search(r'\b[a-z]{4,}\b',re.sub(r'\b(send|from|route|find|data|message|best|please|transfer|traffic|high|medium|congestion|through|packet|packets|between)\b','',s))):
                raise ValueError('Please specify Safety, Emergency, Infotainment or Telemetry.')
            hits=[guess]
    if not hits:raise ValueError('Specify Safety, Emergency, Infotainment or Telemetry, or describe the traffic more clearly.')
    rf=bool(re.search(r'\brf[ -]only\b|only rf\b|no vlc\b|avoid vlc\b|without vlc\b',s))
    vlc=bool(re.search(r'\bvlc[ -]only\b|only vlc\b|no rf\b|avoid rf\b|without rf\b',s))
    both=bool(re.search(r'\b(?:both|require|must use|use) (?:rf (?:and|[+]) vlc|vlc (?:and|[+]) rf)\b|\b(?:rf and vlc|vlc and rf) required\b',s))
    if sum((rf,vlc,both))>1:raise ValueError('Conflicting interface rules.')
    ground=bool(re.search(r'\b(?:no|avoid|without) (?:a |any )?(?:uavs?|drones?)\b|ground[ -]only',s))
    if ground and (via or a.startswith('U') or b.startswith('U')):raise ValueError('Ground-only routing cannot include a UAV.')
    if limits.get('hops',102)<(2 if via or both else 1):raise ValueError('Hop limit conflicts with endpoints, relay or interfaces.')
    return dict(source=a,destination=b,via=via,intent=hits[0],scenario=level,backend=backend,model=model,
        limits=limits,operators=operators,phrases=phrases,both=both,
        mode='RF' if rf else 'VLC' if vlc else 'Hybrid',ground=ground,fast=bool(re.search(r'lowest (?:delay|latency)|fastest|minimi[sz]e (?:delay|latency)|minimum (?:delay|latency)',s)))

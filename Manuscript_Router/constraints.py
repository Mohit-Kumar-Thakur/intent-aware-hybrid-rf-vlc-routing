"""Convert supported natural language bounds to canonical route metrics."""
from decimal import Decimal
import re
NUM=r'(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?'
OPS={
    '<=':['<=','≤','at most','no more than','no higher than','less than or equal to','up to','within','maximum of','maximum','max'],
    '>=':['>=','≥','at least','no less than','no lower than','greater than or equal to','minimum of','minimum','min'],
    '<':['<','below','under','less than','fewer than','lower than'],
    '>':['>','above','over','more than','greater than','higher than']}
OP={word:k for k,words in OPS.items() for word in words}
CMP='|'.join(map(re.escape,sorted(OP,key=len,reverse=True)))
UNITS=r'milliseconds?|ms|seconds?|secs?|s|[gmk]?bps|[gmk]?bit/s|%|percent|hops?'
BOUND=re.compile(r'(?<![\w.])(?:(?P<op>'+CMP+r')\s*)?(?P<n>'+NUM+r')\s*(?P<unit>'+UNITS+r')(?!\w)',re.I)
BARE=re.compile(r'\b(?P<key>ber|bit error rate|hop count|hops?)\s*(?:of |is |: *)?(?P<op>'+CMP+r')?\s*(?P<n>'+NUM+r')(?![\w%]|\.\d)',re.I)
def parse_limits(s):
    limits,ops,words={},{},{}
    def add(key,val,op,phrase):
        if key in limits:raise ValueError('Give just one bound for '+key+'.')
        if val<0 or val>Decimal('1e10') or (key in ('ber','pdr') and val>1):
            raise ValueError('Invalid '+key+' limit.')
        if key=='hops' and int(val)!=val:raise ValueError('Hops must be whole numbers.')
        lower=key in ('pdr','throughput')
        if op and (op[0]=='>')!=lower:
            raise ValueError('Use a minimum delivery or rate, and a maximum delay, loss, BER or hop count.')
        limits[key]=float(val)
        ops[key]=op or ('>=' if lower else '<=')
        words[key]=phrase.strip()
    if re.search(r'(?<!\w)-\s*\d|(?<![<>])= *(?=[.\d])|\b(?:exactly|between)\b|\d\s*(?:to|[-–])\s*\d',s,re.I):
        raise ValueError('Specify a single nonnegative upper or lower limit per metric.')
    if re.search(r'\d(?:\.\d+)?e[+-]?\d{3,}',s,re.I):
        raise ValueError('Exponent outside supported range.')
    chars=list(s)
    for pattern in (BOUND,BARE):
        for m in pattern.finditer(''.join(chars)):
            val=Decimal(m['n'])
            op=OP.get((m['op'] or '').lower())
            unit=m.groupdict().get('unit','').lower().replace('bit/s','bps')
            pre=s[:m.start()].lower()
            post=s[m.end():].lower()
            start,end=m.span()
            if not unit:
                key='hops' if m['key'].lower().startswith('hop') else 'ber'
            elif unit.startswith(('ms','millis','s')):
                key='delay'
                if unit.startswith('s'):val*=1000
            elif unit.startswith('hop'):key='hops'
            elif unit.endswith('bps'):
                key='throughput'
                val*=Decimal({'bps':'0.000001','kbps':'0.001','mbps':'1','gbps':'1000'}[unit])
            else:
                key='pdr'
                if val>100:raise ValueError('Use a percentage from 0 to 100.')
                val/=100
                tag=r'(?:packet |data )?loss(?: rate)?|pdr|(?:packet )?delivery(?: ratio| rate)?|reliability|ber|bit error rate'
                bef=re.search(r'\b('+tag+r')\s*(?:(?:of|is|must be|should be|to|:)\s*)?$',pre)
                aft=re.match(r'\s*('+tag+r')\b',post)
                if not (bef or aft):raise ValueError('Specify whether the percentage means packet loss or PDR.')
                if bef:start=bef.start()
                else:end+=aft.end()
                kind=(bef or aft)[1]
                if 'loss' in kind:
                    val=1-val
                    op={'<':'>','<=':'>=','>':'<','>=':'<='}.get(op)
                if kind in ('ber','bit error rate'):key='ber'
            add(key,val,op,s[start:end])
            chars[m.start():m.end()]=' '*(m.end()-m.start())
    rem=re.sub(r'\b[uv]\d+\b',' ',''.join(chars),flags=re.I)
    if re.search(r'\b(?:at least|at most|under|above|below|over|less than|greater than|more than|fewer than|within)\b',rem,re.I):
        raise ValueError('Place each comparison directly before the number and unit.')
    if re.search(r'\d|[%<>≤≥]|\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:hops?|seconds?|ms|mbps)',rem,re.I):
        raise ValueError('Unrecognized limit. Try “under 10 ms”, “at least 5 Mbps”, “PDR ≥ 90%” or “at most 5 hops”.')
    return limits,ops,words

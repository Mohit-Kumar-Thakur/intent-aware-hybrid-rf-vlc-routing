"""Generate reference labels before running any parser or routing method."""
import csv,random,json,hashlib
from pathlib import Path
banks={
'Safety':"""a safety bulletin about fog|a road safety notice|a safety alert for a narrow bend|a safety advisory for passing bicycles|a safety message about loose gravel|a collision risk alert|a sudden braking notice|a warning about a stalled truck|a crash prevention message|a lane departure notification|a hazard alert for a blind corner|a warning about roadworks|a collision avoidance signal|a warning that the bridge is icy|a brake light alert|an alert about a child running into the street|a notice of an obstacle just past the bend|a heads-up about a wrong-way driver|a caution about a slick road surface|a reminder to slow down near the school|an alert that a pedestrian is on the highway|a notice about a fallen tree blocking traffic|a message to watch out for black ice|a skid risk advisory|a notification of unsafe overtaking""",
'Emergency':"""an emergency request for a medic|an emergency call after a pileup|an emergency evacuation order|an emergency response request|an emergency dispatch for a building fire|an ambulance request|a rescue call for a stranded family|a distress signal after flooding|an SOS from a trapped driver|a call for a paramedic|a fire truck dispatch|a hospital evacuation request|a rescue team deployment order|an ambulance dispatch for an injured passenger|a disaster relief request|a plea for immediate medical aid|a request for firefighters at a burning van|a call for urgent help after a rollover|a call to send medics to an injured cyclist|a request for a stretcher team|an urgent request to evacuate passengers|a call for the fire brigade|a mayday from a sinking car|a request to dispatch an aid crew|an urgent call for a doctor""",
'Infotainment':"""an infotainment programme|an infotainment clip for the rear seats|an infotainment channel|an infotainment broadcast|an infotainment update for passengers|a video of a football match|a music album|a movie trailer|a multimedia presentation|a gaming session|a video lecture|an entertainment show|a music recording|a Netflix episode|a YouTube clip|a comedy podcast|a live concert recording|an audiobook chapter|a cartoon for the kids|the latest radio drama|a collection of passenger playlists|a feature film|a cricket match broadcast|an audio tour for visitors|a high definition sports replay""",
'Telemetry':"""telemetry from the engine|telemetry for fleet monitoring|telemetry about wheel speed|telemetry about fuel usage|a telemetry log from the trip|battery measurements|the GPS trail|tire sensor logs|engine temperature readings|diagnostic information|a speed report|a location update|a battery health report|a set of coordinates|a sensor sample|the latest fuel gauge measurement|a periodic odometer value|the current oil pressure|a record of wheel rotation rates|the motor voltage log|tire pressure history|a periodic report of the car's position|a record of coolant levels|the vehicle's current acceleration|a fuel consumption log"""}
scens=['Low','Medium','High']
seed=251226
rng=random.Random(seed)
ids=rng.sample(range(1,101),50)
rows=[]
for ci,(intent,items) in enumerate(banks.items()):
    assert len(items.split('|'))==25
    for i,item in enumerate(items.split('|')):
        for j in range(4):
            k=(i+7*j+ci*3)%25
            a,b=f'V{ids[k]}',f'V{ids[k+25]}'
            sc=scens[(i+j+ci)%3]
            stem=[f'Send {item} from {a} to {b}',f'Can you forward {item} to {b} from {a}',f'Please relay {item} from vehicle {a[1:]} to vehicle {b[1:]}',f'I need {item} sent from {a} to {b}'][j]
            level=[sc.lower()+' congestion',dict(Low='light',Medium='moderate',High='heavy')[sc]+' traffic',sc.lower()+' load','traffic is '+sc.lower()][j]
            suffix=['',' with PDR at least 90%',' with packet loss below 10% and delay under 0.01 seconds',' via U2 with at least 90% packet delivery'][j]
            text=stem+suffix+' in '+level+'.' if j!=3 else stem+suffix+', '+level+'.'
            mode='Hybrid'
            limits=[{},{'pdr':.9},{'pdr':.9,'delay':10.},{'pdr':.9}][j]
            ops=[{},{'pdr':'>='},{'pdr':'>','delay':'<'},{'pdr':'>='}][j]
            rows.append(dict(id=f'{ci}-{i:02}-{j}',family=f'{ci}-{i:02}',pair=k,group='valid',kind=['Class named','Keyword','Paraphrase'][0 if i<5 else 1 if i<15 else 2],profile=['Basic','Delivery','Strict','Relay'][j],text=text,intent=intent,source=a,destination=b,scenario=sc,via='U2' if j==3 else '',limits=json.dumps(limits),ops=json.dumps(ops)))
for j in range(100):
    i=j%25
    a,b='V'+str(ids[i]),'V'+str(ids[25+i])
    cases=[f'Send something from {a} to {b}.',f'Forward the report from {a} to {b}.',f'Send video from {a} to {b} with throughput at least 999 Gbps.',f'Send telemetry from {a} to {b} with delay under 0 ms.']
    rows.append(dict(id=f'X{j}',group='ambiguous' if j<50 else 'impossible',profile=['Unspecified','Vague','Rate ceiling','Zero delay'][j//25],text=cases[j//25]))
assert len({r['text'] for r in rows})==500
with open('prompts.csv','w',encoding='utf8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(hashlib.sha256(Path('prompts.csv').read_bytes()).hexdigest())

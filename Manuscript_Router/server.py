from flask import Flask,request,jsonify,send_from_directory,abort
from pathlib import Path
from engine import prepare,validation
from adaptive import execute,prepare as optimized_plan
import secrets,json,datetime,collections
import os,webbrowser,threading,sys
app=Flask(__name__,static_folder=None)
app.config['MAX_CONTENT_LENGTH']=4096
@app.before_request
def onlylocal():
    if request.host.split(':')[0] not in ('localhost','127.0.0.1'):abort(403)
    if request.headers.get('Sec-Fetch-Site')=='cross-site' and request.method=='POST':abort(403)
@app.after_request
def policy(resp):
    resp.headers['Cache-Control']='no-store'
    resp.headers['X-Frame-Options']='DENY'
    resp.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'"
    return resp
@app.get('/')
def home():return send_from_directory(Path(__file__).parent,'index.html')
@app.get('/validation')
def metrics():return jsonify(validation['scenarios'])
@app.get('/health')
def health():return jsonify(MiniLM=True)

# Server-side plans prevent edits between inspection and routing.
plans=collections.OrderedDict()
optical={}
guard=threading.Lock()
LOG=Path(__file__).with_name('runs.jsonl')
@app.post('/preview')
@app.post('/route')
def route():
    data=request.get_json()
    if not isinstance(data,dict):return jsonify(error='Invalid request.'),400
    try:
        if request.path=='/route' and 'ticket' in data:
            with guard:plan=plans.get(str(data['ticket']))
            if plan is None:return jsonify(error='Review your request again before routing.'),400
            if 'block' in data:
                with guard:links=optical.get(data['ticket'],[])
                if data['block'] not in links:raise ValueError('Select an optical hop from the current route.')
                plan=dict(plan,request=dict(plan['request'],blocked=data['block']))
        else:
            if not isinstance(data.get('text'),str) or not isinstance(data.get('level','High'),str):
                return jsonify(error='Enter a text request.'),400
            planner=optimized_plan if data.get('optimized') is True else prepare
            plan=planner(data['text'],data.get('level','High'),data.get('model',data.get('online',False)) is True,data.get('floor') is True)
        if request.path=='/preview':
            ticket=secrets.token_urlsafe(24)
            with guard:
                plans[ticket]=plan
                if len(plans)>64:
                    old,_=plans.popitem(last=False)
                    optical.pop(old,None)
            return jsonify(**plan,ticket=ticket)
        result=execute(plan)
        if 'ticket' in data and 'block' not in data:
            with guard:
                if data['ticket'] in plans:
                    optical[data['ticket']]=[[e['u'],e['v'],'VLC'] for e in result['edges'] if e['link']=='VLC']
        result['timestamp']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            with guard,LOG.open('a',encoding='utf8') as f:
                f.write(json.dumps(result,allow_nan=False)+'\n')
        except OSError:
            result['log_error']=True
        return jsonify(result)
    except ValueError as e:return jsonify(error=str(e),reason='clarification'),400
    except (ImportError,OSError):
        return jsonify(error='The local model could not load. Use the project environment or specify a service explicitly.',reason='model_unavailable'),503
if __name__=='__main__':
    port=int(os.environ.get('ROUTER_PORT','8765'))
    if '--open' in sys.argv:threading.Timer(1,lambda:webbrowser.open('http://127.0.0.1:'+str(port))).start()
    app.run(host='127.0.0.1',port=port,debug=False,use_reloader=False)

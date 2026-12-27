"""Rebuild the manuscript MLPs from the reference graph. Run only to retrain."""
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
from paper import *
import sklearn, joblib, hashlib
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
# Source: hybrid-vlc-rf-vanet-fanet-routing/notebooks/02_hybrid_routing_framework.ipynb

# Notebook cell 12
stage1_models, stage1_test, stage1_metrics = {}, {}, {}
for name in SCENARIOS:
    obs = add_observation_noise(raw[name], np.random.default_rng(SEED))
    tr, te = group_split(obs)
    pipe = make_stage1_pipeline()
    pipe.fit(tr[STAGE1_NUM+STAGE1_CAT], tr.intent)
    pred = pipe.predict(te[STAGE1_NUM+STAGE1_CAT])
    acc, f1 = accuracy_score(te.intent, pred), f1_score(te.intent, pred, average="macro")
    stage1_models[name] = pipe; stage1_test[name] = (te, pred)
    stage1_metrics[name] = dict(accuracy=acc, macro_f1=f1, n_test=len(te))
    print(f"{name:7s} Stage 1: accuracy={acc:.3f}  macro-F1={f1:.3f}  (n_test={len(te)})")

# Notebook cell 15
stage2_models, stage2_metrics = {}, {}
for name in SCENARIOS:
    obs = add_observation_noise(raw[name], np.random.default_rng(SEED + 1))
    tr, te = group_split(obs, seed=SEED + 1)
    stage2_models[name] = {}
    for intent in INTENTS:
        sub_tr, sub_te = tr[tr.intent == intent], te[te.intent == intent]
        pipe = make_stage2_pipeline()
        pipe.fit(sub_tr[STAGE2_NUM+STAGE2_CAT], sub_tr.label)
        proba = pipe.predict_proba(sub_te[STAGE2_NUM+STAGE2_CAT])[:, 1]
        acc = accuracy_score(sub_te.label, (proba>=0.5).astype(int))
        f1  = f1_score(sub_te.label, (proba>=0.5).astype(int))
        auc = roc_auc_score(sub_te.label, proba) if sub_te.label.nunique()>1 else float("nan")
        stage2_models[name][intent] = pipe
        stage2_metrics[(name, intent)] = dict(accuracy=acc, f1_reliable=f1, roc_auc=auc,
                                               n_test=len(sub_te), reliable_share=sub_te.label.mean())

s2 = pd.DataFrame(stage2_metrics).T
s2.index.set_names(["scenario","intent"], inplace=True)


# Notebook cell 87
def cascaded_evaluation(scenario):
    obs = add_observation_noise(raw[scenario], np.random.default_rng(SEED + 1))
    tr, te = group_split(obs, seed=SEED + 1)
    pred_intent = stage1_models[scenario].predict(te[STAGE1_NUM + STAGE1_CAT])
    cascaded_pred_label = np.zeros(len(te), dtype=int)
    for intent in INTENTS:
        mask = pred_intent == intent
        if mask.sum() == 0:
            continue
        proba = stage2_models[scenario][intent].predict_proba(te.loc[mask, STAGE2_NUM + STAGE2_CAT])[:, 1]
        cascaded_pred_label[mask] = (proba >= 0.5).astype(int)
    true_label, true_intent = te.label.values, te.intent.values
    cascaded_acc = accuracy_score(true_label, cascaded_pred_label)
    joint_acc = ((pred_intent == true_intent) & (cascaded_pred_label == true_label)).mean()
    cm_cascade = confusion_matrix(true_label, cascaded_pred_label, labels=[0, 1])
    return dict(cascaded_acc=cascaded_acc, joint_acc=joint_acc, cm_cascade=cm_cascade, n=len(te))

cascaded = {name: cascaded_evaluation(name) for name in SCENARIOS}
for name in SCENARIOS:
    c = cascaded[name]
    print(f"{name:7s}: cascaded reliability accuracy={c['cascaded_acc']:.3f}, "
          f"joint accuracy={c['joint_acc']:.3f}  (n={c['n']})")

# Report the intersection of the two independent test splits without changing training.
report = {'sklearn':sklearn.__version__, 'seed':SEED,'scenarios':{},'files':{}}
for name in SCENARIOS:
    te,_ = stage1_test[name]
    _,te2 = group_split(add_observation_noise(raw[name], np.random.default_rng(SEED+1)),seed=SEED+1)
    clean=te2[te2.pair_id.isin(te.pair_id)].copy()
    a=stage1_models[name].predict(clean[STAGE1_NUM+STAGE1_CAT])
    b=np.zeros(len(a),dtype=int)
    for i in INTENTS:
        m=a==i
        b[m]=stage2_models[name][i].predict_proba(clean.loc[m,STAGE2_NUM+STAGE2_CAT])[:,1]>=0.5
    report['scenarios'][name]={'stage1':stage1_metrics[name]['accuracy'],'gate':float(cascaded[name]['cascaded_acc']),'joint':float(cascaded[name]['joint_acc']),'n':int(cascaded[name]['n']),'common_n':len(a),'common_pairs':int(clean.pair_id.nunique()),'common_joint':float(((a==clean.intent)&(b==clean.label)).mean()),'common_gate':float((b==clean.label).mean()),'common_intent':float((a==clean.intent).mean())}
for p in DATA.glob('*.csv'):
    report['files'][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
dest=DATA.parent/'models'
dest.mkdir(exist_ok=True)
joblib.dump((stage1_models,stage2_models),dest/'rebuilt.joblib',compress=3)
report['sha256']=hashlib.sha256((dest/'rebuilt.joblib').read_bytes()).hexdigest()
(dest/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(report)


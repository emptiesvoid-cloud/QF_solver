"""Post-run arithmetic audit of primary outputs. No qf_solver imports, assembly, or solves."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
BENCH=ROOT/'research/l02_a1'


def require(ok,message):
    if not ok: raise ValueError(message)
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def digest(path): return sha256(path.read_bytes()).hexdigest()
def exact(x): return F.from_float(float(x))
def dec(x): return D(x.numerator)/D(x.denominator)
def norm(v): return sum((dec(x*x) for x in v),D(0)).sqrt()
def cross(x,y): return [x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]]
def vectors(doc,key):
    rows=doc[key]
    require([r['node'] for r in rows]==list(range(len(rows))),'node sequence')
    return [exact(r['dofs'][q]) for r in rows for q in ('UX','UY','UZ')]
def load_from_model(model):
    f=[F(0)]*(len(model['nodes'])*3)
    for r in model['loads']:
        require(r['dof']=='UZ','load axis'); f[3*r['node']+2]+=exact(r['value'])
    fixed=[3*r['node']+i for r in model['fixed_dofs'] for i,q in enumerate(('UX','UY','UZ')) if q in r['dofs']]
    return f,fixed

def balances(x,u,f,action,fixed):
    fixed_set=set(fixed); residual=[v-w for v,w in zip(action,f)]
    reaction=[v if i in fixed_set else F(0) for i,v in enumerate(residual)]
    net=[r+v for r,v in zip(reaction,f)]
    force=[sum(net[j::3],F(0)) for j in range(3)]
    moment=[F(0),F(0),F(0)]
    for i,coords in enumerate(x):
        c=cross([exact(v) for v in coords],net[3*i:3*i+3])
        moment=[a+b for a,b in zip(moment,c)]
    wf=sum((a*b for a,b in zip(u,f)),F(0)); wk=sum((a*b for a,b in zip(u,action)),F(0))
    nf=norm(f)
    nums=[abs(dec(wk-wf))/2,norm([v for i,v in enumerate(residual) if i not in fixed_set]),norm(force),norm(moment)]
    den=[max(D(1),abs(dec(wf))/2),max(D(1),nf),max(D(1),nf),max(D(1),20*nf)]
    return {'numerators':list(map(str,nums)),'denominators':list(map(str,den)),
            'ratios':list(map(str,[a/b for a,b in zip(nums,den)])),
            'u_dot_f_J':str(dec(wf)),'u_dot_Ku_J':str(dec(wk)),
            'force_closure_N':list(map(str,map(dec,force))),'moment_closure_Nm':list(map(str,map(dec,moment)))}


def precision(signed,lo,hi):
    require(signed<0,'signed deflection')
    d=-signed; e0=max(F(0),1-d/lo,d/hi-1); e1=max(abs(d/lo-1),abs(d/hi-1))
    return {'signed_m_exact':str(signed),'relative_min_exact':str(e0),'relative_max_exact':str(e1),
            'relative_min':float(e0),'relative_max':float(e1),
            'outcome':'WITHIN_ALL' if e1<=F(1,50) else 'EXCLUDED' if e0>F(1,50) else 'INDETERMINATE'}


def checked_receipt(folder):
    receipt=read(folder/'receipt.json')
    for name,value in receipt['files_sha256'].items():
        require(digest(folder/name)==value,'receipt hash mismatch '+str(folder/name))
    return receipt


def main(run,output):
    run=Path(run); a=read(BENCH/'models/l1_16.json'); b=read(BENCH/'models/hex8_16.json'); m=read(BENCH/'models/j7_4.json')
    require(len(a['elements'])==len(b['elements'])==64,'16 element count')
    a_copy=json.loads(json.dumps(a))
    for e in a_copy['elements']:
        require(e['type']=='HEX8_L1_EXPERIMENTAL','L1 family'); e['type']='HEX8'
    require(a_copy==b,'A/B mismatch')
    require(len(m['nodes'])==45 and len(m['elements'])==16 and all(e['type']=='HEX8' for e in m['elements']),'4x identity')
    witness=read(ROOT/'qualification/studies/j7_distorted_sri_mean_030/witness.json')
    lo=F(witness['reference']['lower_m']); hi=F(witness['reference']['upper_m'])
    # Integral of the endpoint hat against 4*(1/2-t) over [0,1/2]; symmetry gives the last.
    endpoint=F(8)*F(1,2)**3/3
    middle=F(16)*(F(1,16)-F(1,24))
    require(endpoint==middle==F(1,3),'traction-weight integrals')
    result={'independence':'separate process, separate Fraction arithmetic, no product imports and no global solve; same archived primary operators; no human or separate model reviewer',
            'physical_identity':'A/B differ only by family; C/D share the exact same mesh and physical JSON',
            'independent_one_dimensional_weights':[str(endpoint),str(middle),str(endpoint)],
            'independent_face_weights':['1/9']*9,'reference_id':witness['reference']['id'],'reference_exact_m':[str(lo),str(hi)],
            'cases':{},'global_solves':0}
    for case in 'ABCD': checked_receipt(run/case)
    for case,model in [('A',a),('C',m)]:
        folder=run/case/'primary'; cap=read(folder/'capture.json'); rb=read(folder/'readback.json')
        require(digest(folder/cap['primary'])==cap['primary_sha256']==rb['primary_sha256'],'primary digest')
        tip=[i for i,p in enumerate(model['nodes']) if p[0]==20]
        f,fixed=load_from_model(model)
        if case=='A':
            doc=read(folder/'result.json'); h=vectors(doc,'displacements'); l=vectors(doc,'displacements_low')
            u=[x+y for x,y in zip(h,l)]; signed=sum((u[3*i+2] for i in tip),F(0))/9
            rec=doc['solver']['j7']['recovered']; cnd=doc['solver']['j7']['condensed']
            require(len(fixed)==27 and len(rec['reactions_N'])==9,'reaction shape')
            # Independently sum stored reactions and loads, using exact rational operations.
            net=list(f)
            for i,values in enumerate(rec['reactions_N']):
                for j,v in enumerate(values): net[fixed[3*i+j]]+=F(v)
            force=[sum(net[j::3],F(0)) for j in range(3)]
            moment=[F(0)]*3
            for i,p in enumerate(model['nodes']):
                moment=[v+w for v,w in zip(moment,cross([exact(z) for z in p],net[3*i:3*i+3]))]
            for actual,recorded in zip(force,rec['force_gap_N']): require(abs(dec(actual)-D(recorded))<D('1e-60'),'A force recomputation')
            for actual,recorded in zip(moment,rec['moment_gap_Nm']): require(abs(dec(actual)-D(recorded))<D('1e-60'),'A moment recomputation')
            work=sum((v*w for v,w in zip(u,f)),F(0))
            require(abs(dec(work)-D(rec['external_J']))<D('1e-60'),'A external work')
            pair_work=sum((D(row['work_J']) for row in doc['solver']['j7']['pairs']),D(0))
            require(abs(pair_work-D(rec['W_J']))<D('1e-38'),'A recovered pair work')
            require(rec['passed']==cnd['passed']==4 and doc['solver']['j7']['recovery_pass'],'A balances')
            detail={'external_work_J':str(dec(work)),'force_closure_N':list(map(str,map(dec,force))),
                    'moment_closure_Nm':list(map(str,map(dec,moment))),
                    'pair_work_sum_J':str(pair_work), 'reported_ratios':rec['ratios'],
                    'limitation':'free residual and recovered stiffness action are accepted from the product output, not independently reconstructed'}
        else:
            with np.load(folder/'result.npz',allow_pickle=False) as z:
                required={'coordinates','cells','arm','single','k_hi','k_lo','u_hi','u_lo','checksum'}
                require(set(z.files)==required,'C missing word or checksum')
                fields={k:z[k] for k in z.files if k!='checksum'}
                h=sha256(b'qf-distorted-j7-v1')
                for name in sorted(fields):
                    v=np.asarray(fields[name]); h.update(f'{name}:{v.dtype.str}:{v.shape}:'.encode()); h.update(v.tobytes())
                require(h.hexdigest()==str(z['checksum']),'C payload fingerprint')
                x=fields['coordinates']; cells=fields['cells']
                require(np.array_equal(x,np.asarray(model['nodes'])) and np.array_equal(cells,np.array([e['nodes'] for e in model['elements']])), 'C primary mesh')
                require(str(fields['arm'])=='mean','C formulation')
                u=[exact(v)+exact(w) for v,w in zip(fields['u_hi'],fields['u_lo'])]
                signed=sum((u[3*i+2] for i in tip),F(0))/9
                action=[F(0)]*len(u)
                for e,cell in enumerate(cells):
                    indices=[3*int(n)+j for n in cell for j in range(3)]
                    for i,gi in enumerate(indices):
                        action[gi]+=sum(((exact(fields['k_hi'][e,i,j])+exact(fields['k_lo'][e,i,j]))*u[gj]
                                         for j,gj in enumerate(indices)),F(0))
            detail=balances(model['nodes'],u,f,action,fixed)
            require(all(D(r)<=D('1e-10') for r in detail['ratios']),'C exact-rational balance')
            detail['limitation']='stored two-word element blocks; physical element law not independently rederived'
        p=precision(signed,lo,hi)
        require(F(rb['accuracy']['signed_m_fraction'])==signed,'recorded tip')
        require(F(rb['accuracy']['relative_error_min_fraction'])==F(p['relative_min_exact']) and F(rb['accuracy']['relative_error_max_fraction'])==F(p['relative_max_exact']),'recorded accuracy interval')
        result['cases'][case]={'precision':p,'independent_arithmetic':detail,'primary_sha256':cap['primary_sha256']}
    for case in 'BD':
        text=(run/case/'logs/stdout.log').read_text(encoding='utf-8')
        match=re.search(r'direct residual is abnormal: relative=([0-9]+\.[0-9]+e[+-][0-9]+), allowed=([0-9]+\.[0-9]+e[+-][0-9]+)',text)
        require(match is not None and not (run/case/'primary/capture.json').exists(),'missing public solver refusal')
        result['cases'][case]={'public_exception':'NumericalConvergenceError','solver_relative_residual':float(match.group(1)),
                               'solver_limit':float(match.group(2)), 'returned_physical_state':False,
                               'note':'native solver ratio, not the J7 1e-10 ratio'}
    Path(output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=80
        main(sys.argv[1],sys.argv[2])

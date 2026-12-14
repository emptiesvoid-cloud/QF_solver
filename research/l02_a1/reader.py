"""Fresh-process readback. Reassembly/recovery only; never solves a system."""
from decimal import Decimal as D, localcontext
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import os

import numpy as np
import qf_solver
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.experimental.j7_l1 import assembly, recovery
from solveur.experimental.j7_distorted.result import DistortedResult
from solveur.experimental.j7_distorted.operator import assemble as assemble_special, load_and_supports
from solveur.experimental.j7_distorted.words import Words, matvec

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from compare import public_words, weighted_fraction, decision


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def primitive(v):
    if isinstance(v,D): return str(v)
    if isinstance(v,np.generic): return v.item()
    raise TypeError(type(v).__name__)


def fracfloat(x):
    return D.from_float(float(x))


def norms(v):
    return sum((x*x for x in v),D(0)).sqrt()


def full_balances(model, u):
    """Use the installed full-integration stiffness and exact decimal contractions of its stored entries."""
    dofs = model.dof_manager(); asm = GlobalAssembler()
    force = asm.assemble_loads(model,dofs)
    fixed = asm.fixed_indices(model,dofs)
    matrix = asm.assemble_stiffness(model,dofs).tocsr()
    ud = [fracfloat(v) for v in u]; fd = [fracfloat(v) for v in force]
    action=[]
    for i in range(matrix.shape[0]):
        action.append(sum((fracfloat(matrix.data[k])*ud[matrix.indices[k]] for k in range(matrix.indptr[i],matrix.indptr[i+1])),D(0)))
    residual = [a-b for a,b in zip(action,fd)]
    fixed_set = set(map(int,fixed))
    reaction = [v if i in fixed_set else D(0) for i,v in enumerate(residual)]
    net = [a+b for a,b in zip(reaction,fd)]
    resultant = [sum(net[j::3],D(0)) for j in range(3)]
    moment = [D(0)]*3
    for n,p in enumerate(model.nodes):
        x,y,z = map(fracfloat,p); fx,fy,fz = net[3*n:3*n+3]
        moment[0] += y*fz-z*fy; moment[1] += z*fx-x*fz; moment[2] += x*fy-y*fx
    external = sum((x*y for x,y in zip(ud,fd)),D(0))
    internal = sum((x*y for x,y in zip(ud,action)),D(0))
    nf = norms(fd)
    numerator = [abs(internal-external)/2, norms([v for i,v in enumerate(residual) if i not in fixed_set]),norms(resultant),norms(moment)]
    denominator = [max(D(1),abs(external)/2),max(D(1),nf),max(D(1),nf),max(D(1),20*nf)]
    labels = ['energy_identity','free_residual','force_closure','moment_closure']
    units = ['J','N','N','N m']
    return {'method':'installed HEX8 8-point assembly; stored binary64 matrix contracted at 70 decimal digits',
            'u_dot_f_J':external,'u_dot_Ku_J':internal,'half_external_J':external/2,'half_internal_J':internal/2,
            'resultant_closure_N':resultant,'moment_closure_origin_Nm':moment,
            'criteria':{k:{'numerator':n,'denominator':d,'unit':unit,'ratio':n/d,'limit':'1e-10',
                            'status':'PASS' if n/d<=D('1e-10') else 'FAIL'}
                        for k,n,d,unit in zip(labels,numerator,denominator,units)}}


def main(output):
    output=Path(output).resolve()
    capture=json.loads((output/'capture.json').read_text(encoding='utf-8'))
    identity=json.loads((output/'identity.json').read_text(encoding='utf-8'))
    case=capture['case']
    if identity['case'] != case or capture['producer_pid']==os.getpid(): raise ValueError('producer identity')
    primary=output/capture['primary']
    if digest(primary)!=capture['primary_sha256']: raise ValueError('primary digest')
    models={'A':'l1_16.json','B':'hex8_16.json','C':'j7_4.json','D':'j7_4.json'}
    model_path=HERE/'models'/models[case]
    if digest(model_path)!=identity['model_sha256']: raise ValueError('model digest')
    m=qf_solver.load_model(model_path)
    tip=np.flatnonzero(m.nodes[:,0]==20).tolist()
    with localcontext() as ctx:
        ctx.prec=70
        if case=='C':
            result=DistortedResult.load(primary)
            if result.arm!='mean' or not np.array_equal(result.coordinates,m.nodes) or not np.array_equal(result.cells,np.array([e.nodes for e in m.elements])):
                raise ValueError('specialized model or formulation identity')
            hi=result.u.hi.tolist(); lo=result.u.lo.tolist()
            obs=result.observables()
            f,_=load_and_supports(m.nodes); k=assemble_special(result.cells,result.blocks)
            ku=matvec(k,result.u)
            work=(result.u*Words.of(f)).sum_last(); internal=(result.u*ku).sum_last()
            mechanics={'method':'installed mean operator and two-word reconstruction', 'criteria':obs['criteria'],
                       'u_dot_f_J_words':[float(work.hi),float(work.lo)],'u_dot_Ku_J_words':[float(internal.hi),float(internal.lo)],
                       'half_external_J_words':[float(work.hi/2),float(work.lo/2)],
                       'half_internal_J_words':[float(internal.hi/2),float(internal.lo/2)],
                       'force_closure_N':obs['closure_force_N'],'moment_closure_origin_Nm':obs['closure_moment_Nm'],
                       'support_force_N':obs['clamp_force_N'],'support_moment_origin_Nm':obs['clamp_moment_Nm']}
            numeric_status='RETURNED'
            qualification={'status':'NOT_PROMOTED', 'route':'experimental mean; no scope promotion'}
        else:
            doc=json.loads(primary.read_text(encoding='utf-8'))
            hi,lo=public_words(doc,len(m.nodes),require_low=(case=='A'))
            numeric_status=doc['status']
            qualification={'status':'NOT_PROMOTED','run_verdict':doc.get('run_verdict'),
                           'qualification_summary':doc.get('qualification_summary')}
            if case=='A':
                system=assembly.assemble(m,GlobalAssembler(),m.dof_manager())
                check=recovery.evaluate(system,np.array(hi),np.array(lo))
                if Fraction(check['signed_weighted_tip_fraction_m']) != weighted_fraction(hi,lo,tip):
                    raise ValueError('L1 weighted reading mismatch')
                if Fraction(doc['solver']['j7']['signed_weighted_tip_fraction_m']) != weighted_fraction(hi,lo,tip):
                    raise ValueError('L1 serialized reading mismatch')
                mechanics={'method':'installed paired assembly and independent fresh-process physical recovery',
                           'recovered':check['recovered'],'condensed':check['condensed'],
                           'recovery_maxima':check['recovery_maxima'],'recovery_pass':check['recovery_pass'],
                           'note':'u_dot_Ku and external_J are full works; the energy ratio compares half works'}
            else:
                mechanics=full_balances(m,hi)
        signed=weighted_fraction(hi,lo,tip)
        report={'case':case,'reader_pid':os.getpid(),'producer_pid':capture['producer_pid'],
                'primary_sha256':digest(primary),'model_sha256':digest(model_path),'words':2 if case in ('A','C') else 1,
                'tip_nodes':tip,'accuracy':decision(signed),'mechanics':mechanics,'numeric_status':numeric_status,
                'data_validity':'PASS','qualification':qualification,'global_solves_in_reader':0}
    (output/'readback.json').write_text(json.dumps(report,indent=2,default=primitive,allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__': main(sys.argv[1])

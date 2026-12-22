"""Create the machine-readable L02-A1 table from the sealed development receipts."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
BENCH=ROOT/'research/l02_a1'

def read(p): return json.loads(p.read_text(encoding='utf-8'))

def main(run,out):
    run=Path(run); pre=read(run/'preflight.json'); audit=read(run/'audit2/primary/independent-audit.json')
    routes={'A':'qf_solver.solve_model -> paired HEX8_L1_EXPERIMENTAL','B':'qf_solver.solve_model -> HEX8 full 2x2x2',
            'C':'qf_solver.experimental.j7_distorted.solve_distorted_j7(formulation=mean)',
            'D':'qf_solver.solve_model -> HEX8 full 2x2x2'}
    table={'schema':'qf-l02-a1-table-v1','baseline_commit':'7414c468825078ca72c53fbd93d98589c7af1df2',
           'baseline_tree':'ebe19c6a0802b9865b3dc417a39b2829f3581943',
           'wheel_sha256':pre['physical_and_wheel']['wheel_inventory']['wheel_sha256'],
           'reference':pre['physical_and_wheel']['physical']['continuous_reference'],
           'threshold_j7':1e-10,'qualification':'NO_PROMOTION','cases':{},
           'series_seconds':read(run/'microchecks/receipt.json')['series_seconds_used'],
           'audit_independence':audit['independence']}
    for case in 'ABCD':
        folder=run/case; receipt=read(folder/'receipt.json'); p=pre['physical_and_wheel']['physical'][case]
        row={'route':routes[case],'mesh':p['mesh'],'model_sha256':p['sha256'],
             'data_validity':'PREFLIGHT_PASS','process_state':receipt['process_state'],
             'qualification':'NOT_PROMOTED','supervisor':receipt['supervisor'],
             'primary_available':(folder/'primary/capture.json').exists()}
        if row['primary_available']:
            cap=read(folder/'primary/capture.json'); rb=read(folder/'primary/readback.json')
            row.update(numeric_status=cap['numeric_status'],solve_and_save_seconds=cap['solve_and_save_seconds'],
                       primary_sha256=cap['primary_sha256'],accuracy=rb['accuracy'],qualification_details=rb['qualification'])
            if case=='A':
                rec=rb['mechanics']['recovered']; names=['energy_identity','free_residual','force_closure','moment_closure']
                row['balance']={n:{'numerator':v,'denominator':d,'ratio':r,'unit':u,'limit':1e-10,
                                   'status':'PASS' if float(r)<=1e-10 else 'FAIL'}
                    for n,v,d,r,u in zip(names,rec['absolute'],rec['denominators'],rec['ratios'],['J','N','N','N m'])}
                row['work']={'u_dot_f_J':rec['external_J'],'u_dot_Ku_J':rec['W_J'],
                             'note':'full works; identity compares half works'}
                row['recovered_and_condensed_pass']=rb['mechanics']['recovered']['passed']==rb['mechanics']['condensed']['passed']==4
                row['local_recovery_pass']=rb['mechanics']['recovery_pass']
            else:
                rec=rb['mechanics']; units={'energy_identity_relative':'J','dof_equilibrium_residual_relative':'N',
                     'force_resultant_closure_relative':'N','moment_balance_force_length_relative':'N m'}
                row['balance']={name:{**value,'unit':units[name],'limit':1e-10} for name,value in rec['criteria'].items()}
                row['work']={k:v for k,v in rec.items() if k.startswith(('u_dot_','half_'))}
        else:
            row['numeric_status']='REJECTED_BY_PUBLIC_SOLVER'
            row['exception']=audit['cases'][case]
            row['accuracy']={'status':'NOT_AVAILABLE','reason':'solver raised before returning a physical state'}
            row['balance']={'status':'NOT_AVAILABLE','reason':'no returned physical state'}
        table['cases'][case]=row
    table['microchecks']=read(run/'microchecks/primary/microchecks.json')
    Path(out).write_text(json.dumps(table,indent=2,allow_nan=False)+'\n',encoding='utf-8')

if __name__=='__main__': main(sys.argv[1],sys.argv[2])

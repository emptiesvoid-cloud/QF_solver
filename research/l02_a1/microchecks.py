"""Two local imposed-field counterexamples using the installed L1 pair kernel; no global solve."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import numpy as np
from solveur.experimental.j7_l1 import pair
from solveur.experimental.j7_l1.assembly import CELLS


def patch(warp):
    points=[]
    for x in (D('-1.25'),D(0),D('1.25')):
        for sz,sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
            y=D(sy)/4
            z=D(sz)/100+warp*D('0.0003')*(D('18.75')*y-x/4+x*y)
            points.append([x,y,z])
    xyz=np.array(points,dtype=object)
    frame=pair.assemble(xyz,CELLS,D(10**6),D('0.495'))
    return xyz,frame,pair.pair(frame)


def measure(frame,op,u):
    force=pair.zeros(36); xz=D(0); integrated=D(0); station=[]
    for el in op['bricks']:
        v=pair.recover(el,frame['material'],u)
        force+=v['force']; station.append(pair.norm(v['stationarity']))
        xz+=frame['material']['mu']*sum(q['w']*e[5]**2 for q,e in zip(el['points'],v['strain'],strict=True))
        integrated+=frame['material']['bulk']*el['vol']*(el['div']@u)**2
        integrated+=sum(q['w']*(e@frame['material']['dev']@e) for q,e in zip(el['points'],v['strain'],strict=True))
    matrix_work=u@op['K']@u
    physical_work=force@u
    if abs(matrix_work-physical_work)>D('1e-45') or abs(physical_work-integrated)>D('1e-45'):
        raise ValueError('reconstructed work closure')
    return {'uTKu_J':str(matrix_work),'half_work_J':str(matrix_work/2),
            'reconstructed_integral_uTKu_J':str(integrated),'recovered_action_work_J':str(physical_work),
            'xz_uTKu_J':str(xz),'stationarity_max_N':str(max(station))}


def main(path):
    with localcontext() as context:
        context.prec=70
        a=D('0.002'); h=D('1.25')
        xyz,frame,op=patch(D(0))
        field_f=[];field_s=[]
        for x,y,z in xyz:
            slope=a if x<=0 else -a
            field_f.extend([slope*x*z,D(0),-slope*x*x/2])
            field_s.extend([slope*x*z,D(0),a*h*x/2])
        if field_f!=field_s: raise ValueError('different observations')
        straight=measure(frame,op,np.array(field_s,dtype=object))
        mu=F(10**6,2)/(1+F(99,200)); V=2*F(5,4)/100
        independent_xz=mu*V*(F(1,500)*F(5,4))**2/12
        if F(independent_xz)!=F(125,28704) or D(straight['xz_uTKu_J'])>D('1e-100'):
            raise ValueError('opposite slopes counterexample')
        xyz,frame,op=patch(D(1))
        x,y,z=xyz.T; zero=pair.zeros(12)
        u=np.column_stack((a*x*z,zero,-a*x*x/2)).ravel()
        warped=measure(frame,op,u)
        hq=F(5,4); cq=F(3,10000); aq=F(1,500); bulk=F(10**6,3)/(1-2*F(99,200))
        varx=hq*hq/3; vary=varw=F(1,48)
        varz=varw/625+cq*cq*(varx*vary+F(75,4)**2*vary+varx/16)
        full=V*(bulk+4*mu/3)*aq*aq*varz
        mean=V*aq*aq*(4*mu*varz/3+bulk*(cq*hq/8)**2)
        actual=D(warped['uTKu_J']); exact_full=D(full.numerator)/D(full.denominator)
        if abs(actual-D('0.0000015234850013205812'))>D('1e-19') or full!=F(10548137,91852800000):
            raise ValueError('warped bending reference mismatch')
        value={'scope':'two local imposed fields, no global solve',
               'operator_origin':str(Path(pair.__file__).resolve()),
               'straight_opposite_shear':{'nodal_trace_equal':True,'nodes':12,'formulation_L1':straight,
                   'independent_exact_physical_xz_uTKu_J':str(independent_xz),
                   'independent_physical_xz_mJ':float(independent_xz*1000),
                   'independent_physical_half_energy_mJ':float(independent_xz*500)},
               'warped_bending':{'formulation_L1':warped,'independent_full_law_uTKu_J_fraction':str(full),
                   'independent_mean_law_uTKu_J_fraction':str(mean),
                   'full_law_microJ':float(full*10**6),'mean_law_microJ':float(mean*10**6),
                   'L1_microJ':float(actual*10**6),'deficit_percent':float(100*(1-actual/exact_full))},
               'independence':'analytical rational physical references; L1 action and integral use the same installed operator and are not independent proofs',
               'global_solves':0}
    Path(path).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__': main(sys.argv[1])

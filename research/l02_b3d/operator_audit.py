"""Independent application to the correction, and archived element actions only."""
import math
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from common import HOME,FINE,dg,origin,read,save,load,inf,no_product
from algebra import Dyadic,open_system
from crosscheck import frame_geometry,global_vector,local_u,recover_bubble,shear_ties,strains,KAPPA,G
from mechanics import Fields
from residuals import DEN,integer

def actions(blocks,assignment,dofs,u):
    encoded=[list(map(integer,B.ravel())) for B in blocks]
    vals=list(map(integer,u))
    net=[0]*len(u)
    energy=0
    for bid,ix in zip(assignment,dofs,strict=True):
        if not any(vals[j] for j in ix):
            continue
        d=[vals[i] for i in ix]
        m=encoded[bid]
        for k,g in enumerate(ix):
            v=sum(x*y for x,y in zip(m[k*18:(k+1)*18],d,strict=True))
            net[g]+=v
            energy+=v*d[k]
    return np.array([a/DEN for a in net]),energy/(DEN*(1<<384))

def main():
    no_product()
    for tag in FINE:
        start=time.perf_counter()
        p,A,K,b,comp,nodes,prior=open_system(tag)
        src=HOME/"solves"/tag
        data=read(src/"solution.npz")
        x,c=p["xyz"],p["conn"]
        full=np.zeros_like(p["u"])
        full[p["free"]]=data["delta"]
        v=full[p["dofs"]][c]
        frame,xy=frame_geometry(x[c],"MITC3")
        u=local_u(v,frame)[:,:,:,None]
        bubble=recover_bubble(xy,u,dg.T)
        tying=shear_ties(xy,"MITC3",u,bubble)
        product=read(prior/"operator.npz")
        archived=read(origin(tag)[0]/tag/"native-fields.npz")
        assert inf(frame-archived["frame"])<1e-13
        Q=[]
        for r,s,_ in product["points"]:
            strain=strains(xy,"MITC3",r,s,u,bubble,tying)[2][:,:,0]
            Q.append(global_vector(KAPPA*G*dg.T*strain,frame))
        alt=np.transpose(Q,(1,0,2))
        edge=Fields(x[c,:2],v,dg.T)
        edge_q=np.stack([edge.shear(r,s)[0] for r,s,_ in product["points"]],axis=1)
        w=product["weight"]
        norm=lambda field: math.sqrt(np.sum(w*dg.sq(field)))
        diff=norm(alt-edge_q)
        ratio=diff/norm(edge_q)
        assert ratio<1e-7
        fixed_quadrature=norm(edge_q)**2
        q12=load(HOME/"fields"/tag/"comparison.json")["quadratic"]["delta2"]
        assert abs(fixed_quadrature/q12-1)<1e-10
        a=read(prior/"actions.npz")
        z=read(prior/"element_matrices.npz")
        np.testing.assert_array_equal(a["edofs"],p["dofs"][c].reshape(-1,18))
        recomposed,unhalved_energy=actions(z["blocks"],z["which"],a["edofs"],full)
        global_action=np.array([v/DEN for v in Dyadic(K,p["f"]).product([full])])
        assembled_gap=inf(recomposed-global_action)
        energy=load(src/"summary.json")["energy"]
        reduced_gap=abs(unhalved_energy/energy-1)
        assert reduced_gap<1e-6
        save(HOME/"check"/tag/"operators.json",dict(tag=tag,correction_points=len(alt)*7,
            gap_Q_absolute=diff,gap_Q_relative_to_delta=ratio,stiffness_Q2=fixed_quadrature,
            archived_operator_gap=norm(product["Q_stiffness"]-product["Q_edges"])/math.sqrt(dg.EXACT2),
            rounded_action_gap_over_scale=assembled_gap/inf(global_action),
            local_energy=unhalved_energy,reduced_energy=energy,local_vs_reduced_energy=reduced_gap,
            native_assembly_matrix_gap=load(prior/"residual.json")["blocks"]["matrix_gap"],
            energy_ratio_Q_over_S_K=q12/(edge.S*energy),
            correction_internal_rotation_gap=np.linalg.norm(global_vector(bubble[:,:,0],frame)
                -np.c_[-edge.internal[:,1],edge.internal[:,0]])/np.linalg.norm(edge.internal),
            seconds=time.perf_counter()-start,assemblies=0,factorizations=0))
        print(tag,ratio,reduced_gap,flush=True)
    no_product()
if __name__=="__main__":
    main()

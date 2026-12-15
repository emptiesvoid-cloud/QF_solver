"""Raasch E3. Model generation and independent geometrical checks, no solve."""
from pathlib import Path
import math
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evidence import load, save, mapping, verify_product, sha, inf, NAMES
from solveur.api.public import load_model
from solveur.compatibility.preflight import preflight_model
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.solvers import mitc4_static_lot07
from solveur.materials.factory import MaterialFactory
from qf_solver import qualification_scope

INCH = 0.0254
P = 0.45359237 * 9.80665
E = 3300 * P / INCH**2
WIDTH = 20 * INCH
L = (14 * math.pi / 3 + 46 * math.pi * 5 / 6) * INCH


def build(c):
    w, s, b = c["width"], c["small"], c["large"]
    x = []
    cells = []
    for i in range(s + b + 1):
        if i <= s:
            theta = math.radians(60 * i / s)
            xx, yy = 14 * math.sin(theta), 14 * (1 - math.cos(theta))
        else:
            theta = math.radians(150 * (s + b - i) / b)
            xx = 30 * math.sqrt(3) + 46 * math.cos(theta)
            yy = -16 + 46 * math.sin(theta)
        for j in range(w + 1):
            x.append([INCH * xx, INCH * yy, WIDTH * j / w])
            if i < s + b and j < w:
                k = i * (w + 1) + j
                cells.append(dict(type="MITC4", material="shell", nodes=[k, k+w+1, k+w+2, k+1]))
    return dict(schema_version=1, units={"system": "SI"}, verification_profile="engineering",
                analysis=dict(type="linear_static", method="direct", parameters={}),
                materials=dict(shell=dict(type="shell_isotropic", E=E, nu=.35, t=.0508, density=1.0)),
                nodes=x, elements=cells, fixed_dofs=[dict(node=j, dofs=NAMES) for j in range(w+1)],
                distributed_loads=[dict(type="edge_traction", element=i, edge=1,
                                        coordinate_system="global", value=[0., 0., P/WIDTH])
                                   for i in range(len(cells)-w, len(cells))],
                loads=[], springs=[], concentrated_masses=[], multipoint_constraints=[], rbe2=[], rbe3=[], contacts=[])


def check(root, c):
    w, s, b = c["width"], c["small"], c["large"]
    n = s + b
    assert s == round(n * 14*60 / (14*60+46*150))
    folder = root / "models" / c["id"]
    folder.mkdir(parents=True)
    file = folder / "model.json"
    save(file, build(c))
    m = load_model(file)
    xyz = np.asarray(m.nodes)
    conn = np.array([e.nodes for e in m.elements])
    assert len(conn) == n*w and len(xyz) == (w+1)*(n+1)
    assert all(e.type == "MITC4" and e.material == "shell" for e in m.elements)
    mat = MaterialFactory.create(m.materials["shell"])
    assert (mat.E,mat.t,mat.nu,mat.drilling_scale,mat.shear_factor)==(E,.0508,.35,.0001,5/6)
    assert not mitc4_static_lot07.applies(m)
    # Alternative construction by integrating unit tangent along each circular interval.
    angles = np.r_[np.linspace(0,60,s+1),np.linspace(60,-90,b+1)[1:]] * np.pi/180
    mid = (angles[:-1] + angles[1:]) / 2
    chord = 2 * INCH * np.repeat([14.,46.],[s,b]) * np.sin(abs(np.diff(angles))/2)
    tangent = np.column_stack((np.cos(mid),np.sin(mid),np.zeros(n)))
    ref = np.vstack((np.zeros(3), np.cumsum(tangent*chord[:,None],axis=0)))
    grid = xyz.reshape(n+1,w+1,3)
    gap = inf(grid - ref[:,None] - np.linspace([0,0,0],[0,0,.508],w+1))
    assert gap < 1e-13
    assert inf(grid[s,0]/INCH-[7*math.sqrt(3),7,0]) < 1e-12
    assert inf(grid[-1,-1]/INCH-[97.96152422706632,-16,20]) < 1e-12
    ids = np.arange(len(xyz)).reshape(n+1,w+1)
    assert np.array_equal(conn,np.stack([ids[:-1,:-1],ids[1:,:-1],ids[1:,1:],ids[:-1,1:]],axis=2).reshape(-1,4))
    # Each affine rectangle has one constant signed Jacobian on the entire square.
    p = xyz[conn]
    e = np.roll(p,-1,axis=1)-p
    corners = np.cross(e,np.roll(e,-1,axis=1))
    normals = np.repeat(np.cross(tangent,[0,0,1]),w,axis=0)
    jac = np.einsum("ijk,ik->ij",corners,normals)/4
    warp = inf(np.einsum("ijk,ik->ij",p-p[:,0:1],normals))
    assert warp < 1e-13 and inf(e[:,0]+e[:,2]) < 1e-13
    assert jac.min() > 1e-14 and inf(jac[:,0]*4-np.repeat(chord,w)*WIDTH/w)<1e-13
    length = np.linalg.norm(e,axis=2)
    ratio = length.max(axis=1)/length.min(axis=1)
    assert ratio.max()<1.2 and inf(np.sum(e*np.roll(e,-1,axis=1),axis=2)) < 1e-13
    turns = np.degrees(np.diff(mid))
    assert np.all(abs(turns)>1e-6) and np.all(abs(turns)<16)
    # Independent Gauss integration of the end load and arbitrary virtual trace.
    edge = grid[-1]
    nodal = np.zeros((len(xyz),6))
    v = np.cos(np.arange(w+1)*1.79)
    vw = 0.
    for j in range(w):
        h = np.linalg.norm(edge[j+1]-edge[j])
        for xi,weight in zip(*np.polynomial.legendre.leggauss(3)):
            shape = np.array([1-xi,1+xi])/2
            f = weight*h/2*(.05*P/INCH)
            nodal[ids[-1,j:j+2],2] += f*shape
            vw += f*(v[j:j+2]@shape)
    exact = P/w*np.r_[.5,np.ones(w-1),.5]
    assert inf(nodal[ids[-1],2]-exact)<1e-13 and abs(vw-v@exact)<1e-13
    wrench = np.r_[nodal[:,:3].sum(0),np.cross(xyz,nodal[:,:3]).sum(0)]
    assert inf(wrench-[0,0,P,-16*INCH*P,-97.96152422706632*INCH*P,0])<1e-12
    mgr = m.dof_manager()
    dofs = mapping(mgr,len(xyz))
    fixed = GlobalAssembler().fixed_indices(m,mgr)
    assert np.array_equal(fixed,np.sort(dofs[:w+1].ravel()))
    assert np.array_equal(np.sort(dofs.ravel()),np.arange(dofs.size))
    mask = np.zeros(len(xyz),bool)
    mask[ids[[0,-1]]] = True
    route = preflight_model(m)
    scope = qualification_scope(file)
    assert route.ok and route.status=="EXPERIMENTAL_ROUTE" and "observable_qualification" not in scope
    assert route.mesh_quality.classification=="VALID"
    np.savez_compressed(folder/"preflight.npz",xyz=xyz,conn=conn,dofs=dofs,fixed=fixed,
                        normals=normals,defined=mask,consistent=nodal)
    row = dict(**c,model_sha256=sha(file),loaded_sha256=model_sha256(m),compatible=route.ok,
               scope=scope,route=route.status,quality=route.mesh_quality.classification,
               nodes=len(xyz),elements=len(conn),free=dofs.size-len(fixed),total=dofs.size,
               point_A=len(xyz)-1,origin=grid[0,0],junction=grid[s,0],A=xyz[-1],
               normal_start=normals[0],normal_end=normals[-1],max_warp_m=warp,
               signed_jacobian_range_m2=[jac.min(),jac.max()],max_aspect=ratio.max(),
               max_xyz_gap_m=gap,area_m2=jac.sum(),smooth_area_m2=WIDTH*L,
               facet_turn_degrees=[turns[0],turns[s-1],turns[-1]],length_loaded_m=np.linalg.norm(edge[-1]-edge[0]),
               forces_N=exact,wrench=wrench,virtual_work_gap=abs(vw-v@exact),
               young_Pa=E,traction_N_m=P/WIDTH,developed_length_m=L)
    save(folder/"checks.json",row)
    print(c["id"],route.status,row["free"],warp,wrench)
    return row,grid


if __name__=="__main__":
    root = Path(sys.argv[1])
    save(root/"inventory.json",verify_product(root,full=True))
    cases = [check(root,c) for c in load(HERE/"contract.json")["cases"]]
    nesting = inf(cases[0][1]-cases[1][1][::2,::2])
    assert nesting < 1e-14
    save(root/"preflight.json",dict(admissible=True,nesting_gap_m=nesting,cases=[x[0] for x in cases]))

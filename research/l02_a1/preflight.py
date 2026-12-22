"""Pre-solve physical and wheel provenance checks for the L02-A1 registration."""
from fractions import Fraction as F
from hashlib import sha256
from importlib.metadata import distributions, distribution
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import qf_solver
import scipy
import solveur
from threadpoolctl import threadpool_info
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.elements.solid.hex8 import Hex8Element
from solveur.experimental.j7_distorted.operator import check_mesh, load_and_supports
from solveur.experimental.j7_l1.scope import MODEL_SHA256, matches_witness
from solveur.compatibility.mitc3_public_scope import model_sha256
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import LOWER, UPPER, same_physical_pair

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def wheel_inventory(wheel):
    prefix = Path(sys.prefix).resolve()
    require(sys.prefix != sys.base_prefix, 'venv required')
    origins = {x.__name__: str(Path(x.__file__).resolve()) for x in (qf_solver, solveur, np, scipy)}
    require(all(Path(p).is_relative_to(prefix) for p in origins.values()), 'dependency import outside venv')
    require(not any(Path(p).resolve().is_relative_to(ROOT) and Path(p).resolve() != HERE for p in sys.path if p), 'checkout on import path')
    checked = 0
    with zipfile.ZipFile(wheel) as z:
        names = [name for name in z.namelist() if name.startswith(('qf_solver/', 'solveur/')) and name.endswith(('.py', '.json'))]
        require(bool(names), 'empty wheel inventory')
        for name in names:
            source, installed = ROOT / 'src' / name, prefix / 'Lib/site-packages' / name
            data = z.read(name)
            require(source.is_file() and installed.is_file() and source.read_bytes() == data == installed.read_bytes(), 'wheel/source/installed mismatch: ' + name)
            checked += 1
    pools = [p for p in threadpool_info() if p.get('user_api') == 'blas']
    require(bool(pools) and all(p['num_threads'] == 1 for p in pools), 'BLAS must use one thread')
    return {'wheel': str(Path(wheel).resolve()), 'wheel_sha256': digest(wheel), 'package_files_checked': checked,
            'origins': origins, 'sys_executable': sys.executable, 'python': sys.version,
            'dependencies': sorted([{'name': d.metadata['Name'], 'version': d.version} for d in distributions()], key=lambda d: d['name'].lower()),
            'blas_pools': pools}


def physical_record(path, nx):
    doc = json.loads(path.read_bytes())
    m = qf_solver.load_model(path)
    x = m.nodes
    cells = np.array([list(e.nodes) for e in m.elements], dtype=np.int64)
    require(x.shape == (9*(nx+1), 3) and cells.shape == (4*nx, 8), 'mesh dimensions')
    require(m.materials == {'solid': {'type': 'isotropic_3d', 'E': 1000000, 'nu': 0.495}}, 'material mismatch')
    require(not m.distributed_loads and not m.springs and not m.contacts and not m.linear_constraints(), 'extra loads or constraints')
    dofs = m.dof_manager()
    asm = GlobalAssembler()
    force, fixed = asm.assemble_loads(m, dofs), asm.fixed_indices(m, dofs)
    tip = np.flatnonzero(x[:, 0] == 20).tolist()
    root = np.flatnonzero(x[:, 0] == 0).tolist()
    require(len(tip) == len(root) == 9, 'end faces')
    expected_force = np.zeros(x.size)
    expected_force[np.array(tip)*3+2] = -1/9
    expected_fixed = np.array([3*i+j for i in root for j in range(3)])
    require(np.array_equal(force, expected_force) and np.array_equal(fixed, expected_fixed), 'effective loads or supports')
    require(all(dofs.index(i, name) == 3*i+j for i in range(len(x)) for j, name in enumerate(('UX','UY','UZ'))), 'DOF order')
    gap = F(0)
    for k in range(3):
        for j in range(3):
            for i in range(nx+1):
                index = k*3*(nx+1)+j*(nx+1)+i
                xx, yy, w = F(20*i,nx), F(j,2), F(k,2)
                expected = [xx, yy, w/F(25) + F(3,10000)*xx*(yy-F(1,2))]
                gap = max(gap, *(abs(F.from_float(float(v))-e) for v,e in zip(x[index], expected)))
    require(gap < F(4, 10**18), 'nominal geometry mismatch')
    dets = [Hex8Element.jacobian_determinant(x[c], p) for c in cells for p in Hex8Element.integration_points]
    nominal_det = 1/(40*nx)
    require(min(dets)>0 and max(abs(d/nominal_det-1) for d in dets) < 1e-12, 'element orientation/Jacobian')
    q = force.reshape(-1,3)
    resultant = q.sum(axis=0)
    moment = np.cross(x,q).sum(axis=0)
    require(np.allclose(resultant,[0,0,-1],atol=2e-15,rtol=0) and np.allclose(moment,[-.5,20,0],atol=2e-14,rtol=0), 'load wrench')
    require(len(doc['loads']) == 9 and all(load['dof']=='UZ' for load in doc['loads']), 'load definitions')
    if nx == 4:
        check_mesh(x, cells, 'mean')
        special_force, special_fixed = load_and_supports(x)
        require(np.array_equal(force, special_force) and np.array_equal(fixed,np.flatnonzero(special_fixed)), 'specialized effective data')
    return {'file': str(path), 'sha256': digest(path), 'loaded_sha256': model_sha256(m),
            'mesh': [nx,2,2], 'nodes': len(x), 'cells': len(cells), 'free_dofs': int(x.size-len(fixed)),
            'element_types': sorted({e.type for e in m.elements}), 'material': m.materials['solid'],
            'coordinates_sha256': sha256(x.tobytes()).hexdigest(), 'connectivity_sha256': sha256(cells.tobytes()).hexdigest(),
            'force_sha256': sha256(force.tobytes()).hexdigest(), 'fixed_indices': fixed.tolist(),
            'tip_nodes': tip, 'tip_uz_indices': [3*i+2 for i in tip], 'weight_each_exact': '1/9',
            'force_each_binary64_hex': float(-1/9).hex(), 'load_resultant_N': resultant.tolist(),
            'load_moment_origin_Nm': moment.tolist(), 'signed_reading': 'sum((u_hi_z + u_lo_z)/9), metres',
            'jacobian_determinant_min_m3': min(dets), 'jacobian_determinant_max_m3': max(dets),
            'max_nominal_coordinate_gap_m': float(gap), 'no_body_force': True}


def check_models():
    a = HERE / 'models/l1_16.json'; b = HERE / 'models/hex8_16.json'; c = HERE / 'models/j7_4.json'
    left, right = json.loads(a.read_bytes()), json.loads(b.read_bytes())
    require(same_physical_pair(left,right), 'A/B identity')
    ma, mb, mc = physical_record(a,16), physical_record(b,16), physical_record(c,4)
    require(matches_witness(qf_solver.load_model(a)) and ma['loaded_sha256']==MODEL_SHA256, 'L1 frozen witness')
    for key in ('coordinates_sha256','connectivity_sha256','force_sha256','fixed_indices','tip_nodes','material'):
        require(ma[key]==mb[key], 'A/B differs: '+key)
    require(mc['element_types'] == ['HEX8'], '4x mesh JSON must use full HEX8, not an SRI alias')
    return {'A': ma, 'B': mb, 'C': mc, 'D': dict(mc),
            'same_model_pairs': {'A/B': 'identical except element type', 'C/D': 'identical JSON and specialized effective inputs'},
            'continuous_reference': {'id': 'J7-DX-TRACTION-REPARTIE-FLECHE-V1', 'lower_m_exact': str(LOWER), 'upper_m_exact': str(UPPER),
                'traction': '-400*abs(y-1/2)*abs(w-1/2)*e_z Pa on x=20; dS=0.04 dy dw',
                'mapping': 'z=w/25+3*x*(y-1/2)/10000', 'reading': 'traction-weighted signed UZ, not uniform average',
                'binary64_load_scale': str(9*F.from_float(float(1/9))), 'point_load_continuum_is_not_reference': True}}


if __name__ == '__main__':
    result = {'wheel_inventory': wheel_inventory(Path(sys.argv[1])), 'physical': check_models()}
    print(json.dumps(result, indent=2, allow_nan=False))

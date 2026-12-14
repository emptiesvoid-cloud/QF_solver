"""One native case, callable only by the registered L02-A1 test."""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
import time

import numpy as np
import qf_solver
import solveur
from threadpoolctl import threadpool_info
from qf_solver.experimental.j7_distorted import solve_distorted_j7

HERE = Path(__file__).resolve().parent
MODEL = {'A':'l1_16.json', 'B':'hex8_16.json', 'C':'j7_4.json', 'D':'j7_4.json'}


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def main(case):
    if case not in MODEL or os.environ.get('L02_CASE') != case:
        raise ValueError('unregistered case')
    output = Path(os.environ['L02_OUTPUT']).resolve()
    manifest = Path(os.environ['L02_MANIFEST']).resolve()
    reservation = output / 'reservation.json'
    data = json.loads(reservation.read_text(encoding='utf-8'))
    if data['case'] != case or data['manifest_sha256'] != digest(manifest) or data['nodeid'] != os.environ.get('L02_NODEID'):
        raise ValueError('case reservation identity')
    prefix = Path(sys.prefix).resolve()
    if not all(Path(mod.__file__).resolve().is_relative_to(prefix) for mod in (qf_solver,solveur)):
        raise ValueError('solver did not import from installed wheel')
    pools = [p for p in threadpool_info() if p.get('user_api') == 'blas']
    if not pools or any(p['num_threads'] != 1 for p in pools):
        raise ValueError('BLAS threads')
    model_path = HERE / 'models' / MODEL[case]
    m = qf_solver.load_model(model_path)
    identity = {'case':case, 'pid':os.getpid(), 'python':sys.executable,
                'origins':{x.__name__:str(Path(x.__file__).resolve()) for x in (qf_solver,solveur)},
                'model_sha256':digest(model_path), 'manifest_sha256':digest(manifest),
                'reservation_sha256':digest(reservation), 'blas_pools':pools, 'native_solve_calls':1}
    (output/'identity.json').write_text(json.dumps(identity,indent=2)+'\n', encoding='utf-8')
    before = time.monotonic()
    if case == 'C':
        cells = np.array([e.nodes for e in m.elements],dtype=np.int64)
        result = solve_distorted_j7(m.nodes,cells,formulation='mean')
        primary = output/'result.npz'
        result.save(primary)
        numeric_status = 'RETURNED'
    else:
        result = qf_solver.solve_model(m)
        primary = output/'result.json'
        qf_solver.save_result(result,primary)
        numeric_status = result.status
    record = {'case':case, 'native_returned':True, 'numeric_status':numeric_status,
              'solve_and_save_seconds':time.monotonic()-before, 'primary':primary.name,
              'primary_sha256':digest(primary), 'producer_pid':os.getpid()}
    (output/'capture.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    subprocess.run([sys.executable,'-I','-B',str(HERE/'reader.py'),str(output)],cwd=output,check=True)
    reread = json.loads((output/'readback.json').read_text(encoding='utf-8'))
    if reread['reader_pid'] == os.getpid() or reread['primary_sha256'] != record['primary_sha256']:
        raise ValueError('fresh readback identity')


if __name__ == '__main__':
    main(sys.argv[1])

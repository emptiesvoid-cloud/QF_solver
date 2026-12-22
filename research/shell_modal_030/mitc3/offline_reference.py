"""Read the archived FRF witness or prepare and compare dynamic capture files.

This program imports no solver and starts no external process.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / 'mitc3_frf_030_owner/MITC3-FRF-030-EXACT-R2-native.zip'
ARCHIVE_SHA256 = '01123f06c0e4d22b76a7af02d9da99a30b74edb519834ce643929c91c2422656'
BASELINE = 'de837f9460bcdd0dccd3469935832b40723ea299'
CASE = 'MITC3-PLAN-24X6-MODAL-NEWMARK-DIAGNOSTIC'
QF_AXES = ('UX', 'UY', 'UZ', 'RX', 'RY')
ASTER_AXES = ('DX', 'DY', 'DZ', 'DRX', 'DRY')
CHANNELS = ('displacement', 'velocity', 'acceleration')
MODAL_LIMITS = {'relative_group_gap': 0.01, 'relative_frequency_error': 0.02, 'minimum_squared_subspace_cosine': 0.99}
NEWMARK_LIMITS = {'mean_displacement_normalized_rms': 0.01}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open('x', encoding='ascii', newline='\n') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')


def archived_data():
    require(sha256(ARCHIVE.read_bytes()) == ARCHIVE_SHA256, 'Unexpected FRF archive digest')
    with ZipFile(ARCHIVE) as archive:
        members = archive.namelist()
        mesh = archive.read('native/cantilever.mail')
        model = json.loads(archive.read('native/model.json'))
        qf, aster = [json.loads(archive.read(f'native/{name}.json')) for name in ('qf', 'aster')]
    return model, mesh, qf, aster, members


def verify_transfer(model, mesh):
    sections = [section.split() for section in mesh.decode('ascii').split('FINSF')]
    sections = [section for section in sections if section]
    points = next(section[1:] for section in sections if section[0] == 'COOR_3D')
    cells = next(section[1:] for section in sections if section[0] == 'TRIA3')
    groups = {section[1]: section[2:] for section in sections if section[0] == 'GROUP_NO'}
    root = [row['node'] for row in model['fixed_dofs']]
    tip = [row['node'] for row in model['loads']]
    require(len(points) == 4 * len(model['nodes']) == 4 * 175, 'Unexpected node count')
    require(len(cells) == 4 * len(model['elements']) == 4 * 288, 'Unexpected triangle count')
    delta = 0.0
    for i, point in enumerate(model['nodes']):
        label, *coordinates = points[4 * i:4 * i + 4]
        require(label == f'N{i + 1}', 'Unexpected node label or ordering')
        delta = max(delta, *(abs(float(x) - y) for x, y in zip(coordinates, point, strict=True)))
    require(delta <= 1e-14, 'Coordinate transfer differs')
    for i, cell in enumerate(model['elements']):
        expected = [f'M{i + 1}', *(f'N{node + 1}' for node in cell['nodes'])]
        require(cells[4 * i:4 * i + 4] == expected, 'Triangle connectivity or ordering differs')
    require(groups['ROOT'] == [f'N{node + 1}' for node in root], 'Root differs')
    require(groups['TIP'] == [f'N{node + 1}' for node in tip], 'Tip differs')
    require(all(row['dofs'] == [*QF_AXES, 'RZ'] for row in model['fixed_dofs']), 'Clamp DOFs differ')
    require(all(row['dof'] == 'UZ' and row['value'] == -1 / len(tip) for row in model['loads']), 'Tip force differs')
    return root, tip, delta


def audit():
    model, mesh, qf, aster, members = archived_data()
    root, tip, delta = verify_transfer(model, mesh)
    frequencies = [row['frequency_Hz'] for row in aster]
    require(frequencies == [row['frequency_Hz'] for row in qf], 'FRF grids differ')
    reference = [complex(*row['mean_UZ_m']) for row in aster]
    errors = [abs(complex(*row['mean_UZ_m']) - ref) for row, ref in zip(qf, reference, strict=True)]
    skin = model['materials']['skin']
    # Euler-Bernoulli reference in the slender-beam limit, without any FEM outputs.
    beam_hz = 1.875104068711961 ** 2 / (2 * math.pi) * math.sqrt(skin['E'] * skin['t'] ** 2 / (12 * skin['density']))
    return {
        'archive_sha256': ARCHIVE_SHA256, 'members': len(members), 'mesh_sha256': sha256(mesh),
        'max_coordinate_delta_m': delta, 'nodes': 175, 'triangles': 288, 'root_nodes': root, 'tip_nodes': tip,
        'archived_frf_hz': frequencies,
        'archived_frf_normalized_rms': math.sqrt(sum(x * x for x in errors) / len(errors)) / max(map(abs, reference)),
        'analytic_beam_first_frequency_hz': beam_hz,
        'analytic_beam_first_period_s': 1 / beam_hz,
        'modal_and_newmark_archives': 'no such observables in the FRF archive',
    }


def prepare(destination):
    model, mesh, _, _, _ = archived_data()
    root, tip, _ = verify_transfer(model, mesh)
    dt, steps, pulse_end = 0.0015, 160, 0.060
    times = [i * dt for i in range(steps + 1)]
    force_factors = [math.sin(math.pi * i / 40) if 0 < i < 40 else 0.0 for i in range(steps + 1)]
    compared_modes, captured_modes = 6, 7
    qf_modal = {**model, 'loads': [], 'analysis': {
        'type': 'modal', 'method': 'eigh', 'parameters': {
            'modes': captured_modes, 'modal_validation_policy': 'allow_inconclusive',
        },
    }}
    qf_dynamic = {**model, 'analysis': {'type': 'transient_dynamic', 'method': 'newmark', 'parameters': {
        'time_step': dt, 'steps': steps, 'newmark_beta': 0.25, 'newmark_gamma': 0.5,
        'rayleigh_alpha': 0., 'rayleigh_beta': 0.,
        'load_table': [{'time': time, 'factor': factor} for time, factor in zip(times, force_factors, strict=True)],
        'history_probes': [{'node': node, 'dof': 'UZ', 'label': f'UZ_{node}'} for node in tip],
    }}}
    protocol = {
        'case': CASE, 'qf_source_sha': BASELINE, 'geometry_archive_sha256': ARCHIVE_SHA256,
        'aster_image': 'simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435',
        'root_nodes': root, 'tip_nodes': tip, 'free_nodes': [i for i in range(len(model['nodes'])) if i not in root],
        'compared_modes': compared_modes, 'captured_modes': captured_modes, 'time_s': times, 'pulse_end_s': pulse_end,
        'diagnostic_criteria': {'modal': MODAL_LIMITS, 'newmark': NEWMARK_LIMITS},
    }
    destination.mkdir()
    write(destination / 'protocol.json', protocol)
    write(destination / 'qf-modal.json', qf_modal)
    write(destination / 'qf-newmark.json', qf_dynamic)
    (destination / 'cantilever.mail').write_bytes(mesh)
    template = (HERE / 'aster_capture.comm.in').read_text(encoding='ascii')
    for analysis in ('modal', 'newmark'):
        (destination / f'aster-{analysis}.comm').write_text(template.replace('@ANALYSIS@', analysis), encoding='ascii', newline='\n')
    write(destination / 'input-digests.json', {path.name: sha256(path.read_bytes()) for path in sorted(destination.iterdir())})


def compare(directory, analysis, qf_path, aster_path):
    protocol = read(directory / 'protocol.json')
    for name, digest in read(directory / 'input-digests.json').items():
        require(sha256((directory / name).read_bytes()) == digest, f'Input digest differs for {name}')
    qf, aster = read(qf_path), read(aster_path)
    target_analysis, target_method = ('modal', 'eigh') if analysis == 'modal' else ('transient_dynamic', 'newmark')
    require(qf['analysis'] == target_analysis and qf['method'] == target_method, 'Unexpected QF analysis or method')
    validation = qf['solver']
    budget_payload = (analysis == 'modal' and qf['status'] == 'INCONCLUSIVE'
                      and validation.get('calculation_status') == 'COMPUTED'
                      and validation.get('modal_use_policy') == 'ALLOW_INCONCLUSIVE_COMPUTED_MODES'
                      and validation.get('modal_validation_status') == 'INCONCLUSIVE'
                      and validation.get('modal_residual_validation', {}).get('reason') == 'dimension_budget')
    require(qf['status'] == 'PASS' or budget_payload, 'QF source result is unavailable for this diagnostic')
    require(qf['node_count'] == 175 and qf['element_count'] == 288, 'Unexpected QF mesh size')
    require(aster['case'] == protocol['case'] == CASE and aster['connectivity_verified'] is True
            and aster['analysis'] == analysis and 0 <= aster['coordinate_delta_m'] <= 1e-14, 'Unverified external case transfer')
    metrics = (compare_modal(protocol, qf, aster) if analysis == 'modal'
               else compare_newmark(directory, protocol, qf, aster))
    return {'case': CASE, 'analysis': analysis, 'qf_status': qf['status'],
            'qf_modal_validation': validation.get('modal_residual_validation'),
            'source_sha256': {'qf': sha256(qf_path.read_bytes()), 'aster': sha256(aster_path.read_bytes())}, **metrics}


def array(data, shape):
    import numpy as np

    result = np.asarray(data, dtype=float)
    require(result.shape == shape and np.isfinite(result).all(), f'Expected complete finite data with shape {shape}')
    return result


def compare_modal(protocol, qf_m, aster):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    nodes, captured_modes = protocol['free_nodes'], protocol['captured_modes']
    compared_modes = protocol['compared_modes']
    require((compared_modes, captured_modes) == (6, 7), 'Expected six target modes and one guard mode')
    require(aster['mode_nodes'] == nodes and tuple(aster['components']) == ASTER_AXES, 'External modal mapping differs')

    qmodes = []
    for mode in qf_m['modes']:
        by_node = {row['node']: row['dofs'] for row in mode['shape']}
        require(len(by_node) == len(mode['shape']) == qf_m['node_count'], 'Missing or duplicate modal nodes')
        qmodes.append([[by_node[node][dof] for dof in QF_AXES] for node in nodes])
    shape = (captured_modes, len(nodes), len(QF_AXES))
    qshape = array(qmodes, shape)
    aref = array(aster['shapes'], shape)
    qfreq = array([mode['frequency_hz'] for mode in qf_m['modes']], (captured_modes,))
    afreq = array(aster['frequencies_hz'], (captured_modes,))
    require((qfreq > 0).all() and (afreq > 0).all(), 'Expected positive elastic frequencies')
    # L_ref = 1 m converts the two physical rotations to displacement scale.
    qvectors, avectors = (values.reshape(captured_modes, -1) for values in (qshape, aref))
    qnorm, anorm = (np.linalg.norm(values, axis=1) for values in (qvectors, avectors))
    require((qnorm > 0).all() and (anorm > 0).all(), 'An elastic mode has a zero projected norm')
    mac = (qvectors @ avectors.T / np.outer(qnorm, anorm)) ** 2
    qorder, aorder = np.argsort(qfreq, kind='stable'), np.argsort(afreq, kind='stable')
    target_mac = mac[np.ix_(qorder[:compared_modes], aorder[:compared_modes])]
    qr, ar = linear_sum_assignment(target_mac, maximize=True)
    pairs = [{'qf': int(i + 1), 'aster': int(j + 1), 'qf_hz': qfreq[i], 'aster_hz': afreq[j],
              'relative_frequency_difference': abs(qfreq[i] - afreq[j]) / afreq[j], 'mac': mac[i, j]}
             for i, j in zip(qorder[qr], aorder[ar], strict=True)]
    forder = (qfreq[qorder], afreq[aorder])
    criteria = protocol['diagnostic_criteria']['modal']
    require(criteria == MODAL_LIMITS, 'Unexpected modal diagnostic criteria')
    close = np.logical_or.reduce([np.diff(f) / f[1:] <= criteria['relative_group_gap'] for f in forder])
    truncated = bool(close[-1])
    rank_groups = np.split(np.arange(compared_modes), np.flatnonzero(~close[:-1]) + 1)
    groups = []
    for ranks in rank_groups:
        qindices, aindices = qorder[ranks], aorder[ranks]
        bases = []
        for vectors in (qvectors[qindices], avectors[aindices]):
            basis, singular, _ = np.linalg.svd(vectors.T, full_matrices=False)
            require(singular[-1] > singular[0] * max(vectors.shape) * np.finfo(float).eps,
                    'Projected mode group is rank deficient')
            bases.append(basis)
        cosines = np.linalg.svd(bases[0].T @ bases[1], compute_uv=False).clip(0, 1)
        group_frequency_error = np.max(np.abs(qfreq[qindices] - afreq[aindices]) / afreq[aindices])
        clipped = truncated and ranks[-1] == compared_modes - 1
        meets_limits = (group_frequency_error <= criteria['relative_frequency_error']
                        and np.min(cosines ** 2) >= criteria['minimum_squared_subspace_cosine'])
        verdict = 'INCONCLUSIVE' if clipped else ('PASS' if meets_limits else 'FAIL')
        groups.append({'qf_modes': (qindices + 1).tolist(), 'aster_modes': (aindices + 1).tolist(),
                       'squared_subspace_cosines': (cosines ** 2).tolist(),
                       'max_ordered_relative_frequency_difference': group_frequency_error, 'verdict': verdict})
    verdict = 'INCONCLUSIVE' if truncated else ('FAIL' if any(row['verdict'] == 'FAIL' for row in groups) else 'PASS')
    return {'diagnostic_verdict': verdict, 'criteria': criteria, 'pairs': pairs, 'mac_matrix': mac.tolist(),
            'mode_groups': groups, 'group_reaches_guard': truncated,
            'guard_frequencies_hz': {'qf': forder[0][-1], 'aster': forder[1][-1]}}


def compare_newmark(directory, protocol, qf_t, aster):
    import numpy as np

    tip = protocol['tip_nodes']
    criteria = protocol['diagnostic_criteria']['newmark']
    require(criteria == NEWMARK_LIMITS, 'Unexpected Newmark diagnostic criteria')
    require(aster['tip_nodes'] == tip, 'External probe mapping differs')
    times = np.asarray(protocol['time_s'], dtype=float)
    qrows = qf_t['solver']['time_history']
    qtimes = array([row['time'] for row in qrows], (len(times) - 1,))
    atimes = array(aster['time_s'], times.shape)
    for actual, expected in ((qtimes, times[1:]), (atimes, times)):
        require(np.all(np.diff(actual) > 0) and np.allclose(actual, expected, rtol=0, atol=1e-12),
                'Physical timestamps differ from the frozen grid')
    expected_load = read(directory / 'qf-newmark.json')['analysis']['parameters']['load_table'][1:]
    np.testing.assert_allclose([row['load_factor'] for row in qrows], [row['factor'] for row in expected_load], atol=1e-12, rtol=0)
    metrics = {}
    for channel in CHANNELS:
        q = array([[row['probes'][f'UZ_{node}'][channel] for node in tip] for row in qrows], (len(qtimes), len(tip)))
        a = array(aster['history'][channel], (len(atimes), len(tip)))
        require(np.max(np.abs(a[0])) <= 1e-12, f'Code_Aster {channel} at t=0 differs from the declared initial state')
        a = a[1:]
        q = np.column_stack((q, q.mean(axis=1)))
        a = np.column_stack((a, a.mean(axis=1)))
        channel_metrics = {}
        positive_times = times[1:]
        for label, selection in (('all', positive_times > 0), ('forced', positive_times <= protocol['pulse_end_s']),
                                 ('free', positive_times > protocol['pulse_end_s'])):
            ref, measured = a[selection], q[selection]
            peak = np.max(np.abs(ref), axis=0)
            rms = np.sqrt(np.mean((measured - ref) ** 2, axis=0))
            local_times = qtimes[selection]
            channel_metrics[label] = [
                {'probe': name, 'rms_si': rms[i], 'ref_peak_abs_si': peak[i],
                 'normalized_rms': rms[i] / peak[i] if peak[i] > 0 else None,
                 'signed_at_ref_peak_si': ref[np.argmax(np.abs(ref[:, i])), i],
                 'signed_at_qf_peak_si': measured[np.argmax(np.abs(measured[:, i])), i],
                 'qf_minus_ref_peak_time_s': local_times[np.argmax(np.abs(measured[:, i]))] - local_times[np.argmax(np.abs(ref[:, i]))]}
                for i, name in enumerate([*tip, 'mean'])
            ]
        metrics[channel] = channel_metrics
    mean_errors = {label: window[-1]['normalized_rms'] for label, window in metrics['displacement'].items()}
    if any(error is None for error in mean_errors.values()):
        verdict = 'INCONCLUSIVE'
    else:
        verdict = 'PASS' if max(mean_errors.values()) <= criteria['mean_displacement_normalized_rms'] else 'FAIL'
    return {'diagnostic_verdict': verdict, 'criteria': criteria, 'physical_positive_time_count': len(qtimes),
            'mean_displacement_normalized_rms': mean_errors, 'newmark': metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('audit')
    commands.add_parser('prepare').add_argument('directory', type=Path)
    comparison = commands.add_parser('compare')
    comparison.add_argument('analysis', choices=('modal', 'newmark'))
    for name in ('directory', 'qf', 'aster'):
        comparison.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare(args.directory)
    else:
        data = audit() if args.command == 'audit' else compare(args.directory, args.analysis, args.qf, args.aster)
        print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()

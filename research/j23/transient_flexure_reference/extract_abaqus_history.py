"""Extract probe displacement and clamp reactions using Abaqus's odbAccess.

Kept compatible with the older Python runtimes commonly bundled with Abaqus.
Run with: abaqus python extract_abaqus_history.py job.odb abaqus_history.csv
"""

from __future__ import print_function

import csv
import math
import sys
from collections import Counter


def _finite_components(value, indices, series):
    try:
        components = [float(value.data[index]) for index in indices]
    except (IndexError, TypeError, ValueError):
        raise RuntimeError("%s: missing or invalid components for node %d" % (series, value.nodeLabel))
    if any(math.isnan(item) or math.isinf(item) for item in components):
        raise RuntimeError("%s: non-finite components for node %d" % (series, value.nodeLabel))
    return components


def _probe_uz(field, region, node_label, series):
    values = field.getSubset(region=region).values
    matches = [value for value in values if value.nodeLabel == node_label]
    if len(matches) != 1:
        raise RuntimeError("%s: expected one UZ value for node %d, found %d" % (series, node_label, len(matches)))
    return _finite_components(matches[0], (2,), series)[0]


def _node_labels(node_set):
    labels = []
    for entry in node_set.nodes:
        if hasattr(entry, "label"):
            labels.append(entry.label)
        else:
            labels.extend(node.label for node in entry)
    return labels


def _reaction_wrench(values, fixed_labels, coordinates, series):
    counts = Counter(value.nodeLabel for value in values)
    missing = sorted(fixed_labels - set(counts))
    extra = sorted(set(counts) - fixed_labels)
    duplicates = sorted(label for label, count in counts.items() if count > 1)
    if missing or extra or duplicates:
        raise RuntimeError("%s: RF nodes missing %s, unexpected %s, duplicate %s" % (
            series, missing, extra, duplicates,
        ))
    reaction_force = [0.0, 0.0, 0.0]
    reaction_moment = [0.0, 0.0, 0.0]
    for value in values:
        force = _finite_components(value, (0, 1, 2), series)
        position = coordinates[value.nodeLabel]
        moment = (
            position[1] * force[2] - position[2] * force[1],
            position[2] * force[0] - position[0] * force[2],
            position[0] * force[1] - position[1] * force[0],
        )
        for axis in range(3):
            reaction_force[axis] += force[axis]
            reaction_moment[axis] += moment[axis]
    return tuple(reaction_force) + tuple(reaction_moment)


def extract(odb_path, csv_path):
    from odbAccess import openOdb

    odb = openOdb(path=odb_path, readOnly=True)
    try:
        if "TRANSIENT" not in odb.steps:
            raise RuntimeError("ODB does not contain the TRANSIENT step")
        assembly = odb.rootAssembly
        instance = assembly.instances["BEAM-1"]
        midspan_nodes = assembly.nodeSets["MIDSPAN_PROBE"]
        tip_nodes = assembly.nodeSets["TIP_PROBE"]
        fixed_nodes = assembly.nodeSets["FIXED_NODES"]
        step = odb.steps["TRANSIENT"]
        coordinates = dict((node.label, node.coordinates) for node in instance.nodes)
        fixed_labels = set(label for label, point in coordinates.items() if abs(point[0]) <= 1e-12)
        if len(fixed_labels) != 81 or sorted(fixed_labels) != sorted(_node_labels(fixed_nodes)):
            raise RuntimeError("FIXED_NODES must contain each of the 81 J13 clamp nodes at x=0")
        for region, label, name in ((midspan_nodes, 113, "MIDSPAN_PROBE"), (tip_nodes, 117, "TIP_PROBE")):
            if _node_labels(region) != [label]:
                raise RuntimeError("%s must contain J13 node %d" % (name, label))

        rows = []
        for frame_index, frame in enumerate(step.frames):
            time_s = float(frame.frameValue)
            if frame_index == 0 and time_s == 0.0:
                continue
            frame_name = "TRANSIENT frame %d at %.12g s" % (frame_index, time_s)
            if time_s <= 0.0 or math.isnan(time_s) or math.isinf(time_s):
                raise RuntimeError("%s: expected a finite positive frame time" % frame_name)
            if "U" not in frame.fieldOutputs or "RF" not in frame.fieldOutputs:
                raise RuntimeError("%s: missing U or RF field output" % frame_name)
            u_field = frame.fieldOutputs["U"]
            rf_field = frame.fieldOutputs["RF"]
            midspan_uz = _probe_uz(u_field, midspan_nodes, 113, frame_name + " MIDSPAN_PROBE")
            tip_uz = _probe_uz(u_field, tip_nodes, 117, frame_name + " TIP_PROBE")
            wrench = _reaction_wrench(
                rf_field.getSubset(region=fixed_nodes).values, fixed_labels, coordinates, frame_name + " RF",
            )
            rows.append((time_s, midspan_uz, tip_uz) + wrench)

        if not rows:
            raise RuntimeError("ODB contains no positive-time field frames")
        if sys.version_info[0] < 3:
            stream = open(csv_path, "wb")
        else:
            stream = open(csv_path, "w", newline="")
        try:
            writer = csv.writer(stream)
            writer.writerow(("time_s", "midspan_uz_m", "tip_uz_m", "reaction_fx_n", "reaction_fy_n", "reaction_fz_n", "reaction_mx_nm", "reaction_my_nm", "reaction_mz_nm"))
            for row in rows:
                writer.writerow(["%.17g" % value for value in row])
        finally:
            stream.close()
        return len(rows)
    finally:
        odb.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: abaqus python extract_abaqus_history.py job.odb abaqus_history.csv")
    count = extract(sys.argv[1], sys.argv[2])
    print("wrote %d positive-time frames to %s" % (count, sys.argv[2]))

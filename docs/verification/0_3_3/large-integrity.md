# Large v1 conversion and numerical integrity

These checks apply to the development candidate for the linear-static TET4 array format. They cover input and diagnostic integrity. They confer no release qualification or solver accuracy guarantee.

## Deciding whether to convert

Use the standard model path for distributed loads, springs, concentrated masses (including rotating disks), multipoint constraints, RBE2, RBE3, contacts and unsupported connectors. A conversion that discarded any of them could change equilibrium, load transfer or inertia. A static request does not justify removing a declared mass. The converter rejects these features before opening a destination. Its exception identifies the unsupported category. No connector support has been added.

The supported path carries coordinates, TET4 connectivity, material names and indices, compatible material dictionaries, translational restraints and nodal forces. It preserves the analysis method and parameters, units, verification profile and schema version. The in-memory conversion owns its copied data. The JSON reader remains responsible for its schema and raw syntax. An earlier loss or coercion before the typed model reaches the converter cannot be recovered here.

For an existing conversion, compare the original model and its declarations with this list. The array file alone cannot prove that an unsupported entity was absent from its source. Preserve both originals, rerun conversion to a different file under a validated implementation, and independently review affected results before reuse. Do not remove a mechanical declaration to make an input pass.

## File and audit contracts

* The serial path accepts NPZ and HDF5. The partitioned reader accepts HDF5 only. It checks array shapes, one value per entry, bounds and finite numeric data before filtering by partition. Disjoint blocks limit transient storage. A failed partition reports its error before partition-specific processing.
* Invalid indices, non-finite arrays and numeric metadata, ambiguous metadata keys and known unsupported mechanical records in the array file are rejected. Numeric material coefficients and common tolerance fields also reject textual non-finite values. Free-form labels remain textual. Historical defaults still apply to optional omitted metadata. Defaults do not establish original provenance.
* Saving revalidates mutable data and writes a temporary file in the destination directory. The destination is replaced only after the writer closes successfully. Use separate input and output files. This protects the target on ordinary codec errors. It cannot provide a multi-writer transaction or guarantee storage durability after a power failure.
* An audit that encounters mutated non-finite input, a non-finite supplied observation or overflow of a reported norm fails. An invalid numerical summary is omitted or marked unavailable. An audit cannot reconstruct missing mechanics from a formally valid legacy array file.

## Verification boundary

The regression cases in `tests/unit/test_large_integrity_033.py` exercise Python conversion, JSON conversion, serial round-trips, deliberate archive corruption, failed writes and diagnostic reports on synthetic data. Distributed checks use a single-rank substitute and an injected remote error. Live MPI, parallel I/O faults, large-scale performance, physical assembly and solution accuracy require separate review. The admission checks do not certify every possible material law, geometry, custom extension or user-supplied unit convention.

# Archived J10 HEX8 geometry section

This internal research tool renders the X–Z mesh section at y = 0.5 m from the four archived J10 geometry states. It shows the reference and the displaced interior mesh nodes. The vertical rendering uses a 200× scale and retains physical metre labels.

Retrieve the raw result.json and hex8_j7_distortion_states.npz blobs from commit 0d6b6384c7b334d664e7645d75c8413499b9036f at research/j10/results/diagnostic-2026-11-16/hex8_j7_distortion/. Their byte sizes, Git object IDs, and SHA-256 values are in research/archive_recovery/j8_j22_original_pr_files.json. Use raw bytes, preserving line endings.

~~~sh
python -m research.j10_hex8.plot_distortion_section --result <result.json> --state <state.npz> --output-dir <new-directory>
~~~

The parent directory must exist. NumPy and Matplotlib are already QF Solver dependencies. The PNG and its JSON manifest are produced in the new directory. Font and renderer versions can change the image bytes. This is a geometry figure. It reads stored coordinates and does not assemble or solve a model.

# Saved J33 continuation archive inspection

Internal read-only extraction of the J34C consumer at 2f26e58ff00e0b4edaa69382e3ca863b75ca13c8. The three input identities come from archive-replay-001.json at 096591b0610e8551e404c7afec00c50070059fee and the matching historical summaries and contracts. This port uses Python's standard library. The historical controller, attempt reservation and worker execution stay outside the reader.

~~~sh
python -m research.j33.inspect_saved_archive --case J33S-002 --archive <result-directory> --contract <frozen-contract.json>
~~~

Use the directory containing summary.json, accepted checkpoints and trials. The logical path prefix stored in the frozen summary is checked and then mapped to the supplied result directory. The tool checks paths, archive size, summary, contract and checkpoint digests, trial evidence, recorded checker decisions and load operands. It reports checkpoint identities for comparison across saved states. It reads stored evidence, with no numerical replay of the checker or reassessment of mechanical balances.

Only J33S-002, J33U-003 and J33V-001 have registered inputs. An offline PASS preserves any historical failure or incomplete archive verdict. J33S-001 lacks a complete summary in the authenticated corpus and is outside this reader.

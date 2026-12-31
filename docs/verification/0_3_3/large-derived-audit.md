# Large TET4 audit of derived geometry

For large-model linear statics, finite coordinates do not guarantee a representable signed volume. Serial and partitioned audits reject non-finite volumes before assembly. The global minimum is unavailable if any partition reports a non-finite volume. Empty local partitions do not invalidate a finite global minimum. Serial quality statistics covering a non-finite value are unavailable. On failure, consumers must check status before using statistics or samples, which may be null. Non-finite edge measures or shape metrics invalidate the serial audit even when the signed volume is finite.

The signed-volume threshold is unchanged. An overflow indicates an unavailable numerical diagnostic and does not by itself prove geometric inversion. Unsupported mechanical records remain rejected on conversion. Tests exercise array diagnostics and simulated reductions only. Collective HDF5 failures and real MPI execution require separate evidence.

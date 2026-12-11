# NumPy np.sort on 10M uniform random uint32 (internal timing, like lsort)
import numpy as np, time
a = np.random.default_rng(0x123456789).integers(0, 2**32, size=10_000_000, dtype=np.uint32)
t = time.perf_counter(); b = np.sort(a); dt = time.perf_counter() - t
assert (b[1:] >= b[:-1]).all()
print(f"numpy np.sort: {dt*1e3:.2f} ms")

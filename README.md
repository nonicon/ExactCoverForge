# ExactCoverForge

[![make.fun bounty](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/nonicon/ExactCoverForge/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/nonicon/ExactCoverForge/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

An exact minimum set cover solver in pure Python 3.13 (standard library
only), built for the make.fun Exact Set Cover Benchmark.

## How it works

Each instance's subsets become integer bitmasks, and duplicate or dominated
subsets are dropped. Plain and rarity-weighted greedy covers, improved by
redundant-subset removal and two-for-one swaps, give an upper bound. Size,
element-packing, and dual-weight bounds (element weights that no subset
sums above one, raised by coordinate ascent) give a lower bound.

When the bounds disagree, an iterative-deepening decision search asks
whether a cover of a given size exists, branching on the uncovered element
contained in the fewest subsets. All subset gains are maintained packed one
per byte in a single integer and updated incrementally down the recursion,
so the gain bound and its candidate threshold stay cheap. Failed uncovered
masks are memoized. The first feasible size is the exact minimum; an
element contained in no subset yields -1.

## Input and output

The program reads the batch from the single `.in` file in
`MAKEFUN_INPUT_DIR` (default `/input`) and writes one answer per instance
to the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (default `/output`).
With no input file present it reads standard input and writes standard
output, for local use.

## License

MIT. See [LICENSE](LICENSE).

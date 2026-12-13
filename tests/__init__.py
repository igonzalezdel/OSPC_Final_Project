# Makes `tests` a regular package, so the cluster's Python-bundle-PyPI module,
# which also ships a top-level `tests` package, cannot shadow ours.
#
# AI USE: Claude (Anthropic, https://claude.ai) helped me diagnose why the unit
# tests failed in fresh-clone job 44719 and suggested this file. I applied the
# fix and confirmed it in fresh-clone job 44723 (29 tests OK).

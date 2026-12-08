# Versions and hashes (2026-12-02)

No git repository; versions are fixed by SHA-256 of the source files.

## v0.1 (pre Priority-0) — archive/code_v0.1_pre_priority0/SHA256SUMS.txt
```
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ./ci/__init__.py
a7dbf9efba487272500672edd5490963000c21d5f3e30623b3be520b82bafb92  ./ci/anatomy.py
462beb5d236bb5daebbfb61d7984b43ffd657d4c4746ee897ad5f418e346a112  ./ci/build.py
a32fdf4c85d91c93e31290a28b0e28a9e5ddb2456159f2c05a32514baaa62422  ./ci/context.py
805feae6eafbebdd4e08058f6b772f3928bea67a786c71c91dc0a7fb6c83abd2  ./ci/controls.py
15033a9fd36e96a023e4b1903e16a297524b54cf11bd59f23638d16ab9a1a442  ./ci/data.py
6a8dc88d4a71ab92a504107cb271a179dd37334623b47648510fdb852e4b5e31  ./ci/events.py
f973af967545c757a74511f106f7cfb46c516d369416382aeec0555ebdeb3ec2  ./ci/interpret.py
91e6c0e79d11669b949e3dec07a8af9231fd2491b93b19407df628d667c60a0e  ./ci/outcomes.py
634ea33a51bc3adbfd0648b8ffad793d5428822f3727209df513b4eabd88183b  ./ci/paths.py
81e7f49db0a6c64f897627817eaa6b6b9f76a6ce206c218dc90ad29bb52aaac6  ./ci/stats.py
c86a70a5d245e4d72f916b6bcf6e5db01f37832c5afdb85add76e3e6e8b42d9b  ./tests/test_m2.py
```

## v0.2 (Priority-0 fixes) — data/metadata/code_v0.2_SHA256SUMS.txt
```
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ci/__init__.py
37bdbf94fef198f2aa68be0f09c1833a83b917a9c99cb0b48256e59a68cbd9c1  ci/anatomy.py
462beb5d236bb5daebbfb61d7984b43ffd657d4c4746ee897ad5f418e346a112  ci/build.py
56895bd981fbfb26892726038f764829f6ba16c4c55ee737aaaf32a2f245dc80  ci/context.py
805feae6eafbebdd4e08058f6b772f3928bea67a786c71c91dc0a7fb6c83abd2  ci/controls.py
e1a3ff3b89508f87ea98826a49be8a7e4f11be7a0eb4f1b19f66a51f0a58f81f  ci/costs.py
bc83b63fec7f35123055955cfeb0913cd80f236d2c396db104413e5596b9295d  ci/data.py
21184e088c5bb636b3a8b125afbb4d29c6d0fe38e108ad4afc8de5d3e2eda787  ci/events.py
4d442657421f6699f2b83acef981b25bcbd9c500ab252e64e93a248eb9a52d9c  ci/interpret.py
91e6c0e79d11669b949e3dec07a8af9231fd2491b93b19407df628d667c60a0e  ci/outcomes.py
51d5dd29389b2dddf5981d2c1c55fd81bff94e6abe06767d8f2881a8ce3190b1  ci/paths.py
6008953f0cedd2e11e49009bd1965902ea5e575e79336a2122326a363582650b  ci/stats.py
```

## Tests at v0.2
`~/anaconda3/bin/python -m pytest tests -q` -> 44 passed

## Processed data (v0.1 build, unchanged) — first 16 hex of SHA-256
- data/processed/gc_15m/meta.json 59a83b5171cb841f
- data/processed/gc_5m/meta.json 910f1ef8ca07a051
- data/processed/spot_xag_5m/meta.json 207c0071566946f1
- data/processed/spot_xau_15m/meta.json 2a0a73f8ada7f5d2
- data/processed/spot_xau_5m/meta.json d8d393748a62c62a
- data/processed/events/gc_15m/level_attempts.parquet 2c6d4da0d820b17e
- data/processed/events/gc_5m/level_attempts.parquet 140ca51cf6fa4bdd
- data/processed/events/spot_xag_5m/level_attempts.parquet 7a00668c27e3f62c
- data/processed/events/spot_xau_15m/level_attempts.parquet e325857487fb85a7
- data/processed/events/spot_xau_5m/level_attempts.parquet f5e282211e1061d1
- data/metadata/gc_rolls.csv ea843afe8daabbaa

## v0.3.3 (Milestone 6, 2026-12-02)
- New: ci/records.py (conf_n/rob_n required; dual-control helpers), ci/holdout_guard.py (cutoff 2026-12-03T00:00Z, bar-open UTC), holdout_tools/holdout_seal.py.
- Changed: ci/data.py, ci/stats.py (guard); experiment scripts store conf_n/rob_n and check tables before writing.
- Tests: 128 passed. Hashes: data/metadata/code_v0.3.3_m6_SHA256SUMS.txt. Outputs unchanged (primary control rerun identical).
- Forward holdout: hey hey/forward_holdout/ — status NOT_YET_AVAILABLE (set up before the cutoff).

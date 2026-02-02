# Historical Benchmarking - Quick Reference

## TL;DR

Run benchmarks across all ~1700 commits of MuJoCo Warp history:

```bash
cd /Users/hugh/git/mujoco_warp/benchmarks

# Quick test (2 min)
./historical_benchmark.py --commits=10 --mode=core --mock

# Quick scan (6 hrs) - RECOMMENDED FIRST STEP
./historical_benchmark.py --mode=core --stride=10 --output=results/scan.jsonl

# Full core history (56 hrs)
./historical_benchmark.py --mode=core --output=results/full_core.jsonl
```

## What This Does

The script runs MuJoCo Warp benchmarks across the repository's entire commit history (~1700 commits spanning March 2025 to February 2026), automatically handling three different benchmark infrastructure eras.

## Files Created

| File | Purpose |
|------|---------|
| `BENCHMARK_STRATEGY.md` | **START HERE** - Executive summary and quick start |
| `BENCHMARK_HISTORY_ANALYSIS.md` | Detailed analysis of all three eras |
| `benchmarks/historical_benchmark.py` | Main implementation script |
| `benchmarks/HISTORICAL_BENCHMARKING.md` | User guide and documentation |
| `HISTORICAL_BENCHMARK_SUMMARY.md` | Summary of findings and solution |

## Quick Reference

### Commands

```bash
# Test on last 10 commits (mock mode, fast)
./historical_benchmark.py --commits=10 --mode=core --mock

# Quick scan: every 10th commit, core benchmarks (6 hours)
./historical_benchmark.py --mode=core --stride=10 --output=results/scan.jsonl

# Recent: last 100 commits, all benchmarks (20 hours)
./historical_benchmark.py --commits=100 --mode=hybrid --output=results/recent.jsonl

# Full: all commits, core benchmarks (56 hours)
./historical_benchmark.py --mode=core --output=results/full_core.jsonl

# Resume after interruption (automatic)
./historical_benchmark.py --mode=core --output=results/full_core.jsonl
```

### Modes

- **`core`**: humanoid + three_humanoids (available on 99.9% of commits)
- **`extended`**: benchmarks added later (available on 55% of commits)
- **`hybrid`**: both core + extended (recommended)
- **`current`**: all current benchmarks (recent commits only)

## Key Features

✅ Handles 3 different benchmark infrastructure eras automatically  
✅ Works across entire 1700-commit history  
✅ Resumes automatically if interrupted  
✅ Uses HEAD's testspeed.py for consistency  
✅ Outputs JSONL format compatible with nightly benchmarks  
✅ Mock mode for fast testing  
✅ Configurable stride for quick scans  

## Output

JSONL format (one JSON object per line):
```json
{"commit": "ea8b9be...", "timestamp": "2026-02-02T05:19:11+00:00", "benchmark": "humanoid", "steps_per_second": 2729192.34, ...}
```

## Benchmark Availability

| Benchmark | Available From | Commits |
|-----------|----------------|---------|
| humanoid | Beginning | ~1704 (99.9%) |
| three_humanoids | Beginning | ~1704 (99.9%) |
| aloha_pot | Mid-2025 | ~936 (55%) |
| cloth | Mid-2025 | ~936 (55%) |
| franka_emika_panda | Mid-2025 | ~936 (55%) |
| apptronik_apollo | Mid-2025 | ~936 (55%) |

## Recommended Workflow

1. **Validate** (15 min): `--commits=10 --mode=core --mock`
2. **Quick scan** (6 hrs): `--mode=core --stride=10`
3. **Recent detail** (20 hrs): `--commits=100 --mode=hybrid`
4. **Full history** (56 hrs): `--mode=core`

## Help

```bash
./historical_benchmark.py --help
```

## Documentation

Read `BENCHMARK_STRATEGY.md` for the complete overview and recommended approach.


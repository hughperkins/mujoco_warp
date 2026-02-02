# Historical Benchmarking for MuJoCo Warp

## Quick Start

The `historical_benchmark.py` script allows you to run benchmarks across the entire commit history of MuJoCo Warp.

### Installation

Ensure you have MuJoCo Warp's development environment set up:

```bash
cd /Users/hugh/git/mujoco_warp
uv venv
source .venv/bin/activate
uv pip install -e .[dev]
```

### Usage Examples

#### 1. Quick Test (Last 10 Commits, Mock Mode)
Test the system on recent commits with fast execution:

```bash
cd benchmarks
./historical_benchmark.py --commits=10 --mode=core --mock
```

This runs in ~2 minutes and produces `historical_benchmarks.jsonl`.

#### 2. Recent History (Last 100 Commits)
Run all available benchmarks on the last 100 commits:

```bash
./historical_benchmark.py --commits=100 --mode=hybrid --output=results/recent_100.jsonl
```

Runtime: ~20 hours

#### 3. Full Core Benchmarks (All ~1700 Commits)
Run the two core benchmarks (humanoid, three_humanoids) across entire history:

```bash
./historical_benchmark.py --mode=core --output=results/full_core.jsonl
```

Runtime: ~56 hours

#### 4. Quick Scan (Every 10th Commit)
Get a quick overview of performance trends:

```bash
./historical_benchmark.py --mode=core --stride=10 --output=results/quick_scan.jsonl
```

Runtime: ~5-6 hours (processes ~170 commits)

#### 5. Specific Commit Range
Benchmark a specific range of commits:

```bash
./historical_benchmark.py --start=HEAD~500 --end=HEAD~400 --mode=hybrid
```

#### 6. Resume Interrupted Run
The script automatically resumes from where it left off:

```bash
# If this gets interrupted
./historical_benchmark.py --mode=core --output=results/full.jsonl

# Just run the same command again - it will resume
./historical_benchmark.py --mode=core --output=results/full.jsonl
```

To start fresh instead:

```bash
./historical_benchmark.py --mode=core --output=results/full.jsonl --no-resume
```

## Benchmark Modes

### `--mode=core` (Recommended for full history)
Runs only benchmarks available throughout entire history:
- humanoid
- three_humanoids

**Best for**: Long-term performance trend analysis

### `--mode=extended`
Runs only benchmarks that became available later (commits 770+):
- aloha_pot
- cloth
- franka_emika_panda
- apptronik_apollo_flat

**Best for**: Testing complex scenarios in recent history

### `--mode=hybrid` (Recommended for comprehensive analysis)
Runs core benchmarks on all commits + extended benchmarks when available.

**Best for**: Maximum insight with continuous baseline metrics

### `--mode=current`
Attempts to run all current benchmarks (may fail on older commits).

**Best for**: Recent commits only (last ~100)

## Output Format

Results are written in JSONL (JSON Lines) format, compatible with the nightly benchmark system:

```json
{"commit": "ea8b9be...", "timestamp": "2026-02-02T05:19:11+00:00", "benchmark": "humanoid", "jit_duration": 0.343, "run_time": 3.002, "steps_per_second": 2729192.34, ...}
{"commit": "ea8b9be...", "timestamp": "2026-02-02T05:19:11+00:00", "benchmark": "three_humanoids", "jit_duration": 0.421, "run_time": 4.123, ...}
```

Each line is a complete JSON object for one benchmark run.

## How It Works

1. **Checkout**: For each commit, the script clones the repo to a temporary directory and checks out that commit
2. **Inject testspeed.py**: Copies HEAD's `testspeed.py` to ensure consistent benchmarking across history
3. **Copy benchmark scenes** (default): Copies HEAD's benchmark scenes to enable running modern benchmarks on older commits
   - If a scene requires features not yet implemented, the benchmark will fail gracefully and be skipped
   - This maximizes benchmark coverage across history
   - Can be disabled with `--no-copy-scenes`
4. **Find scenes**: Intelligently searches for benchmark scenes in different locations:
   - `test_data/` (early commits)
   - `benchmark/` (mid history with ASV)
   - `benchmarks/` (current)
   - Copied scenes from HEAD (when copy-scenes is enabled)
5. **Run benchmark**: Uses `uv run` to handle per-commit dependencies automatically
6. **Save results**: Appends JSON result to output file
7. **Track progress**: Remembers completed benchmarks for resumability

## Troubleshooting

### "Scene not found"
With `--copy-scenes` (the default), scenes are copied from HEAD. If you still see this, it means the scene doesn't exist in HEAD either. You can disable scene copying with `--no-copy-scenes` to only run benchmarks that naturally existed in each commit.

### Benchmark timeout
If a benchmark takes > 10 minutes, it's killed and skipped. This usually indicates a broken commit or incompatible features.

### Benchmark failures on older commits
When copying scenes from HEAD (default behavior), some benchmarks may fail on older commits that don't support required features:
- **SDF benchmarks** (e.g., `aloha_sdf`) will fail before June 2025
- **Cloth benchmarks** may fail or behave incorrectly before flex features were complete
- These failures are expected and logged; the script continues with other benchmarks

To avoid feature-incompatibility issues, use `--no-copy-scenes` to only run benchmarks that naturally existed in each commit.

### Out of memory
For older commits with memory issues, try:
- Reducing the number of parallel processes
- Using `--mock` mode for initial testing
- Running with smaller `--stride` values

### GPU errors
The script clears Warp's cache between benchmarks. If you see GPU errors:
```bash
# Clear GPU state manually
nvidia-smi --gpu-reset

# Then resume
./historical_benchmark.py --mode=core --output=results/full.jsonl
```

## Performance Estimates

| Mode | Commits | Benchmarks/Commit | Total Runs | Est. Time |
|------|---------|-------------------|------------|-----------|
| Quick test (mock) | 10 | 2 | 20 | 2 min |
| Quick scan (stride=10) | 170 | 2 | 340 | 6 hours |
| Core full | 1706 | 2 | 3412 | 56 hours |
| Hybrid last 100 | 100 | ~8 avg | 800 | 20 hours |
| Hybrid full | 1706 | ~5 avg | 8500 | 400 hours |

*Assumes ~1 minute per benchmark run on average*

## Recommended Workflow

### Phase 1: Validation (30 minutes)
```bash
# Test on recent commits
./historical_benchmark.py --commits=10 --mode=core --mock --output=test.jsonl

# Verify output format
cat test.jsonl | head -5
```

### Phase 2: Quick Scan (6 hours)
```bash
# Get overall trends
./historical_benchmark.py --mode=core --stride=10 --output=results/scan.jsonl
```

### Phase 3: Recent Comprehensive (20 hours)
```bash
# Detailed recent history
./historical_benchmark.py --commits=100 --mode=hybrid --output=results/recent.jsonl
```

### Phase 4: Full History Core (56 hours)
```bash
# Complete baseline dataset
./historical_benchmark.py --mode=core --output=results/full_core.jsonl
```

## Data Analysis

Once you have results, analyze with Python:

```python
import json
import pandas as pd

# Load results
data = []
with open('historical_benchmarks.jsonl') as f:
    for line in f:
        data.append(json.loads(line))

df = pd.DataFrame(data)

# Plot performance over time
import matplotlib.pyplot as plt

humanoid = df[df['benchmark'] == 'humanoid']
plt.plot(humanoid['timestamp'], humanoid['steps_per_second'])
plt.xlabel('Date')
plt.ylabel('Steps/Second')
plt.title('Humanoid Performance Over Time')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('performance_trend.png')
```

## Integration with Existing Tools

The output format is compatible with:
- `benchmarks/nightly.sh` results
- `benchmarks/backfill.sh` results
- Any tooling that works with the nightly benchmark JSONL files

You can concatenate results:
```bash
cat results/full_core.jsonl >> ../mujoco_warp_gh_pages/nightly/humanoid.jsonl
```

## Notes

- The script always uses HEAD's `testspeed.py` for consistency
- Dependencies are resolved automatically per commit using `uv run`
- Failed benchmarks are logged but don't stop execution
- GPU memory is managed automatically
- All work is done in temporary directories (original repo is never modified)


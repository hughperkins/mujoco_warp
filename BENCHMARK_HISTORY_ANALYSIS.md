# MuJoCo Warp Benchmark History Analysis

## Summary

This document analyzes the benchmark infrastructure evolution across the ~1700 commits in the MuJoCo Warp repository (spanning March 2025 to February 2026) and proposes a strategy for running benchmarks across most of the repository's history.

## Repository History Overview

- **Total commits**: 1706
- **Time span**: March 12, 2025 to February 2, 2026 (~11 months)
- **First commit**: `bae44bc` (2025-03-12) - Initial commit
- **Second commit**: `37b32aa` (2025-03-18) - Single commit representing mjx_warp state

## Benchmark Infrastructure Evolution

### Phase 1: Early Days with testspeed.py (commits 1-770)
**Commit Range**: `37b32aa` to `1b45160` (~770 commits, Mar 2025 - May 2025)

**Characteristics**:
- Basic `testspeed.py` located in `mujoco_warp/testspeed.py`
- Test scenes in `mujoco_warp/test_data/`
- Simple command-line benchmarking
- Scenes available:
  - `test_data/humanoid/humanoid.xml`
  - `test_data/humanoid/n_humanoids.xml`
  - `test_data/collision.xml`
  - `test_data/constraints.xml`
  - `test_data/pendula.xml`

**Sample testspeed.py command from this era**:
```bash
python -m mujoco_warp.testspeed \
  --mjcf=humanoid/humanoid.xml \
  --batch_size=4096 \
  --nstep=1000
```

### Phase 2: ASV Benchmark Suite (commits 771-1642)
**Commit Range**: `1b45160` to `ceacaba` (~871 commits, May 2025 - Jan 2026)

**Characteristics**:
- Introduction of ASV (Airspeed Velocity) benchmarking framework
- Benchmarks moved to `benchmark/` directory (commit `1b45160`, 2025-05-30)
- Structured benchmark classes in `benchmark/benchmark.py`
- Configuration via `asv.conf.json`
- More comprehensive test scenes added:
  - `benchmark/humanoid/humanoid.xml`
  - `benchmark/humanoid/n_humanoid.xml`
  - `benchmark/aloha_pot/scene.xml` (added 2025-05-30)
  - `benchmark/aloha_cloth/scene.xml` (added 2025-08-22)
  - `benchmark/cloth/scene.xml`
  - `benchmark/franka_emika_panda/scene.xml`
  - `benchmark/apptronik_apollo/` (multiple scenes)

**Benchmark structure**:
```python
class Humanoid(benchmark.BenchmarkSuite):
  path = "humanoid/humanoid.xml"
  params = benchmark.BenchmarkSuite.params + ("step.euler",)
  batch_size = 8192
  nconmax = 24
  njmax = 64
```

### Phase 3: Current System with config.txt (commits 1643-1706)
**Commit Range**: `ceacaba` to `HEAD` (~64 commits, Jan 2026 - Feb 2026)

**Characteristics**:
- ASV removed (commit `ed1ac00`)
- New system with `benchmarks/` directory (note the 's')
- Configuration via `benchmarks/config.txt`
- Shell-based runner: `benchmarks/run.sh`
- Enhanced `testspeed.py` with JSON output support
- Automated nightly benchmarking infrastructure
- Current benchmarks:
  - humanoid, three_humanoids
  - aloha_cloth, aloha_pot, aloha_sdf
  - apptronik_apollo (flat, hfield, terrain variants)
  - cloth
  - franka_emika_panda

**Current config.txt format**:
```
# NAME                     MJCF                                      NWORLD  NCONMAX  NJMAX  NSTEP  REPLAY
humanoid                   humanoid/humanoid.xml                     8192    24       64     -      -
aloha_pot                  aloha_pot/scene.xml                       8192    24       128    -      lift_pot
```

## Key Findings

### 1. Stable Core Components
- `testspeed.py` has existed since the very beginning (commit `37b32aa`)
- `mujoco_warp._src.benchmark.benchmark()` function has been relatively stable
- The humanoid benchmark has existed in some form throughout history

### 2. Major Breaking Changes
- **May 2025**: Move from `test_data/` to `benchmark/` directory
- **January 2026**: Move from `benchmark/` to `benchmarks/` and remove ASV

### 3. Benchmark Scene Availability Timeline

| Scene                    | First Available | Commit    | Notes                           |
|--------------------------|-----------------|-----------|----------------------------------|
| humanoid                 | 2025-03-18      | 37b32aa   | Available throughout history     |
| n_humanoid/three_humanoids| 2025-03-18     | 37b32aa   | Available throughout history     |
| collision                | 2025-03-18      | 37b32aa   | Test scene, not in benchmarks    |
| constraints              | 2025-03-18      | 37b32aa   | Test scene, not in benchmarks    |
| pendula                  | 2025-03-18      | 37b32aa   | Test scene, not in benchmarks    |
| aloha_pot                | 2025-05-30      | 1b45160   | ~730 commits of history          |
| aloha_cloth              | 2025-08-22      | 8e34e3d   | ~330 commits of history          |
| cloth                    | ~2025-05-30     | ~1b45160  | ~730 commits of history          |
| franka_emika_panda       | ~2025-05-30     | ~1b45160  | ~730 commits of history          |
| apptronik_apollo         | ~2025-05-30     | ~1b45160  | ~730 commits of history          |
| aloha_sdf                | Unknown         | Unknown   | Recent addition                  |

## Proposed Benchmark Strategy

### Option A: Universal Benchmarks (Recommended)
Run a small set of benchmarks that work across ALL ~1700 commits using HEAD's testspeed.py

**Benchmarks to run**:
1. **humanoid** - Available from commit 2 onwards
2. **three_humanoids** - Available from commit 2 onwards (as n_humanoid.xml)

**Implementation approach**:
```bash
# For each commit in history:
# 1. Checkout commit
# 2. Copy HEAD's testspeed.py to working directory
# 3. Find the XML file (path may vary: test_data/ vs benchmark/ vs benchmarks/)
# 4. Run benchmark with standardized parameters
```

**Advantages**:
- Works across entire history (1706 commits)
- Consistent comparison
- Tracks core performance evolution
- Fast to execute (only 2 benchmarks)

**Disadvantages**:
- Limited benchmark coverage
- Doesn't test complex scenarios

### Option B: Era-Specific Benchmarks
Run different benchmark sets for different eras of the repository

**Phase 1 (commits 1-770)**: 2 benchmarks
- humanoid
- three_humanoids

**Phase 2 (commits 771-1642)**: 6+ benchmarks
- humanoid
- three_humanoids
- aloha_pot (from commit 770+)
- cloth
- franka_emika_panda
- apptronik_apollo variants

**Phase 3 (commits 1643-1706)**: All 11 benchmarks
- All benchmarks from current config.txt

**Advantages**:
- Maximum coverage for each era
- Tests new features as they become available
- More comprehensive performance data

**Disadvantages**:
- More complex to implement
- Inconsistent benchmark set across history
- Harder to compare trends

### Option C: Hybrid Approach (Most Comprehensive)
Combine both approaches:

1. **Core benchmarks** (run on ALL commits):
   - humanoid
   - three_humanoids

2. **Extended benchmarks** (run when available):
   - aloha_pot (commits 770+)
   - aloha_cloth (commits ~1370+)
   - cloth (commits 770+)
   - franka_emika_panda (commits 770+)
   - apptronik_apollo (commits 770+)

**Advantages**:
- Best of both worlds
- Continuous core metrics + rich era-specific data
- Maximum insight into performance evolution

**Disadvantages**:
- Most complex to implement
- Longest runtime

## Implementation Plan

### Tool: Historical Benchmark Runner

Create a new script: `benchmarks/historical_benchmark.py`

**Features**:
1. **Automatic scene discovery**: Intelligently find scenes in `test_data/`, `benchmark/`, or `benchmarks/`
2. **HEAD testspeed.py injection**: Always use the latest testspeed.py for consistency
3. **Configurable benchmark sets**: Support different benchmark profiles
4. **Progress tracking**: Resume interrupted runs
5. **Output format**: JSONL format matching nightly benchmarks
6. **Failure handling**: Skip commits that fail to build/run

**Sample configuration file** (`benchmarks/historical_config.yaml`):
```yaml
core_benchmarks:
  # These run on ALL commits
  - name: humanoid
    paths:
      - "test_data/humanoid/humanoid.xml"           # Phase 1
      - "benchmark/humanoid/humanoid.xml"           # Phase 2
      - "benchmarks/humanoid/humanoid.xml"          # Phase 3
    nworld: 8192
    nconmax: 24
    njmax: 64
    
  - name: three_humanoids
    paths:
      - "test_data/humanoid/n_humanoids.xml"        # Phase 1
      - "test_data/humanoid/n_humanoid.xml"         # Phase 1 (alt)
      - "benchmark/humanoid/n_humanoid.xml"         # Phase 2
      - "benchmarks/humanoid/three_humanoids.xml"   # Phase 3
    nworld: 8192
    nconmax: 100
    njmax: 192

extended_benchmarks:
  # These run when available (commits 770+)
  - name: aloha_pot
    min_commit: "1b45160"
    paths:
      - "benchmark/aloha_pot/scene.xml"
      - "benchmarks/aloha_pot/scene.xml"
    nworld: 8192
    nconmax: 24
    njmax: 128
    replay: "lift_pot"
```

### Execution Modes

**Mode 1: Quick scan (every 10th commit, core benchmarks only)**
```bash
./benchmarks/historical_benchmark.py \
  --mode=core \
  --stride=10 \
  --output=results/quick_scan.jsonl
```
Runtime estimate: ~8 hours (170 commits × 2 benchmarks × ~2 min/benchmark)

**Mode 2: Full scan (all commits, core benchmarks)**
```bash
./benchmarks/historical_benchmark.py \
  --mode=core \
  --stride=1 \
  --output=results/full_core.jsonl
```
Runtime estimate: ~56 hours (1706 commits × 2 benchmarks × ~1 min/benchmark)

**Mode 3: Comprehensive (all commits, all available benchmarks)**
```bash
./benchmarks/historical_benchmark.py \
  --mode=hybrid \
  --stride=1 \
  --output=results/comprehensive.jsonl
```
Runtime estimate: ~400 hours for full run

**Mode 4: Recent history (last 100 commits, all benchmarks)**
```bash
./benchmarks/historical_benchmark.py \
  --mode=current \
  --commits=HEAD~100..HEAD \
  --output=results/recent.jsonl
```
Runtime estimate: ~20 hours

## Recommended Starting Point

**Phase 1: Proof of Concept**
1. Test on last 20 commits with core benchmarks (~1 hour)
2. Validate data quality and format
3. Verify backfill.sh compatibility

**Phase 2: Recent History**
4. Run on last 100 commits with all current benchmarks (~20 hours)
5. Generate visualizations
6. Identify any data quality issues

**Phase 3: Full History Core**
7. Run core benchmarks (humanoid, three_humanoids) on all 1706 commits (~56 hours)
8. Generate long-term performance trend analysis

**Phase 4: Comprehensive (Optional)**
9. Run extended benchmarks on commits 770+ (~300 hours)
10. Full historical performance database

## Technical Considerations

### Challenge 1: testspeed.py API Changes
**Solution**: Always use HEAD's testspeed.py by copying it into each checked-out commit

### Challenge 2: Scene Path Variations
**Solution**: Multi-path fallback mechanism in config

### Challenge 3: Dependency Changes
**Solution**: Use `uv run` to handle per-commit dependency resolution

### Challenge 4: Build Failures
**Solution**: Automatic skip with logging, continue to next commit

### Challenge 5: Memory/GPU Constraints
**Solution**: 
- Reduce nworld for older commits if needed
- Add `--mock` mode (nworld=1, nstep=10) for testing
- Clear GPU memory between runs

### Challenge 6: Resume Capability
**Solution**: Track progress in state file, skip already-completed commit+benchmark pairs

## Output Format

Follow the existing nightly benchmark JSONL format:
```json
{
  "commit": "ea8b9be085217ec62a241da1849e2241205b1c6d",
  "timestamp": "2026-02-02T05:19:11+00:00",
  "jit_duration": 0.343,
  "run_time": 3.002,
  "steps_per_second": 2729192.34,
  "converged_worlds": 8192,
  "step": 364.29,
  "step.forward": 361.76,
  ...
}
```

## Visualization & Analysis

Once data is collected, create dashboards showing:

1. **Performance over time**: Steps/second across history
2. **JIT compilation trends**: How compilation time evolved
3. **Solver convergence**: Convergence rates across commits
4. **Memory usage**: Memory consumption trends
5. **Feature impact**: Performance changes when major features landed
6. **Regression detection**: Automatic identification of performance regressions

## Conclusion

The repository has three distinct benchmark infrastructure eras, but the core benchmarking capability has existed throughout. The **Hybrid Approach (Option C)** provides the best balance of historical coverage and rich performance data:

- Run humanoid + three_humanoids on all 1706 commits for continuous baseline
- Add additional benchmarks when they become available in history
- Use HEAD's testspeed.py for consistency
- Output to JSONL format compatible with existing tooling

This enables comprehensive performance analysis across the entire development history of MuJoCo Warp.


#!/usr/bin/env python3
"""Benchmark a single commit of MuJoCo Warp.

This script checks out a specific commit, runs benchmarks on it, and outputs results.
It's designed to be called by historical_benchmark.py or run standalone.

Usage:
  # Benchmark a specific commit
  python benchmark_commit.py abc123 --benchmarks=humanoid,aloha_pot

  # Output to file
  python benchmark_commit.py abc123 --benchmarks=humanoid --output=results.jsonl

  # Mock mode for testing
  python benchmark_commit.py abc123 --benchmarks=humanoid --mock
"""

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class BenchmarkConfig:
  """Configuration for a single benchmark."""
  name: str
  paths: List[str]  # Ordered list of possible paths (try in order)
  nworld: int
  nconmax: int
  njmax: int
  nstep: Optional[int] = None
  replay: Optional[str] = None


# All available benchmarks
ALL_BENCHMARKS = {
  "humanoid": BenchmarkConfig(
    name="humanoid",
    paths=[
      "test_data/humanoid/humanoid.xml",
      "benchmark/humanoid/humanoid.xml",
      "benchmarks/humanoid/humanoid.xml",
    ],
    nworld=8192,
    nconmax=24,
    njmax=64,
  ),
  "three_humanoids": BenchmarkConfig(
    name="three_humanoids",
    paths=[
      "test_data/humanoid/n_humanoids.xml",
      "test_data/humanoid/n_humanoid.xml",
      "benchmark/humanoid/n_humanoid.xml",
      "benchmarks/humanoid/three_humanoids.xml",
    ],
    nworld=8192,
    nconmax=100,
    njmax=192,
  ),
  "aloha_pot": BenchmarkConfig(
    name="aloha_pot",
    paths=[
      "benchmark/aloha_pot/scene.xml",
      "benchmarks/aloha_pot/scene.xml",
    ],
    nworld=8192,
    nconmax=24,
    njmax=128,
    replay="lift_pot",
  ),
  "aloha_cloth": BenchmarkConfig(
    name="aloha_cloth",
    paths=[
      "benchmark/aloha_cloth/scene.xml",
      "benchmarks/aloha_cloth/scene.xml",
    ],
    nworld=32,
    nconmax=920,
    njmax=6300,
    nstep=100,
  ),
  "aloha_sdf": BenchmarkConfig(
    name="aloha_sdf",
    paths=[
      "benchmark/aloha_sdf/scene.xml",
      "benchmarks/aloha_sdf/scene.xml",
    ],
    nworld=8192,
    nconmax=32,
    njmax=226,
  ),
  "cloth": BenchmarkConfig(
    name="cloth",
    paths=[
      "benchmark/cloth/scene.xml",
      "benchmarks/cloth/scene.xml",
    ],
    nworld=32,
    nconmax=200,
    njmax=3000,
    nstep=100,
  ),
  "franka_emika_panda": BenchmarkConfig(
    name="franka_emika_panda",
    paths=[
      "benchmark/franka_emika_panda/scene.xml",
      "benchmarks/franka_emika_panda/scene.xml",
    ],
    nworld=32768,
    nconmax=1,
    njmax=5,
  ),
  "apptronik_apollo_flat": BenchmarkConfig(
    name="apptronik_apollo_flat",
    paths=[
      "benchmark/apptronik_apollo/scene_flat.xml",
      "benchmarks/apptronik_apollo/scene_flat.xml",
    ],
    nworld=8192,
    nconmax=16,
    njmax=64,
  ),
  "apptronik_apollo_hfield": BenchmarkConfig(
    name="apptronik_apollo_hfield",
    paths=[
      "benchmark/apptronik_apollo/scene_hfield.xml",
      "benchmarks/apptronik_apollo/scene_hfield.xml",
    ],
    nworld=8192,
    nconmax=32,
    njmax=128,
  ),
  "apptronik_apollo_terrain": BenchmarkConfig(
    name="apptronik_apollo_terrain",
    paths=[
      "benchmark/apptronik_apollo/scene_terrain.xml",
      "benchmarks/apptronik_apollo/scene_terrain.xml",
    ],
    nworld=8192,
    nconmax=48,
    njmax=96,
  ),
}


class CommitBenchmarkRunner:
  """Runner for benchmarking a single commit."""

  def __init__(
    self,
    repo_path: Path,
    commit: str,
    benchmarks: List[str],
    mock: bool = False,
    copy_scenes: bool = True,
    work_dir: Optional[Path] = None,
    cleanup: bool = True,
  ):
    self.repo_path = Path(repo_path).absolute()
    self.commit = commit
    self.benchmark_names = benchmarks
    self.mock = mock
    self.copy_scenes = copy_scenes
    self.cleanup = cleanup
    self.work_dir = Path(work_dir) if work_dir else None
    
    # Setup logging
    self.logger = logging.getLogger(__name__)
    
    # Validate benchmarks
    for name in benchmarks:
      if name not in ALL_BENCHMARKS:
        raise ValueError(f"Unknown benchmark: {name}. Available: {list(ALL_BENCHMARKS.keys())}")
    
    # Get HEAD references
    self.head_testspeed = self.repo_path / "mujoco_warp" / "testspeed.py"
    if not self.head_testspeed.exists():
      raise FileNotFoundError(f"testspeed.py not found at {self.head_testspeed}")
    
    self.head_benchmarks = self.repo_path / "benchmarks"
    if copy_scenes and not self.head_benchmarks.exists():
      self.logger.warning(f"HEAD benchmarks directory not found at {self.head_benchmarks}")
      self.copy_scenes = False

  def _get_commit_timestamp(self) -> str:
    """Get ISO timestamp for the commit."""
    result = subprocess.run(
      ["git", "log", "-1", "--format=%ci", self.commit],
      cwd=self.repo_path,
      capture_output=True,
      text=True,
      check=True,
    )
    from datetime import datetime
    timestamp_str = result.stdout.strip()
    dt = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S %z")
    return dt.isoformat()

  def _setup_work_dir(self) -> Path:
    """Clone repo and checkout commit."""
    if self.work_dir:
      work_dir = self.work_dir
      work_dir.mkdir(parents=True, exist_ok=True)
    else:
      work_dir = Path(tempfile.mkdtemp(prefix="mjwarp_benchmark_"))
    
    self.logger.info(f"Cloning to {work_dir}")
    subprocess.run(
      ["git", "clone", "--quiet", str(self.repo_path), str(work_dir)],
      capture_output=True,
      check=True,
    )
    
    self.logger.info(f"Checking out {self.commit}")
    subprocess.run(
      ["git", "checkout", "--quiet", "--force", self.commit],
      cwd=work_dir,
      capture_output=True,
      check=True,
    )
    
    return work_dir

  def _inject_testspeed(self, work_dir: Path):
    """Copy HEAD's testspeed.py to work directory."""
    testspeed_dest = work_dir / "mujoco_warp" / "testspeed.py"
    if testspeed_dest.parent.exists():
      shutil.copy(self.head_testspeed, testspeed_dest)
      self.logger.debug("Injected HEAD's testspeed.py")

  def _copy_scenes(self, work_dir: Path):
    """Copy benchmark scenes from HEAD."""
    if not self.copy_scenes:
      return
    
    scene_dirs = list(set(
      benchmark.paths[0].split('/')[0] 
      for benchmark in ALL_BENCHMARKS.values()
      if '/' in benchmark.paths[0]
    ))
    
    copied = 0
    for scene_dir in scene_dirs:
      src = self.head_benchmarks / scene_dir
      if not src.exists():
        continue
      
      for target_base in ["benchmarks", "benchmark"]:
        dst = work_dir / target_base / scene_dir
        if dst.exists():
          continue
        
        try:
          dst.parent.mkdir(parents=True, exist_ok=True)
          shutil.copytree(src, dst)
          copied += 1
        except Exception as e:
          self.logger.debug(f"Failed to copy {scene_dir}: {e}")
    
    if copied > 0:
      self.logger.info(f"Copied {copied} scene directories from HEAD")

  def _find_scene(self, work_dir: Path, benchmark: BenchmarkConfig) -> Optional[Path]:
    """Find the benchmark scene file."""
    for path in benchmark.paths:
      full_path = work_dir / path
      if full_path.exists():
        return full_path
    return None

  def _run_benchmark(
    self,
    work_dir: Path,
    benchmark: BenchmarkConfig,
    scene_path: Path,
    timestamp: str,
  ) -> Optional[Dict]:
    """Run a single benchmark."""
    self.logger.info(f"Running benchmark: {benchmark.name}")
    
    # Override for mock mode
    nworld = 1 if self.mock else benchmark.nworld
    nstep = 10 if self.mock else (benchmark.nstep or 1000)
    
    # Build command
    cmd = [
      "mjwarp-testspeed",
      str(scene_path),
      f"--nworld={nworld}",
      f"--nconmax={benchmark.nconmax}",
      f"--njmax={benchmark.njmax}",
      f"--nstep={nstep}",
      "--clear_warp_cache=true",
      "--format=json",
      "--event_trace=true",
      "--memory=true",
      "--measure_solver=true",
      "--measure_alloc=true",
    ]
    
    if benchmark.replay:
      cmd.append(f"--replay={benchmark.replay}")
    
    try:
      result = subprocess.run(
        ["uv", "run"] + cmd,
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=600,
        env={**os.environ, "UV_NO_CONFIG": "1"},
      )
      
      if result.returncode != 0:
        self.logger.error(f"Benchmark failed: {result.stderr[-200:]}")
        return None
      
      # Parse JSON from last line
      for line in reversed(result.stdout.strip().split("\n")):
        try:
          data = json.loads(line)
          # Add metadata
          data["commit"] = self.commit
          data["timestamp"] = timestamp
          data["benchmark"] = benchmark.name
          return data
        except json.JSONDecodeError:
          continue
      
      self.logger.error("Failed to parse JSON output")
      return None
      
    except subprocess.TimeoutExpired:
      self.logger.error("Benchmark timed out")
      return None
    except Exception as e:
      self.logger.error(f"Benchmark failed: {e}")
      return None

  def run(self) -> List[Dict]:
    """Run all benchmarks and return results."""
    results = []
    work_dir = None
    
    try:
      # Setup
      work_dir = self._setup_work_dir()
      self._inject_testspeed(work_dir)
      self._copy_scenes(work_dir)
      timestamp = self._get_commit_timestamp()
      
      # Run each benchmark
      for benchmark_name in self.benchmark_names:
        benchmark = ALL_BENCHMARKS[benchmark_name]
        
        # Find scene
        scene_path = self._find_scene(work_dir, benchmark)
        if not scene_path:
          self.logger.warning(f"Scene not found for {benchmark_name}, skipping")
          continue
        
        self.logger.debug(f"Found scene at {scene_path.relative_to(work_dir)}")
        
        # Run benchmark
        result = self._run_benchmark(work_dir, benchmark, scene_path, timestamp)
        if result:
          results.append(result)
          self.logger.info(f"✓ {benchmark_name}: {result.get('run_time', 0):.2f}s")
        else:
          self.logger.warning(f"✗ {benchmark_name}: failed")
      
      return results
      
    finally:
      if self.cleanup and work_dir and work_dir.exists():
        shutil.rmtree(work_dir)
        self.logger.debug(f"Cleaned up {work_dir}")


def main():
  parser = argparse.ArgumentParser(
    description="Run MuJoCo Warp benchmarks on a specific commit",
    formatter_class=argparse.RawDescriptionHelpFormatter,
  )
  
  parser.add_argument(
    "commit",
    help="Git commit hash to benchmark",
  )
  parser.add_argument(
    "--repo",
    type=Path,
    default=Path(__file__).parent.parent,
    help="Path to mujoco_warp repository",
  )
  parser.add_argument(
    "--benchmarks",
    required=True,
    help="Comma-separated list of benchmarks to run (e.g., humanoid,aloha_pot)",
  )
  parser.add_argument(
    "--output",
    type=Path,
    help="Output file (JSONL format). If not specified, prints to stdout",
  )
  parser.add_argument(
    "--mock",
    action="store_true",
    help="Run in mock mode (nworld=1, nstep=10)",
  )
  parser.add_argument(
    "--no-copy-scenes",
    dest="copy_scenes",
    action="store_false",
    default=True,
    help="Don't copy HEAD's benchmark scenes",
  )
  parser.add_argument(
    "--work-dir",
    type=Path,
    help="Working directory for checkout (default: temporary)",
  )
  parser.add_argument(
    "--no-cleanup",
    dest="cleanup",
    action="store_false",
    default=True,
    help="Don't clean up working directory (useful for debugging)",
  )
  parser.add_argument(
    "-v", "--verbose",
    action="store_true",
    help="Verbose output",
  )
  
  args = parser.parse_args()
  
  # Setup logging
  logging.basicConfig(
    level=logging.DEBUG if args.verbose else logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
  )
  
  # Parse benchmark list
  benchmark_names = [b.strip() for b in args.benchmarks.split(",")]
  
  # Run benchmarks
  runner = CommitBenchmarkRunner(
    repo_path=args.repo,
    commit=args.commit,
    benchmarks=benchmark_names,
    mock=args.mock,
    copy_scenes=args.copy_scenes,
    work_dir=args.work_dir,
    cleanup=args.cleanup,
  )
  
  results = runner.run()
  
  # Output results
  if args.output:
    with open(args.output, "w") as f:
      for result in results:
        f.write(json.dumps(result) + "\n")
    logging.info(f"Wrote {len(results)} results to {args.output}")
  else:
    for result in results:
      print(json.dumps(result))
  
  # Exit code based on success
  sys.exit(0 if results else 1)


if __name__ == "__main__":
  main()


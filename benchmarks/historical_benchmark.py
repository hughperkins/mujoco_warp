#!/usr/bin/env python3
# Copyright 2026 The Newton Developers
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
# ==============================================================================

"""Historical benchmark runner for MuJoCo Warp.

This script runs benchmarks across the repository's commit history, handling
different benchmark infrastructure eras (test_data/, benchmark/, benchmarks/).

Usage:
  # Quick test on last 10 commits
  python historical_benchmark.py --commits=10 --mode=core --mock

  # Full core benchmarks on all commits
  python historical_benchmark.py --mode=core

  # Comprehensive run on last 100 commits
  python historical_benchmark.py --commits=100 --mode=hybrid

  # Specific commit range
  python historical_benchmark.py --start=HEAD~100 --end=HEAD --mode=core
"""

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


# Benchmark configuration with multi-era path support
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
  min_commit_count: int = 0  # Minimum commit number in history (0 = always available)


# Core benchmarks available throughout history
CORE_BENCHMARKS = [
  BenchmarkConfig(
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
  BenchmarkConfig(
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
]

# Extended benchmarks (available from certain commits onwards)
EXTENDED_BENCHMARKS = [
  BenchmarkConfig(
    name="aloha_pot",
    paths=[
      "benchmark/aloha_pot/scene.xml",
      "benchmarks/aloha_pot/scene.xml",
    ],
    nworld=8192,
    nconmax=24,
    njmax=128,
    replay="lift_pot",
    min_commit_count=770,  # Available from commit ~770 onwards
  ),
  BenchmarkConfig(
    name="cloth",
    paths=[
      "benchmark/cloth/scene.xml",
      "benchmarks/cloth/scene.xml",
    ],
    nworld=32,
    nconmax=200,
    njmax=3000,
    nstep=100,
    min_commit_count=770,
  ),
  BenchmarkConfig(
    name="franka_emika_panda",
    paths=[
      "benchmark/franka_emika_panda/scene.xml",
      "benchmarks/franka_emika_panda/scene.xml",
    ],
    nworld=32768,
    nconmax=1,
    njmax=5,
    min_commit_count=770,
  ),
  BenchmarkConfig(
    name="apptronik_apollo_flat",
    paths=[
      "benchmark/apptronik_apollo/scene_flat.xml",
      "benchmarks/apptronik_apollo/scene_flat.xml",
    ],
    nworld=8192,
    nconmax=16,
    njmax=64,
    min_commit_count=770,
  ),
]


class HistoricalBenchmarkRunner:
  """Runner for historical benchmarks across git commits."""

  def __init__(
    self,
    repo_path: Path,
    output_file: Path,
    mode: str = "core",
    mock: bool = False,
    stride: int = 1,
    resume: bool = True,
    copy_scenes: bool = True,
  ):
    self.repo_path = Path(repo_path)
    self.output_file = Path(output_file)
    self.mode = mode
    self.mock = mock
    self.stride = stride
    self.resume = resume
    self.copy_scenes = copy_scenes
    
    # Setup logging
    logging.basicConfig(
      level=logging.INFO,
      format="[%(asctime)s] %(levelname)s: %(message)s",
      datefmt="%Y-%m-%d %H:%M:%S",
    )
    self.logger = logging.getLogger(__name__)
    
    # Track completed benchmarks for resume
    self.completed: Dict[str, set] = {}  # commit -> set of benchmark names
    if resume and output_file.exists():
      self._load_completed()
    
    # Save HEAD's testspeed.py for injection
    self.head_testspeed = self.repo_path / "mujoco_warp" / "testspeed.py"
    if not self.head_testspeed.exists():
      raise FileNotFoundError(f"testspeed.py not found at {self.head_testspeed}")
    
    # Save HEAD's benchmarks directory for scene copying
    self.head_benchmarks = self.repo_path / "benchmarks"
    if not self.head_benchmarks.exists():
      self.logger.warning(f"HEAD benchmarks directory not found at {self.head_benchmarks}")
      self.copy_scenes = False

  def _load_completed(self):
    """Load already-completed benchmarks from output file."""
    self.logger.info(f"Loading completed benchmarks from {self.output_file}")
    try:
      with open(self.output_file) as f:
        for line in f:
          if line.strip():
            data = json.loads(line)
            commit = data.get("commit")
            benchmark = data.get("benchmark")
            if commit and benchmark:
              if commit not in self.completed:
                self.completed[commit] = set()
              self.completed[commit].add(benchmark)
      count = sum(len(v) for v in self.completed.values())
      self.logger.info(f"Found {count} completed benchmarks across {len(self.completed)} commits")
    except Exception as e:
      self.logger.warning(f"Failed to load completed benchmarks: {e}")

  def _get_commits(self, start: Optional[str], end: Optional[str], count: Optional[int]) -> List[str]:
    """Get list of commits to benchmark."""
    if count is not None:
      # Get last N commits
      cmd = ["git", "rev-list", "--reverse", f"HEAD~{count}..HEAD"]
    elif start and end:
      # Get commits in range
      cmd = ["git", "rev-list", "--reverse", f"{start}..{end}"]
    else:
      # Get all commits
      cmd = ["git", "rev-list", "--reverse", "HEAD"]
    
    result = subprocess.run(
      cmd,
      cwd=self.repo_path,
      capture_output=True,
      text=True,
      check=True,
    )
    commits = [line.strip() for line in result.stdout.strip().split("\n")]
    
    # Apply stride
    if self.stride > 1:
      commits = commits[::self.stride]
    
    return commits

  def _get_commit_timestamp(self, commit: str) -> str:
    """Get ISO timestamp for a commit."""
    result = subprocess.run(
      ["git", "log", "-1", "--format=%ci", commit],
      cwd=self.repo_path,
      capture_output=True,
      text=True,
      check=True,
    )
    # Convert to ISO format with timezone
    timestamp_str = result.stdout.strip()
    # Parse and reformat
    from datetime import datetime
    dt = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S %z")
    return dt.isoformat()

  def _find_scene(self, work_dir: Path, benchmark: BenchmarkConfig) -> Optional[Path]:
    """Find the benchmark scene file in the checked-out commit."""
    for path in benchmark.paths:
      full_path = work_dir / path
      if full_path.exists():
        return full_path
    return None

  def _copy_head_scenes(self, work_dir: Path):
    """Copy benchmark scenes from HEAD to the working directory."""
    if not self.copy_scenes:
      return
    
    self.logger.info("  Copying benchmark scenes from HEAD")
    
    # Ensure target directories exist
    for target_dir in ["benchmarks", "benchmark"]:
      (work_dir / target_dir).mkdir(exist_ok=True)
    
    # Get list of scene directories to copy
    scene_dirs = [
      "aloha_pot", "aloha_cloth", "aloha_sdf",
      "cloth", "franka_emika_panda",
      "apptronik_apollo", "humanoid"
    ]
    
    copied_count = 0
    for scene_dir in scene_dirs:
      src = self.head_benchmarks / scene_dir
      if not src.exists():
        continue
      
      # Copy to both possible locations (benchmarks/ and benchmark/)
      for target_base in ["benchmarks", "benchmark"]:
        dst = work_dir / target_base / scene_dir
        if dst.exists():
          # Already exists, skip
          continue
        
        try:
          shutil.copytree(src, dst)
          copied_count += 1
          self.logger.debug(f"    Copied {scene_dir} to {target_base}/")
        except Exception as e:
          self.logger.debug(f"    Failed to copy {scene_dir}: {e}")
    
    if copied_count > 0:
      self.logger.info(f"    Copied {copied_count} scene directories")

  def _get_benchmarks(self, commit_number: int) -> List[BenchmarkConfig]:
    """Get list of benchmarks to run for this commit."""
    if self.mode == "core":
      return CORE_BENCHMARKS
    elif self.mode == "extended":
      return [b for b in EXTENDED_BENCHMARKS if commit_number >= b.min_commit_count]
    elif self.mode == "hybrid":
      extended = [b for b in EXTENDED_BENCHMARKS if commit_number >= b.min_commit_count]
      return CORE_BENCHMARKS + extended
    elif self.mode == "current":
      # All current benchmarks (only works on recent commits)
      return CORE_BENCHMARKS + EXTENDED_BENCHMARKS
    else:
      raise ValueError(f"Unknown mode: {self.mode}")

  def _run_benchmark(
    self,
    work_dir: Path,
    benchmark: BenchmarkConfig,
    scene_path: Path,
    commit: str,
    timestamp: str,
  ) -> Optional[Dict]:
    """Run a single benchmark and return results."""
    self.logger.info(f"  Running benchmark: {benchmark.name}")
    
    # Override parameters for mock mode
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
    
    self.logger.info(f"    Command: UV_NO_CONFIG=1 uv run {' '.join(cmd)}")
    
    try:
      # Run with uv to handle dependencies
      result = subprocess.run(
        ["uv", "run"] + cmd,
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=600,  # 10 minute timeout
        env={**os.environ, "UV_NO_CONFIG": "1"},
      )
      
      if result.returncode != 0:
        self.logger.error(f"    Benchmark failed with return code {result.returncode}")
        self.logger.error(f"    stderr: {result.stderr[-500:]}")  # Last 500 chars
        return None
      
      # Parse JSON output (last line should be JSON)
      lines = result.stdout.strip().split("\n")
      json_line = None
      for line in reversed(lines):
        try:
          json_line = json.loads(line)
          break
        except json.JSONDecodeError:
          continue
      
      if json_line is None:
        self.logger.error("    Failed to parse JSON output")
        return None
      
      # Add metadata
      json_line["commit"] = commit
      json_line["timestamp"] = timestamp
      json_line["benchmark"] = benchmark.name
      
      return json_line
      
    except subprocess.TimeoutExpired:
      self.logger.error(f"    Benchmark timed out after 10 minutes")
      return None
    except Exception as e:
      self.logger.error(f"    Benchmark failed: {e}")
      return None

  def run(
    self,
    start: Optional[str] = None,
    end: Optional[str] = None,
    count: Optional[int] = None,
  ):
    """Run benchmarks across commit history."""
    self.logger.info("Starting historical benchmark run")
    self.logger.info(f"  Repo: {self.repo_path}")
    self.logger.info(f"  Output: {self.output_file}")
    self.logger.info(f"  Mode: {self.mode}")
    self.logger.info(f"  Mock: {self.mock}")
    self.logger.info(f"  Stride: {self.stride}")
    self.logger.info(f"  Copy scenes: {self.copy_scenes}")
    
    # Get commits to process
    commits = self._get_commits(start, end, count)
    self.logger.info(f"Found {len(commits)} commits to process")
    
    # Create output directory
    self.output_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Open output file in append mode
    with open(self.output_file, "a") as outfile:
      # Process each commit
      for i, commit in enumerate(commits):
        self.logger.info(f"\n[{i+1}/{len(commits)}] Processing commit {commit}")
        
        # Check if already in completed set
        if self.resume and commit in self.completed:
          benchmarks = self._get_benchmarks(i)
          completed_names = self.completed[commit]
          remaining = [b for b in benchmarks if b.name not in completed_names]
          if not remaining:
            self.logger.info(f"  Skipping (all benchmarks completed)")
            continue
          self.logger.info(f"  Resuming ({len(remaining)} benchmarks remaining)")
          benchmarks = remaining
        else:
          benchmarks = self._get_benchmarks(i)
        
        # Create temporary work directory
        with tempfile.TemporaryDirectory() as work_dir_str:
          work_dir = Path(work_dir_str)
          
          # Clone repo to work directory
          self.logger.info(f"  Cloning to temporary directory")
          subprocess.run(
            ["git", "clone", str(self.repo_path), str(work_dir)],
            capture_output=True,
            check=True,
          )
          
          # Checkout commit
          self.logger.info(f"  Checking out commit")
          subprocess.run(
            ["git", "checkout", "--force", commit],
            cwd=work_dir,
            capture_output=True,
            check=True,
          )
          
          # Copy HEAD's testspeed.py
          testspeed_dest = work_dir / "mujoco_warp" / "testspeed.py"
          if testspeed_dest.parent.exists():
            shutil.copy(self.head_testspeed, testspeed_dest)
          
          # Copy HEAD's benchmark scenes if enabled
          self._copy_head_scenes(work_dir)
          
          # Get commit timestamp
          timestamp = self._get_commit_timestamp(commit)
          
          # Run benchmarks
          for benchmark in benchmarks:
            # Find scene file
            scene_path = self._find_scene(work_dir, benchmark)
            if scene_path is None:
              self.logger.warning(f"  Benchmark {benchmark.name}: scene not found, skipping")
              continue
            
            self.logger.info(f"  Found scene at: {scene_path.relative_to(work_dir)}")
            
            # Run benchmark
            result = self._run_benchmark(work_dir, benchmark, scene_path, commit, timestamp)
            
            if result:
              # Write result
              outfile.write(json.dumps(result) + "\n")
              outfile.flush()
              self.logger.info(f"    ✓ Completed in {result.get('run_time', 0):.2f}s")
              
              # Track completion
              if commit not in self.completed:
                self.completed[commit] = set()
              self.completed[commit].add(benchmark.name)
            else:
              self.logger.warning(f"    ✗ Failed")
    
    self.logger.info("\n" + "="*80)
    self.logger.info("Historical benchmark run completed!")
    self.logger.info(f"Results written to: {self.output_file}")


def main():
  parser = argparse.ArgumentParser(
    description="Run MuJoCo Warp benchmarks across git history",
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
Examples:
  # Quick test on last 10 commits
  python historical_benchmark.py --commits=10 --mode=core --mock

  # Full core benchmarks on all commits
  python historical_benchmark.py --mode=core --output=results/full_core.jsonl

  # Comprehensive run on last 100 commits
  python historical_benchmark.py --commits=100 --mode=hybrid

  # Specific commit range
  python historical_benchmark.py --start=HEAD~100 --end=HEAD --mode=core
    """,
  )
  
  parser.add_argument(
    "--repo",
    type=Path,
    default=Path(__file__).parent.parent,
    help="Path to mujoco_warp repository (default: parent of this script)",
  )
  parser.add_argument(
    "--output",
    type=Path,
    default=Path("historical_benchmarks.jsonl"),
    help="Output file path (default: historical_benchmarks.jsonl)",
  )
  parser.add_argument(
    "--mode",
    choices=["core", "extended", "hybrid", "current"],
    default="core",
    help="Benchmark mode: core (always available), extended (when available), hybrid (both), current (all current benchmarks)",
  )
  parser.add_argument(
    "--commits",
    type=int,
    help="Number of recent commits to process (e.g., 100 for last 100 commits)",
  )
  parser.add_argument(
    "--start",
    help="Start commit (e.g., HEAD~100)",
  )
  parser.add_argument(
    "--end",
    default="HEAD",
    help="End commit (default: HEAD)",
  )
  parser.add_argument(
    "--stride",
    type=int,
    default=1,
    help="Process every Nth commit (default: 1, use 10 for quick scan)",
  )
  parser.add_argument(
    "--mock",
    action="store_true",
    help="Run in mock mode (nworld=1, nstep=10) for quick testing",
  )
  parser.add_argument(
    "--no-resume",
    dest="resume",
    action="store_false",
    help="Don't resume from existing output file (start fresh)",
  )
  parser.add_argument(
    "--no-copy-scenes",
    dest="copy_scenes",
    action="store_false",
    default=True,
    help="Don't copy HEAD's benchmark scenes to older commits (default: copy scenes)",
  )
  
  args = parser.parse_args()
  
  # Validation
  if args.commits and (args.start or (args.end and args.end != "HEAD")):
    parser.error("--commits cannot be used with --start/--end")
  
  # Run benchmarks
  runner = HistoricalBenchmarkRunner(
    repo_path=args.repo,
    output_file=args.output,
    mode=args.mode,
    mock=args.mock,
    stride=args.stride,
    resume=args.resume,
    copy_scenes=args.copy_scenes,
  )
  
  runner.run(start=args.start, end=args.end, count=args.commits)


if __name__ == "__main__":
  main()


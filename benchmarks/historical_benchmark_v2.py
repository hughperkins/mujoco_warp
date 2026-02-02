#!/usr/bin/env python3
"""Historical benchmark orchestrator for MuJoCo Warp.

This script iterates over commits and calls benchmark_commit.py for each one.

Usage:
  # Quick test on last 10 commits
  python historical_benchmark.py --commits=10 --benchmarks=humanoid,three_humanoids --mock

  # Full scan with stride
  python historical_benchmark.py --benchmarks=humanoid,three_humanoids --stride=10

  # Specific commit range
  python historical_benchmark.py --start=HEAD~100 --end=HEAD --benchmarks=humanoid
"""

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

# Import the single-commit runner
from benchmark_commit import CommitBenchmarkRunner, ALL_BENCHMARKS


class HistoricalBenchmarkOrchestrator:
  """Orchestrates running benchmarks across many commits."""

  def __init__(
    self,
    repo_path: Path,
    output_file: Path,
    benchmarks: List[str],
    mock: bool = False,
    stride: int = 1,
    resume: bool = True,
    copy_scenes: bool = True,
  ):
    self.repo_path = Path(repo_path).absolute()
    self.output_file = Path(output_file)
    self.benchmarks = benchmarks
    self.mock = mock
    self.stride = stride
    self.resume = resume
    self.copy_scenes = copy_scenes
    
    # Setup logging
    self.logger = logging.getLogger(__name__)
    
    # Validate benchmarks
    for name in benchmarks:
      if name not in ALL_BENCHMARKS:
        raise ValueError(f"Unknown benchmark: {name}. Available: {list(ALL_BENCHMARKS.keys())}")
    
    # Track completed benchmarks for resume
    self.completed: Dict[str, Set[str]] = {}  # commit -> set of benchmark names
    if resume and output_file.exists():
      self._load_completed()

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

  def _get_commits(
    self,
    start: Optional[str],
    end: Optional[str],
    count: Optional[int],
  ) -> List[str]:
    """Get list of commits to benchmark."""
    if count is not None:
      cmd = ["git", "rev-list", "--reverse", f"HEAD~{count}..HEAD"]
    elif start and end:
      cmd = ["git", "rev-list", "--reverse", f"{start}..{end}"]
    else:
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

  def _get_remaining_benchmarks(self, commit: str) -> List[str]:
    """Get list of benchmarks still needed for this commit."""
    if not self.resume or commit not in self.completed:
      return self.benchmarks
    
    completed = self.completed[commit]
    return [b for b in self.benchmarks if b not in completed]

  def run(
    self,
    start: Optional[str] = None,
    end: Optional[str] = None,
    count: Optional[int] = None,
  ):
    """Run benchmarks across commit history."""
    self.logger.info("="*80)
    self.logger.info("Historical Benchmark Orchestrator")
    self.logger.info("="*80)
    self.logger.info(f"Repo: {self.repo_path}")
    self.logger.info(f"Output: {self.output_file}")
    self.logger.info(f"Benchmarks: {', '.join(self.benchmarks)}")
    self.logger.info(f"Mock: {self.mock}")
    self.logger.info(f"Stride: {self.stride}")
    self.logger.info(f"Copy scenes: {self.copy_scenes}")
    self.logger.info(f"Resume: {self.resume}")
    
    # Get commits
    commits = self._get_commits(start, end, count)
    self.logger.info(f"Found {len(commits)} commits to process")
    self.logger.info("="*80)
    
    # Create output directory
    self.output_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Process each commit
    total_results = 0
    with open(self.output_file, "a") as outfile:
      for i, commit in enumerate(commits, 1):
        # Check what benchmarks are needed
        remaining = self._get_remaining_benchmarks(commit)
        if not remaining:
          self.logger.info(f"[{i}/{len(commits)}] {commit[:7]}: ✓ All benchmarks completed (skipping)")
          continue
        
        self.logger.info(f"[{i}/{len(commits)}] {commit[:7]}: Running {len(remaining)} benchmarks...")
        
        # Run benchmarks for this commit
        try:
          runner = CommitBenchmarkRunner(
            repo_path=self.repo_path,
            commit=commit,
            benchmarks=remaining,
            mock=self.mock,
            copy_scenes=self.copy_scenes,
            work_dir=None,
            cleanup=True,
          )
          
          results = runner.run()
          
          # Write results
          for result in results:
            outfile.write(json.dumps(result) + "\n")
            outfile.flush()
            total_results += 1
            
            # Track completion
            if commit not in self.completed:
              self.completed[commit] = set()
            self.completed[commit].add(result["benchmark"])
          
          self.logger.info(f"  → Completed {len(results)}/{len(remaining)} benchmarks")
          
        except Exception as e:
          self.logger.error(f"  → Failed: {e}")
          continue
    
    self.logger.info("="*80)
    self.logger.info(f"Orchestration complete!")
    self.logger.info(f"Total results written: {total_results}")
    self.logger.info(f"Output: {self.output_file}")
    self.logger.info("="*80)


def main():
  parser = argparse.ArgumentParser(
    description="Orchestrate MuJoCo Warp benchmarks across git history",
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
Examples:
  # Quick test
  python historical_benchmark.py --commits=10 --benchmarks=humanoid --mock

  # Core benchmarks with stride
  python historical_benchmark.py --benchmarks=humanoid,three_humanoids --stride=10

  # Specific range
  python historical_benchmark.py --start=HEAD~100 --end=HEAD --benchmarks=humanoid
    """,
  )
  
  parser.add_argument(
    "--repo",
    type=Path,
    default=Path(__file__).parent.parent,
    help="Path to mujoco_warp repository",
  )
  parser.add_argument(
    "--output",
    type=Path,
    default=Path("historical_benchmarks.jsonl"),
    help="Output file path",
  )
  parser.add_argument(
    "--benchmarks",
    required=True,
    help="Comma-separated list of benchmarks (e.g., humanoid,aloha_pot,cloth)",
  )
  parser.add_argument(
    "--commits",
    type=int,
    help="Number of recent commits to process",
  )
  parser.add_argument(
    "--start",
    help="Start commit (e.g., HEAD~100)",
  )
  parser.add_argument(
    "--end",
    default="HEAD",
    help="End commit",
  )
  parser.add_argument(
    "--stride",
    type=int,
    default=1,
    help="Process every Nth commit",
  )
  parser.add_argument(
    "--mock",
    action="store_true",
    help="Run in mock mode (nworld=1, nstep=10)",
  )
  parser.add_argument(
    "--no-resume",
    dest="resume",
    action="store_false",
    help="Don't resume from existing output",
  )
  parser.add_argument(
    "--no-copy-scenes",
    dest="copy_scenes",
    action="store_false",
    default=True,
    help="Don't copy HEAD's benchmark scenes",
  )
  parser.add_argument(
    "-v", "--verbose",
    action="store_true",
    help="Verbose output",
  )
  
  args = parser.parse_args()
  
  # Validation
  if args.commits and (args.start or (args.end and args.end != "HEAD")):
    parser.error("--commits cannot be used with --start/--end")
  
  # Setup logging
  logging.basicConfig(
    level=logging.DEBUG if args.verbose else logging.INFO,
    format="[%(asctime)s] %(message)s",
    datefmt="%H:%M:%S",
  )
  
  # Parse benchmarks
  benchmarks = [b.strip() for b in args.benchmarks.split(",")]
  
  # Run orchestrator
  orchestrator = HistoricalBenchmarkOrchestrator(
    repo_path=args.repo,
    output_file=args.output,
    benchmarks=benchmarks,
    mock=args.mock,
    stride=args.stride,
    resume=args.resume,
    copy_scenes=args.copy_scenes,
  )
  
  orchestrator.run(start=args.start, end=args.end, count=args.commits)


if __name__ == "__main__":
  main()


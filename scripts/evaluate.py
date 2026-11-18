"""Run the unchanged official evaluator from a portable source checkout."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--algorithm', default='algorithm.py')
    parser.add_argument('--suite', default='data/practice')
    args = parser.parse_args()
    algorithm = (ROOT / args.algorithm).resolve()
    suite = (ROOT / args.suite).resolve()
    if not algorithm.is_file() or not suite.is_dir():
        parser.error('Policy or scenario directory does not exist.')
    output = ROOT / 'results' / ('run_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    output.mkdir(parents=True, exist_ok=False)
    source = algorithm.read_bytes()
    snapshot = output / 'algorithm.py'
    snapshot.write_bytes(source)
    from handover_bench.config import Config
    from dataclasses import asdict
    metadata = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'algorithm': str(algorithm), 'python': sys.version,
        'policy_sha256': hashlib.sha256(source).hexdigest(),
        'config': asdict(Config()), 'suite': str(suite),
        'scenario_clock_note': 'Official scenario replay spacing determines delta_t_ms.',
        'random_seed': None, 'runtime_randomness': 'Packaged SafeHold service-budget policy is deterministic.',
        'data_use': 'Previously observed public development data; not fresh validation.',
    }
    meta_path = output / 'run_metadata.json'
    meta_path.write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print('Output:', output, flush=True)
    completed = subprocess.run([
        sys.executable, '-m', 'handover_bench.cli', 'evaluate',
        '--algorithm', str(snapshot), '--suite', str(suite), '--output', str(output),
    ], cwd=ROOT, check=False)
    result_file = output / 'results.json'
    if result_file.is_file():
        result = json.loads(result_file.read_text(encoding='utf-8'))
        metadata.update(status=result['status'], scenario_ids=result['scenario_ids'],
                        score=result['student']['score']['score'],
                        source_unchanged_during_run=source == algorithm.read_bytes())
        meta_path.write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    if completed.returncode:
        raise SystemExit(completed.returncode)
    print('Dashboard:', output / 'dashboard.html', flush=True)


if __name__ == '__main__':
    main()

"""Compare the Moon and Ocean residents offline with a local upstream Berry runtime.

Each minified upload runs in its own Node process. A matching heap probe before
load, after initialization and after drawing excludes the shared test harness.
The resulting deltas are comparisons, never authorization for a panel install.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

from ocean_memory_profile import RUNTIME_SHA256, RUNTIME_URL, RUNNER
from script_swap import INSTALL_BLOCK_RATIO, required_block
from weather.minify_ax import minify

ROOT = Path(__file__).resolve().parent
MOON = ROOT / 'weather/moon-panel-v3.0.ax'
OCEAN = ROOT / 'ocean-v4.0.ax'
FRAMES = 5000
PROBE = 'gc.collect() print("HEAP",gc.allocated())'
# Keep counters in the harness. Only calls inside draw() count, including a
# complete line as one invocation, regardless of length or clipping.
SETUP = (
    'import gc var ms=0 var p=nil var code=nil var calls=0 '
    'def now_ms() return ms end def epoch_ms() return 1793066400000+ms end '
    'def year() return 2026 end def minute() return int(ms/60000) end '
    'def clear() calls+=1 end def pixel(x,y,c) calls+=1 end '
    'def line(x,y,x1,y1,c) calls+=1 end def text(x,y,s,c) calls+=1 end '
    'def text_ink_width(s) return size(s)*4 end '
    'class Shared def get(k) '
    'if k=="nowplaying.pace" return "m" end '
    'if k=="sunset.phase" return hour()==12?"day":"night" end end '
    'def age(k) return 5 end end var shared=Shared()'
)
WARM = (
    'def warm(n) var frames=0,total=0,peak=0 '
    'var eligible=p.should_show(),visit=p.duration() p.on_show() '
    'while frames<n ms+=40 calls=0 p.draw() total+=calls '
    'if calls>peak peak=calls end frames+=1 '
    'if frames%25==0 p.loop() end end p.should_show() '
    'print("DRAWS",frames,total,peak,eligible,visit) end'
)


def inputs(source: str, hour: int) -> list[str]:
    """Chunk only the REPL input. Berry compiles the exact minified payload."""
    return [
        f'def hour() return {hour} end ' + SETUP, WARM, PROBE, 'code=""',
        *['code=code+' + json.dumps(source[i:i+120]) for i in range(0, len(source), 120)],
        'p=compile(code)() code=nil', PROBE, f'warm({FRAMES})', PROBE,
    ]


def measurements(run: subprocess.CompletedProcess, name: str) -> dict:
    # The REPL can report a Berry exception and still exit successfully.
    transcript = run.stdout + run.stderr
    heaps = [int(value) for value in re.findall(r'\bHEAP (\d+)', transcript)]
    stats = re.findall(r'\bDRAWS (\d+) (\d+) (\d+) true (\d+)', transcript)
    if (run.returncode or re.search(r'\b\w+_error:', transcript)
            or len(heaps) != 3 or len(stats) != 1 or int(stats[0][0]) != FRAMES):
        raise RuntimeError(f'Incomplete Berry run for {name}\n{transcript[-1200:]}')
    baseline, fresh, warm = heaps
    frames, total, peak, visit = map(int, stats[0])
    return {'fresh_bytes': fresh - baseline, 'warm_bytes': warm - baseline,
            'draw_calls_total': total, 'draw_calls_peak': peak,
            'draw_calls_mean': round(total / frames, 3), 'visit_ms': visit}


def profile(runtime: Path, output: Path, *, node: str = 'node',
            moon: Path = MOON, ocean: Path = OCEAN) -> dict:
    upstream = runtime.read_bytes()
    if sha256(upstream).hexdigest() != RUNTIME_SHA256:
        raise ValueError('Runtime does not match the reviewed official upstream build')
    results = {}
    with tempfile.TemporaryDirectory(prefix='resident-profile-') as directory:
        scratch = Path(directory)
        runner, berry, data = (scratch / name for name in ('run.cjs', 'berry.js', 'input.json'))
        runner.write_text(RUNNER, encoding='utf-8')
        berry.write_bytes(upstream)
        for scene, hour, baseline, candidate in (
            ('moon', 22, ROOT / 'weather/moon-panel-v2.7.1.ax', moon),
            ('ocean', 12, ROOT / 'ocean-v3.5.1.ax', ocean),
        ):
            pair = results[scene] = {}
            for label, path in [('baseline', baseline), ('candidate', candidate)]:
                raw = path.read_bytes()
                source = minify(raw.decode('utf-8'))
                body = source.encode('utf-8')
                data.write_text(json.dumps(inputs(source, hour)), encoding='utf-8')
                run = subprocess.run([node, str(runner), str(berry), str(data)], cwd=scratch,
                                     capture_output=True, text=True, timeout=60)
                pair[label] = {
                    'source': path.name, 'raw_bytes': len(raw), 'minified_bytes': len(body),
                    'minified_sha256': sha256(body).hexdigest(),
                    'upload_floor_bytes': required_block(len(body)),
                    **measurements(run, path.name),
                }
            pair['candidate_minus_baseline'] = {
                key: round(pair['candidate'][key] - value, 3)
                for key, value in pair['baseline'].items() if isinstance(value, (int, float))
            }
    report = {
        'runtime_source': RUNTIME_URL, 'runtime_sha256': RUNTIME_SHA256,
        'node_version': subprocess.check_output([node, '--version'], text=True).strip(),
        'panel_requests': 0, 'not_device_budget_evidence': True,
        'upload_block_ratio': INSTALL_BLOCK_RATIO, 'frames_per_run': FRAMES,
        'fixture': 'Moon at 22h and Ocean at noon with fresh shared phase and pace m. '
                   'Continuous 40 ms draws beyond visit duration, loop every second. '
                   'Counts clear, pixel, line and text. Text width assumed 4 px per character.',
        'boundaries': 'Per-resident GC deltas in separate upstream VMs. ESP32 allocator, '
                      'precision and IRAM differ. Device memory, upload feasibility, display '
                      'and frame rate need separate hardware verification.',
        'results': results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--moon', type=Path, default=MOON)
    parser.add_argument('--ocean', type=Path, default=OCEAN)
    parser.add_argument('--node', default='node')
    print(json.dumps(profile(**vars(parser.parse_args())), indent=2))

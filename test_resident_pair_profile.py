"""Offline coverage. Neither the optional JS runtime nor Node is needed here."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import CompletedProcess

import pytest

import resident_pair_profile as pair
from weather.minify_ax import minify


def test_unrecognized_runtime_never_starts_node(tmp_path, monkeypatch):
    js = tmp_path / 'unknown.js'
    js.write_bytes(b'unreviewed')
    monkeypatch.setattr(pair.subprocess, 'run', lambda *a, **kw: pytest.fail('ran Node'))
    with pytest.raises(ValueError, match='Runtime'):
        pair.profile(js, tmp_path / 'report.json')
    assert not (tmp_path / 'report.json').exists()


def test_minified_uploads_and_isolated_probes(tmp_path, monkeypatch):
    js, report = tmp_path / 'berry.js', tmp_path / 'profile.json'
    js.write_bytes(b'local test fixture')
    monkeypatch.setattr(pair, 'RUNTIME_SHA256', sha256(js.read_bytes()).hexdigest())
    payloads = []

    def simulate_node(args, **kwargs):
        assert Path(args[2]).read_bytes() == js.read_bytes()
        lines = json.loads(Path(args[3]).read_text(encoding='utf-8'))
        assert lines.count(pair.PROBE) == 3
        assert 'shared=Shared()' in lines[0]
        prefix = 'code=code+'
        source = ''.join(json.loads(s[len(prefix):]) for s in lines if s.startswith(prefix))
        payloads.append(source.encode())
        # Each process has a different starting heap.
        heap = 5000 * len(payloads)
        fresh = heap + len(payloads) * 100
        transcript = (f'HEAP {heap}\nHEAP {fresh}\nDRAWS {pair.FRAMES} {pair.FRAMES*3} '
                      f'7 true 11000\nHEAP {fresh+20}\n')
        return CompletedProcess(args, 0, transcript, '')

    monkeypatch.setattr(pair.subprocess, 'run', simulate_node)
    monkeypatch.setattr(pair.subprocess, 'check_output', lambda *a, **kw: 'v1\n')
    result = pair.profile(js, report)
    assert json.loads(report.read_text(encoding='utf-8')) == result
    assert result['not_device_budget_evidence'] and result['panel_requests'] == 0
    assert len(payloads) == 4
    for index, (scene, path) in enumerate([('moon', pair.MOON), ('ocean', pair.OCEAN)]):
        measurements = result['results'][scene]
        candidate = measurements['candidate']
        body = minify(path.read_text(encoding='utf-8')).encode()
        assert payloads[2*index+1] == body
        assert candidate['raw_bytes'] == len(path.read_bytes())
        assert candidate['minified_bytes'] == len(body)
        assert candidate['minified_sha256'] == sha256(body).hexdigest()
        assert candidate['upload_floor_bytes'] == (7*len(body)+1)//2
        assert candidate['fresh_bytes'] == 200 * (index+1)
        assert candidate['warm_bytes'] == candidate['fresh_bytes'] + 20
        assert candidate['draw_calls_mean'] == 3 and candidate['draw_calls_peak'] == 7
        assert measurements['candidate_minus_baseline']['warm_bytes'] == 100


@pytest.mark.parametrize('frames,stderr', [(pair.FRAMES-1, ''), (pair.FRAMES, 'type_error: nil')])
def test_incomplete_or_failed_berry_run_rejected_even_on_zero_exit(frames, stderr):
    text = f'HEAP 50\nHEAP 70\nDRAWS {frames} 40000 17 true 11000\nHEAP 80\n'
    with pytest.raises(RuntimeError, match='broken.ax'):
        pair.measurements(CompletedProcess([], 0, text, stderr), 'broken.ax')

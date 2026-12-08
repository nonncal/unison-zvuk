"""Measure audible sync between two devices from one microphone recording.

Workflow (see docs/SYNC-BENCHMARK.md, "Акустический замер"):

1. ``clicks`` writes a click track (120 BPM by default) to upload into a room.
2. Both devices play it in the same room. One microphone records both; put device A closer
   so its clicks are louder; the louder click of every pair is attributed to A.
3. ``analyze`` finds the click pairs and reports the offset B − A per beat: p50, p95, max,
   drift over time and the share of beats where only one click was heard.

``selftest`` mixes two synthetic tracks with a known offset and drift, then checks that
``analyze`` recovers them. It needs no devices.

Only the standard library is used, so the script runs anywhere ``uv run`` works.
"""

import argparse
import array
import json
import math
import random
import statistics
import sys
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CLICK_HZ = 2000.0
CLICK_MS = 3.0


def write_wav(path: Path, samples: array.array[int], rate: int) -> None:
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(samples.tobytes())


def read_wav(path: Path) -> tuple[array.array[int], int]:
    with wave.open(str(path), "rb") as source:
        if source.getsampwidth() != 2:
            raise SystemExit("Need 16-bit PCM WAV: ffmpeg -i in.m4a -ac 1 -ar 48000 out.wav")
        rate, channels = source.getframerate(), source.getnchannels()
        raw = array.array("h", source.readframes(source.getnframes()))
    if sys.byteorder == "big":
        raw.byteswap()
    if channels > 1:
        raw = array.array("h", raw[::channels])
    return raw, rate


def click_track(seconds: int, bpm: int, rate: int, lead_in: float = 2.0) -> array.array[int]:
    """Short 2 kHz bursts with a sharp attack: easy to find in a room recording."""
    total = int(seconds * rate)
    out = array.array("h", bytes(2 * total))
    length = int(rate * CLICK_MS / 1000)
    burst = [
        int(26000 * math.sin(2 * math.pi * CLICK_HZ * i / rate) * (1 - i / length))
        for i in range(length)
    ]
    period = 60.0 / bpm
    t = lead_in
    while t < seconds - 0.1:
        start = int(t * rate)
        for i, value in enumerate(burst):
            if start + i < total:
                out[start + i] = value
        t += period
    return out


@dataclass
class Onset:
    time: float
    peak: int


def onsets(samples: array.array[int], rate: int, refractory_ms: float = 4.0) -> list[Onset]:
    """Rising crossings of an adaptive threshold; peak amplitude measured just after."""
    step = max(1, rate // 2000)
    sample = [abs(samples[i]) for i in range(0, len(samples), step)]
    noise = statistics.median(sample) if sample else 0
    loud = sorted(sample)[int(len(sample) * 0.999)] if sample else 0
    threshold = max(noise * 6, loud * 0.15, 300)
    refractory = int(rate * refractory_ms / 1000)
    window = int(rate * 0.002)
    found: list[Onset] = []
    i, n = 0, len(samples)
    while i < n:
        if abs(samples[i]) >= threshold:
            peak = max(abs(v) for v in samples[i : i + window])
            found.append(Onset(i / rate, peak))
            i += refractory
            continue
        i += 1
    return found


def analyze(
    path: Path, bpm: int, max_offset_ms: float, refractory_ms: float = 4.0
) -> dict[str, Any]:
    samples, rate = read_wav(path)
    found = onsets(samples, rate, refractory_ms)
    period = 60.0 / bpm
    if max_offset_ms * 2 >= period * 1000:
        raise SystemExit("--max-offset-ms must be below half the beat period")
    pairs: list[tuple[float, float]] = []
    single = 0
    i = 0
    while i < len(found):
        group = [found[i]]
        j = i + 1
        while j < len(found) and found[j].time - found[i].time <= max_offset_ms / 1000:
            group.append(found[j])
            j += 1
        if len(group) == 1:
            single += 1
        else:
            louder = max(group, key=lambda o: o.peak)
            other = max((o for o in group if o is not louder), key=lambda o: o.peak)
            pairs.append((louder.time, (other.time - louder.time) * 1000))
        i = j
    offsets = [offset for _, offset in pairs]
    result: dict[str, Any] = {
        "file": path.name,
        "sampleRate": rate,
        "durationSeconds": round(len(samples) / rate, 1),
        "onsets": len(found),
        "pairs": len(pairs),
        "singleClicks": single,
        "note": (
            "offset = device B − device A, A is the louder device; single clicks mean "
            "the devices were closer than the click length (≈3 ms) or one was not heard"
        ),
    }
    if offsets:
        ordered = sorted(abs(x) for x in offsets)
        result.update(
            {
                "offsetMs": {
                    "p50": round(statistics.median(offsets), 1),
                    "absP50": round(statistics.median(ordered), 1),
                    "absP95": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 1),
                    "absMax": round(ordered[-1], 1),
                },
                "driftMsPerMinute": round(slope(pairs) * 60, 2) if len(pairs) > 2 else None,
                "series": [
                    {"t": round(t, 2), "offsetMs": round(offset, 1)} for t, offset in pairs[::10]
                ],
            }
        )
    return result


def slope(points: list[tuple[float, float]]) -> float:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / den if den else 0.0


def selftest(work: Path) -> None:
    rate, seconds, bpm = 48000, 60, 120
    base = click_track(seconds, bpm, rate)
    offset_ms, drift_ms_per_min = 37.0, 6.0
    rng = random.Random(7)
    mixed = array.array("h", bytes(2 * len(base)))
    period = 60.0 / bpm
    for i in range(len(base)):
        t = i / rate
        shift = (offset_ms + drift_ms_per_min * t / 60) / 1000
        j = int((t - shift) * rate)
        b = base[j] if 0 <= j < len(base) else 0
        value = 0.9 * base[i] + 0.45 * b + rng.gauss(0, 120)
        mixed[i] = max(-32768, min(32767, int(value)))
    path = work / "selftest.wav"
    write_wav(path, mixed, rate)
    report = analyze(path, bpm, max_offset_ms=period * 1000 / 2 - 10)
    expected_mid = offset_ms + drift_ms_per_min * seconds / 2 / 60
    got = report["offsetMs"]["p50"]
    drift = report["driftMsPerMinute"]
    print(json.dumps({k: v for k, v in report.items() if k != "series"}, indent=2))
    assert abs(got - expected_mid) < 2.0, (got, expected_mid)
    assert drift is not None and abs(drift - drift_ms_per_min) < 1.0, drift
    assert report["pairs"] >= (seconds - 3) * bpm / 60 - 2, report["pairs"]
    print(f"selftest ok: offset p50 {got} ms (expected {expected_mid}), drift {drift} ms/min")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    clicks = sub.add_parser("clicks", help="write a click track WAV to upload into a room")
    clicks.add_argument("--out", type=Path, required=True)
    clicks.add_argument("--seconds", type=int, default=600)
    clicks.add_argument("--bpm", type=int, default=120)
    clicks.add_argument("--rate", type=int, default=32000, help="32 kHz keeps 10 min under 50 MiB")
    measure = sub.add_parser("analyze", help="measure offsets in a microphone recording")
    measure.add_argument("recording", type=Path)
    measure.add_argument("--bpm", type=int, default=120)
    measure.add_argument("--max-offset-ms", type=float, default=240.0)
    measure.add_argument(
        "--refractory-ms", type=float, default=4.0, help="raise it if room echo adds false clicks"
    )
    measure.add_argument("--report", type=Path)
    check = sub.add_parser("selftest", help="verify the analyzer on a synthetic recording")
    check.add_argument("--work", type=Path, default=Path("."))
    args = parser.parse_args()
    if args.command == "clicks":
        write_wav(args.out, click_track(args.seconds, args.bpm, args.rate), args.rate)
        print(f"wrote {args.out} ({args.seconds} s, {args.bpm} BPM)")
    elif args.command == "analyze":
        report = analyze(args.recording, args.bpm, args.max_offset_ms, args.refractory_ms)
        text = json.dumps(report, ensure_ascii=False, indent=2)
        if args.report:
            args.report.write_text(text + "\n")
        print(text)
    else:
        selftest(args.work)


if __name__ == "__main__":
    main()

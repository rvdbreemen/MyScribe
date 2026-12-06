"""Opt-in benchmark of local speech models on a shared WAV/reference corpus."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import wave


def tokens(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*",
                      unicodedata.normalize("NFC", text).casefold().replace("’", "'"))


def word_errors(reference, hypothesis):
    """Levenshtein counts; ties prefer substitution, deletion, then insertion."""
    ref, hyp = tokens(reference), tokens(hypothesis)
    row = [(i, 0, 0, i) for i in range(len(hyp) + 1)]
    for i, a in enumerate(ref, 1):
        next_row = [(i, 0, i, 0)]
        for j, b in enumerate(hyp, 1):
            cost, sub, delete, insert = row[j - 1]
            if a == b:
                next_row.append(row[j - 1])
                continue
            dc, ds, dd, di = row[j]
            ic, ins, ide, ii = next_row[-1]
            next_row.append(min(
                (cost + 1, sub + 1, delete, insert),
                (dc + 1, ds, dd + 1, di),
                (ic + 1, ins, ide, ii + 1),
                key=lambda x: x[0],
            ))
        row = next_row
    _, sub, delete, insert = row[-1]
    return dict(words=len(ref), substitutions=sub, deletions=delete, insertions=insert)


def diarization_errors(reference, hypothesis, duration):
    """Exact interval DER, overlap included, no collar; labels mapped per clip."""
    def validate(items, *, clip_to_audio=False):
        turns = []
        for item in items:
            start, end = float(item["start"]), float(item["end"])
            if not (math.isfinite(start) and math.isfinite(end) and start < end):
                raise ValueError(f"invalid speaker interval: {start:g}–{end:g}s")
            if clip_to_audio:
                # A diarizer can emit turns extending into model padding at EOF.
                start, end = max(0., start), min(duration, end)
                if start >= end:
                    continue
            elif not (0 <= start < min(end, duration) and end <= duration + 0.001):
                raise ValueError(f"invalid speaker interval: {start:g}–{end:g}s")
            if item["speaker"] is None or str(item["speaker"]) == "":
                raise ValueError("speaker label must be nonempty")
            turns.append((start, min(end, duration), str(item["speaker"])))
        return turns

    ref, hyp = validate(reference), validate(hypothesis, clip_to_audio=True)
    rlabels = sorted({s for _, _, s in ref})
    hlabels = sorted({s for _, _, s in hyp})
    if min(len(rlabels), len(hlabels)) > 12:
        raise ValueError("DER scorer supports up to 12 speakers on the smaller side")
    events = defaultdict(list)
    for side, turns in enumerate((ref, hyp)):
        for start, end, speaker in turns:
            events[start].append((side, speaker, 1))
            events[end].append((side, speaker, -1))
    bounds = sorted(events)
    active = (Counter(), Counter())
    overlap = {}
    totals = dict(speaker_seconds=0., missed_seconds=0., false_alarm_seconds=0.,
                  confusion_seconds=0.)
    for a, b in zip(bounds, bounds[1:]):
        for side, speaker, change in events[a]:
            active[side][speaker] += change
            if not active[side][speaker]:
                del active[side][speaker]
        r, h = active
        dt = b - a
        totals["speaker_seconds"] += len(r) * dt
        totals["missed_seconds"] += max(0, len(r) - len(h)) * dt
        totals["false_alarm_seconds"] += max(0, len(h) - len(r)) * dt
        totals["confusion_seconds"] += min(len(r), len(h)) * dt
        for x in r:
            for y in h:
                overlap[x, y] = overlap.get((x, y), 0.) + dt

    # Iterate over the larger side, use a subset mask only for the smaller side.
    # An unmatched speaker is allowed; labels are never compared by name.
    states = {0: 0.}
    flip = len(rlabels) < len(hlabels)
    big, small = (hlabels, rlabels) if flip else (rlabels, hlabels)
    for x in big:
        nxt = states.copy()
        for mask, score in states.items():
            for i, y in enumerate(small):
                bit = 1 << i
                weight = overlap.get((y, x) if flip else (x, y), 0.)
                if weight and not mask & bit:
                    key = mask | bit
                    nxt[key] = max(nxt.get(key, 0.), score + weight)
        states = nxt
    totals["confusion_seconds"] = max(0., totals["confusion_seconds"] - max(states.values()))
    return totals


class VramSample:
    """Optional GPU-wide nvidia-smi samples; includes other processes."""

    def __init__(self, gpu):
        self.gpu, self.samples = gpu, []
        self.stop = threading.Event()

    def sample(self):
        while not self.stop.is_set():
            try:
                result = subprocess.run(
                    ["nvidia-smi", "-i", self.gpu, "--query-gpu=memory.used",
                     "--format=csv,noheader,nounits"],
                    check=True, capture_output=True, text=True, timeout=2,
                )
                self.samples.append(int(result.stdout.strip()))
            except (OSError, ValueError, subprocess.SubprocessError):
                return
            self.stop.wait(0.2)

    def __enter__(self):
        if self.gpu is not None:
            self.thread = threading.Thread(target=self.sample, daemon=True)
            self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        if self.gpu is not None:
            self.thread.join()


def waveform(path):
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    return samples.astype(np.float32) / 32768


def run(args, clips):
    # Set before ML imports; no inference endpoint, downloads or app state.
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      PYANNOTE_METRICS_ENABLED="0")
    model = args.model.resolve(strict=True)
    env = os.environ.copy()
    if args.engine.startswith("nemo-"):
        if not model.is_file() or model.suffix.lower() != ".gguf":
            raise ValueError("NeMo requires a local .gguf file")
        binary = args.nemo.resolve(strict=True)
        if not binary.is_file() or binary.suffix.lower() in {".cmd", ".bat"}:
            raise ValueError("provide the native nemo-speech executable")

        def infer(clip):
            task = "transcribe" if args.engine == "nemo-asr" else "diarize"
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "result.json"
                cmd = [str(binary), task, str(clip["wav"]), "--model", str(model),
                       "--device", args.device, "--format", "json", "--output", str(output)]
                if task == "transcribe":
                    cmd += ["--word-times", "--verbatim"]
                    if language := clip.get("language"):
                        cmd += ["--language", language]
                subprocess.run(cmd, check=True, env=env, stdout=subprocess.DEVNULL,
                               timeout=args.timeout)
                return json.loads(output.read_text(encoding="utf-8"))

        def initialize():
            return None
    elif args.engine == "whisper":
        if not model.is_dir() or not all((model / name).is_file()
                                         for name in ("model.bin", "tokenizer.json")):
            raise ValueError("Whisper needs a local CTranslate2 model directory with tokenizer")
        from faster_whisper import WhisperModel

        def initialize():
            return WhisperModel(str(model), device=args.device,
                                compute_type=args.compute_type, local_files_only=True)

        def infer(clip):
            segments, _ = engine.transcribe(
                waveform(clip["wav"]), language=clip.get("language"), beam_size=5,
                word_timestamps=True, vad_filter=False,
            )
            segments = list(segments)
            return {"text": "".join(s.text for s in segments).strip(),
                    "words": [{"word": w.word, "start": w.start, "end": w.end}
                              for s in segments for w in s.words or []]}
    else:
        if not (model.is_file() and model.suffix.lower() in {".yaml", ".yml"}):
            raise ValueError("pyannote requires a local Community-1 config.yaml")
        import torch
        from pyannote.audio import Pipeline

        def initialize():
            pipeline = Pipeline.from_pretrained(str(model), token=False)
            if pipeline is None:
                raise ValueError("could not load the local pyannote pipeline")
            return pipeline.to(torch.device(args.device))

        def infer(clip):
            samples = torch.from_numpy(waveform(clip["wav"])).unsqueeze(0)
            output = engine({"waveform": samples, "sample_rate": 16000})
            turns = []
            for segment, _, label in output.speaker_diarization.itertracks(yield_label=True):
                start, end = max(segment.start, 0), min(segment.end, clip["duration"])
                if start < end:
                    turns.append(dict(start=start, end=end, speaker=label))
            return {"segments": turns}

    rows = []
    with VramSample(args.gpu) as monitor:
        start = time.perf_counter()
        engine = initialize()
        startup = time.perf_counter() - start
        for clip in clips:
            start = time.perf_counter()
            result = infer(clip)
            elapsed = time.perf_counter() - start
            row = dict(id=clip["id"], audio_seconds=clip["duration"], seconds=elapsed,
                       real_time_factor=elapsed / clip["duration"])
            if args.engine in {"whisper", "nemo-asr"}:
                row["word_errors"] = word_errors(clip["text"], result["text"])
                words = result.get("words") or []
                row["word_timestamps"] = {
                    "returned_words": len(words),
                    "invalid_intervals": sum(
                        not (isinstance(w.get("start"), (int, float))
                             and isinstance(w.get("end"), (int, float))
                             and 0 <= w["start"] < w["end"] <= clip["duration"] + 0.001)
                        for w in words),
                }
            else:
                row["diarization_errors"] = diarization_errors(
                    clip["turns"], result["segments"], clip["duration"])
            rows.append(row)
    return rows, startup, max(monitor.samples, default=None), len(monitor.samples)


def load_clips(manifest, asr):
    corpus = json.loads(manifest.read_text(encoding="utf-8"))
    seen = set()
    clips = []
    for entry in corpus["clips"]:
        clip = dict(entry)
        if not isinstance(clip["id"], str) or not clip["id"] or clip["id"] in seen:
            raise ValueError("clip IDs must be unique, nonempty strings")
        seen.add(clip["id"])
        key, kind = ("text", str) if asr else ("turns", list)
        if key not in clip:  # single-speaker ASR sets may omit a diarization reference
            continue
        if not isinstance(clip[key], kind):
            raise ValueError(f"{clip['id']}: expected {key} as {kind.__name__}")
        clip["wav"] = (manifest.parent / clip["wav"]).resolve(strict=True)
        with wave.open(str(clip["wav"]), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
                raise ValueError(f"{clip['id']}: expected 16 kHz mono PCM16 WAV")
            clip["duration"] = wav.getnframes() / 16000
        if not clip["duration"]:
            raise ValueError(f"{clip['id']}: empty WAV")
        clips.append(clip)
    if not clips:
        raise ValueError("no clips with references for this engine")
    return clips


def summarize(rows, asr):
    field = "word_errors" if asr else "diarization_errors"
    counts = {key: sum(row[field][key] for row in rows) for key in rows[0][field]}
    denominator = counts["words" if asr else "speaker_seconds"]
    return {**counts, ("wer" if asr else "der"):
            (sum(counts.values()) - denominator) / denominator if denominator else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("engine", choices=["whisper", "nemo-asr", "pyannote", "nemo-diar"])
    parser.add_argument("--model", type=Path, required=True, help="local model path")
    parser.add_argument("--nemo", type=Path, help="local nemo-speech executable")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="default", help="Whisper only")
    parser.add_argument("--gpu", help="optional physical nvidia-smi GPU index or UUID")
    parser.add_argument("--timeout", type=float, default=3600, help="NeMo seconds per clip")
    parser.add_argument("--label", required=True, help="public model/revision/precision label")
    parser.add_argument("--output", type=Path, required=True, help="new report JSON file")
    args = parser.parse_args()
    if args.engine.startswith("nemo-") and args.nemo is None:
        parser.error("--nemo is required for NeMo engines")
    if args.engine == "whisper" and args.device not in {"cpu", "cuda"}:
        parser.error("Whisper supports --device cpu or cuda")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive and finite")
    if args.output.exists():
        parser.error("--output already exists")
    asr = args.engine in {"whisper", "nemo-asr"}
    try:
        clips = load_clips(args.manifest, asr)
        rows, startup, peak, samples = run(args, clips)
        seconds = sum(r["seconds"] for r in rows)
        audio = sum(r["audio_seconds"] for r in rows)
        report = dict(schema_version=1, engine=args.engine, label=args.label, device=args.device,
                      compute_type=args.compute_type if args.engine == "whisper" else None,
                      audio_seconds=audio, seconds=seconds, startup_seconds=startup,
                      real_time_factor=seconds / audio, gpu_peak_sampled_mib=peak,
                      gpu_samples=samples, metrics=summarize(rows, asr), clips=rows)
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2, allow_nan=False)
            out.write("\n")
    except (OSError, ValueError, KeyError, TypeError, wave.Error, subprocess.SubprocessError,
            ImportError, RuntimeError) as exc:
        print(f"benchmark failed: {exc}", file=sys.stderr)
        return 1
    key = "wer" if asr else "der"
    score = report["metrics"][key]
    print(f"{args.label}: {len(rows)} clips, {key.upper()} "
          f"{score:.2%}" if score is not None else f"{args.label}: {key.upper()} unavailable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

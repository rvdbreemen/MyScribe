# Local speech benchmark

Run this opt-in script to compare speech engines without changing MyScribe's
settings, library, job runner, or default models. It scores ASR and diarization
separately so one does not hide errors in the other. It sends nothing to an
inference service and stores only metrics, not audio or transcripts. Download
dependencies and weights first, then disconnect networking for the test. For
NeMo, you provide a trusted native executable; this script does not sandbox it.

## Prepare a corpus

Use 16 kHz, mono, signed 16-bit PCM WAV. For example:
`ffmpeg -i original.flac -ar 16000 -ac 1 -c:a pcm_s16le clip.wav`.

Keep audio and annotations outside the checkout. Use the same manifest for every
run; WAV paths are relative to the manifest. Example:

```json
{
  "clips": [
    {
      "id": "nl-en-overlap-01",
      "wav": "clip.wav",
      "text": "Ja, uh, goed. That works for me.",
      "turns": [
        {"start": 0.0, "end": 1.8, "speaker": "A"},
        {"start": 1.5, "end": 3.2, "speaker": "B"}
      ]
    }
  ]
}
```

Include literal fillers and repetitions in the reference. Omit `language` for
mixed-language clips; optionally use `"language": "nl"` for Dutch-only clips.
Speaker turns use seconds and may overlap. Omit `turns` for unannotated clips or
`text` for diarization-only clips. Use an empty list only for annotated silence.
Include silence and overlap, 2–3 speakers, a Dutch/English switch, and a longer
recording; use more than one example of each before ranking models.

## Run on the laptop

The examples use the repository's Python environment. On Windows, replace
`.venv/bin/python` with `.venv/Scripts/python.exe` and use the local
`nemo-speech.exe`. Run each command separately against the same manifest:

```bash
.venv/bin/python scripts/benchmark_speech.py corpus.json whisper --model ./weights/whisper-turbo --device cuda --compute-type int8_float16 --gpu 0 --label whisper-turbo-int8-fp16 --output whisper.json
.venv/bin/python scripts/benchmark_speech.py corpus.json nemo-asr --nemo ./bin/nemo-speech --model ./weights/parakeet.q8_0.gguf --device cuda --gpu 0 --label parakeet-v3-q8 --output parakeet.json
.venv/bin/python scripts/benchmark_speech.py corpus.json pyannote --model ./weights/community-1/config.yaml --device cuda --gpu 0 --label community-1 --output pyannote.json
.venv/bin/python scripts/benchmark_speech.py corpus.json nemo-diar --nemo ./bin/nemo-speech --model ./weights/sortformer-v2.gguf --device cuda --gpu 0 --label sortformer-v2-q8 --output sortformer.json
```

Repeat the NeMo commands with local GGUFs for Nemotron 3.5 ASR Streaming 0.6B
and Nemotron 3 Diarization, using distinct labels and output files. Tested NeMo
CLI version: 0.3.1. The Whisper baseline takes a local CTranslate2 snapshot with
its tokenizer (see `scribe/models.json` for MyScribe's pinned baseline). The
pyannote config and all nested weights must already be available locally. For
a CPU smoke test, use `--device cpu`, drop `--gpu 0` and use
`--compute-type int8` for Whisper.

## Interpret results

* **WER** is substitutions + deletions + insertions divided by reference word
  count. Case and punctuation are ignored; fillers and accents are not.
* **DER** is missed speech + false alarm + speaker confusion divided by
  reference speaker-seconds. It includes overlap, uses no boundary tolerance
  and finds the best one-to-one label mapping independently for each clip.
  An empty reference denominator produces `null`, not zero. Neither DER nor
  WER checks that a manually named speaker retains their identity on rerun.
* **Timing**: real-time factor below 1 is faster than playback. NeMo starts a
  process and loads weights per clip; Whisper and pyannote load once and
  report startup separately. Use a longer clip for a GPU headroom check;
  don't read short-clip timings as steady-state throughput.
* **VRAM**: `--gpu` is the physical GPU index/UUID for `nvidia-smi`, not a
  device selector. The report shows a sampled GPU-wide peak, including other
  applications; fast spikes can be missed. If sampling is unavailable, the
  peak is `null`. Compare runs with background GPU load held constant.
* **Word times**: a count of returned words and invalid intervals is a
  sanity check, not an alignment quality score.

Before changing MyScribe's defaults, exercise the best candidate through the
actual pipeline and verify playback timestamps, word-to-speaker attribution,
and preservation of speaker names on rerun. Cloud API costs, name retention,
and alternative runtime adapters such as Canary/NeMo Python are out of scope
for this script.

Tests: `.venv/bin/python -m pytest -q tests/test_benchmark_speech.py`.

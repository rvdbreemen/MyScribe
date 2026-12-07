import json
from pathlib import Path
import subprocess
import sys
import wave

import pytest

from scripts.benchmark_speech import diarization_errors, summarize, word_errors

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_speech.py"


def test_word_errors_keep_fillers_and_count_omissions():
    assert word_errors("Hé, uh, goed begin", "HE\u0301, goed begin.") == {
        "words": 4, "substitutions": 0, "deletions": 1, "insertions": 0,
    }


def test_wer_is_weighted_by_reference_words():
    rows = [{"word_errors": word_errors("een", "")},
            {"word_errors": word_errors("twee drie vier", "twee drie vier")}]
    assert summarize(rows, asr=True)["wer"] == 0.25


def t(start, end, speaker):
    return {"start": start, "end": end, "speaker": speaker}


def test_der_maps_labels_and_scores_overlap_as_speaker_time():
    reference = [t(0, 3, "a"), t(1, 2, "b")]
    assert diarization_errors(reference, [t(0, 3, 5), t(1, 2, 0)], 4) == {
        "speaker_seconds": 4, "missed_seconds": 0, "false_alarm_seconds": 0,
        "confusion_seconds": 0,
    }
    assert diarization_errors(reference, [t(0, 4, 5)], 4) == {
        "speaker_seconds": 4, "missed_seconds": 1, "false_alarm_seconds": 1,
        "confusion_seconds": 0,
    }


def test_der_counts_label_swaps_and_supports_more_hypothesis_labels():
    reference = [t(0, 2, "a"), t(2, 4, "b")]
    hypothesis = [t(0, 1, 0), t(1, 3, 1), t(3, 4, 0), t(4, 5, 2)]
    result = diarization_errors(reference, hypothesis, 5)
    assert result["confusion_seconds"] == 2
    assert result["false_alarm_seconds"] == 1


def test_der_limits_hypothesis_to_audio_duration():
    reference = [t(29.222, 30, "a")]
    hypothesis = [t(29.222, 30.08, 0), t(30.09, 30.2, 1)]
    counts = diarization_errors(reference, hypothesis, 30)
    assert counts["missed_seconds"] == 0
    assert counts["false_alarm_seconds"] == 0
    assert counts["confusion_seconds"] == 0


def test_der_rejects_reference_extending_beyond_audio():
    with pytest.raises(ValueError, match="invalid speaker interval"):
        diarization_errors([t(29.222, 30.08, "a")], [], 30)


def test_der_rejects_reversed_turn():
    with pytest.raises(ValueError, match="invalid speaker interval"):
        diarization_errors([t(2, 1, "a")], [], 4)


def test_cli_rejects_noncanonical_wav_before_loading_model(tmp_path):
    with wave.open(str(tmp_path / "clip.wav"), "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\0\0" * 8000)
    manifest = tmp_path / "corpus.json"
    manifest.write_text(json.dumps({"clips": [
        {"id": "test", "wav": "clip.wav", "text": "referentie"}
    ]}), encoding="utf-8")
    out = tmp_path / "report.json"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(manifest), "whisper", "--model",
         "unused", "--label", "test", "--output", str(out)], capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "expected 16 kHz mono PCM16 WAV" in result.stderr
    assert not out.exists()

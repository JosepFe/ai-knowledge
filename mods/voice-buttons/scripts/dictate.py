"""Record the microphone until stdin closes, then print the text.

Usage: dictate.py <models folder> <language>
The audio stays in memory. Whisper loads while you speak.
VOICE_BUTTONS_RAW=file reads s16le 16 kHz mono PCM from there instead of the microphone (tests).
"""
import os
import subprocess
import sys
import threading

MAX_SECONDS = 300
models, language = sys.argv[1:3]
raw = os.environ.get("VOICE_BUTTONS_RAW")
command = ["cat", raw] if raw else [
    "arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", "16000", "-c", "1", "-d", str(MAX_SECONDS)]
recorder = subprocess.Popen(command, stdout=subprocess.PIPE)
chunks = []


def collect():
    while chunk := recorder.stdout.read1(65536):
        chunks.append(chunk)


def stop_on_eof():
    sys.stdin.buffer.read()
    if not raw:
        recorder.terminate()


reader = threading.Thread(target=collect, daemon=True)
reader.start()
threading.Thread(target=stop_on_eof, daemon=True).start()

import numpy as np
from faster_whisper import WhisperModel

model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=min(4, os.cpu_count() or 1),
                     download_root=models, local_files_only=True)
reader.join()
pcm = b"".join(chunks)
if not pcm:
    sys.exit("the microphone gave no audio")
audio = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
segments, _ = model.transcribe(audio, language=language, vad_filter=True, beam_size=1)
# On silence or noise Whisper makes up short phrases: drop the doubtful ones.
print(" ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.6 and s.avg_logprob > -1.0).strip())

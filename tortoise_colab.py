# Tortoise TTS — Automated Colab-ready tool
# -------------------------------------------------
# This file is written to be pasted into a Google Colab notebook
# or saved as a Python script and run in a Colab-style environment.
# It automates:
#  1) installing tortoise-tts
#  2) uploading voice samples
#  3) preparing a voice folder
#  4) splitting a long script into chunks
#  5) generating each chunk with tortoise
#  6) merging outputs into one final audio file
#
# HOW TO USE (Colab quick steps):
# 1) Create a new Colab notebook.
# 2) Create a code cell and paste the first cell chunk below (INSTALL CELL) and run.
# 3) Then paste and run the following cells in order.
# 4) Upload your voice sample files when prompted (5-15 minutes of clean audio).
# 5) Paste your full motivational script when asked.
# 6) Wait for generation; final file will be saved as `final_output.wav`.
#
# NOTES & REQUIREMENTS:
# - In Colab choose Runtime -> Change runtime type -> GPU
# - The repo used: https://github.com/neonbjb/tortoise-tts or a stable fork.
# - You should have a reliable internet connection; Colab session may timeout if idle.
# - Always have permission to use the voice you're cloning.

# ------------------------
# %% INSTALL CELL (run in Colab)
# ------------------------
!pip install -q --upgrade pip
# clone a known working fork if needed; adjust if repo location changes
!git clone https://github.com/neonbjb/tortoise-tts.git || true
%cd tortoise-tts
!pip install -q -r requirements.txt
# pydub and ffmpeg for merging and audio handling
!pip install -q pydub soundfile
!apt-get update -qq && apt-get install -y -qq ffmpeg

# ------------------------
# %% UPLOAD VOICE SAMPLES (run interactively)
# ------------------------
# This cell will work in Google Colab. It uploads files to /content/tortoise-tts/voices/<voice_name>/
from google.colab import files
import os

voice_name = 'myvoice'  # change to whatever alias you want
voices_dir = f"/content/tortoise-tts/voices/{voice_name}"
os.makedirs(voices_dir, exist_ok=True)
print(f"Upload your WAV/MP3 voice sample files (5-15 minutes total). They will be saved to: {voices_dir}")
uploaded = files.upload()
for fname in uploaded.keys():
    dest = os.path.join(voices_dir, fname)
    with open(dest, 'wb') as f:
        f.write(uploaded[fname])
print('Upload complete. Files:')
print(os.listdir(voices_dir))

# ------------------------
# %% OPTIONAL: AUTO-CLEAN / CONVERT (ensure WAV 16k/24k if needed)
# ------------------------
# We'll convert everything to WAV (16-bit) using ffmpeg to avoid format issues.
import subprocess
for f in os.listdir(voices_dir):
    src = os.path.join(voices_dir, f)
    if not f.lower().endswith('.wav'):
        dst = os.path.join(voices_dir, os.path.splitext(f)[0] + '.wav')
        cmd = ['ffmpeg', '-y', '-i', src, '-ar', '24000', '-ac', '1', dst]
        subprocess.run(cmd, check=False)
# remove non-wav originals (optional)
for f in os.listdir(voices_dir):
    if not f.lower().endswith('.wav'):
        os.remove(os.path.join(voices_dir, f))
print('Converted to WAV. Current files:')
print(os.listdir(voices_dir))

# ------------------------
# %% SPLIT TEXT INTO CHUNKS
# ------------------------
# Tortoise works better with chunks; we split by characters but try to keep sentences intact.
import re

def split_text_into_chunks(text, max_chars=1200):
    # split by paragraphs first
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    chunks = []
    cur = ''
    for p in paragraphs:
        if len(cur) + len(p) + 1 <= max_chars:
            cur = (cur + ' ' + p).strip()
        else:
            if cur:
                chunks.append(cur)
            if len(p) <= max_chars:
                cur = p
            else:
                # further split long paragraph by sentences
                sentences = re.split(r'(?<=[.!?]) +', p)
                temp = ''
                for s in sentences:
                    if len(temp) + len(s) + 1 <= max_chars:
                        temp = (temp + ' ' + s).strip()
                    else:
                        if temp:
                            chunks.append(temp)
                        temp = s
                if temp:
                    cur = temp
    if cur:
        chunks.append(cur)
    return chunks

# quick test (comment out)
# print(split_text_into_chunks('Hello world. ' * 200, max_chars=200))

# ------------------------
# %% GENERATE AUDIO FOR CHUNKS
# ------------------------
# This cell runs the tortoise script for each chunk and saves outputs to /content/tortoise-tts/results/<voice_name>/
import os
import subprocess
from pathlib import Path

results_base = '/content/tortoise-tts/results'
Path(results_base).mkdir(parents=True, exist_ok=True)

# User input: paste your full script here
print('Paste your full motivational script now (press Enter twice to finish):')
import sys
full_script_lines = []
while True:
    try:
        line = input()
    except EOFError:
        break
    if line == '':
        # detect double Enter end (empty line after input) -> break
        if full_script_lines and full_script_lines[-1] == '':
            full_script_lines.pop()
            break
    full_script_lines.append(line)
full_script = '\n'.join(full_script_lines).strip()
if not full_script:
    raise SystemExit('No script provided — stop.')

# split
chunks = split_text_into_chunks(full_script, max_chars=1200)
print(f'Will generate {len(chunks)} chunks.')

# generate each chunk
generated_files = []
for i, chunk in enumerate(chunks, 1):
    print(f'Generating chunk {i}/{len(chunks)} (chars={len(chunk)})...')
    # Save chunk to temp text file
    txtfile = f'/content/tortoise-tts/tmp_chunk_{i}.txt'
    with open(txtfile, 'w', encoding='utf-8') as f:
        f.write(chunk)
    outdir = os.path.join(results_base, voice_name)
    os.makedirs(outdir, exist_ok=True)
    # Call tortoise's CLI. Adjust flags as needed. This assumes do_tts.py accepts --text_file or similar.
    # If do_tts.py does not accept a text file, use the --text argument. We use python invocation with args.
    cmd = [
        'python', 'do_tts.py',
        '--text', chunk,
        '--voice', voice_name,
        '--out_dir', outdir
    ]
    # If your version of do_tts.py has different flags, adjust above.
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print('Error running tortoise for chunk', i, ' — continuing with next chunk. Error:', e)
        continue
    # Find the newest wav in outdir
    wavs = sorted([os.path.join(outdir, f) for f in os.listdir(outdir) if f.lower().endswith('.wav')], key=os.path.getmtime)
    if wavs:
        generated_files.append(wavs[-1])
    else:
        print('No wav found for chunk', i)

print('Generated files:', generated_files)

# ------------------------
# %% MERGE ALL WAVS INTO FINAL FILE
# ------------------------
from pydub import AudioSegment

if not generated_files:
    raise SystemExit('No generated audio files found. Exiting.')

combined = None
for f in generated_files:
    seg = AudioSegment.from_file(f)
    if combined is None:
        combined = seg
    else:
        # small crossfade to avoid clicks — adjust duration as needed (milliseconds)
        combined = combined.append(seg, crossfade=20)

final_out = '/content/final_output.wav'
combined.export(final_out, format='wav')
print('Final merged file saved to', final_out)

# Provide a download link (in Colab)
from google.colab import files as colab_files
colab_files.download(final_out)

# ------------------------
# %% CLEANUP NOTES
# ------------------------
# - If you want background music automatically mixed, add code to load a music file and overlay at lower volume.
# - If tortoise's CLI flags differ, update the subprocess command accordingly.
# - For more robust runs, add retry logic and small delays between chunk runs.

# END

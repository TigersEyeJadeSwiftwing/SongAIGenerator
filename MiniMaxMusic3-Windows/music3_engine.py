"""Song generation for MiniMax Music 3 (compressed GGUF versions).

CPU mode uses the audio.cpp native CPU engine and a Q4 model package
(about 8.1 GB).  It can run on a 16 GB Windows computer with no GPU.

GPU mode uses the minimaxmusic.cpp native CUDA engine and the smaller Q3/Q4
"Minimal" model package (about 6.5 GB).  It is made for NVIDIA cards with
8 GB of video memory.  The two file sets are separate.  If the chosen set
is not complete, the other complete set is used.

No PyTorch and no internet connection are needed after setup.  Songs can be
5 to 300 seconds long.  This module uses only the standard library.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

APP_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = APP_DIR / "runtime"
CLI_PATH = RUNTIME_DIR / "audiocpp_cli.exe"
MODEL_DIR = APP_DIR / "models" / "MiniMax-Music3-GGUF"
OUTPUT_DIR = APP_DIR / "songs"

# Separate GPU (NVIDIA CUDA) files, made by SETUP_CUDA.bat.
CUDA_RUNTIME_DIR = APP_DIR / "cuda_runtime"
CUDA_SERVER_PATH = CUDA_RUNTIME_DIR / "mm-server.exe"
CUDA_MODEL_DIR = APP_DIR / "models" / "MiniMax-Music3-CUDA-8GB"
CUDA_BACKEND = "cuda12"
# The engine reads MM3_CUDA_BACKEND as the full path of this file (as the
# Studio launcher passes it), not as a folder name.
CUDA_BACKEND_PATH = CUDA_RUNTIME_DIR / CUDA_BACKEND / "ggml-cuda.dll"
CUDA_LM_FILE = "mm3-lm-Q3_K_M.gguf"
CUDA_DEPTH_FILE = "mm3-depth-Q4_K_M.gguf"
CUDA_COND_FILE = "MiniMax-Music3-condition_encoder-F32.gguf"
CUDA_DIT_FILE = "mm3-dit-Q3_K_M.gguf"
CUDA_VAE_FILE = "MiniMax-Music3-vocoder-F32.gguf"
CUDA_RUNTIME_REQUIRED = [
    "ggml.dll",
    "ggml-base.dll",
    "ggml-cpu-x64.dll",
    "cudart64_12.dll",
    "cublas64_12.dll",
    "cublasLt64_12.dll",
    "cuda12/ggml-cuda.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "msvcp140.dll",
    "msvcp140_1.dll",
    "vcomp140.dll",
]
CUDA_MODEL_REQUIRED = [
    CUDA_LM_FILE,
    CUDA_DEPTH_FILE,
    CUDA_COND_FILE,
    CUDA_DIT_FILE,
    CUDA_VAE_FILE,
]

MAX_TEXT_CHARS = 10000  # keep the command line below the Windows limit
MIN_DURATION = 5        # shortest song the app will ask for (fast tests)
MAX_DURATION = 300      # 5 minutes is the model's long-song range on CPU
LONG_SONG_SECONDS = 120 # show an extra warning above this length
MAX_THREADS = 256       # fixed cap, even on a computer with more CPU threads
MAX_SONG_NAME = 80      # keep the WAV file name short
DEPTH_FILE = "rvq_depth_decoder_q4_k.gguf"
DEPTH_OPTION = "minimax_music3.rvq_depth_decoder_gguf=" + DEPTH_FILE

# Windows process priority classes.  The engine process gets the chosen class.
# "Normal" is the default.  "Realtime" can make the computer slow to respond
# and Windows may need administrator rights to use it.
DEFAULT_PRIORITY = "normal"
PRIORITY_LABELS = {
    "idle": "Idle (lowest)",
    "below_normal": "Below normal",
    "normal": "Normal",
    "above_normal": "Above normal",
    "high": "High",
    "realtime": "Realtime (highest)",
}
PRIORITY_FLAGS = {
    "idle": 0x00000040,          # IDLE_PRIORITY_CLASS
    "below_normal": 0x00004000,  # BELOW_NORMAL_PRIORITY_CLASS
    "normal": 0x00000020,        # NORMAL_PRIORITY_CLASS
    "above_normal": 0x00008000,  # ABOVE_NORMAL_PRIORITY_CLASS
    "high": 0x00000080,          # HIGH_PRIORITY_CLASS
    "realtime": 0x00000100,      # REALTIME_PRIORITY_CLASS
}

MODEL_REQUIRED = [
    "config.json",
    "config/language_model.json",
    "config/rvq_depth_decoder.json",
    "config/condition_encoder.json",
    "config/transformer.json",
    "config/vocoder.json",
    "tokenizer/tokenizer.json",
    "tokenizer/tokenizer_config.json",
    "language_model_q4_0.gguf",
    DEPTH_FILE,
    "condition_encoder.gguf",
    "transformer_q4_0.gguf",
    "vocoder.gguf",
]

RUNTIME_REQUIRED = [
    "audiocpp_cli.exe",
    "ggml.dll",
    "ggml-base.dll",
    "model_specs/minimax_music3.json",
]

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class SetupNeededError(RuntimeError):
    """Raised when the runtime or model files are missing."""


def tidy_lyrics(text: str) -> str:
    """Put section tags on their own lines.

    The model drops words that share a line with a leading tag, such as
    "[verse] Hello".  Most people paste lyrics that way, so split them apart.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    output = []
    leading = re.compile(r"^[ \t]*((?:\[[^\]]+\][ \t]*)+)(.*)$")
    for raw_line in text.split("\n"):
        match = leading.match(raw_line)
        if match:
            tags = re.findall(r"\[[^\]]+\]", match.group(1))
            rest = match.group(2).strip()
            output.extend(tags)
            if rest:
                output.append(rest)
        else:
            output.append(raw_line.rstrip())
    return "\n".join(output).strip()


# --------------------------------------------------- style text for the model
#
# MiniMax Music 3 was trained on a "Structured Caption" with three headings
# (Global Metadata, Vocal Details, Arrangement) and eleven field labels.
# Free text works a little, but the trained labels give the model much
# stronger control.  This code builds that caption from normal text.
#
# The training captions contain only some genre names.  "Thrash metal" and
# "speed metal", for example, are not in them, so those words carry little
# signal.  The code maps such names to the nearest trained names and writes
# the playing style out in the Arrangement fields.

STYLE_STRENGTH_DEFAULT = 2.0   # app default; the model's own default is 1.5
STYLE_STRENGTH_MIN = 1.0
STYLE_STRENGTH_MAX = 3.0
STYLE_STRENGTH_BASELINE = 1.5

_CAPTION_HEADING_RE = re.compile(
    r"^[ \t]*(?:[#>*\-\u2022][ \t]*)*(global metadata|vocal details|arrangement)[ \t]*:?[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_STYLE_LABEL_RE = re.compile(
    r"(?i)(?<![A-Za-z])"
    r"(genre|subgenre|style|bpm|tempo|speed|key|scale|mood|feelings?|emotions?|theme|"
    r"vocals?|singer|voice|singing|arrangement|instruments?|instrumentation|groove|drums?|bass|"
    r"production|mix|mastering|scenarios?|scenes?|imagery)"
    r"[ \\t]*[:=][ \\t]*"
)
_LABEL_FIELD = {
    "genre": "genre", "subgenre": "genre", "style": "style",
    "bpm": "tempo", "tempo": "tempo", "speed": "tempo",
    "key": "key", "scale": "key",
    "mood": "mood", "feeling": "mood", "feelings": "mood",
    "emotion": "mood", "emotions": "mood", "theme": "mood",
    "vocal": "vocals", "vocals": "vocals", "singer": "vocals",
    "voice": "vocals", "singing": "vocals",
    "arrangement": "arrangement", "instrument": "arrangement", "instruments": "arrangement",
    "instrumentation": "arrangement", "groove": "arrangement", "drum": "arrangement",
    "drums": "arrangement", "bass": "arrangement",
    "production": "production", "mix": "production", "mastering": "production",
    "scenario": "scene", "scenarios": "scene", "scene": "scene", "scenes": "scene",
    "imagery": "scene",
}

_GENRE_HINT_RE = re.compile(
    r"(?i)\b(metal|rock|punk|pop|folk|country|jazz|blues|soul|funk|disco|house|trance|techno|"
    r"hip-hop|rap|trap|r&b|classical|orchestral|cinematic|edm|reggae|gospel|bluegrass|americana|"
    r"swing|ballad|hardcore|grunge|emo|acoustic|electronic|synth)\b"
)
_INSTRUMENTAL_RE = re.compile(r"(?i)\b(instrumental|no vocals?|without vocals?|vocal-free)\b")
_VOCAL_WORD_RE = re.compile(
    r"(?i)\b(vocals?|voices?|sing(?:s|er|ers|ing)?|choir|duet|rapper|male|female|tenor|baritone|"
    r"soprano|alto|mezzo|yell(?:s|ing)?|shout(?:s|ing)?|bellow(?:s|ing)?|scream(?:s|ing)?|"
    r"growl(?:s|ing)?|raspy|a cappella)\b"
)
_INSTRUMENT_WORD_RE = re.compile(
    r"(?i)\b(guitars?|riff(?:s|ing)?|pianos?|synths?|synthesizers?|keyboards?|keys|drums?|drumming|"
    r"bass|strings?|brass|violins?|cello|flutes?|sax(?:ophone)?|trumpets?|trombone|banjos?|"
    r"ukulele|organs?|percussion|shakers?|pads?|orchestra|horns?|harp|mandolin|fiddle|"
    r"beats?|groove|rhythm)\b"
)
_MOOD_WORD_RE = re.compile(
    r"(?i)\b(aggressi(?:on|ve)|energy|energetic|bloodthirsty|hard-hitting|driving|intense|intensity|"
    r"powerful|angry|anger|happy|sad|melanchol(?:y|ic)|dark|bright|hopeful|warm|gentle|calm|"
    r"peaceful|epic|triumphant|defiant|urgent|relentless|frantic|chaotic|fun|playful|romantic|"
    r"bittersweet|lonely|haunting|dreamy|ethereal|moody|brooding|confident|upbeat|joyful|somber|"
    r"menacing|heroic|anthemic|emotional|raw|soft|sweet|smooth|heavy|fast|fast-paced|slow)\b"
)
_PRODUCTION_WORD_RE = re.compile(
    r"(?i)\b(production|produced|mix|mixed|master(?:ed|ing)?|reverb|delay|stereo|lo-?fi|"
    r"polished|compressed|compression|soundstage|analog|digital|wall of sound)\b"
)
_SCENE_WORD_RE = re.compile(
    r"(?i)\b(scene|scenes|setting|soundtrack|imagery|montage|night drive|road trip|workout|party|"
    r"club|film|movie|video game|cutscene|listening|background|cafe|beach|dance floor|mosh pit|"
    r"live show|concert|stage|cinematic)\b"
)
_ARC_WORD_RE = re.compile(
    r"(?i)\b(starts?|opens?|begins?|builds?|ends?|closes?|fades?|returns?|through|into the|"
    r"from the|outro|intro|chorus|verse|bridge)\b"
)

# Unsupported or misleading genre names, mapped to trained names.
# Each entry: (pattern, trained names, extra playing description).
_UNSUPPORTED_GENRE_RULES = [
    (r"\bhappy\s+hardcore\b", ["Happy Hardcore", "Electronic Pop"], ""),
    (r"\bthrash(?:\s+punk)?\s+metal\b|\bthrash\s+metal\b|\bthrash\b",
     ["Metalcore", "Death Metal"],
     "Fast, palm-muted, down-picked riffing with tight changes, double-bass drumming, and aggressive shouted vocals."),
    (r"\bspeed\s+metal\b", ["Power Metal", "Heavy Metal"],
     "Fast, driving palm-muted riffs and relentless double-kick drumming."),
    (r"\bblack\s+metal\b", ["Death Metal", "Melodic Death Metal"],
     "Tremolo-picked riffs, blast-beat drumming, and harsh high screams."),
    (r"\bgrindcore\b", ["Deathcore", "Death Metal"],
     "Short, explosive bursts of blast beats and low, guttural vocals."),
    (r"\bhardcore\s+punk\b|\bhardcore\b", ["Metalcore", "Post-Hardcore"],
     "Fast, raw, shouted verses over driving punk-speed drumming."),
    (r"\bprogressive\s+metal\b", ["Metalcore", "Alternative Metal"],
     "Technical, shifting riffs and tight stop-start rhythms."),
    (r"\bprogressive\s+rock\b|\bart\s+rock\b", ["Symphonic Rock", "Alternative Rock"],
     "Long instrumental passages, counterpoint between guitar and keys, and an abrupt ending."),
    (r"\bpsychedelic\s+rock\b|\bpsychedelic\b", ["Blues Rock", "Ambient Pop"],
     "Hypnotic grooves, slide guitar, echo, and swirling textures."),
    (r"\bpost[-\s]?rock\b", ["Ambient Pop", "Cinematic Orchestral"],
     "A slow crescendo across the whole piece, with sustained guitars, feedback, and a steady groove."),
    (r"\bshoegaze\b", ["Dream Pop", "Ambient Pop"],
     "Blurred, sustained guitar swells and soft, buried vocals."),
    (r"\bdoom\s+metal\b|\bsludge\s+metal\b|\bstoner\s+metal\b|\bstoner\s+rock\b|\bdoom\b",
     ["Alternative Metal", "Hard Rock"],
     "Slow, down-tuned heavy riffs held under 70 BPM with half-time drums."),
    (r"\bpost[-\s]?metal\b", ["Alternative Metal", "Post-Hardcore"],
     "Long builds, feedback between sections, and heavy down-tuned riffs."),
    (r"\bmath\s+rock\b", ["Alternative Rock", "Post-Hardcore"],
     "Angular, stop-start rhythms and tight, shifting riffs."),
    (r"\bnoise\s+rock\b", ["Alternative Rock", "Alternative Metal"],
     "Dense distorted guitars, feedback, and raw room noise."),
    (r"\bgarage\s+rock\b", ["Alternative Rock", "Hard Rock"],
     "Raw, live-in-the-room guitars and a loose, driving beat."),
    (r"\bglam\s+metal\b", ["Hard Rock", "Heavy Metal"],
     "Catchy distorted riffs, big drums, and shouted group choruses."),
    (r"\bemo\b|\bemocore\b", ["Alternative Rock", "Post-Hardcore"],
     "Confessional vocals that move from restrained verses to shouted choruses."),
    (r"\bnew\s+wave\b", ["Synth-Pop", "Alternative Rock"],
     "Bright synth hooks, clean guitar lines, and a steady dance beat."),
    (r"\bsynthwave\b|\bretrowave\b", ["Synth-Pop", "Electronic Pop"],
     "Warm analog-style synth pads, arpeggios, and a steady drum machine beat."),
    (r"\bpunk\s+rock\b|\bpunk\b", ["Pop Punk", "Alternative Rock"],
     "Fast, raw distorted guitars and a driving backbeat."),
    (r"\brap[-\s]?rock\b|\brap[-\s]?metal\b", ["Nu-Metal", "Rap Rock"], ""),
    (r"\bguitar\s+hero\b", ["Hard Rock", "Heavy Metal"], ""),
]

# Trained genre names, longest and most specific first.
_GENRE_TERM_RULES = [
    (r"\bmelodic death metal\b", ["Melodic Death Metal"]),
    (r"\bdeath metal\b", ["Death Metal"]),
    (r"\bdeathcore\b", ["Deathcore"]),
    (r"\bmetalcore\b", ["Metalcore"]),
    (r"\bpost[-\s]?hardcore\b", ["Post-Hardcore"]),
    (r"\bnu[-\s]?metal\b", ["Nu-Metal"]),
    (r"\balternative metal\b", ["Alternative Metal"]),
    (r"\bpower metal\b", ["Power Metal"]),
    (r"\bsymphonic metal\b", ["Symphonic Metal"]),
    (r"\bfolk metal\b", ["Folk Metal"]),
    (r"\bheavy metal\b", ["Heavy Metal"]),
    (r"\bhard rock\b", ["Hard Rock"]),
    (r"\bpop[-\s]?punk\b", ["Pop Punk"]),
    (r"\bpost[-\s]?punk\b", ["Post-Punk"]),
    (r"\balternative rock\b", ["Alternative Rock"]),
    (r"\bpop[-\s]?rock\b", ["Pop Rock"]),
    (r"\bindie rock\b", ["Indie Rock"]),
    (r"\bj-?rock\b", ["J-Rock"]),
    (r"\bsymphonic rock\b", ["Symphonic Rock"]),
    (r"\barena rock\b", ["Arena Rock"]),
    (r"\bblues rock\b", ["Blues Rock"]),
    (r"\bcountry rock\b", ["Country Rock"]),
    (r"\bsouthern rock\b", ["Southern Rock"]),
    (r"\bfolk rock\b", ["Folk Rock"]),
    (r"\bacoustic folk\b", ["Acoustic Folk"]),
    (r"\bindie folk\b", ["Indie Folk"]),
    (r"\bcontemporary folk\b", ["Contemporary Folk"]),
    (r"\bfolk\b", ["Folk"]),
    (r"\bamericana\b", ["Americana"]),
    (r"\bcountry\b", ["Country"]),
    (r"\bbluegrass\b", ["Bluegrass"]),
    (r"\bsinger[-\s]?songwriter\b", ["Singer-Songwriter"]),
    (r"\bcontemporary r&b\b|\br&b\b|\br'n'b\b", ["Contemporary R&B"]),
    (r"\bneo[-\s]?soul\b", ["Neo-Soul"]),
    (r"\bsoul\b", ["Soul"]),
    (r"\bblues\b", ["Blues"]),
    (r"\bgospel\b", ["Gospel"]),
    (r"\blo-?fi hip hop\b", ["Lo-fi Hip Hop"]),
    (r"\bhip[-\s]?hop\b", ["Hip-Hop"]),
    (r"\btrap\b", ["Trap"]),
    (r"\brap\b", ["Hip-Hop"]),
    (r"\bdance[-\s]?pop\b", ["Dance-Pop"]),
    (r"\belectronic pop\b|\belectropop\b", ["Electronic Pop"]),
    (r"\bsynth[-\s]?pop\b|\bsynthpop\b", ["Synth-Pop"]),
    (r"\bdream pop\b", ["Dream Pop"]),
    (r"\bambient pop\b", ["Ambient Pop"]),
    (r"\bcinematic pop\b", ["Cinematic Pop"]),
    (r"\bcinematic ballad\b", ["Cinematic Ballad"]),
    (r"\bpower ballad\b", ["Power Ballad"]),
    (r"\bpop ballad\b|\bballad\b", ["Pop Ballad"]),
    (r"\bacoustic pop\b", ["Acoustic Pop"]),
    (r"\bindie pop\b", ["Indie Pop"]),
    (r"\bnu[-\s]?disco\b", ["Nu-Disco"]),
    (r"\bfunk\b", ["Funk"]),
    (r"\bdisco\b", ["Nu-Disco"]),
    (r"\bprogressive house\b", ["Progressive House"]),
    (r"\bhouse\b", ["House"]),
    (r"\btrance\b", ["Vocal Trance"]),
    (r"\btechno\b", ["Techno"]),
    (r"\bdubstep\b", ["Melodic Dubstep"]),
    (r"\bedm\b", ["EDM"]),
    (r"\bjazz\b", ["Vocal Jazz"]),
    (r"\bbig band\b", ["Big Band Jazz"]),
    (r"\bswing\b", ["Swing"]),
    (r"\bmusical theatre\b|\btheatre\b", ["Musical Theatre"]),
    (r"\bcinematic orchestral\b|\borchestral\b", ["Cinematic Orchestral"]),
    (r"\bclassical\b", ["Cinematic Orchestral"]),
    (r"\bpop\b", ["Pop"]),
    (r"\bmetal\b", ["Heavy Metal"]),
    (r"\brock\b", ["Alternative Rock"]),
]

# label: (BPM, key, scale, profile)
_GENRE_DEFAULTS = {
    "Metalcore": (188, "E", "minor", "heavy_fast"),
    "Death Metal": (182, "D", "minor", "heavy_fast"),
    "Melodic Death Metal": (128, "D", "minor", "heavy"),
    "Deathcore": (185, "Bb", "minor", "heavy_fast"),
    "Post-Hardcore": (175, "B", "minor", "heavy_fast"),
    "Heavy Metal": (145, "E", "minor", "heavy"),
    "Power Metal": (190, "Eb", "minor", "heavy_fast"),
    "Symphonic Metal": (100, "Eb", "minor", "heavy"),
    "Folk Metal": (110, "D", "minor", "heavy"),
    "Alternative Metal": (100, "Bb", "minor", "heavy"),
    "Nu-Metal": (100, "Bb", "minor", "heavy"),
    "Hard Rock": (125, "E", "minor", "heavy"),
    "Pop Punk": (176, "D", "major", "fast"),
    "Post-Punk": (146, "E", "minor", "medium"),
    "Alternative Rock": (125, "E", "minor", "medium"),
    "Pop Rock": (120, "C", "major", "medium"),
    "Indie Rock": (112, "G", "major", "medium"),
    "J-Rock": (176, "Eb", "major", "fast"),
    "Symphonic Rock": (100, "D", "minor", "medium"),
    "Arena Rock": (125, "D", "major", "medium"),
    "Blues Rock": (95, "E", "minor", "medium"),
    "Country Rock": (105, "G", "major", "medium"),
    "Southern Rock": (95, "D", "minor", "medium"),
    "Acoustic Folk": (90, "G", "major", "calm"),
    "Indie Folk": (92, "C", "major", "calm"),
    "Contemporary Folk": (90, "G", "major", "calm"),
    "Folk Rock": (100, "G", "major", "calm"),
    "Folk": (90, "G", "major", "calm"),
    "Americana": (90, "G", "major", "calm"),
    "Country": (95, "G", "major", "calm"),
    "Bluegrass": (120, "G", "major", "medium"),
    "Singer-Songwriter": (88, "C", "major", "calm"),
    "Acoustic Pop": (105, "C", "major", "calm"),
    "Indie Pop": (110, "C", "major", "medium"),
    "Pop": (110, "C", "major", "medium"),
    "Pop Ballad": (75, "F", "major", "calm"),
    "Cinematic Ballad": (72, "D", "minor", "calm"),
    "Power Ballad": (75, "G", "minor", "calm"),
    "Cinematic Pop": (85, "D", "minor", "calm"),
    "Contemporary R&B": (90, "Bb", "minor", "medium"),
    "Neo-Soul": (85, "F", "minor", "medium"),
    "Soul": (88, "Bb", "major", "medium"),
    "Blues": (90, "E", "minor", "medium"),
    "Gospel": (85, "Bb", "major", "medium"),
    "Hip-Hop": (90, "E", "minor", "medium"),
    "Trap": (140, "F", "minor", "medium"),
    "Lo-fi Hip Hop": (82, "F", "minor", "calm"),
    "Dance-Pop": (118, "C", "major", "electronic"),
    "Electronic Pop": (118, "C", "minor", "electronic"),
    "Synth-Pop": (118, "F#", "minor", "electronic"),
    "Dream Pop": (100, "D", "major", "calm"),
    "Ambient Pop": (85, "C", "major", "calm"),
    "Happy Hardcore": (180, "A", "major", "electronic"),
    "Nu-Disco": (118, "A", "minor", "electronic"),
    "Funk": (108, "E", "minor", "medium"),
    "Progressive House": (126, "A", "minor", "electronic"),
    "House": (124, "A", "minor", "electronic"),
    "Vocal Trance": (138, "A", "minor", "electronic"),
    "Techno": (132, "A", "minor", "electronic"),
    "Melodic Dubstep": (150, "F", "minor", "electronic"),
    "EDM": (128, "A", "minor", "electronic"),
    "Vocal Jazz": (100, "F", "major", "calm"),
    "Big Band Jazz": (120, "Bb", "major", "medium"),
    "Swing": (120, "Bb", "major", "medium"),
    "Musical Theatre": (100, "C", "major", "medium"),
    "Cinematic Orchestral": (85, "D", "minor", "cinematic"),
}

_MOOD_GROUPS = [
    ("aggressive", r"aggressi(?:on|ve)"),
    ("bloodthirsty", r"bloodthirsty"),
    ("energetic", r"energetic|energy"),
    ("fast-paced", r"fast-paced|fast"),
    ("hard-hitting", r"hard-hitting"),
    ("driving", r"driving"),
    ("intense", r"intense|intensity"),
    ("powerful", r"powerful"),
    ("relentless", r"relentless"),
    ("frantic", r"frantic"),
    ("chaotic", r"chaotic"),
    ("angry", r"angry|anger"),
    ("defiant", r"defiant"),
    ("triumphant", r"triumphant"),
    ("heroic", r"heroic"),
    ("epic", r"epic"),
    ("hopeful", r"hopeful"),
    ("happy", r"happy"),
    ("upbeat", r"upbeat"),
    ("joyful", r"joyful"),
    ("playful", r"playful"),
    ("romantic", r"romantic"),
    ("warm", r"warm"),
    ("gentle", r"gentle"),
    ("calm", r"calm"),
    ("peaceful", r"peaceful"),
    ("sad", r"sad"),
    ("melancholic", r"melanchol(?:y|ic)"),
    ("lonely", r"lonely"),
    ("haunting", r"haunting"),
    ("dark", r"dark"),
    ("brooding", r"brooding"),
    ("dreamy", r"dreamy"),
    ("ethereal", r"ethereal"),
    ("bittersweet", r"bittersweet"),
    ("somber", r"somber"),
    ("raw", r"raw"),
    ("menacing", r"menacing"),
    ("anthemic", r"anthemic"),
    ("slow", r"slow"),
]

_HEADLINE_MOOD = {
    "heavy_fast": "The song stays aggressive and high-energy from start to finish.",
    "heavy": "The song keeps a heavy, powerful mood from start to finish.",
    "fast": "The song keeps a bright, high-energy mood from start to finish.",
    "electronic": "The song keeps a confident, dance-ready mood from start to finish.",
    "calm": "The song keeps a calm, gentle mood from start to finish.",
    "cinematic": "The music keeps an epic, cinematic mood from start to finish.",
    "medium": "The song keeps a steady, confident mood from start to finish.",
}
_ARC = {
    "heavy_fast": "It starts at full intensity, stays relentless through the verses and choruses, and ends at the same peak.",
    "heavy": "It opens with tense restraint, builds through the verses, and reaches full power in the choruses before a heavy ending.",
    "fast": "It launches at full speed, keeps the energy high through the verses and choruses, and ends on a strong final hit.",
    "electronic": "It builds from a sparse intro into a full drop, holds the energy through the final chorus, and ends on a clean beat.",
    "calm": "It opens quietly, builds gently into the chorus, and settles back into a soft, warm close.",
    "cinematic": "It starts with a bold statement, builds through the middle sections, and closes on a strong final chord.",
    "medium": "It starts with a steady verse, opens up in the chorus, and closes on a strong final refrain.",
}
_SCENE = {
    "heavy_fast": "High-energy action scenes, intense workout sessions, or a live concert; music for pushing hard.",
    "heavy": "A live show, a hard workout, or a dramatic action scene; music with real weight.",
    "fast": "A road trip, a live show, or a high-energy playlist.",
    "electronic": "A dance floor, a late-night drive, or a party playlist.",
    "calm": "A quiet room, a late-night drive, or headphones; music for calm reflection.",
    "cinematic": "An epic fantasy film, an ancient myth, or a dramatic trailer; music for a heroic journey.",
    "medium": "Everyday listening, a commute, or a playlist for the mood.",
}
_PRODUCTION = {
    "heavy_fast": "Loud, dense modern mix with a wide wall of distorted guitars, punchy drums, and a thick low end. Heavy compression keeps the energy hard-hitting from start to finish.",
    "heavy": "Loud, full mix with distorted guitars up front, punchy drums, and a solid low end. The dynamics leave room for the chorus to hit harder.",
    "fast": "Bright, punchy mix with distorted guitars up front, a tight drum sound, and a solid low end. The vocal sits clearly on top.",
    "electronic": "Wide, clean modern mix with a deep low end, crisp highs, and a clear vocal in front.",
    "calm": "Clean, natural mix with the lead vocal in front, a warm low end, and gentle room space around the instruments.",
    "cinematic": "Wide, natural cinematic mix with a deep low end, powerful brass and drums, and a large, resonant hall reverb.",
    "medium": "Clear, balanced mix with the lead vocal in front, natural drums, and a warm low end.",
}
_GROOVE = {
    "heavy_fast": "The drums pound out a fast, hard-hitting backbeat with lots of speed. The kick and snare stay tight and driving, the bass locks with the kick, and the groove stays at full power from the first bar to the last with no half-time drop.",
    "heavy": "A heavy, steady backbeat anchors the song. The kick and snare are punchy and dry, the bass locks with the kick, and the groove opens up in the choruses before dropping back for the final verse.",
    "fast": "A fast, driving backbeat pushes the song forward. The kick and snare are tight, the bass locks with the kick, and the groove stays energetic from the first bar to the last.",
    "electronic": "A steady four-on-the-floor kick drives the track, with crisp claps and hats on the offbeats. The synth bass locks with the kick, and the groove lifts into a full drop in the chorus.",
    "calm": "A slow, gentle groove carries the song, with a soft kick and light snare or shaker. The bass stays round and simple, and the rhythm never rushes.",
    "cinematic": "The drums and timpani set a bold, heavy pulse. The rhythm grows from sparse strikes into full martial patterns, with horns and low strings locked to the drums.",
    "medium": "A steady mid-tempo backbeat holds the song together. The bass locks with the kick, and the groove opens slightly in the chorus without losing its pulse.",
}
_EMBELLISH = {
    "heavy_fast": "Tight stops, crashing cymbals, and quick tom fills mark each section change. The song ends on an abrupt, hard-hitting final chord.",
    "heavy": "Reverse cymbal swells, tom fills, and guitar feedback mark the chorus entries. The song ends on a heavy, sustained final chord.",
    "fast": "Cymbal swells, quick fills, and a ringing final chord mark the section changes.",
    "electronic": "Risers, filtered sweeps, and short drops mark the section changes. The song ends on a clean beat and a short reverb tail.",
    "calm": "Soft swells and subtle room noise mark the transitions. The song fades out on a long, gentle reverb tail.",
    "cinematic": "Cymbal swells, gong strikes, and rolling timpani mark the section changes. The piece ends on a long, resonant final chord with a hall reverb tail.",
    "medium": "Light fills and cymbal swells mark the section changes. The song ends on a clean final chord.",
}
_PRIMARY_FALLBACK = {
    "heavy_fast": "Heavily distorted electric guitars play fast, palm-muted riffs and power chords, with a driving bass and hard-hitting drums from the first bar to the last.",
    "heavy": "Distorted electric guitars carry the main riffs, with a solid bass and live drums from the first bar to the last.",
    "fast": "Distorted electric guitars play fast power-chord riffs, with a driving bass and tight drums from the first bar to the last.",
    "electronic": "Synth leads and pads carry the harmony, with a deep synth bass and a steady drum machine from the first bar to the last.",
    "calm": "Acoustic guitar or piano carries the harmony, with a soft bass and light percussion from the first bar to the last.",
    "cinematic": "A full symphony orchestra carries the piece, with low strings, violins, brass, and timpani drums from the first bar to the last.",
    "medium": "The lead instrument carries the main melody and harmony, with a bass and drums from the first bar to the last.",
}
_SECONDARY = {
    "heavy_fast": "A driving bass guitar locks tightly with the kick drum, and cymbal crashes mark the riff changes. No softer layers or clean breakdowns interrupt the attack.",
    "heavy": "A driving bass guitar locks tightly with the kick drum, and a second rhythm guitar doubles the main riffs in the choruses. No softer layers interrupt the attack.",
    "fast": "A driving bass guitar locks with the kick, and a second rhythm guitar doubles the main riffs through the chorus.",
    "electronic": "A deep synth bass locks with the kick, while pads and arpeggios fill the space between verses and lift in the chorus.",
    "calm": "A soft bass and light percussion support the main instrument, with strings or pads entering gently in the chorus.",
    "cinematic": "A large choir and sustained strings support the main theme, entering softly and growing with the brass in the climax.",
    "medium": "A bass guitar and a light keyboard pad support the main instrument, entering in the verse and lifting in the chorus.",
}


def style_strength_value(value) -> float:
    """Keep the Style strength value in its allowed range."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return STYLE_STRENGTH_DEFAULT
    if number != number or number in (float("inf"), float("-inf")):
        return STYLE_STRENGTH_DEFAULT
    return max(STYLE_STRENGTH_MIN, min(STYLE_STRENGTH_MAX, round(number, 2)))


def style_guidance(strength=None) -> tuple[float, float]:
    """Return (AR CFG, acoustic CFG) for a Style strength value.

    The AR (language model) guidance is the main control for how closely
    the song follows the Style text.  The acoustic guidance gets a smaller
    lift, so the sound keeps its energy without going harsh.
    """
    value = style_strength_value(strength)
    ar = round(value, 2)
    dit = round(max(1.4, min(2.0, 1.7 + (value - STYLE_STRENGTH_BASELINE) * 0.1)), 2)
    return ar, dit


def _clean_piece(text: str) -> str:
    piece = re.sub(r"\s+", " ", str(text or "")).strip()
    return piece.strip("-*\u2022 \t;,")


def _end_sentence(text: str) -> str:
    piece = _clean_piece(text)
    if not piece:
        return ""
    if piece[0].islower():
        piece = piece[0].upper() + piece[1:]
    if piece[-1] not in ".!?\"'":
        piece += "."
    return piece


def _as_sentences(items: list[str]) -> str:
    out: list[str] = []
    for item in items:
        sentence = _end_sentence(item)
        if sentence and sentence not in out:
            out.append(sentence)
    return " ".join(out)


def _join_words(words: list[str]) -> str:
    if not words:
        return ""
    if len(words) == 1:
        return words[0]
    if len(words) == 2:
        return words[0] + " and " + words[1]
    return ", ".join(words[:-1]) + ", and " + words[-1]


def _split_sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", str(text or "")).strip()
    if not flat:
        return []
    parts = re.split(r"(?<=[.!?])\s+", flat)
    return [_clean_piece(part) for part in parts if _clean_piece(part)]


def _scan_rules(text: str, rules, limit: int = 3) -> tuple[list[str], list[str]]:
    """Take trained genre names from the text and blank out what was used."""
    work = " " + text + " "
    labels: list[str] = []
    extras: list[str] = []
    for rule in rules:
        pattern, mapped = rule[0], rule[1]
        extra = rule[2] if len(rule) > 2 else ""
        while len(labels) < limit:
            match = re.search(pattern, work, re.IGNORECASE)
            if not match:
                break
            for label in mapped:
                if label not in labels and len(labels) < limit:
                    labels.append(label)
            if extra and extra not in extras:
                extras.append(extra)
            work = work[: match.start()] + " " + work[match.end() :]
    return labels, extras


def _extract_genres(text: str) -> tuple[list[str], list[str]]:
    labels, extras = _scan_rules(text, _UNSUPPORTED_GENRE_RULES, 3)
    # Remove unsupported names here too, so "thrash punk metal" does not
    # also add Pop Punk from the word "punk".
    work = " " + text + " "
    for pattern, _mapped, _extra in _UNSUPPORTED_GENRE_RULES:
        work = re.sub(pattern, " ", work, flags=re.IGNORECASE)
    more, _ = _scan_rules(work.strip(), _GENRE_TERM_RULES, 3)
    for label in more:
        if label not in labels and len(labels) < 3:
            labels.append(label)
    return labels, extras


def _profile_for(labels: list[str], text: str) -> str:
    for label in labels:
        if label in _GENRE_DEFAULTS:
            return _GENRE_DEFAULTS[label][3]
    low = text.lower()
    if re.search(r"\b(synth|electronic|edm|house|techno|trance|dubstep)\b", low):
        return "electronic"
    if re.search(r"\b(acoustic|gentle|soft|ballad|lullaby|piano|folk|ambient)\b", low):
        return "calm"
    if re.search(r"\b(distorted|heavy|pounding|hard-hitting|aggressive|metal)\b", low):
        return "heavy"
    if re.search(r"\b(fast|fast-paced|punk|rock|upbeat)\b", low):
        return "fast"
    return "medium"


def _fallback_genres(text: str) -> list[str]:
    low = text.lower()
    if re.search(r"\b(synth|electronic|edm|house|techno|trance|dubstep)\b", low):
        return ["Electronic Pop"]
    if re.search(r"\b(acoustic|folk|singer-songwriter)\b", low):
        return ["Acoustic Folk", "Folk"]
    if re.search(r"\b(piano|ballad)\b", low) and not re.search(r"\b(guitar|drums)\b", low):
        return ["Pop Ballad"] if re.search(r"\b(slow|ballad)\b", low) else ["Pop"]
    if re.search(r"\b(jazz|saxophone)\b", low):
        return ["Vocal Jazz"]
    if re.search(r"\b(country|americana)\b", low):
        return ["Country"]
    if re.search(r"\b(heavy|distorted|aggressive|hard-hitting|pounding)\b", low) and re.search(
        r"\b(guitar|riff|drum)\b", low
    ):
        return ["Hard Rock", "Alternative Metal"]
    if re.search(r"\b(guitar|riff|drums?|punk|rock)\b", low):
        return ["Alternative Rock"]
    return ["Pop"]


def _explicit_bpm(text: str) -> int | None:
    for pattern in (
        r"\b(\d{2,3})\s*(?:bpm|beats per minute)\b",
        r"\bbpm\s*(?:is|of|:|=)?\s*(\d{2,3})\b",
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = int(match.group(1))
            if 40 <= value <= 240:
                return value
    return None


def _guess_bpm(labels: list[str], profile: str, text: str) -> int:
    base = 110
    for label in labels:
        if label in _GENRE_DEFAULTS:
            base = _GENRE_DEFAULTS[label][0]
            break
    low = text.lower()
    if re.search(r"\bvery slow\b", low):
        base = min(base, 62)
    elif re.search(r"\b(slow|slowly|gentle|calm)\b", low):
        base = min(base, 75)
    elif re.search(r"\b(mid-?tempo|moderate)\b", low):
        base = min(base, 100)
    if re.search(r"\b(fast|fast-paced|rapid|speedy|quick|frantic|blistering|relentless)\b", low):
        if profile not in ("calm", "heavy_fast"):
            base = max(base, 160)
    if profile == "heavy_fast":
        base = max(base, 170)
    return max(50, min(220, int(base)))


def _explicit_key(text: str) -> tuple[str, str] | None:
    match = re.search(
        r"\bkey\s*(?:is|of|:|=)?\s*([A-Ga-g][#b]?)\b(?:\s*,?\s*(?:and\s+)?scale\s*(?:is|:|=)?\s*(major|minor|maj|min))?",
        text,
        re.IGNORECASE,
    )
    if match:
        key = match.group(1)[0].upper() + match.group(1)[1:]
        scale = (match.group(2) or "").lower()
        if scale in ("maj", "major"):
            scale = "major"
        elif scale in ("min", "minor"):
            scale = "minor"
        else:
            near = re.search(r"\b(major|minor|maj|min)\b", text[match.end() : match.end() + 30], re.IGNORECASE)
            scale = (near.group(1).lower() if near else "")
            scale = "major" if scale in ("maj", "major") else ("minor" if scale in ("min", "minor") else "")
        return key, scale
    match = re.search(r"\b([A-G][#b]?)\s*(major|minor)\b", text)
    if match:
        return match.group(1), match.group(2)
    match = re.search(r"\b([A-G][#b]?)\s*(major|minor)\b", text, re.IGNORECASE)
    if match and not (match.group(1) == "A" and text[max(0, match.start() - 1) : match.start()].strip().lower() == "a"):
        return match.group(1), match.group(2)
    return None


def _guess_key(labels: list[str], profile: str, text: str, explicit) -> tuple[str, str]:
    key, scale = "", ""
    if explicit:
        key, scale = explicit
    if not key:
        for label in labels:
            if label in _GENRE_DEFAULTS:
                key = _GENRE_DEFAULTS[label][1]
                scale = _GENRE_DEFAULTS[label][2]
                break
    if not key:
        key, scale = ("C", "major") if profile in ("calm", "medium", "fast", "electronic") else ("E", "minor")
    if not scale:
        low = text.lower()
        if re.search(r"\b(sad|dark|melanchol|lonely|somber|angry|menacing)\b", low):
            scale = "minor"
        elif re.search(r"\b(happy|upbeat|joyful|bright|hopeful)\b", low):
            scale = "major"
        elif profile in ("heavy", "heavy_fast"):
            scale = "minor"
        else:
            key = "G" if key == "C" else key
            scale = "major"
    return key, scale


def _parse_labels(text: str) -> tuple[list[tuple[str, str]], str]:
    matches = list(_STYLE_LABEL_RE.finditer(text))
    if not matches:
        return [], text
    parts: list[tuple[str, str]] = []
    plain_before = _clean_piece(text[: matches[0].start()])
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        value = _clean_piece(text[match.end() : end])
        if value:
            parts.append((_LABEL_FIELD[match.group(1).lower()], value))
    return parts, plain_before


def _split_genre_lead(sentence: str) -> tuple[str, str] | None:
    """Split "Thrash metal, with heavy guitars and drums" into genre and band."""
    for pattern in (
        r"^(.*?)(?:,\s*with\b|\s+with\b)(.+)$",
        r"^(.*?),\s*(.+)$",
    ):
        match = re.match(pattern, sentence, re.IGNORECASE)
        if not match:
            continue
        prefix = _clean_piece(match.group(1))
        suffix = _clean_piece(match.group(2))
        if (
            prefix
            and suffix
            and len(prefix.split()) <= 9
            and _GENRE_HINT_RE.search(prefix)
            and _INSTRUMENT_WORD_RE.search(suffix)
            and not _VOCAL_WORD_RE.search(suffix)
        ):
            return prefix, suffix
    return None


def _route_sentence(
    sentence: str,
    first: bool,
    instrumental: bool,
    buckets: dict[str, list[str]],
) -> None:
    piece = _clean_piece(sentence)
    if not piece:
        return
    if not instrumental:
        vocals = len(_VOCAL_WORD_RE.findall(piece))
        instruments = len(_INSTRUMENT_WORD_RE.findall(piece))
        moods = len(_MOOD_WORD_RE.findall(piece))
        if first and instruments and not vocals:
            split = _split_genre_lead(piece)
            if split:
                buckets["global"].append(split[0])
                buckets["arrangement"].append(split[1])
                return
        if vocals and vocals >= instruments:
            buckets["vocals"].append(piece)
            return
        if instruments and not (moods >= 2 and instruments <= 1):
            buckets["arrangement"].append(piece)
            return
    if _SCENE_WORD_RE.search(piece) and not _PRODUCTION_WORD_RE.search(piece):
        buckets["scene"].append(piece)
    elif _PRODUCTION_WORD_RE.search(piece):
        buckets["production"].append(piece)
    elif _MOOD_WORD_RE.search(piece):
        buckets["mood"].append(piece)
    else:
        buckets["global"].append(piece)


def _mood_extra(text: str, base: str) -> str:
    present = base.lower()
    found: list[str] = []
    for display, pattern in _MOOD_GROUPS:
        if re.search(r"\b(?:" + pattern + r")\b", text, re.IGNORECASE) and not re.search(
            r"\b(?:" + pattern + r")\b", present, re.IGNORECASE
        ):
            if display not in found:
                found.append(display)
    if not found:
        return ""
    return "The mood is " + _join_words(found) + "."


def _vocal_fields(
    text: str, vocal_items: list[str], profile: str, instrumental: bool
) -> tuple[str, str, str, str]:
    if instrumental:
        return (
            "Instrumental, no vocals.",
            "No sung or spoken vocal. The lead instrument carries the melody from the first bar to the last.",
            "No backing vocals or harmony layers are present.",
            "No vocal effects; the mix stays instrumental.",
        )

    has_male = bool(re.search(r"\b(male|man|men|boy|gentleman)\b", text, re.IGNORECASE))
    has_female = bool(re.search(r"\b(female|woman|women|girl|lady)\b", text, re.IGNORECASE))
    duet = bool(re.search(r"\b(duet|both voices|male and female|female and male)\b", text, re.IGNORECASE))
    if (has_male and has_female) or duet:
        roster = "Singer A (Female) and Singer B (Male)"
    elif has_female:
        roster = "Singer A (Female)"
    elif has_male:
        roster = "Singer A (Male)"
    else:
        roster = "Singer A"

    style_parts: list[str] = []
    if vocal_items:
        first = vocal_items[0]
        match = re.search(r"\b(who|that)\s+(.+)$", first, re.IGNORECASE)
        if match and len(match.group(2).split()) >= 2:
            head = _clean_piece(first[: match.start()])
            tail = _clean_piece(match.group(2))
            gender = roster + ". " + (_end_sentence(head) if head else "")
            style_parts.append(tail)
            style_parts.extend(vocal_items[1:])
        else:
            head, comma, tail = first.partition(",")
            head = _clean_piece(head)
            tail = _clean_piece(tail)
            if (
                comma
                and head
                and len(tail.split()) >= 3
                and re.search(r"\b(vocal|vocals|singer|voice|vocalist|tenor|baritone|soprano|alto|rapper)\s*$", head, re.IGNORECASE)
            ):
                gender = roster + ". " + _end_sentence(head)
                style_parts.append(tail)
                style_parts.extend(vocal_items[1:])
            else:
                gender = roster + ". " + _as_sentences(vocal_items)
                if len(vocal_items) > 1:
                    style_parts.extend(vocal_items[1:])
    else:
        gender = roster + ". A clear lead vocal with a natural timbre."
        style_parts.append("Sings the melody clearly and stays steady on pitch.")

    if style_parts:
        style = _as_sentences(style_parts)
    else:
        style = _as_sentences(vocal_items) or "Sings the melody clearly with a steady delivery."
    if not _ARC_WORD_RE.search(style):
        if profile in ("heavy_fast", "heavy"):
            style += " The delivery stays full-throated and relentless from the first verse to the final chorus."
        elif profile == "calm":
            style += " The delivery stays close and gentle in the verses and opens slightly in the chorus."
        else:
            style += " The delivery stays steady from the first verse through the final chorus."
    gender = gender.strip()
    if not gender.endswith("."):
        gender += "."
    if _clean_piece(gender) == roster + ".":
        gender = roster + ". A clear lead vocal with a natural timbre."

    low = text.lower()
    all_sents = _split_sentences(text)
    if re.search(r"\b(no|without)\s+(distinct\s+)?(backing|harmony|harmonies)", low):
        harmony = "No distinct backing vocals or harmony layers are present; the lead vocal carries the song alone."
    elif re.search(r"\b(backing|harmon(?:y|ies)|choir|gang vocal|stacked vocal|double(?:d|s)? vocal)\b", low):
        hits = [s for s in all_sents if re.search(r"\b(backing|harmon|choir|gang vocal|stacked|double)\b", s, re.IGNORECASE)]
        harmony = _as_sentences(hits[:2]) if hits else "Stacked backing vocals and harmonies enter in the chorus and lift the final chorus."
    else:
        harmony = "No distinct backing vocals or harmony layers are present; the lead vocal carries the song alone."

    if re.search(r"\b(reverb|delay|dry|autotune|auto-tune|pitch correction|saturation|compression|echo)\b", low):
        hits = [s for s in all_sents if re.search(r"\b(reverb|delay|dry|autotune|auto-tune|pitch correction|saturation|compression|echo)\b", s, re.IGNORECASE)]
        vocal_fx = _as_sentences(hits[:2]) if hits else _default_vocal_fx(profile)
    else:
        vocal_fx = _default_vocal_fx(profile)
    return gender, style, harmony, vocal_fx


def _default_vocal_fx(profile: str) -> str:
    if profile == "cinematic":
        return "A wide hall reverb places the voices in a large cinematic space."
    if profile in ("heavy_fast", "heavy"):
        return "Dry, upfront lead vocal with light saturation and no pitch correction, keeping the performance raw and aggressive."
    if profile == "calm":
        return "A close, dry lead vocal with a soft plate reverb tail keeps the delivery intimate."
    if profile == "electronic":
        return "A clean lead vocal with light compression, a short delay throw at phrase ends, and a touch of plate reverb."
    return "Light plate reverb and gentle compression keep the lead vocal clear in front."


def structure_caption(style: str, instrumental_hint: bool = False) -> str:
    """Build the Structured Caption that MiniMax Music 3 was trained on.

    Text that already has a heading line (Global Metadata, Vocal Details, or
    Arrangement) is kept as written.  Other text is read for genre, singer,
    instruments, mood, and production details, then written into the full
    three-heading, eleven-label layout.  Missing backing details get musical
    defaults for the genre, so general text still gives the model a complete
    caption.  A tempo or key is added only when the Style text gives one.
    When it does not, the model picks it during the song, and the seed can
    change it.  instrumental_hint=True builds the caption for an instrumental
    song even when the Style text does not say so.
    """
    text = str(style or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return text
    if _CAPTION_HEADING_RE.search(text):
        return text

    flat = re.sub(r"\s+", " ", text).strip()
    instrumental = bool(instrumental_hint or _INSTRUMENTAL_RE.search(flat))
    labels, extras = _extract_genres(flat)
    if not labels:
        labels = _fallback_genres(flat)
    profile = _profile_for(labels, flat)
    explicit_bpm = _explicit_bpm(flat)
    bpm = explicit_bpm
    if bpm is None:
        bpm = _guess_bpm(labels, profile, flat)
    if bpm >= 160 and profile in ("heavy", "medium", "fast"):
        profile = "heavy_fast" if profile == "heavy" else "fast"
    elif bpm >= 130 and profile == "calm":
        # An explicit faster tempo overrides a calm genre preset, so the
        # caption does not ask for a slow groove and a fast BPM at once.
        profile = "medium"
    elif bpm <= 85 and profile not in ("heavy", "heavy_fast", "calm", "cinematic"):
        profile = "calm"
    explicit_key = _explicit_key(flat)
    if explicit_key is not None:
        key, scale = _guess_key(labels, profile, flat, explicit_key)
    else:
        key, scale = "", ""
    genre_line = " / ".join(labels[:3])
    basic_parts = []
    if explicit_bpm is not None:
        basic_parts.append(f"bpm is {explicit_bpm}.")
    if key:
        basic_parts.append(f"key is {key}, and scale is {scale}.")
    basic_parts.append(genre_line + ".")
    basic_attributes = " ".join(basic_parts)

    parsed, plain_before = _parse_labels(flat)
    buckets: dict[str, list[str]] = {
        "global": [], "vocals": [], "arrangement": [], "mood": [],
        "production": [], "scene": [],
    }
    first_plain = True
    for sentence in _split_sentences(plain_before):
        _route_sentence(sentence, first_plain, instrumental, buckets)
        first_plain = False
    for field, value in parsed:
        sentences = _split_sentences(value)
        if field == "style":
            for index, sentence in enumerate(sentences):
                _route_sentence(sentence, first_plain and index == 0, instrumental, buckets)
            first_plain = False
        elif field == "genre":
            for sentence in sentences[1:]:
                _route_sentence(sentence, False, instrumental, buckets)
        elif field == "vocals":
            if instrumental:
                _route_sentence(value, False, instrumental, buckets)
            else:
                buckets["vocals"].extend(sentences or [value])
        elif field == "arrangement":
            buckets["arrangement"].extend(sentences or [value])
        elif field == "mood":
            buckets["mood"].extend(sentences or [value])
        elif field == "production":
            buckets["production"].extend(sentences or [value])
        elif field == "scene":
            buckets["scene"].extend(sentences or [value])

    # Global Metadata
    progression = _as_sentences(buckets["mood"])
    extra_mood = _mood_extra(flat, progression)
    if extra_mood:
        progression = (progression + " " + extra_mood).strip()
    if not progression:
        progression = _HEADLINE_MOOD.get(profile, _HEADLINE_MOOD["medium"])
    if not _ARC_WORD_RE.search(progression):
        progression += " " + _ARC.get(profile, _ARC["medium"])

    scene = _as_sentences(buckets["scene"]) or _SCENE.get(profile, _SCENE["medium"])
    production = _as_sentences(buckets["production"])
    if not production:
        production = _PRODUCTION.get(profile, _PRODUCTION["medium"])
    elif len(production.split()) < 7:
        production += " " + _PRODUCTION.get(profile, _PRODUCTION["medium"])

    # Vocal Details
    gender, vocal_style, harmony, vocal_fx = _vocal_fields(
        flat, buckets["vocals"], profile, instrumental
    )

    # Arrangement
    primary = _as_sentences(buckets["arrangement"])
    if extras:
        primary = (primary + " " + " ".join(_end_sentence(item) for item in extras)).strip()
    if primary:
        if not re.search(r"\b(from the|throughout|to the last|to the final|present)\b", primary, re.IGNORECASE):
            if profile in ("heavy_fast", "heavy"):
                primary += " The core sound stays from the opening riff to the final chord."
            elif profile in ("calm", "cinematic"):
                primary += " The arrangement carries from the first bar to the last."
            else:
                primary += " The core sound stays from the intro through the outro."
    else:
        primary = _PRIMARY_FALLBACK.get(profile, _PRIMARY_FALLBACK["medium"])

    low = flat.lower()
    has_support = bool(
        re.search(r"\b(bass|synth|pad|piano|keys|keyboard|strings|organ|second guitar|rhythm guitar|shaker|percussion)\b", low)
        and len(_INSTRUMENT_WORD_RE.findall(_as_sentences(buckets["arrangement"]))) >= 2
    )
    if has_support:
        secondary = "No additional lead instruments are added; the supporting parts stay steady under the main instruments, with no sudden drops."
    else:
        secondary = _SECONDARY.get(profile, _SECONDARY["medium"])

    groove = _GROOVE.get(profile, _GROOVE["medium"])
    embellish = _EMBELLISH.get(profile, _EMBELLISH["medium"])

    lines = [
        "Global Metadata",
        f"Basic Attributes: {basic_attributes}",
        f"Global Emotional Progression: {progression}",
        f"Application Scenarios & Imagery: {scene}",
        f"Sonics & Production Profile: {production}",
        "Vocal Details",
        f"Vocal Gender & Timbre: {gender}",
        f"Vocal Style: {vocal_style}",
        f"Harmony/Backing Vocals: {harmony}",
        f"Vocal FX: {vocal_fx}",
        "Arrangement",
        "Instrument Lifecycle Description (Primary/Secondary Layering):",
        f"Primary: {primary}",
        f"Secondary: {secondary}",
        f"Groove & Foundation Progression: {groove}",
        f"Embellishments, Textures & Spatial FX: {embellish}",
    ]
    return "\n".join(lines)


def _unlink_quietly(path: Path | None) -> None:
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _missing_files() -> list[str]:
    missing = []
    if not CLI_PATH.is_file():
        missing.append("runtime/audiocpp_cli.exe")
    for name in RUNTIME_REQUIRED:
        if not (RUNTIME_DIR / name).is_file():
            missing.append("runtime/" + name)
    for name in MODEL_REQUIRED:
        if not (MODEL_DIR / name).is_file():
            missing.append("models/MiniMax-Music3-GGUF/" + name)
    # Drop duplicates while keeping the order.
    return list(dict.fromkeys(missing))


def _missing_cuda_files() -> list[str]:
    """List the GPU (CUDA) engine and model files that are missing."""
    missing = []
    if not CUDA_SERVER_PATH.is_file():
        missing.append("cuda_runtime/mm-server.exe")
    for name in CUDA_RUNTIME_REQUIRED:
        if not (CUDA_RUNTIME_DIR / name).is_file():
            missing.append("cuda_runtime/" + name)
    for name in CUDA_MODEL_REQUIRED:
        if not (CUDA_MODEL_DIR / name).is_file():
            missing.append("models/MiniMax-Music3-CUDA-8GB/" + name)
    return list(dict.fromkeys(missing))


def pick_backend(use_gpu) -> str | None:
    """Pick the engine for the files that are ready.

    Tick "Use GPU": use the GPU when its files are ready; if not, use the CPU
    when the CPU files are ready.  Do not tick it: use the CPU when ready; if
    not, use the GPU files (the set that is installed).  None means neither
    set is complete.
    """
    cpu_ok = not _missing_files()
    gpu_ok = not _missing_cuda_files()
    if use_gpu:
        if gpu_ok:
            return "cuda"
        if cpu_ok:
            return "cpu"
    else:
        if cpu_ok:
            return "cpu"
        if gpu_ok:
            return "cuda"
    return None


def _missing_lines() -> str:
    """Short list of missing files for both versions, for an error box."""
    cpu_missing = _missing_files()
    cuda_missing = _missing_cuda_files()
    lines = []
    for title, items in (("CPU files missing", cpu_missing), ("GPU files missing", cuda_missing)):
        if items:
            shown = ", ".join(items[:4])
            if len(items) > 4:
                shown += f", and {len(items) - 4} more"
            lines.append(title + ": " + shown)
    return "\n".join(lines)


def _free_tcp_port() -> int:
    """Find a free local port for the GPU engine's private web server."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(url: str, payload=None, timeout: float = 30.0) -> dict:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    return json.loads(raw.decode("utf-8"))


def _multipart_audio(content_type: str, body: bytes) -> bytes | None:
    """Return the first audio part of a multipart/mixed answer from mm-server."""
    match = re.search(r'boundary="?([^";]+)"?', content_type or "", re.IGNORECASE)
    if not match:
        return None
    marker = b"--" + match.group(1).strip().encode("latin-1", "replace")
    for part in body.split(marker):
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if not part or part.startswith(b"--"):
            continue
        head, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        headers = head.decode("latin-1", "replace").lower()
        if "audio/" in headers or ".wav" in headers:
            return data
    return None


def clean_log_line(line: str) -> str:
    return _ANSI_RE.sub("", line).strip()


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.getnframes()
        return frames / float(rate) if rate else 0.0


def cpu_count() -> int:
    """Number of logical CPU threads on this computer (at least 1)."""
    return max(1, os.cpu_count() or 1)


def default_threads() -> int:
    """Thread count for a new install: all detected CPUs, up to the 256 cap."""
    return min(cpu_count(), MAX_THREADS)


def _thread_count(requested=None) -> int:
    """Pick the CPU thread count.

    A positive number from the app is used as given, from 1 to the fixed cap
    of 256, even if it is larger than the detected CPU count.  No number
    means all detected logical CPUs (up to 256).  The MM3_THREADS environment
    variable still works when the engine is called without a number.
    """
    if isinstance(requested, int) and not isinstance(requested, bool) and requested > 0:
        return min(requested, MAX_THREADS)
    override = os.environ.get("MM3_THREADS", "").strip()
    if override.isdigit() and int(override) > 0:
        return min(int(override), MAX_THREADS)
    return default_threads()


def _priority_key(value) -> str:
    """Return a known priority key; an unknown or empty value means Normal."""
    key = str(value or "").strip().lower()
    return key if key in PRIORITY_FLAGS else DEFAULT_PRIORITY


_INVALID_NAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *("COM%d" % number for number in range(1, 10)),
    *("LPT%d" % number for number in range(1, 10)),
}


def safe_song_name(name: str) -> str:
    """Make a song name that is safe in a Windows file name.

    Remove characters that Windows does not allow in a file name, and fix
    names that Windows reserves.  An empty name becomes "song".
    """
    text = str(name or "")
    text = re.sub(r"[\x00-\x1f]", " ", text)
    text = _INVALID_NAME_RE.sub("", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    if len(text) > MAX_SONG_NAME:
        text = text[:MAX_SONG_NAME].rstrip(" .")
    if not text:
        return "song"
    if text.upper() in _RESERVED_NAMES:
        text = text + "_song"
    return text


PROGRESS_RATE_SAMPLES = 6      # average the speed from this many recent checks
PROGRESS_SAVE_PERCENT = 0.99   # keep the last 1% for saving the WAV file
PROGRESS_DEFAULT_AR_SHARE = 0.5

_AR_FRAME_RE = re.compile(r"\[AR\] Frame\s+(\d+)\s*/\s*(\d+)")
_DIT_WINDOW_RE = re.compile(r"\[DiT\] Window\s+(\d+)\s*/\s*(\d+)")
_AR_END_RE = re.compile(r"\[AR\] Song \d+: end of audio token at frame (\d+)")
_AR_SONG_FRAMES_RE = re.compile(r"\[AR\] Song \d+: (\d+) frames \(")
_AR_TOTAL_RE = re.compile(r"\[AR\]\s+(\d+)\s+frames total,\s+([\d.]+)\s*s")
_DIT_TOTAL_RE = re.compile(r"\[DiT\]\s+CFG=[\d.]+\s*,\s*(\d+)\s+windows\s*,\s*([\d.]+)\s*s")


def dit_windows_for_frames(frames) -> int:
    """Synthesis windows for a frame count (200 frame window, 100 frame hop)."""
    try:
        count = int(frames)
    except (TypeError, ValueError):
        return 0
    if count <= 0:
        return 0
    if count <= 200:
        return 1
    return (count - 100 + 99) // 100


def progress_now(state, now=None):
    """Extrapolate a ProgressTracker snapshot to the current time.

    Returns None when the engine has not printed a progress line yet.
    """
    if not isinstance(state, dict) or not state.get("progress_found"):
        return None
    now = time.monotonic() if now is None else float(now)
    fraction = float(state.get("fraction") or 0.0)
    rate = state.get("rate")
    updated = state.get("updated")
    speed = float(rate) if rate and rate > 0 else None
    end = float(state.get("stage_end", PROGRESS_SAVE_PERCENT))
    stage = state.get("stage")
    if speed is not None and updated is not None and now > updated:
        moved = fraction + speed * (now - float(updated))
        fraction = end if moved >= end else moved
    fraction = max(0.0, min(PROGRESS_SAVE_PERCENT, fraction))

    def positive(key):
        value = state.get(key)
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return value if value > 0 else None

    ar_share = positive("ar_share") or PROGRESS_DEFAULT_AR_SHARE
    fill = positive("frame_fill") or 1.0
    fill = min(1.0, max(0.05, fill))
    cost = positive("dit_step_cost")
    steps = positive("steps")
    ar_frames = positive("ar_frames")
    ar_budget = positive("ar_budget")
    dit_windows = positive("dit_windows")
    done = int(state.get("done") or 0)
    total = int(state.get("total") or 0)

    remaining = None
    if stage == "ar":
        if speed is not None and ar_budget and ar_share > 0:
            # The frame counter goes up to the budget.  It can stop early, when
            # the model writes its end-of-audio token.  Use the typical frame
            # count from earlier songs while the song is below it.  If the
            # song runs past that count, use the full budget.
            frame_rate = speed * ar_budget / ar_share
            if frame_rate > 0:
                use_fill = cost is not None and steps is not None and fill < 0.999
                expected = min(int(ar_budget), int(round(ar_budget * fill)))
                # Add the frames expected since the last engine line.
                done_now = int(round(fraction * ar_budget / ar_share))
                done_now = max(done, min(int(ar_budget), done_now))
                target = expected if use_fill and done_now < expected else int(ar_budget)
                ar_left = max(0.0, (target - done_now) / frame_rate)
                dit_left = None
                if cost is not None and steps is not None:
                    windows = dit_windows_for_frames(target)
                    if windows > 0:
                        dit_left = windows * steps * cost
                if dit_left is None and target >= ar_budget:
                    # No learned synthesis cost yet: use the older guess.
                    dit_left = max(0.0, (PROGRESS_SAVE_PERCENT - ar_share) / speed)
                if dit_left is not None:
                    remaining = ar_left + dit_left
    elif stage == "dit":
        if speed is not None:
            remaining = max(0.0, (1.0 - fraction) / speed)
        else:
            # When the frame stage ends, use its real frame count to estimate
            # the remaining synthesis windows.
            if total > 0:
                windows_left = max(0, total - done)
            elif ar_frames is not None:
                windows_left = dit_windows_for_frames(ar_frames)
            elif dit_windows is not None:
                windows_left = int(dit_windows)
            else:
                windows_left = None
            if windows_left is not None and cost is not None and steps is not None:
                remaining = windows_left * steps * cost
    return {
        "fraction": fraction,
        "rate": speed,
        "remaining": remaining,
        "stage": stage,
        "done": done,
        "total": total,
        "detail": str(state.get("detail") or ""),
    }


class ProgressTracker:
    """Read the engine's progress lines and estimate percent done and time left.

    The engine prints one ``[AR] Frame done/total`` line for every 100 audio
    frames while the language model writes them, then one ``[DiT] Window
    done/total`` line for every synthesis window.  The first stage takes
    ``ar_share`` of the work and the second stage takes the rest, up to
    PROGRESS_SAVE_PERCENT.  The speed is the mean of the last few stage speed
    samples, so one slow or fast line does not move the estimate much.
    """

    def __init__(
        self,
        ar_share=PROGRESS_DEFAULT_AR_SHARE,
        frame_fill=1.0,
        dit_step_cost=None,
        steps=0,
    ):
        try:
            share = float(ar_share)
        except (TypeError, ValueError):
            share = PROGRESS_DEFAULT_AR_SHARE
        self.ar_share = min(0.90, max(0.10, share))
        try:
            fill = float(frame_fill)
        except (TypeError, ValueError):
            fill = 1.0
        self.frame_fill = min(1.0, max(0.05, fill))
        try:
            cost = float(dit_step_cost) if dit_step_cost is not None else None
        except (TypeError, ValueError):
            cost = None
        self.dit_step_cost = cost if cost and cost > 0 else None
        try:
            self.steps = max(0, int(steps or 0))
        except (TypeError, ValueError):
            self.steps = 0
        self.stage = None
        self.stage_done = 0
        self.stage_total = 0
        self.stage_fraction = 0.0
        self.stage_end = self.ar_share
        self.job_fraction = 0.0
        self.rate = None
        self.updated = None
        self.ar_seconds = None
        self.dit_seconds = None
        self.ar_frames = None
        self.ar_budget = None
        self.dit_windows = None
        self._rates: list[float] = []
        self._last_fraction = None
        self._last_time = None

    def feed(self, line, now=None) -> bool:
        """Read one engine log line.  Return True when the progress changes."""
        text = str(line or "")
        now = time.monotonic() if now is None else float(now)
        match = _AR_FRAME_RE.search(text)
        if match:
            done, total = int(match.group(1)), int(match.group(2))
            if total <= 0:
                return False
            self.ar_budget = total
            fraction = min(1.0, max(0.0, done / float(total)))
            return self._advance("ar", 0.0, self.ar_share, fraction, done, total, now)
        match = _DIT_WINDOW_RE.search(text)
        if match:
            done, total = int(match.group(1)), int(match.group(2))
            if total <= 0:
                return False
            self.dit_windows = total
            fraction = min(1.0, max(0.0, done / float(total)))
            return self._advance(
                "dit", self.ar_share, PROGRESS_SAVE_PERCENT, fraction, done, total, now
            )
        match = _AR_END_RE.search(text)
        if match:
            # "end of audio token at frame N" means N frames were kept (0..N-1).
            self.ar_frames = max(0, int(match.group(1)) - 1)
            self._enter_dit(now)
            return True
        match = _AR_SONG_FRAMES_RE.search(text)
        if match:
            self.ar_frames = int(match.group(1))
            self._enter_dit(now)
            return True
        match = _AR_TOTAL_RE.search(text)
        if match:
            self.ar_frames = int(match.group(1))
            self.ar_seconds = float(match.group(2))
            self._enter_dit(now)
            return True
        match = _DIT_TOTAL_RE.search(text)
        if match:
            self.dit_windows = int(match.group(1))
            self.dit_seconds = float(match.group(2))
            return True
        return False

    def _enter_dit(self, now) -> bool:
        """Move from the frame stage to the synthesis stage, once."""
        if self.stage == "dit":
            return False
        self.stage = "dit"
        self.stage_done = 0
        self.stage_total = 0
        self.stage_fraction = 0.0
        self.stage_end = PROGRESS_SAVE_PERCENT
        self.job_fraction = self.ar_share
        self.rate = None
        self._rates = []
        self._last_fraction = None
        self._last_time = None
        self.updated = now
        return True

    def _advance(self, stage, start, end, stage_fraction, done, total, now) -> bool:
        target = start + (end - start) * stage_fraction
        if self.stage != stage:
            self.stage = stage
            self.stage_end = end
            self.rate = None
            self._rates = []
            self._last_fraction = target
            self._last_time = now
        elif self._last_fraction is None:
            self._last_fraction = target
            self._last_time = now
        elif now > self._last_time and target > self._last_fraction:
            sample = (target - self._last_fraction) / (now - self._last_time)
            self._rates.append(sample)
            if len(self._rates) > PROGRESS_RATE_SAMPLES:
                del self._rates[:-PROGRESS_RATE_SAMPLES]
            self.rate = sum(self._rates) / len(self._rates)
            self._last_fraction = target
            self._last_time = now
        elif target < self._last_fraction:
            # A count went back (this should not happen).  Start the average again.
            self._rates = []
            self.rate = None
            self._last_fraction = target
            self._last_time = now
        self.stage_fraction = stage_fraction
        self.stage_done = done
        self.stage_total = total
        self.job_fraction = target
        self.updated = now
        return True

    def snapshot(self, now=None) -> dict:
        """State for the window.  Call progress_now() to add time since this snapshot."""
        return {
            "progress_found": self.stage is not None,
            "stage": self.stage,
            "done": self.stage_done,
            "total": self.stage_total,
            "detail": (
                f"{self.stage_done}/{self.stage_total}"
                if self.stage and self.stage_total > 0
                else ""
            ),
            "fraction": self.job_fraction,
            "rate": self.rate,
            "updated": self.updated,
            "stage_end": self.stage_end,
            "ar_share": self.ar_share,
            "ar_seconds": self.ar_seconds,
            "dit_seconds": self.dit_seconds,
            "ar_frames": self.ar_frames,
            "ar_budget": self.ar_budget,
            "dit_windows": self.dit_windows,
            "frame_fill": self.frame_fill,
            "dit_step_cost": self.dit_step_cost,
            "steps": self.steps,
        }


class Engine:
    """Checks the local files and runs the CPU or the GPU engine for each song."""

    def load(self, on_status=None) -> str:
        if on_status is not None:
            on_status("Checking the CPU and GPU engine files...")
        cpu_missing = _missing_files()
        cuda_missing = _missing_cuda_files()
        if cpu_missing and cuda_missing:
            raise SetupNeededError(
                "Setup is not complete. Neither the CPU version nor the GPU (CUDA) version has all its files.\n\n"
                + _missing_lines()
                + "\n\nClose this window. Double-click SETUP.bat for the CPU version (about 8.1 GB), "
                "or SETUP_CUDA.bat for the NVIDIA GPU version for 8 GB cards (about 7.1 GB download). "
                "Setup needs an internet connection. After setup, the app works offline."
            )
        parts = []
        if not cpu_missing:
            parts.append("CPU engine ready. Compressed MiniMax Music 3 model found (about 8.1 GB).")
        if not cuda_missing:
            parts.append("GPU (CUDA) engine ready. 8 GB MiniMax Music 3 model found (about 6.5 GB).")
        if cpu_missing:
            parts.append("CPU files are not complete; the app will use the GPU version.")
        elif cuda_missing:
            parts.append("GPU files are not installed (SETUP_CUDA.bat is optional).")
        return " ".join(parts)

    def generate(self, job, stop_event, on_progress=None, on_status=None, on_log=None) -> dict:
        style = str(job.get("style", "")).strip()
        lyrics = tidy_lyrics(str(job.get("lyrics", "")))
        if not style:
            raise ValueError("Type a style in the Style box first.")
        if not lyrics:
            # An empty Lyrics box means an instrumental song.
            lyrics = "[instrumental]"
        if len(style) + len(lyrics) > MAX_TEXT_CHARS:
            raise ValueError(
                "The style and lyrics are too long for this app. "
                f"Keep the two boxes together under {MAX_TEXT_CHARS:,} characters and try again."
            )

        backend = pick_backend(job.get("use_gpu"))
        if backend is None:
            raise SetupNeededError(
                "Setup is not complete. No complete engine file set was found.\n\n"
                + _missing_lines()
                + "\n\nRun SETUP.bat for the CPU version, or SETUP_CUDA.bat for the GPU version, then start the app again."
            )
        if job.get("use_gpu") and backend == "cpu":
            if on_log is not None:
                on_log("GPU requested, but the GPU files are not complete; using the CPU engine instead.")
        elif not job.get("use_gpu") and backend == "cuda":
            if on_log is not None:
                on_log("CPU files are not complete; using the GPU (CUDA) engine instead.")

        ar_cfg, dit_cfg = style_guidance(job.get("style_strength"))
        instrumental_lyrics = lyrics.strip().lower() in ("[instrumental]", "instrumental")
        caption = structure_caption(style, instrumental_hint=instrumental_lyrics)
        if on_log is not None:
            on_log(
                "STYLE formatted for the model: %d chars -> %d chars (style strength %.2f, AR CFG %.2f, acoustic CFG %.2f)"
                % (len(style), len(caption), style_strength_value(job.get("style_strength")), ar_cfg, dit_cfg)
            )

        duration = max(MIN_DURATION, min(MAX_DURATION, int(round(float(job.get("duration", 30))))))
        seed = max(0, int(job.get("seed", 0)))
        steps = max(1, min(60, int(job.get("steps", 30))))
        threads = _thread_count(job.get("threads"))
        priority = _priority_key(job.get("thread_priority"))
        name = safe_song_name(job.get("song_name", ""))
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        stem = f"{name} (seed {seed})"
        final_path = OUTPUT_DIR / (stem + ".wav")
        counter = 2
        while final_path.exists():
            final_path = OUTPUT_DIR / f"{stem} ({counter}).wav"
            counter += 1

        progress_opts = {
            "ar_share": job.get("progress_ar_share", PROGRESS_DEFAULT_AR_SHARE),
            "frame_fill": job.get("progress_frame_fill", 1.0),
            "dit_step_cost": job.get("progress_dit_step_cost"),
            "steps": steps,
        }
        if backend == "cuda":
            return self._run_cuda_engine(
                caption, lyrics, duration, seed, steps, threads, priority, ar_cfg, dit_cfg,
                progress_opts, stop_event, final_path, on_status, on_progress, on_log
            )
        return self._run_engine(
            caption, lyrics, duration, seed, steps, threads, priority, ar_cfg, dit_cfg,
            progress_opts, stop_event, final_path, on_status, on_progress, on_log
        )

    def _run_engine(
        self,
        style: str,
        lyrics: str,
        duration: int,
        seed: int,
        steps: int,
        threads: int,
        priority: str,
        ar_cfg: float,
        dit_cfg: float,
        progress_opts: dict,
        stop_event,
        final_path: Path,
        on_status=None,
        on_progress=None,
        on_log=None,
    ) -> dict:
        temp_path = final_path.with_name(final_path.stem + ".part.wav")
        _unlink_quietly(temp_path)

        cmd = [
            str(CLI_PATH),
            "--task", "gen",
            "--family", "minimax_music3",
            "--model", str(MODEL_DIR),
            "--backend", "cpu",
            "--threads", str(threads),
            "--session-option", DEPTH_OPTION,
            "--session-option", "minimax_music3.mem_saver=true",
            "--text", style,
            "--request-option", "lyrics=" + lyrics,
            "--request-option", f"duration_sec={duration}",
            "--request-option", f"num_inference_steps={steps}",
            "--request-option", f"guidance_scale={dit_cfg}",
            "--request-option", f"ar_guidance_scale={ar_cfg}",
            "--request-option", f"seed={seed}",
            "--out", str(temp_path),
            "--metrics",
            "--log",
        ]

        env = os.environ.copy()
        env["HF_HUB_OFFLINE"] = "1"
        env["CUDA_VISIBLE_DEVICES"] = ""
        # Let the engine use all requested CPU worker threads as well.
        env["OMP_NUM_THREADS"] = str(threads)

        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            creationflags |= PRIORITY_FLAGS[priority]

        priority_name = PRIORITY_LABELS[priority]
        if on_status is not None:
            on_status(
                f"Starting the CPU engine with {threads} threads at {priority_name} priority. "
                "It will use the compressed model. Please wait..."
            )

        started = time.time()
        tracker = ProgressTracker(**progress_opts)
        if on_log is not None:
            on_log(
                "AUDIOCPP START model=%s duration=%s seed=%s steps=%s threads=%s priority=%s ar_cfg=%s dit_cfg=%s"
                % (MODEL_DIR, duration, seed, steps, threads, priority, ar_cfg, dit_cfg)
            )

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                cwd=str(RUNTIME_DIR),
                env=env,
                creationflags=creationflags,
            )
        except OSError as exc:
            raise RuntimeError(
                "The CPU engine could not start. Run SETUP.bat again, then start the app again.\n\n" + str(exc)
            ) from exc

        stopped_by_user = threading.Event()

        def watch_for_stop() -> None:
            # Stop must work even when the engine prints no new output for a long time.
            while proc.poll() is None:
                if stop_event.wait(0.2):
                    stopped_by_user.set()
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    try:
                        proc.wait(timeout=6)
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass
                    return

        watcher = threading.Thread(target=watch_for_stop, name="mm3-stop-watch", daemon=True)
        watcher.start()

        tail: list[str] = []
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    line = clean_log_line(raw_line)
                    if not line:
                        continue
                    tail.append(line)
                    if len(tail) > 40:
                        del tail[:-40]
                    if on_log is not None:
                        on_log(line)
                    if tracker.feed(line, time.monotonic()) and on_progress is not None:
                        on_progress(tracker.snapshot())
            returncode = proc.wait()
        finally:
            watcher.join(timeout=1.0)

        elapsed = time.time() - started
        if on_log is not None:
            on_log("AUDIOCPP END returncode=%s elapsed=%.1f" % (returncode, elapsed))

        if stopped_by_user.is_set() or (stop_event.is_set() and returncode != 0):
            _unlink_quietly(temp_path)
            return {"cancelled": True, "path": None, "seconds": 0.0, "seed": seed, "elapsed": elapsed}

        if returncode != 0 or not temp_path.is_file():
            details = "\n".join(tail[-14:]).strip()
            low = details.lower()
            if any(word in low for word in ("out of memory", "bad_alloc", "not enough memory", "failed to allocate")):
                message = (
                    "There is not enough RAM to make this song.\n\n"
                    "Close other programs. Try Length 120 seconds or less. "
                    "A 16 GB computer needs as much free RAM as possible."
                )
            else:
                message = (
                    f"The CPU engine stopped with code {returncode} and did not make a song."
                    + ("\n\nLast messages:\n" + details if details else "")
                )
            raise RuntimeError(message)

        try:
            seconds = wav_duration(temp_path)
        except Exception as exc:
            raise RuntimeError("The engine made a file, but it is not a valid WAV file.") from exc
        if seconds <= 0:
            raise RuntimeError("The engine made an empty WAV file.")

        try:
            temp_path.replace(final_path)
        except OSError as exc:
            raise RuntimeError("The song was made, but it could not be saved in the songs folder.") from exc

        return {
            "cancelled": False,
            "path": str(final_path),
            "seconds": float(seconds),
            "seed": seed,
            "elapsed": elapsed,
            "ar_seconds": tracker.ar_seconds,
            "dit_seconds": tracker.dit_seconds,
            "ar_frames": tracker.ar_frames,
            "ar_budget": tracker.ar_budget,
            "dit_windows": tracker.dit_windows,
        }

    # ----------------------------------------------------------- GPU engine

    @staticmethod
    def _cancelled_result(seed: int, started: float) -> dict:
        return {
            "cancelled": True,
            "path": None,
            "seconds": 0.0,
            "seed": seed,
            "elapsed": time.time() - started,
        }

    @staticmethod
    def _gpu_failure(what: str, details: str = "") -> str:
        low = details.lower()
        memory_problem = any(
            word in low
            for word in (
                "out of memory",
                "outofmemory",
                "bad_alloc",
                "not enough memory",
                "failed to allocate",
                "cudamalloc",
                "alloc failed",
            )
        )
        if memory_problem:
            message = (
                "There is not enough video memory (VRAM) on the GPU to make this song.\n\n"
                "Close other programs that use the GPU. Try a shorter Length, for example 60 or 30 seconds. "
                "On an 8 GB NVIDIA card, songs over about 120 seconds may not fit.\n"
                "Leave 'Use GPU (CUDA, 8 GB)' unticked to use the CPU files instead."
            )
        else:
            message = "The GPU engine " + what + "."
        if details:
            message += "\n\nLast messages:\n" + details
        return message

    def _run_cuda_engine(
        self,
        style: str,
        lyrics: str,
        duration: int,
        seed: int,
        steps: int,
        threads: int,
        priority: str,
        ar_cfg: float,
        dit_cfg: float,
        progress_opts: dict,
        stop_event,
        final_path: Path,
        on_status=None,
        on_progress=None,
        on_log=None,
    ) -> dict:
        """Run one song on the local mm-server CUDA engine and save its WAV."""
        temp_path = final_path.with_name(final_path.stem + ".part.wav")
        _unlink_quietly(temp_path)

        port = _free_tcp_port()
        base = f"http://127.0.0.1:{port}"
        cmd = [
            str(CUDA_SERVER_PATH),
            "--models", str(CUDA_MODEL_DIR),
            "--host", "127.0.0.1",
            "--port", str(port),
            "--device", "CUDA0",
        ]

        env = os.environ.copy()
        env["HF_HUB_OFFLINE"] = "1"
        env["TRANSFORMERS_OFFLINE"] = "1"
        env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        # The module hides CUDA from the CPU engine.  The GPU engine needs it.
        env["CUDA_VISIBLE_DEVICES"] = "0"
        env["MM3_CUDA_BACKEND"] = str(CUDA_BACKEND_PATH)
        # Do not set OMP_NUM_THREADS here.  mm-server counts its CPU helper
        # threads itself (half of the detected CPU threads, at least 1) and
        # has no option to change that number.  The Threads box is for the
        # CPU engine only.
        env["PATH"] = str(CUDA_RUNTIME_DIR) + os.pathsep + env.get("PATH", "")

        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            creationflags |= PRIORITY_FLAGS[priority]

        priority_name = PRIORITY_LABELS[priority]
        if on_status is not None:
            on_status(
                f"Starting the GPU engine (CUDA, 8 GB model) at {priority_name} priority. "
                "The GPU engine sets its own CPU helper threads. Please wait..."
            )

        started = time.time()
        tracker = ProgressTracker(**progress_opts)
        if on_log is not None:
            on_log(
                "GPU THREADS: the GPU engine sets its own CPU helper threads (half of the detected CPU threads, at least 1). "
                "The Threads box value (%s) is for the CPU engine only." % threads
            )
            on_log(
                "CUDA START model=%s duration=%s seed=%s steps=%s priority=%s backend=%s lm_cfg=%s dit_cfg=%s"
                % (CUDA_MODEL_DIR, duration, seed, steps, priority, CUDA_BACKEND_PATH, ar_cfg, dit_cfg)
            )

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                cwd=str(CUDA_RUNTIME_DIR),
                env=env,
                creationflags=creationflags,
            )
        except OSError as exc:
            raise RuntimeError(
                "The GPU engine could not start. Run SETUP_CUDA.bat again, then start the app again.\n\n"
                + str(exc)
            ) from exc

        tail: list[str] = []
        tail_lock = threading.Lock()
        stopped_by_user = threading.Event()
        finished = threading.Event()
        job_id_holder = {"id": None}

        def read_output() -> None:
            if proc.stdout is None:
                return
            try:
                for raw_line in proc.stdout:
                    line = clean_log_line(raw_line)
                    if not line:
                        continue
                    with tail_lock:
                        tail.append(line)
                        if len(tail) > 80:
                            del tail[:-80]
                    if on_log is not None:
                        on_log(line)
                    if tracker.feed(line, time.monotonic()) and on_progress is not None:
                        on_progress(tracker.snapshot())
            except Exception:
                pass

        def cancel_job() -> None:
            job_id = job_id_holder.get("id")
            if not job_id:
                return
            try:
                url = base + "/job?id=" + urllib.parse.quote(str(job_id)) + "&cancel=1"
                with urllib.request.urlopen(url, data=b"", timeout=3) as response:
                    response.read(64)
            except Exception:
                pass

        def watch_for_stop() -> None:
            while proc.poll() is None and not finished.is_set():
                if stop_event.wait(0.2):
                    stopped_by_user.set()
                    cancel_job()
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    try:
                        proc.wait(timeout=6)
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass
                    return

        def last_messages(limit: int = 14) -> str:
            with tail_lock:
                return "\n".join(tail[-limit:]).strip()

        reader = threading.Thread(target=read_output, name="mm3-gpu-output", daemon=True)
        watcher = threading.Thread(target=watch_for_stop, name="mm3-gpu-stop-watch", daemon=True)
        reader.start()
        watcher.start()

        succeeded = False
        try:
            # Wait for the private local web server of the GPU engine.
            deadline = time.time() + 120.0
            ready = False
            while time.time() < deadline:
                if stopped_by_user.is_set() or stop_event.is_set():
                    break
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(base + "/health", timeout=2) as response:
                        if response.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(0.3)

            if not ready:
                if stopped_by_user.is_set() or stop_event.is_set():
                    return self._cancelled_result(seed, started)
                reader.join(timeout=0.4)
                details = last_messages()
                if proc.poll() is None:
                    raise RuntimeError(
                        "The GPU engine did not get ready in 120 seconds.\n\n"
                        + (
                            "Last messages:\n" + details
                            if details
                            else "Check that the NVIDIA driver is installed and that the GPU has 8 GB of free video memory."
                        )
                    )
                raise RuntimeError(
                    self._gpu_failure(
                        "stopped before it was ready (code %s). Run SETUP_CUDA.bat if a file is missing" % proc.poll(),
                        details,
                    )
                )

            payload = {
                "caption": style,
                "lyrics": lyrics,
                "duration": float(duration),
                "steps": int(steps),
                "seed": int(seed),
                "lm_seed": int(seed),
                "lm_cfg": float(ar_cfg),
                "dit_cfg": float(dit_cfg),
                "output_format": "wav16",
                "lm_model": CUDA_LM_FILE,
                "depth_model": CUDA_DEPTH_FILE,
                "cond_model": CUDA_COND_FILE,
                "dit_model": CUDA_DIT_FILE,
                "vae_model": CUDA_VAE_FILE,
            }
            try:
                reply = _http_json(base + "/synth", payload, timeout=60.0)
            except urllib.error.HTTPError as exc:
                try:
                    detail = exc.read().decode("utf-8", "replace")
                except Exception:
                    detail = str(exc)
                raise RuntimeError(f"The GPU engine refused the song (HTTP {exc.code}).\n\n{detail[:900]}")
            except Exception as exc:
                if stopped_by_user.is_set() or stop_event.is_set():
                    return self._cancelled_result(seed, started)
                raise RuntimeError(
                    self._gpu_failure("could not accept the song", (last_messages() + "\n" + str(exc)).strip())
                )

            job_id = str(reply.get("id") or "")
            if not job_id:
                raise RuntimeError(self._gpu_failure("did not return a job number", last_messages()))
            job_id_holder["id"] = job_id

            status_value = "queued"
            poll_errors = 0
            while True:
                if stopped_by_user.is_set() or stop_event.is_set():
                    break
                if proc.poll() is not None:
                    break
                try:
                    state = _http_json(base + "/job?id=" + urllib.parse.quote(job_id), timeout=10.0)
                    status_value = str(state.get("status") or "")
                    poll_errors = 0
                except Exception:
                    poll_errors += 1
                    if poll_errors >= 20:
                        break
                if status_value in ("done", "failed", "cancelled"):
                    break
                stop_event.wait(0.5)

            if stopped_by_user.is_set() or stop_event.is_set():
                if status_value != "done":
                    return self._cancelled_result(seed, started)
            if status_value == "failed":
                raise RuntimeError(self._gpu_failure("could not make this song", last_messages()))
            if status_value == "cancelled":
                raise RuntimeError(self._gpu_failure("cancelled the song", last_messages()))
            if status_value != "done":
                if proc.poll() is not None:
                    raise RuntimeError(
                        self._gpu_failure(
                            "stopped before the song was ready (code %s). Run SETUP_CUDA.bat if a file is missing"
                            % proc.poll(),
                            last_messages(),
                        )
                    )
                raise RuntimeError(self._gpu_failure("stopped answering", last_messages()))

            # Stop must not kill the server while the finished WAV is collected.
            job_id_holder["id"] = None
            try:
                with urllib.request.urlopen(
                    base + "/job?id=" + urllib.parse.quote(job_id) + "&result=1", timeout=300
                ) as response:
                    content_type = response.headers.get("Content-Type", "")
                    body = response.read()
            except Exception as exc:
                raise RuntimeError(
                    self._gpu_failure("could not send the finished song", (last_messages() + "\n" + str(exc)).strip())
                )

            audio = _multipart_audio(content_type, body)
            if not audio:
                raise RuntimeError(self._gpu_failure("sent an answer without a WAV file", last_messages()))
            try:
                temp_path.write_bytes(audio)
                seconds = wav_duration(temp_path)
            except Exception as exc:
                raise RuntimeError("The GPU engine made a file, but it is not a valid WAV file.") from exc
            if seconds <= 0:
                raise RuntimeError("The GPU engine made an empty WAV file.")

            try:
                temp_path.replace(final_path)
            except OSError as exc:
                raise RuntimeError("The song was made, but it could not be saved in the songs folder.") from exc

            succeeded = True
            elapsed = time.time() - started
            if on_log is not None:
                on_log("CUDA END returncode=0 elapsed=%.1f" % elapsed)
            return {
                "cancelled": False,
                "path": str(final_path),
                "seconds": float(seconds),
                "seed": seed,
                "elapsed": elapsed,
                "ar_seconds": tracker.ar_seconds,
                "dit_seconds": tracker.dit_seconds,
            }
        finally:
            finished.set()
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=6)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            try:
                proc.wait(timeout=2)
            except Exception:
                pass
            watcher.join(timeout=1.0)
            reader.join(timeout=1.5)
            if not succeeded:
                _unlink_quietly(temp_path)
                if on_log is not None:
                    on_log("CUDA END returncode=%s elapsed=%.1f" % (proc.poll(), time.time() - started))

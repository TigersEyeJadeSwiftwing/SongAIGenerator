MINIMAX MUSIC 3 - LOCAL WINDOWS APP FOR 16 GB RAM
===================================================

This folder is a desktop app for MiniMax Music 3. It makes songs from a
style description and lyrics. It can run on the CPU, or on an NVIDIA GPU with
CUDA and 8 GB of video memory. It works without the internet after setup.

The CPU version uses the compressed GGUF copy of the model and the native
audio.cpp CPU engine. The model files are about 8.1 GB instead of 29 GB. That
makes it suitable for a computer with 16 GB of RAM. It can ask for songs up
to 300 seconds (5 minutes) in one run.

The GPU version is optional. It uses a separate CUDA engine and a smaller
Q3/Q4 GGUF model set (about 6.5 GB) for NVIDIA cards with 8 GB of video
memory. The two versions use separate files and do not overwrite each other.


WHAT YOU NEED
-------------

- Windows 11 (64-bit).
- 64-bit Python 3.11, 3.12, or 3.13, in one of two forms:
  a) Portable Python in a subfolder called "python" in this folder.
     For example, unzip the Windows embeddable package from python.org
     into a folder named "python". The setup scripts, the app, and
     "RUN MiniMax Music 3.bat" use this copy first when it works.
  b) Python installed on the computer from python.org:
     https://www.python.org/downloads/windows/
     Python 3.12 is recommended. Keep the "py launcher" option ticked
     during installation. You do not need to add Python to PATH.
     Setup uses this Python when there is no usable portable copy.
- 16 GB of RAM. Close web browsers and other large programs before you make
  a song. 32 GB is more comfortable if you can add it later.
- About 12 GB of free disk space for the CPU version. An SSD is much faster
  than a hard disk.
- Internet access for the one-time setup only.
- Optional, for GPU mode: an NVIDIA GPU (GTX 16 or RTX 20 series or newer)
  with 8 GB of video memory, a recent NVIDIA driver, and about 9 GB more free
  disk space. See "GPU (CUDA) SETUP" below.


SETUP (ONCE)
------------

1. Put this whole folder in a simple place, for example C:\MiniMaxMusic3.
   Do not run it from inside the ZIP file.
2. Double-click SETUP.bat.
3. Wait. Setup first prints the Python version(s) it found and the Python it
   uses: the portable Python in the "python" subfolder, or an installed
   Python. Then it installs the Qt window library, downloads the CPU engine
   and the GGUF model (about 8.1 GB), and makes a desktop shortcut named
   "MiniMax Music 3". With an installed Python it makes a private Python
   folder (.venv). With a portable Python it installs into the "python"
   subfolder and adds pip there if pip is missing.
4. When setup says "Setup is complete", close the setup window.

If you used an older copy of this folder, run SETUP.bat again. It downloads one
smaller model file (about 400 MB) that lowers memory use and makes the long
song mode easier to fit.

If the download stops, run SETUP.bat again. Files that already finished are
kept, so the download continues from where it stopped.

You can make the desktop shortcut again at any time by double-clicking
"Create Desktop Shortcut.bat".

You can also download the GGUF files by hand from:
  https://huggingface.co/audio-cpp/MiniMax-Music3-GGUF
Put them in models\MiniMax-Music3-GGUF. SETUP.bat is easier because it picks
the right files and checks their sizes.


GPU (CUDA) SETUP (OPTIONAL, FOR NVIDIA CARDS WITH 8 GB)
-------------------------------------------------------

Do this only if you want to make songs on an NVIDIA GPU. You can do it
before or after SETUP.bat. It does not change the CPU engine or the CPU
model files.

1. Double-click SETUP_CUDA.bat.
2. Wait. It downloads about 7.1 GB:
   - the CUDA engine (minimaxmusic.cpp) and NVIDIA cuBLAS (about 1 GB)
   - a separate Q3/Q4 model set for 8 GB cards (about 6.5 GB)
   It puts them in cuda_runtime\ and models\MiniMax-Music3-CUDA-8GB\.
   SETUP_CUDA.bat does not install PyTorch.
3. When setup says "GPU setup is complete", close the window.
4. Start the app and tick "Use GPU (CUDA, 8 GB)" in the options row.

SETUP_CUDA.bat checks Python in the same way as SETUP.bat. It prints the
Python version(s) it found and the Python it uses, and it uses the same
.venv folder or "python" subfolder as SETUP.bat.

SETUP_CUDA.bat first looks for an NVIDIA GPU and driver. If it finds no
NVIDIA card, no NVIDIA driver, or no working CUDA device, it prints a NOTICE
and still downloads all of the GPU files. This is on purpose. You can
download on a computer with fast internet, then copy the whole folder to an
offline computer that has an NVIDIA card with 8 GB of video memory. The CPU
files still work on a computer without an NVIDIA card. If the computer that
will make the songs prints this NOTICE, GPU mode will not work there until
you add a supported card and a recent NVIDIA driver.

If the download stops, run SETUP_CUDA.bat again. Finished and partial
downloads are kept. The CUDA engine is minimaxmusic.cpp (MIT licence) from
the MiniMax Music3 Studio 4.0.3 portable release. It needs the CUDA 12
backend files in cuda_runtime\ and NVIDIA cuBLAS 12.9. The model files come
from the scragnog/MiniMax-Music3-GGUF and Serveurperso/MiniMax-Music3-GGUF
folders on Hugging Face. SETUP_CUDA.bat picks the right files and checks
their sizes and checksums.

The GPU model set is smaller and more compressed than the CPU set, so its
sound quality can be a little lower. On an 8 GB card, the engine loads the
language model and the other parts one stage at a time. Its attention cache
is sized to the song. Lengths up to about 120 seconds have the best chance
to fit. A 300-second song can need more than 8 GB of video memory and may
fail with a video memory error. If that happens, use a shorter Length, or
leave the GPU box unticked to use the CPU.


RUN THE APP
-----------

Double-click the desktop shortcut "MiniMax Music 3", or double-click
"RUN MiniMax Music 3.bat" in this folder.

A Qt window opens. It starts maximized, with the normal title bar and the
minimize, maximize/restore, and close buttons. Windows keeps the maximized
window clear of the taskbar, whether the taskbar is normal size, small, or
hidden. If you restore the window, it is about 1800 by 1000 pixels on a
1920 x 1080 screen, so it almost fills the screen and is still easy to move
to another screen. On a smaller screen it opens smaller when the screen has
room for the whole options row. The row now has nine options and needs a
window about 1725 pixels wide, so the window does not go below that width.
Wait for the message "Ready."

The top line of the window shows which Python runs the app, for example
"Using installed python v3.12.10." or "Using portable python v3.13.7 in
subfolder "python"." At startup, music3.log also lists the Python
version(s) it found and the Python in use. If a usable portable Python (with
PySide6) is in the "python" subfolder, the app restarts with it. If not,
the app stays on the installed Python.

At startup, the app can show one or two warning windows: one when no usable
Python was found, and one when neither the CPU nor the GPU model files were
found. See "STARTUP WARNINGS" below.

Then:
1. Type a song name in the Song Name box. This name goes in the WAV file name.
2. Paste a style description into the Style box.
3. Paste lyrics into the Lyrics box. To make an instrumental song, leave the
   Lyrics box empty. See the "LYRICS BOX" section below.
4. Leave Length at 15 seconds for your first test. You can choose 5 to 300
   seconds (up to 5 minutes). Use 5 seconds for a fast quick test.
5. Leave Threads at the default (all detected CPU threads, up to 256),
   unless you want fewer or more. The box allows 1 to 256. The text next to
   it shows how many CPU threads the computer reports. The Threads box sets
   the CPU engine. In GPU mode the GPU does the heavy math, and the GPU
   engine picks its own helper threads. See "CPU threads" below.
6. Leave "Style strength" at 2.00, or raise it to 2.20 or 2.40 if the song
   does not follow your Style text enough. See the "STYLE STRENGTH" section
   below.
7. Leave the CPU thread priority drop-down at Normal. See the "CPU THREAD
   PRIORITY" section below.
8. To make the song on an NVIDIA GPU, tick "Use GPU (CUDA, 8 GB)". Leave it
   unticked to use the CPU. See the "GPU (CUDA) MODE" section below.
9. Click "Generate song".
10. Wait. The status line shows the time used and whether the song is made on
    the CPU or the GPU. Click "Stop" to cancel. The app does not save a
    half-finished song, so Stop discards it.
11. When the song is done, click "Play" to hear it. "Open in player" opens it
    in your normal music player. "Open songs folder" opens the folder with
    your WAV files.

To make several songs at once with the same text and options, tick "New seed
each time", tick "Multiple takes", and set its number box to 2 to 10 before
you click "Generate song". See "MULTIPLE TAKES" below.

The song options are in one row below the text buttons and above "Generate
song". From left to right they are Length, Seed, New seed each time, Multiple
takes, Steps, Threads, Use GPU (CUDA, 8 GB), Style strength, and CPU thread
priority.
Each option sits inside its own thin black 1-pixel rectangle so the labels
and controls stay easy to tell apart. The option labels are not bold. The
window has these buttons:
- "Open README" at the top right opens this file, the same way "Open log"
  opens music3.log.
- "Load example" opens a window that lists the example songs in the
  "examples" subfolder. The window says "Please pick an example song". Click
  a song, or move with the up and down arrow keys, to select it. Below the
  list, the window shows a preview of the song: the song title, the maximum
  song length, and the Style text. If the song is an instrumental, the
  preview also shows "(Instrumental)". A value that the example does not set
  shows as blank space, except the song title: if the title is missing or
  the file cannot be read, the preview shows "(Missing / Error)". Click
  "Okay" to put the example into the boxes and options. Click "Cancel" to
  close the window and change nothing. Loading an example does not start a
  song. A value or text that the example does not set stays as it is now.
  See the "EXAMPLES" section below.
- "Clear song" empties the Song Name, Style, and Lyrics boxes.
- "Clear log" empties music3.log. The app then adds one new line to show
  where the new log starts.
- "Factory defaults" asks first, then deletes music3_settings.json and puts
  every box and saved setting back to its first-run default, including
  hidden warnings. It does not delete songs in the songs folder.

If the files for the chosen version are missing, the app uses the other
version that is installed. For example, if the GPU files are missing, a
ticked box uses the CPU. If the CPU files are missing, the app still uses
the GPU files. The status line shows which one will run.

To make many songs from one or more .TXT files, click "Generate Batch from
.TXT file" (to the right of "Stop"). See the "BATCH JOBS" section below.

Each WAV file is saved in the songs folder with the song name and the seed.
For example:
  A Day at the Beach (seed 12345).wav
Characters that cannot go in a file name are removed. If the Song Name box is
empty, the file name starts with "song". If a file with the same name already
exists, the app adds a number such as " (2)" at the end.

"Clear log" and "Factory defaults" are disabled while a song or batch runs.

While a song runs, the status line shows the time used and the percent
done. The app uses the engine's own progress lines when the engine prints
them. In GPU mode the engine prints "Frame 0/7500", "Frame 100/7500", and
so on while it writes the audio frames (the AR stage). Then it prints
"Window 1/74", "Window 2/74", and so on for each synthesis window (the
DiT stage). The app reads both kinds of lines in GPU mode and CPU mode.
If the CPU engine prints the same lines, the app uses them there too.
The percent done comes from these counters. The frame stage takes the
first part of the work and the synthesis stage takes the rest, up to 99%.
The last 1% stays until the WAV file is saved.

The frame count after the slash is the frame budget for the chosen Length.
It is a maximum, not always the final count. The model can stop the frame
stage early with its end-of-audio token. The log then shows lines such as
"Song 0: end of audio token at frame 3628" and "3627 frames total". The
app then uses the real frame count, and the percent bar moves forward to
the start of the synthesis stage. It does not go back. The synthesis
stage then has fewer windows, for example 36 windows instead of 74.

The time left uses the speed of the last 6 progress checks in the current
stage. It is the mean of those 6 speeds, not only the newest line, so one
slow or fast window does not move the time left too much. Between engine
lines, the app moves the percent and the time left forward with that speed.
During the frame stage, the app uses the typical frame count from earlier
finished songs for the time left. It also estimates the synthesis time
from the earlier synthesis windows and the Steps value. So the time left
does not assume that every song will use the full frame budget. If a song
runs past the typical frame count, the app goes back to the full budget
for its time left. When the frame stage ends early, the app uses the real
frame count at once to estimate the remaining synthesis windows. If it has
no earlier synthesis time data, it shows "Time left: calculating..."
until the first new speed check arrives.

Before the first progress line arrives, or if the engine prints no
progress lines, the app uses its older rough estimate from finished songs.
It learns from how long earlier songs took, and adjusts the estimate for
the chosen Length and Steps. A song that ended early still counts for the
Length you asked for, not its shorter audio length. The newest finished
song counts the most, and CPU songs and GPU songs are kept apart. Finished
songs also teach the app how much of the work is frames and how much is
synthesis (50/50 at first), how much of the frame budget songs usually
use, and how long each synthesis window takes at the chosen Steps. That
split, the frame use, the window time, and the speed records are in
music3_speed.json in the app folder. The time left is still an estimate and
can be far off, mostly when you change Length or Steps a lot, or on the
first song after an update.


MESSAGES AND HIDDEN WARNINGS
----------------------------

Every message box has a check box named "Hide this warning next time". This
includes warning boxes such as "Style is empty", the "Long song" question,
the startup warnings ("Python not found" and "Downloaded files not found"),
batch messages, and error boxes such as "Setup needed" or "Generation
failed". If you tick the box and click a button, the app saves that choice in
music3_settings.json under "hidden_warnings" and does not show that box
again.

When a box is hidden, the app does the same thing that the box would do:
- "Long song" is treated as Yes, so the song starts.
- "Factory defaults" is treated as Yes, so the reset goes ahead.
- A warning with only OK does nothing after it is hidden.
- An error still stops the action. The status line still shows what happened,
  and music3.log still gets the details.

To show all hidden warnings again, click "Factory defaults". You can also
close the app and remove the "hidden_warnings" line from
music3_settings.json.


STARTUP WARNINGS
----------------

If the app finds no downloaded model files (neither the CPU set from SETUP.bat
nor the GPU set from SETUP_CUDA.bat), it shows a warning window at startup.
The window explains that the files the app needs were not found and suggests
running one of the setup files. It has these buttons:
- "OK" closes the warning and keeps the app open. Songs cannot be made yet.
- "Close and run CPU setup (SETUP.bat)" closes the app and starts SETUP.bat.
- "Close and run GPU setup (SETUP_CUDA.bat)" closes the app and starts
  SETUP_CUDA.bat.
The warning explains that the app will close and that you can start it again
after the download finishes. The setup file opens in its own window. When
setup says it is complete, close the setup window, then start the app again
with the desktop shortcut or "RUN MiniMax Music 3.bat".

The warning has the "Hide this warning next time" check box. If you tick it
and click a button, the warning does not show again, and the app stays open
after the warning is hidden. The choice is saved in music3_settings.json under
"hidden_warnings" as "setup_needed". Click "Factory defaults" to show the
warning again.

If the app finds no usable Python (no usable copy in the "python" subfolder
and no installed Python 3.11 to 3.13), it shows a "Python not found" warning
window at startup. The window explains that Python is missing and names
Python 3.11, 3.12, and 3.13 (64-bit). It gives the download page:
  https://www.python.org/downloads/windows/
and says to search for "Python 3.12 64-bit download for Windows" in a search
engine. Python 3.12 (64-bit) is recommended. The window has an "OK" button
and the "Hide this warning next time" check box. The choice is saved in
music3_settings.json under "hidden_warnings" as "python_missing". "Factory
defaults" deletes music3_settings.json and shows the warning again.

If Python is missing completely, the app cannot open at all. "RUN MiniMax
Music 3.bat" then starts SETUP.bat, and SETUP.bat prints the same download
page.


LONG SONGS (UP TO 5 MINUTES)
----------------------------

Length 300 asks the engine for one 5-minute song. It does not make parts and
join them. The Length value is an upper limit, not an exact target. The model
can finish earlier than the number you choose.

Memory use grows with the requested length. The engine reserves room for the
whole requested length when it starts. For 300 seconds, it must reserve about
4.7 GB for its attention cache and about 1 GB for saved audio frames, on top
of about 6.4 GB of model files. That is about 12 GB before Windows and other
programs. On a 16 GB computer this is close to the limit. It may work, or it
may run out of RAM.

To give a 5-minute song the best chance on 16 GB:
- Close web browsers, games, and every other large program first.
- Set Length to 300 and click Yes on the warning. You can tick "Hide this
  warning next time" first if you do not want to see the question again.
- Keep the Windows page file enabled. Windows can use the disk page file
  when RAM is full. It may stop an out-of-memory error, but the song can
  become much slower. Use an SSD if you can.
- If the song fails with "not enough RAM", try Length 180 or 120. If 120
  still fails, this model needs more than 16 GB on that computer.
- 32 GB of RAM is the simple fix for long songs in one run.

In GPU (CUDA) mode on an 8 GB NVIDIA card, the limit is video memory (VRAM),
not RAM. The engine sizes the language-model cache to the song, but a
300-second song can still need more than 8 GB of VRAM. Try 120 seconds or
less first. A video memory error does not switch to the CPU by itself.

A 5-minute song is one long CPU run. It can take many hours, and possibly
more than a day on a slow CPU.


WHAT TO TYPE
------------

SONG NAME BOX:
Type the name of the song. The app uses it in the WAV file name, for example:
  A Day at the Beach (seed 12345).wav

STYLE BOX (one box):
MiniMax Music 3 follows the Style box best when the text uses its trained
Structured Caption: three headings (Global Metadata, Vocal Details,
Arrangement) and eleven named fields. The app builds that full caption for
you from normal text. You can type general words and the app fills in the
rest, such as backing vocals and the song arc. If you do not give a tempo
or key, the app leaves it out of the caption. The model then picks it as
part of the song, so a new seed can give a different tempo and key.

Example (all in the one Style box):
  Modern fast-paced thrash punk metal, with heavy distorted electric guitar
  riffs that have a thick and heavy-sound, pounding drums, and lots of speed
  and bloodthirsty energy. A single young male singer who yells, shouts, and
  bellows with pitch and melody, without sounding raspy. Lots of aggression
  and energy, hard-hitting and driving, and with a beat. BPM: 188. Key: E minor.

The app sends a caption like this:
  Global Metadata
  Basic Attributes: bpm is 188. key is E, and scale is minor.
  Metalcore / Death Metal.
  Global Emotional Progression: Lots of aggression and energy, hard-hitting
  and driving, and with a beat. The mood is bloodthirsty and fast-paced. It
  starts at full intensity, stays relentless through the verses and choruses,
  and ends at the same peak.
  Application Scenarios & Imagery: High-energy action scenes, intense
  workout sessions, or a live concert; music for pushing hard.
  Sonics & Production Profile: Loud, dense modern mix with a wide wall of
  distorted guitars, punchy drums, and a thick low end. Heavy compression
  keeps the energy hard-hitting from start to finish.
  Vocal Details
  Vocal Gender & Timbre: Singer A (Male). A single young male singer.
  Vocal Style: Yells, shouts, and bellows with pitch and melody, without
  sounding raspy. The delivery stays full-throated and relentless from the
  first verse to the final chorus.
  Harmony/Backing Vocals: No distinct backing vocals or harmony layers are
  present; the lead vocal carries the song alone.
  Vocal FX: Dry, upfront lead vocal with light saturation and no pitch
  correction, keeping the performance raw and aggressive.
  Arrangement
  Instrument Lifecycle Description (Primary/Secondary Layering):
  Primary: Heavy distorted electric guitar riffs that have a thick and
  heavy-sound, pounding drums, and lots of speed and bloodthirsty energy.
  Fast, palm-muted, down-picked riffing with tight changes, double-bass
  drumming, and aggressive shouted vocals. The core sound stays from the
  opening riff to the final chord.
  Secondary: A driving bass guitar locks tightly with the kick drum, and
  cymbal crashes mark the riff changes. No softer layers or clean breakdowns
  interrupt the attack.
  Groove & Foundation Progression: The drums pound out a fast, hard-hitting
  backbeat with lots of speed. The kick and snare stay tight and driving, the
  bass locks with the kick, and the groove stays at full power from the first
  bar to the last with no half-time drop.
  Embellishments, Textures & Spatial FX: Tight stops, crashing cymbals, and
  quick tom fills mark each section change. The song ends on an abrupt,
  hard-hitting final chord.

Some genre names are absent from the model's training captions. For example,
"thrash metal", "speed metal", "black metal", and "hardcore punk" have little
signal on their own. The app replaces such names with the nearest names the
model knows (for "thrash punk metal": Metalcore / Death Metal) and writes the
playing style into the Arrangement fields. Other absent names, such as
"progressive" and "psychedelic", are also handled this way.

If you know the tempo or key, add them: "BPM: 188. Key: E minor." The app
uses your values. If you give only one, the app uses it and leaves the other
out. The model picks any missing value while it makes the song, so a new seed
can give a different result. You can also use labels like the example below:
  Genre: acoustic folk. BPM: 90. Key: G major. Mood: warm and gentle.
  Vocals: warm male vocal, close in the verse and stronger in the chorus.
  Arrangement: fingerpicked acoustic guitar, soft piano, light shaker,
  and a simple bass. Production: natural and warm.
The app reads those labels and fills every field. Other details you do not give get
neutral defaults for the genre.

You can type the style on several lines. The app joins the lines, reads the
sentences, and puts each part in the right field. A multi-line style block in
a batch file works the same way.

If the Style box already has a line that is only one of the three headings
(Global Metadata, Vocal Details, or Arrangement), the app sends your text as
written and does not change it. Use this when you want to write the full
Structured Caption yourself. The example caption above shows this layout.

Keep the text specific. Name the genre, the singer (female or male and the
voice), the main instruments, the mood, and the production. About 150 to 300
words works best. General text now gets a full caption, but the model still
follows clear, concrete words better than vague ones.

For an instrumental song, leave the Lyrics box empty. You can also type
[instrumental] in the Lyrics box, or say "no vocals" or "instrumental" in
the Style box.

LYRICS BOX:
Leave the Lyrics box completely empty to make an instrumental song. The app
puts [instrumental] in the box when the song starts, and the song has no
vocals. The same rule applies in a batch: a song that starts with empty
lyrics is instrumental.

Paste lyrics from Notepad, WordPad, or any text editor.
Put section tags on their own line. These tags work:
[intro] [verse] [pre-chorus] [chorus] [post-chorus] [bridge]
[instrumental] [solo] [outro]

The app also fixes common pastes. If you write:
  [verse] First line of the song
the app moves [verse] and the words onto separate lines, because the model
drops words that share a line with a tag.

Keep the two boxes together under 10,000 characters. That is much more than
a normal song needs. A 15 second test needs only a few lines, for example:
  [verse]
  Two short lines for a first try
  Then the music says goodbye

For a 5-minute song, write a full set of lyrics with several sections. Enough
words help the model sing through the whole length. With only a few lines, it
can stop early or make weak vocals.


MULTIPLE TAKES
--------------

The "Multiple takes" option is in the options row, next to "New seed each
time". It has a check box and a small number box with up and down arrows.
The number box chooses how many songs to make: a whole number from 2 to 10.
The first-run default is 2, and the check box starts unticked.

The option is enabled only when "New seed each time" is ticked and enabled.
If "New seed each time" is unticked, the "Multiple takes" check box and its
number box are greyed out and do nothing. Tick "New seed each time" again to
use them. The small number box is greyed out until you tick "Multiple takes".

When "Multiple takes" is ticked and "New seed each time" is ticked, click
"Generate song" to make the song several times. Every take uses the same
Song Name, Style, Lyrics, Length, Steps, Threads, Style strength, CPU thread
priority, and GPU choice that were in the window when you clicked the
button. Each take gets a new random seed. The app makes sure the seeds in
one run are all different. Changes that you make to the boxes while the run
goes do not change the later takes.

The status line shows which take is running, for example "Making music on
the CPU (take 2 of 5)...". "Stop" stops the current take and the rest of
the run. If a take fails, the run stops and the other takes do not start.
At the end, the status line shows the number of takes and the total time.
The Seed box shows the seed of the last take. Each song is saved as its own
WAV file, with its own seed in the file name, for example:
  A Day at the Beach (seed 12345).wav
  A Day at the Beach (seed 67890).wav

For a song over 120 seconds, the "Long song" question shows once, before
the first take. All takes are long.

In a batch, tick "New seed each time" and "Multiple takes" before you click
"Generate Batch from .TXT file". The app saves the "Multiple takes" setting
and number when the batch starts. It reads one file or several files as
usual, and makes every song in the plan. Then it goes back to the first
command and makes every song again, in the same order, until it has done
all takes. For example, with songs A and B and 3 takes, the order is:
  A, B, A, B, A, B
A batch with two files works the same way: all songs of the first file,
then all songs of the second file, and then the same list again for the
next take. Each take starts from the values that were in the boxes before
the batch started, then reads the commands again. The status line counts
every song in the full run, for example "song 2 of 6" for two songs with
3 takes.

In a batch with "Multiple takes" on, every song gets a new random seed and
all seeds in the run are different. This overrides a seed in the file. A
">>seed 12345" command does not fix the seed while "Multiple takes" runs.
If a file sets a seed, the app still turns off "New seed each time" and
greys out the "Multiple takes" option in the window as it reads the file,
but the running batch keeps making all takes with random seeds. The option
and the ticks come back when the batch ends. A ">>quit" command still stops
the whole batch at that point, so later takes do not run. "Stop" also stops
the whole batch.

The app remembers "multiple_takes" and "multiple_take_count" in
music3_settings.json. "Factory defaults" unticks "Multiple takes" and sets
the number back to 2.


STYLE STRENGTH
--------------

The "Style strength" box is in the options row, next to the "Use GPU" check
box and the CPU thread priority drop-down. It sets two guidance values that
the engine uses. The first is the guidance
for the language model (AR CFG). This is the main control for how closely the
song follows the Style text. The second is the guidance for the sound maker
(acoustic CFG). It gets a smaller lift so the song keeps its energy.

Choices:
  1.50  The model's own default. More free, less tied to the Style text.
  2.00  The app default. A stronger tie to the Style text.
  2.20 to 2.40  For a style that still drifts. Use small steps.
  Above 2.50  Can sound harsh, brittle, or out of tune. Use only for tests.

The app passes the values to the engine as ar_guidance_scale and
guidance_scale (CPU) or lm_cfg and dit_cfg (GPU). These settings help, but
they are not a promise. The model can still change tempo, instruments, or
mood a little. Keep the same Seed and Length, and change only Style strength,
to compare. The choice applies to the next song and is saved in
music3_settings.json as "style_strength". In a batch file, use
">>strength 2.2" to set it.

CPU THREAD PRIORITY
-------------------

The CPU thread priority drop-down box is in the options row, next to Style
strength. It sets how much CPU time Windows gives the song maker while it
runs. The choices are:

  Idle (lowest)       The song runs only when the CPU is free.
  Below normal        Lower than normal. Good when you use the computer too.
  Normal              The default. The same as most programs.
  Above normal        More CPU time than normal programs.
  High                Much more CPU time. Other programs can get slower.
  Realtime (highest)  The song goes first. This needs administrator rights.
                      Windows may use High instead. It can freeze the
                      computer for a while, so use it only if you must.

The choice applies to the next song. The app remembers it in
music3_settings.json. In GPU mode, this sets the priority of the GPU engine
program as well.


GPU (CUDA) MODE (NVIDIA, 8 GB)
------------------------------

The check box "Use GPU (CUDA, 8 GB)" is in the options row, next to Style
strength and the CPU thread priority drop-down.

- Ticked: make the song on the NVIDIA GPU. If the GPU files are not
  complete, the app uses the CPU files when they are available.
- Unticked: make the song on the CPU. If the CPU files are not complete,
  the app uses the GPU files that are installed.
- The app uses whichever complete set it finds. If neither set is complete,
  it shows a setup message that names the missing files.

When the app is ready and no song is running, ticking or unticking the box
changes the "Ready." message at once. The message names the engine the next
song will use, for example "Ready. Songs will use the CPU." or "Ready.
Songs will use the GPU (CUDA).".

The app remembers the tick in music3_settings.json as "use_gpu". The check
box applies to normal songs and batch songs. Batch commands do not change
it. In GPU mode the GPU does the heavy math. The GPU engine picks its own
CPU helper threads: half of the CPU threads it detects, at least 1. On a
16-thread computer that is 8. On a 24-thread computer it is 12. The Threads
box does not change this number. The engine has no option to change it.
Lines like "[Load] ... backend: CUDA0 (CPU threads: 8)" in music3.log show
the number. "Stop" cancels the GPU song and discards the part made so far.

The GPU engine runs a private local web address (127.0.0.1) that only this
app uses. It stops when the song ends. music3.log shows "CUDA START" and
"CUDA END" for GPU songs. If the app falls back to the other version, the
status line and music3.log say so.

For a song above 120 seconds, the app asks the "Long song" question before
it starts. In GPU mode the text also says that the song may not fit in 8 GB
of video memory. The question has the "Hide this warning next time" check
box. If you hide it, long songs start without the question.


BATCH JOBS (ONE OR MORE .TXT FILES WITH MANY SONGS)
---------------------------------------------------

The "Generate Batch from .TXT file" button (to the right of "Stop") reads
one or more plain text files and makes the songs it finds, one at a time.
Make the files in any text editor, for example Notepad. Save them as .txt
files. Ready-to-run example batch files are in the "examples" subfolder. You
can open them with "Generate Batch from .TXT file", or copy one and change it.
"Load example" reads the same files.

When you click the button, a file window opens. Choose one file, or choose
several files (hold Ctrl or Shift, or press Ctrl+A to select all). The
first time, the window starts in the app folder (the folder with RUN MiniMax
Music 3.bat). After that, it starts in the folder of the last batch file
you chose. The app remembers that folder in music3_settings.json as
"batch_folder".

The app reads the chosen files one by one, in the order that the file
window gives them, and joins all of their commands into one list. It
treats the list as if all commands were in one file. If a file has a
>>quit command, the batch stops there, so the files after it are not read.

One batch can make up to 256 songs. If the files have more than 256
>>generate commands, the app stops before it makes any song and shows a
message with the file name and line number. This limit counts the
>>generate commands. With "Multiple takes" on, each of those songs runs
once per take, so 256 songs with 10 takes make 2560 songs.

Before the first song starts, the app reads all of the commands and makes
a plan of every song the batch will make. The plan keeps the Song Name,
Style, Lyrics, Length, Seed, Steps, Threads, and Style Strength for each
song. This lets the app show which song is running and estimate the time for
the whole batch, even when the songs have different Length or Steps values.
When "Multiple takes" is on, the plan has one copy of every song for each
take, and the batch counts them all as songs in the run.

HOW THE APP READS THE FILE:

- A line that starts with >> is a command. Command words are not case
  sensitive, so >>NAME and >>name do the same thing. Spaces before >> are
  allowed.
- Text after // at the end of a command line is a comment and is ignored.
  For example, ">>length 90 // a short test song" is the same command as
  ">>length 90". A line like ">> // a note" is the same as a line that is
  only >>. Inside a >>style or >>lyrics text block, // is normal text and
  is not a comment.
- Command lines never go into the Song Name, Style, or Lyrics box.
- Text below a >>lyrics line goes into the Lyrics box. It stops at the next
  line that starts with >>. Use it for all of the song text, with tags such
  as [intro], [verse], and [chorus] on their own lines.
- If the Lyrics box is empty when a >>generate command runs, that song is
  instrumental. The app puts [instrumental] in the box for that song.
- A >>style command with text on the same line, for example
  ">>style Modern fast-paced thrash punk metal.", sets the Style box to that
  one line only. The lines below it are not part of the style. The app builds
  the full Structured Caption from it, as it does for the Style box.
- A >>style line with nothing after it sets the Style box to the lines
  below it. The text stops at the next line that starts with >>. You can
  write the style on several lines this way.
- A line that is only >> (with nothing after it) is ignored. Use it to
  mark the end of a >>style or >>lyrics text block. Extra >> lines do
  nothing and do not cause an error.
- Other lines that do not start with >> are ignored. Use them as notes, or
  leave blank lines between songs.
- The app reads each file from top to bottom, and reads the files in the
  order you chose them. It changes the Song Name, Style, Lyrics, Length,
  Seed, Steps, Threads, and Style strength boxes as it goes, so you can watch
  the boxes change.

COMMANDS:

  >>name A Day at the Beach
      Set the song name. The app uses it in the WAV file name.
  >>style Modern fast-paced thrash punk metal with heavy guitars.
      Set the Style text. Write the whole style on this one line. The
      lines below this line are not part of the style.
  >>style
      Set the Style text from the lines below this command. The text stops
      at the next line that starts with >>, or a line that is only >>.
  >>lyrics
      Start the lyrics. All lines below this line go into the Lyrics box,
      until the next line that starts with >>, or a line that is only >>.
  >>length 50
      Set the song length in seconds. Limited to 5 to 300 seconds.
  >>seed 12345
      Set the seed to this number for the next songs. It turns off
      "New seed each time". The seed can be 0 to 2147483647.
  >>seed random
      Use a new random seed for each song. This is the same as ticking
      "New seed each time".
  >>steps 20
      Set the quality steps. Limited to 4 to 60. 30 is the normal value.
  >>threads 10
      Set the number of CPU threads for the CPU engine. Limited to 1 to 256.
      The GPU engine sets its own CPU helper threads. See "CPU threads"
      below.
  >>threads default
      Use all CPU threads that the computer reports for the CPU engine, up
      to 256. This is the same number that a new install uses.
  >>strength 2.2
      Set the Style strength. Limited to 1.0 to 3.0. 2.0 is the normal
      value. See "STYLE STRENGTH" above.
  >>generate
      Make one song with the text and values that are set at this point.
      The app waits for the song to finish, then reads the rest of the file.
      With "Multiple takes" on, this song runs again in each later take
      with a new random seed.
  >>quit
      Stop the batch now. The app ignores the rest of the file and any
      files after it. With "Multiple takes" on, this also stops the later
      takes.
  >>
      End the Style or Lyrics text above it. The app ignores this line
      and any other line that is only >>. It is not an error.

An unknown command or a wrong number stops the batch before any more songs
are made, and the app shows a message with the file name and line number.
Fix the file and try again. A failed song (for example, not enough RAM)
also stops the batch.

WHAT HAPPENS WHEN SOMETHING IS NOT SET:

At the start, the app uses the values that are in the boxes and lists at that
moment. A command changes a value for the songs after it, until a later
command changes it again. A value stays the same between >>generate lines,
so you can make many versions of one song with only the seed changed.

EXAMPLE FILE:

  Notes here are ignored.
  >>name A Day at the Beach
  >>style Modern fast-paced thrash punk metal with heavy guitars.
  >>lyrics
  [verse]
  Songs for a sunny day
  [chorus]
  Run to the water now
  >>length 15
  >>steps 30
  >>threads 16
  >>seed 12345
  >>generate
  >>seed 777
  >>generate
  >>seed random
  >>generate
  >>length 60
  >>name A Day at the Beach (long)
  >>generate
  >>quit
  This line is ignored.

This file makes four songs. The first three use the same name, style, and
lyrics, with different seeds. The fourth is longer and has a new name.

STYLE ON SEVERAL LINES:

A batch file can give the style as a block. End the block with the next
command, or with a line that is only >>:

  >>name Metal Test
  >>style
  Modern fast-paced thrash punk metal with heavy distorted guitars and
  pounding drums. An aggressive male singer who shouts.
  >>strength 2.2
  >>lyrics
  [verse]
  Songs for a sunny day
  >>length 15
  >>generate

The app puts the lines between >>style and >> into the Style box. It joins
those lines, then builds the full Structured Caption. It also maps "thrash"
to Metalcore / Death Metal. It adds no tempo or key here, so the model
picks them. It uses Style strength 2.2 for this song. If you write the labels
(Genre, Vocals, Arrangement, and so on), the app reads them and fills every field.
If you write the three headings (Global Metadata, Vocal Details, Arrangement)
in the block, the app keeps your line breaks and sends the text as written.

WHILE A BATCH RUNS:

- Each song shows the percent done, elapsed time, and time left in the same
  way as a single song, using the engine's progress lines when the engine
  prints them. The status line also shows which song is running, for
  example "Making music on the CPU (song 1 of 6)...".
- With "Multiple takes" on, the counts include every take. The app makes
  every song of the batch, then reads the first command again and makes
  every song again for the next take. Each song gets a new random seed,
  even when the files give a seed.
- After the time left for the current song, the status line shows the time
  left for the whole batch in parentheses, for example "Time left: about
  2 min (all 6 songs: about 11 min)". The current song uses its engine
  progress when available. The songs after it use the older estimate,
  each with its own Length and Steps.
- After each finished song, the app recalibrates its time estimate, the
  frame/synthesis split, the typical frame use, and the synthesis window
  time from that song, so the next song gets a new estimate. The time
  left for all songs is recalculated with the new weights when the next
  song starts.
- The status line shows the total time so far after each song. At the end
  of the batch, it shows the total time for all of the songs made. The
  total is also written in music3.log.
- Each song uses the current setting of "Use GPU (CUDA, 8 GB)". Batch
  commands do not change that check box.
- "Stop" stops the current song and the batch. The stopped song is not saved.
- A song longer than 120 seconds does not ask the "Long song" question in a
  batch. Check the memory tips above before you use a long length.
- When the batch ends (finished, >>quit, Stop, or an error), the Song Name,
  Style, Lyrics, Length, Seed, Steps, Threads, Style strength, and "New seed
  each time" boxes go back to the values they had before the batch started.
  The "Multiple takes" tick and number stay as you set them before the
  batch.
- Batch values are not saved in music3_settings.json. This includes values
  set by >>style and >>strength. Your own inputs stay saved. The only thing a
  batch saves is the batch file folder.


EXAMPLES (THE "examples" SUBFOLDER)
-----------------------------------

The "examples" subfolder has nine ready-to-run batch .TXT files:
- "Example, 80s Rock, Happy Birthday.txt"
- "Example, 80s Rock, Wild Skies.txt"
- "Example, Heavy Metal, Break the Static.txt"
- "Example, Metalcore - Death Metal, Happy Birthday.txt"
- "Example, Metalcore - Death Metal, Shred Like a Storm.txt"
- "Example, Modern Rock, Break the Static.txt"
- "Example, Symphony Choir, Happy Birthday.txt"
- "Example, Symphony Choir, The Ancient Oath.txt"
- "Example, Symphony Choir, Wild Skies.txt"
Each file shows a full song and the comment style. Text after // on a
command line is a comment and the app ignores it. "Shred Like a Storm",
"The Ancient Oath", and both "Wild Skies" files use >>length 300, the
longest song the app can make. On a 16 GB computer a 300-second song can be
very slow and may run out of RAM. Start with the shorter examples first.

"The Ancient Oath" is an epic orchestral piece with a choir. Its comment names
the old fantasy film music that inspired it. It sets no tempo or key. Its
Lyrics box has only choir sounds (Ahhh and Ohhh) and a few original
Latin-style words, not words from any film. The app shows "(Instrumental)"
only when Lyrics is empty or has only [instrumental], and that turns off all
choir and other vocals. So this file does not show "(Instrumental)".

The two "Break the Static" files have the same lyrics and use different
styles, so you can hear how the Style text changes the song.

The style text in these files uses genre names and keywords that the model
handles well. The app already maps some names and words to trained names,
but clear words in the file give a stronger result:
- "Arena Rock" is the trained genre for the 80s rock song. "80s Rock" is not
  a genre name in the model's training captions.
- "Cinematic Orchestral" is the trained genre for the orchestra and choir
  song. The app maps "Classical" to the same trained name.
- "Heavy Metal" is a trained genre. The Heavy Metal file uses it.
- "Modern Rock" is not a trained genre name. The app reads the word
  "rock" in the Modern Rock file as "Alternative Rock". The other style
  words stay in the Style text. Change the genre words to another
  trained name if you want a different result.
- The files use mood words such as "upbeat", "joyful", "anthemic",
  "energetic", "aggressive", "relentless", and "triumphant" in place of
  weaker words such as "lively", "positive", "inspirational", and "vigor".
- The files leave out negative phrases such as "without sounding raspy" and
  "without sounding harsh", because the model follows clear positive words
  better than negations.
- The files use clear instrument words (electric guitars, synth, bass,
  drums, symphony orchestra, strings, brass, timpani, horns, choir) and
  some give the tempo and/or key directly, for example "Tempo: 150 bpm"
  and "Key: D major". The two "Wild Skies" files and "The Ancient Oath"
  leave tempo and key out. The model picks them while it makes each song,
  so a new seed can give a different tempo and key.

To put an example into the boxes, click "Load example" and pick the file.
The window lists the files. Select one with a click or the arrow keys. The
preview below the list shows the song title, the maximum song length (from
the >>length command), the Style text, and "(Instrumental)" when the song
has no lyrics or has only the [instrumental] tag. Then click "Okay". The
app reads the file and changes only the boxes and options that the file
sets. The other boxes and options stay as they are. The example is not run.

To make the example as a batch, click "Generate Batch from .TXT file" and
pick the same file, or a file that you copied from it.

The app reads two kinds of "default" value in the example file:
- >>threads default uses all CPU threads that the computer reports, up to
  256.
- >>seed random ticks "New seed each time".
  With "Multiple takes" also ticked, the whole example runs again for each
  take.

To add your own example, put a batch .TXT file in the "examples" subfolder.
It shows in the "Load example" window the next time you open it.


HOW LONG DOES IT TAKE?
----------------------

CPU generation is slow. A 15 second test can take many minutes. A 5-minute
song can take many hours. On a slow CPU it can take more than a day. The
optional GPU mode on an 8 GB NVIDIA card is usually much faster, but it is
not required.

For GPU mode, close other programs that use the GPU. Try Length 120 or less
first. On an 8 GB card, a long song can run out of video memory.

Tips to get a result sooner and use less memory:
- Start with Length set to 15 seconds, or 5 seconds for a fast quick test.
- Close web browsers, games, and other large programs first.
- Keep Steps at 30. Lower values are faster but may sound worse.
- The Length value is an upper limit. The model can finish earlier.
- Do not open the app twice. Two copies would each load the model and run
  out of memory.
- If you use the disk page file, keep the Windows page file set to "System
  managed" or give it enough room on the SSD. A full disk or a very small
  fixed page file can still cause an out-of-memory error.


HOW THE 16 GB VERSION SAVES MEMORY
----------------------------------

- The language model and the music transformer use 4-bit compressed GGUF
  weights.
- The depth decoder uses a smaller 4-bit file. It is about 400 MB instead of
  714 MB, and it is faster.
- Only the files needed for one stage are loaded at a time.
- The full-size PyTorch version is not used. Setup does not install PyTorch.
- The model weights total about 8.1 GB. Windows and the app need another few
  GB, so 16 GB is the low end.
- A longer requested song needs more memory. A 300 second request is much
  heavier than a 15 second test. For a long song, close every other program
  first.

If the app closes by itself or says "not enough RAM", close other programs
and try Length 120 or less. If 120 still fails, this model needs more than
16 GB of free memory on your computer. A RAM upgrade to 32 GB is the simple fix.

If Use GPU is ticked, the app uses the separate Q3/Q4 GPU model set instead.
See "GPU (CUDA) SETUP" above.


OFFLINE USE
-----------

After setup, the app does not use the internet.
The program and model files stay in this folder:
  runtime\                         the CPU engine
  models\MiniMax-Music3-GGUF\      the CPU GGUF model
  cuda_runtime\                    the GPU (CUDA) engine and NVIDIA cuBLAS
  models\MiniMax-Music3-CUDA-8GB\  the Q3/Q4 GPU model set

Do not delete these folders. If the CPU folders are missing, run SETUP.bat
again. If the GPU folders are missing, run SETUP_CUDA.bat again. You can
have the CPU set, the GPU set, or both. The app and the engines run from
local files only.


FILES IN THIS FOLDER
--------------------

SETUP.bat                    One-time CPU setup. Run this first.
SETUP_CUDA.bat               Optional one-time setup for NVIDIA GPU mode.
RUN MiniMax Music 3.bat      Starts the app. Also starts CPU setup if needed.
Create Desktop Shortcut.bat  Makes the desktop shortcut again.
MiniMaxMusic3.py             The Qt window and app logic.
music3_engine.py             Formats the Style text, runs the chosen engine, checks the WAV.
python_check.py              Finds the portable or installed Python and reports
                             which one the app uses (also written to music3.log).
download_model.py            Downloads the CPU engine and GGUF model.
download_cuda.py             Downloads the CUDA engine and the 8 GB GGUF set.
requirements.txt             Fixed library versions used by setup.
README.txt                   This file. The "Open README" button shows it.
examples\                    Nine ready-to-run example batch .TXT files.
                             "Load example" lists them, and "Generate Batch
                             from .TXT file" can run them.
music3_settings.json         Your saved boxes and values, including
                             style_strength, multiple_takes,
                             multiple_take_count, and hidden_warnings
                             (made at run time).
music3_speed.json            Time records and stage split from finished songs
                             (made at run time).
music3.log                   Error and progress details (made at run time).
                             "Clear log" empties it.
songs\                       Your finished WAV files (made at run time).
runtime\                     The audio.cpp CPU engine (made by CPU setup).
models\MiniMax-Music3-GGUF\  The CPU GGUF model (made by CPU setup).
cuda_runtime\                The GPU engine, CUDA backend and DLLs (GPU setup).
models\MiniMax-Music3-CUDA-8GB\  The Q3/Q4 GPU model set (GPU setup).
cuda_downloads\              Temporary GPU setup downloads (removed when done).
.venv\                       The private Python environment (made by setup when an
                             installed Python is used).
python\                      Optional portable Python 3.11 to 3.13 (64-bit),
                             unzipped here by you. Setup uses it when it works.
__pycache__\                 Python's saved startup files (made at run time).
                             You can delete this folder and its contents.
                             The app makes it again the next time it runs.
                             Do not delete it while the app is open.


IF SOMETHING GOES WRONG
-----------------------

"Setup is not complete." or "Downloaded files not found."
  Close the window and run SETUP.bat for the CPU version, or SETUP_CUDA.bat
  for the GPU version. Let the downloads finish.
  At startup, if neither set of model files was found, the app shows a
  warning window. Use its CPU setup or GPU setup button, or click "OK" and
  then run a setup file yourself. See "STARTUP WARNINGS" above.
  If you used an older copy of this folder, this message can mean a file is
  missing. The message names the missing files. Run the matching setup again.
  You only need one complete set (CPU or GPU) to use the app.

Python was not found during setup, or the app shows "Python not found".
  Download Python 3.11, 3.12, or 3.13 (64-bit) from:
    https://www.python.org/downloads/windows/
  Python 3.12 (64-bit) is recommended. In a search engine, search for:
    Python 3.12 64-bit download for Windows
  Keep "py launcher" ticked during installation. You can also put a portable
  Python 3.11 to 3.13 (64-bit, with pythonw.exe) in the subfolder "python"
  of this folder. Then run SETUP.bat again.
  If the app window opens and shows the "Python not found" warning, click
  "OK", install Python, then run SETUP.bat again.

The app uses installed python, but a portable Python is in "python".
  The portable Python must be 64-bit Python 3.11 to 3.13 and must be able to
  load PySide6. Run SETUP.bat again so the Qt window library is installed
  into the "python" subfolder. The last "Python check" lines in
  music3.log show the version it found and why it was not used.

"Not enough free disk space."
  Free some space on the drive. Setup needs about 12 GB free on a first run.

The CPU engine download is damaged (checksum mismatch).
  Run SETUP.bat again. It downloads the small engine file again.

"Not enough RAM to make this song."
  Close other programs. Try Length 120 seconds or less. Do not run two copies
  of the app. If every length fails, the computer does not have enough free
  memory for this model.

"The CPU engine stopped with code ... and did not make a song."
  Look at the last messages in the error box and in music3.log.
  Run SETUP.bat if a file is missing.
  Some very old CPUs do not have the instructions the engine needs (AVX2
  is common on computers from about 2013 and newer). Then the engine cannot
  run on that computer.

The app does not open, or closes at once.
  Open music3.log with Notepad. The last lines show the error.
  Run SETUP.bat again if a library is missing.

The song has no vocals.
  If the Lyrics box was empty, the song is an instrumental on purpose. Add
  lyrics for a singer. Also say the singer clearly in the Style box, for
  example "warm female vocal" or "deep male voice", and keep [instrumental]
  out of the lyrics.

The song seems to ignore the Style box and sounds random.
  First raise "Style strength" to 2.20 or 2.40. The app default is 2.00 and
  the model default is 1.50. Keep the same Seed and Length, and change only
  Style strength to compare. Do not go above 2.50 unless you are testing:
  high values can sound harsh or out of tune.
  Then add detail to the Style box. Name the genre, the singer (for example
  "female vocal" or "male vocal"), the main instruments, and the mood.
  The app builds the full Structured Caption and supplies backing details.
  It adds a tempo or key only when you give them. See "STYLE BOX" and
  "STYLE STRENGTH" above.
  Some style names are not in the model's training captions (for example
  "thrash metal" or "black metal"). The app maps them to trained names such
  as Metalcore and Death Metal, but the result can still drift. Describe the
  guitars, drums, and vocals clearly.
  The GPU model set is more compressed than the CPU set, so its style is a
  little weaker. Untick "Use GPU (CUDA, 8 GB)" to compare with the CPU.
  music3.log shows the formatted caption size and the guidance values. The
  full caption is not saved in the log.

The desktop shortcut does not work after moving the folder.
  Double-click "Create Desktop Shortcut.bat" in the new folder.

The built-in Play button does not start.
  Click "Open in player". That opens the WAV in your normal music player.

"Use GPU (CUDA, 8 GB)" is ticked, but songs run on the CPU.
  SETUP_CUDA.bat was not run, or it did not finish. Run SETUP_CUDA.bat again.
  The app uses the CPU files when the GPU files are missing. The status line
  and music3.log say that it fell back to the CPU.
  If SETUP_CUDA.bat printed a NOTICE about no NVIDIA GPU, this computer has
  no working NVIDIA card or driver. GPU mode needs one.

"The GPU engine could not make this song" (video memory error).
  Close other programs that use the GPU. Try Length 60 or 30 seconds.
  On an 8 GB card, songs over about 120 seconds may not fit in video memory.
  Untick "Use GPU (CUDA, 8 GB)" to use the CPU files instead.

"The GPU engine could not start" or "did not get ready".
  Update the NVIDIA driver from nvidia.com. The GPU mode needs an NVIDIA
  GTX 16 or RTX 20 series card or newer with 8 GB of video memory.
  Run SETUP_CUDA.bat again if a file is missing, then check music3.log.

"A file could not be unpacked" or a GPU checksum mismatch during setup.
  Run SETUP_CUDA.bat again. It downloads the damaged file again. The CPU
  files are not changed.

"A warning box no longer shows."
  You ticked "Hide this warning next time" for it. Click "Factory defaults"
  to show all warnings again, or remove the "hidden_warnings" line from
  music3_settings.json. Hidden boxes still do their normal action; see
  "MESSAGES AND HIDDEN WARNINGS" above.

"Multiple takes" is greyed out.
  If the "Multiple takes" check box is greyed out, "New seed each time" is
  unticked. Tick "New seed each time" to turn the option on. The small
  number box is greyed out until you tick "Multiple takes". In a batch,
  the option can look greyed out for a song that sets a seed in the file.
  The batch still makes every take with a new random seed while "Multiple
  takes" was ticked when the batch started.

"Clear log" says it could not clear the log.
  Close Notepad or another program that has music3.log open, then click
  "Clear log" again.

SETUP_CUDA.bat printed a NOTICE about no NVIDIA GPU, but finished.
  This is normal on a computer without an NVIDIA card. Setup still downloads
  all GPU files. Copy the whole folder to the offline computer that has an
  NVIDIA card with 8 GB of video memory. On the computer that makes songs,
  the card and a recent NVIDIA driver must be installed before you tick
  "Use GPU (CUDA, 8 GB)".

The log says "[Load] Device backend: CUDA0 (CPU threads: 8)" in GPU mode,
but the Threads box has a larger number.
  This is normal. The GPU engine (mm-server.exe) sets its own CPU helper
  thread count: half of the CPU threads it detects, at least 1. On a
  16-thread computer that is 8. On a 24-thread computer that is 12. The
  engine has no option to change this count. The Threads box does not
  change it. In GPU mode the GPU does the heavy math. The CPU helper
  threads only do small fallback work, so a larger count gives little or
  no speed gain. See "CPU threads" below.

CPU threads:
  The Threads box sets how many CPU threads make the song on the CPU
  engine. The box goes from 1 to 256. The text next to the box shows how
  many CPU threads the computer reports (for example "of 16 detected" or
  "of 48 detected"). A new install starts with all detected CPU threads (up
  to 256), because that is fastest. You can choose any number from 1 to
  256, even one above the detected count. Use fewer threads if the computer
  feels slow while a song runs. The app remembers this value in
  music3_settings.json. If you move the folder to another computer, the app
  keeps the saved number (still 1 to 256).

  In GPU mode the Threads box does not set the CPU helper threads. The GPU
  engine (mm-server.exe) sets its own CPU helper thread count: half of the
  CPU threads that it detects, but not less than 1. On a 16-thread computer
  that is 8. On a 24-thread computer that is 12. The engine has no setting
  for this number. The Threads box cannot raise it. The GPU does the heavy
  math in GPU mode. The CPU helper threads only do small fallback work when
  the GPU cannot do an operation. A higher count gives little or no speed
  gain in GPU mode. A count above the CPU count can make the computer slow.
  music3.log shows the count in lines like "[Load] Device backend: CUDA0
  (CPU threads: 8)".


LIMITS AND CREDITS
------------------

- This app can use the CPU only (no GPU needed), or an optional NVIDIA GPU
  with CUDA and 8 GB of video memory.
- The compressed GGUF model is smaller and faster than the full model, but
  its sound quality can be a little lower. That is the trade-off for 16 GB RAM.
  The GPU model set is smaller again (Q3/Q4), so its quality can be a little
  lower than the CPU set.
- The model supports songs up to about 5 minutes (300 seconds). The Length
  value is a limit, not an exact target. The model can finish earlier.
- This app allows 5 to 300 seconds in one run. A 300 second song on 16 GB is
  close to the memory limit. It may fail even after you close other programs.
- Windows virtual memory (the disk page file) can add space, but it is much
  slower than RAM. It does not replace more RAM for a long song.
- Results vary. Same text and same seed give similar, not always identical,
  results on different computers.
- "Style strength" sets classifier-free guidance. Above 2.50 the result can
  sound harsh, brittle, or out of tune. No setting makes the model follow
  every word of the caption.
- The CPU engine is audio.cpp v0.9.9 by 0xShug0 and contributors:
  https://github.com/0xShug0/audio.cpp
  It is a separate community program. It is not made by MiniMax.
- The optional GPU engine is minimaxmusic.cpp by ServeurpersoCom and
  contributors (MIT licence). It is distributed in the MiniMax Music3 Studio
  4.0.3 portable release by timoncool:
  https://github.com/ServeurpersoCom/minimaxmusic.cpp
  https://github.com/timoncool/MiniMax-Music3-Studio
  It is a separate community program. It is not made by MiniMax.
- NVIDIA cuBLAS 12.9 comes from NVIDIA's redistributable CUDA files:
  https://developer.nvidia.com/cuda-downloads
- The model is MiniMaxAI/MiniMax-Music3:
  https://huggingface.co/MiniMaxAI/MiniMax-Music3
  The compressed CPU files come from:
  https://huggingface.co/audio-cpp/MiniMax-Music3-GGUF
  The 8 GB GPU files come from:
  https://huggingface.co/scragnog/MiniMax-Music3-GGUF
  https://huggingface.co/Serveurperso/MiniMax-Music3-GGUF
- The MiniMax Music 3 model uses the MiniMax-Music3 Community License.
  Read the LICENSE file in models\MiniMax-Music3-GGUF or
  models\MiniMax-Music3-CUDA-8GB before commercial use. The CPU engine
  licence is in runtime\LICENSE.

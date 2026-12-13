# Hi-Res Audio Checker

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3](https://img.shields.io/badge/python-3-blue.svg)

A desktop app that checks whether a hi-res audio file is what it claims to be, or whether it was upsampled, transcoded from a lossy file, or padded from 16-bit to 24-bit. It uses plain signal processing (numpy and scipy), no machine learning.

It can't prove a file is genuine. It only tells you if something looks off.

I originally wrote this for a university course project (OOP in Python), but it ended up not being used there. The code was written with AI assistance.

## Preview

<table>
  <tr>
    <td align="center"><a href="screenshots/hi-res.png"><img src="screenshots/hi-res.png" alt="Hi-Res (JEITA Spec)"></a><br><sub>Hi-Res (JEITA Spec)</sub></td>
    <td align="center"><a href="screenshots/cd-quality.png"><img src="screenshots/cd-quality.png" alt="CD Quality"></a><br><sub>CD Quality</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="screenshots/upsampling.png"><img src="screenshots/upsampling.png" alt="Upsampling"></a><br><sub>Upsampling</sub></td>
    <td align="center"><a href="screenshots/lossy.png"><img src="screenshots/lossy.png" alt="Lossy"></a><br><sub>Lossy</sub></td>
  </tr>
</table>

## Features

- Checks the format against the JEITA hi-res definition
- Bit usage, zero-padding and dither detection
- Spectrum cutoff (steep low-pass) detection
- MDCT hole check for lossy transcodes
- Resampling check
- Energy check above 26 kHz for files over 48 kHz
- Folder scan with CSV export

Reads FLAC, WAV, AIFF, MP3, OGG and Opus.

## Installation

You need Python 3 with Tkinter. The Python packages are listed in `requirements.txt` (numpy, scipy, soundfile, matplotlib, psutil).

```
pip install -r requirements.txt
python main.py
```

Use `python3` instead of `python` if that is what your system calls it.

Tkinter comes with Python on some systems and not on others:

- **Windows**: the installer from python.org includes it. Keep "tcl/tk and IDLE" ticked.
- **macOS**: the installer from python.org includes it. With Homebrew Python, run `brew install python-tk`.
- **Linux**: install it from your package manager (`python3-tk` on Debian/Ubuntu, `tk` on Arch).

To check it works, run `python -m tkinter`. A small test window should open.

The `soundfile` package ships libsndfile in its wheels for 64-bit Windows, macOS and Linux, so you don't need to install any audio libraries yourself.

Tested on Linux so far. Windows and macOS haven't been tested yet.

## Usage

- **Analyze File** checks one file.
- **Analyze Folder** scans a folder in parallel and can export the results to CSV. The number of workers depends on how much RAM is free.
- **Help > Known Limitations & Confidence Guide** explains the verdicts and confidence tiers.

## How it works

Each check runs on its own. A small rule-based step then combines the results into a verdict and a confidence tier. The tier is not a probability.

| Check | What it looks at |
|---|---|
| Format | Sample rate and bit depth, compared with the JEITA hi-res definition |
| Bit usage | How much each bit is used, number of unique levels, zero-padding, dither in quiet parts |
| Spectrum | 90th percentile spectrum of the whole track, and a steep cutoff detector |
| MDCT holes | Empty coefficients at 10-20 kHz left behind by lossy codecs, checked in four segments |
| Resampling | Periodic traces in the second derivative |
| Energy above 26 kHz | Only for files above 48 kHz |

Verdicts: `Hi-Res (JEITA Spec)`, `Hi-Res (Band-Limited)`, `Hi-Res (16-bit Upscaled)`, `CD Quality`, `Upsampling`, `Lossy`.

`CD Quality` means CD spec (44.1 or 48 kHz, 16-bit) and nothing suspicious. `Upsampling` means signs of resampling, a lossy transcode or a hard low-pass. It's a suspicion, not a finding. `Lossy` means the file itself is in a lossy format (MP3, OGG, Opus).

### The hi-res rule

This follows JEITA's definition ([announcement, PDF](https://home.jeita.or.jp/page_file/20140328095728_rhsiN0Pz8x.pdf)). Sample rate and bit depth both have to be at least CD level (44.1/48 kHz, 16-bit), and at least one has to be above it.

So 24-bit/44.1 kHz and 96 kHz/16-bit count as hi-res, and 48 kHz/16-bit doesn't. The 96 kHz/24-bit number you see in many places is the Japan Audio Society's logo requirement for devices. It isn't part of this definition.

### Reading the plots

The spectrogram only shows the loudest 40 seconds, to keep memory use down. The P90 plot covers the whole track.

P90 values are offset from real dBFS. A 1 kHz test sine at -20 dBFS reads -92.57 dB, so the true level is the plotted value plus 72.6 dB (FFT 8192) or 78.6 dB (FFT 16384, used above 48 kHz). The formula was left as it is so the tuned thresholds stay valid, so every level threshold in the code uses this scale.

## Limitations

- A clean result only means nothing looked suspicious.
- Synths limited to 22 kHz, old analog recordings and low-passed masters can look like upsampled files.
- High bitrate AAC and transparent Opus often leave nothing to find.
- The MDCT check is simplified. MP3 uses a hybrid filterbank and Vorbis has its own window, and neither is modelled exactly. Block alignment is only checked at 32, 44.1 and 48 kHz, so 96/192 kHz files rely on the spectrum and resampling checks.
- 16-bit audio converted to 24-bit with dither or gain fills every bit and passes the padding check.
- Static noise added above 26 kHz, or noise shaping from DSD sources, is hard to tell apart from a real noise floor.
- Recordings with little high-frequency content, like vocal stems, are hard cases. One 48 kHz/16-bit stem with a steep cutoff at 21.4 kHz shows up as CD Quality with a note about its bandwidth. The file alone can't tell you whether it came from a 44.1 kHz session or was low-passed when it was mastered.
- The thresholds were tuned on 272 files: 34 CD rips with 8 variants each (lossless, MP3 320, AAC 256, Opus 128, Vorbis q8, 44.1 to 96 kHz upsample, 16 to 24-bit pad, ultrasonic noise). That's a small set, the same one used for tuning, and it has no real 96/192 kHz masters. The path for files above 48 kHz is not validated.

## Project structure

```text
HiRes-Audio-Checker/
├── main.py                          # Entry point
├── requirements.txt                 # Python dependencies
├── LICENSE
├── README.md
├── screenshots/                     # Images used in this README
│   ├── hi-res.png
│   ├── cd-quality.png
│   ├── upsampling.png
│   └── lossy.png
└── hires_audio_checker/
    ├── __init__.py
    ├── analyzers/                   # Independent signal and metadata checks
    │   ├── bit_depth.py             # Active bits, zero-padding and dither
    │   ├── cliff.py                 # Steep high-frequency cutoff detection
    │   ├── jeita.py                 # JEITA format classification
    │   ├── mdct.py                  # MDCT holes and segment consensus
    │   ├── spectrum.py              # STFT, P90 spectrum and >26 kHz energy
    │   └── upsampling.py            # Interpolation periodicity trace
    ├── gui/                         # Tkinter + Matplotlib front end
    │   ├── app.py                   # Main window
    │   ├── batch_window.py          # Folder scan results and CSV export
    │   ├── dialogs.py               # Known Limitations & Confidence Guide
    │   ├── panels.py                # Verdict and file info panels
    │   ├── plots.py                 # Spectrogram, P90 and bit usage plots
    │   └── theme.py                 # Colors and fonts
    ├── audio_io.py                  # Reading files and metadata
    ├── batch.py                     # Folder scans
    ├── constants.py                 # Shared constants and CSV columns
    ├── decision.py                  # Turns evidence into verdict and confidence
    ├── labels.py                    # Verdict labels and colors
    ├── models.py                    # Data classes for evidence and results
    ├── pipeline.py                  # Runs one file through the analyzers
    ├── report.py                    # Info panel rows and CSV export
    └── resources.py                 # Picks the worker count from free RAM
```

The analyzers don't depend on the GUI, so you can call them from a script.

## Credits

Ideas for the checks come from these projects and papers:

- [lossless-checker](https://github.com/NaughtyDogOfSchrodinger/lossless-checker): cutoff measured against the spectrum peak, and the check for energy above 26 kHz
- [simpleaudiospectral](https://github.com/fishingpvalues/simpleaudiospectral): the 90th percentile spectrum, per-bit usage and the steepest drop above 10 kHz
- [choon](https://github.com/tetra-fox/choon) and [FlacCompagnon](https://github.com/craft-and-code/FlacCompagnon): codec traces in the MDCT domain, including quantization-grid detection, which this project only approximates with a simpler hole count
- J. Lacroix, Y. Prime, A. Remy and O. Derrien, Lossless Audio Checker: a software for the detection of upscaling, upsampling and transcoding in lossless musical tracks, AES 139th Convention, paper 9416, 2015 ([AES E-Library](https://www.aes.org/e-lib/browse.cfm?elib=17972), [Semantic Scholar](https://www.semanticscholar.org/paper/Lossless-Audio-Checker%3A-A-Software-for-the-of-and-Lacroix-Prime/ba44a5df51e802a2859200b7ba302014b051e139))
- O. Derrien, [Detection of Genuine Lossless Audio Files: Application to the MPEG-AAC Codec](https://hal.science/hal-02055742), JAES 67(3), 2019
- B. Kim and Z. Rafii, [Lossy Audio Compression Identification](https://eurasip.org/Proceedings/Eusipco/Eusipco2018/papers/1570436395.pdf), EUSIPCO 2018
- Resampling traces in the periodicity of the second derivative: [Hou, Wu and Zhang (2014)](https://www.journal.shu.edu.cn/CN/abstract/abstract5816.shtml) and [Xu and Xia (2015)](https://www.dline.info/fpaper/jdim/v13i2/v13i2_5.pdf). Only the second-derivative feature is used here, not the sparse-representation classifier from Xu and Xia.

## License

MIT. See [LICENSE](LICENSE).

# ToneScope 0.1.0 — DTMF laboratory

Independent desktop DTMF tool for local audio and authorized test signals. No network features, no radio control, no automatic collection of radio identifiers. English GUI. Developed with ChatGPT (Zoriana project persona); concept and hardware testing: Vitalii. This is a first development preview, not a certified telecommunications test instrument.

## Quick start

Install Python 3.12 or 3.13 from python.org with Tkinter. On macOS use the Python installer that matches your machine architecture. Internet is required once to install Python packages. Run the commands in the extracted folder.

- macOS: `bash run_mac.command` (grant microphone access to Terminal/Python if macOS asks).
- Windows: double-click `run_windows.cmd` (requires Python launcher `py`), or run from Command Prompt.

If the application cannot load the audio backend, the WAV decoder and internal self-test remain usable. Select the actual input device and press Start for live monitoring. Threshold is set at start; stop and restart after changing it. The application records decoded digits and approximate timing only, not microphone audio. Use the Stop button to close audio input. No cloud calls.

## Test without hardware

1. In Live decoder / WAV, open `samples/all_symbols.wav`. Expected: `123A456B789C*0#D`.
2. Open `samples/repeated_digits.wav`. Expected: `10001##AA`.
3. In Tone generator, enter a sequence and use Self-test / decode; no audio device is needed.
4. Play a test sequence at a comfortable volume on a second device and use the built-in mic. For radio testing, use your own authorized equipment and signal. Do not directly connect amplified speaker outputs to a laptop mic input without compatible attenuation and isolation.
5. Export CSV for review. The visible sequence restarts after approximately 700 ms of silence; log is per symbol. Duration and timestamps are estimates; discontinuities may distort live timings. Log stays in memory until exported.

## Build

- macOS: `bash build_mac.command` creates `dist/ToneScope.app` and a native architecture DMG. Build independently on Intel and Apple Silicon; no universal binary is promised. Ad-hoc signed, not notarized. Microphone usage description included.
- Windows: double-click `build_windows.cmd`. Output `dist/ToneScope/ToneScope.exe` alongside required dependencies; keep the complete folder. No MSI or publisher signature in this preview.

The build scripts are supplied but not executed on Windows or macOS in the development environment. Microphone permissions, PortAudio device access, native packaging and real radio signals require hardware/OS validation. If installation fails, preserve the Terminal or Command Prompt error for troubleshooting.

## Implementation

Tkinter, NumPy and sounddevice/PortAudio. Narrowband DFT at 8 exact DTMF frequencies (mathematically equivalent target-bin evaluation to Goertzel); 40 ms windows, 10 ms hop, amplitude/dominance/twist gates and debounce. Displays eight bins, not a full FFT spectrum. Supports uncompressed integer PCM WAV 8/16/24/32-bit. Timing is approximate; short tones and noisy signals may be missed, speech may cause false detections. This is not ITU-T compliance-tested.

## Automated tests

`python -m unittest discover -s tests -v` (requires NumPy). Synthetic signals cover all symbols, repeated digits, multiple sample rates, noise, silence, single-frequency rejection, short tones and WAV reading.

Future features not implemented in this preview: ANI alias database, full FFT spectrum, Ukrainian localization, MSI, app icon, and audio recording.

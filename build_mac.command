#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt 'pyinstaller>=6,<7'
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m PyInstaller --noconfirm --clean --windowed --name ToneScope --osx-bundle-identifier org.tonescope.dtmf --collect-binaries sounddevice --collect-data sounddevice --collect-all _sounddevice_data main.py
PLIST=dist/ToneScope.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c 'Add :NSMicrophoneUsageDescription string ToneScope uses your selected audio input to decode local DTMF test signals.' "$PLIST" || /usr/libexec/PlistBuddy -c 'Set :NSMicrophoneUsageDescription ToneScope uses your selected audio input to decode local DTMF test signals.' "$PLIST"
codesign --force --deep --sign - dist/ToneScope.app
hdiutil create -ov -volname ToneScope -srcfolder dist/ToneScope.app -format UDZO "dist/ToneScope-0.1.0-$(uname -m).dmg"
echo 'Build output: dist/ToneScope.app and DMG'

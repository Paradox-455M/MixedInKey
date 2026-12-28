#!/usr/bin/env python3
"""Tests for the Traktor NML export, against the layout Traktor itself writes."""

import os
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'src', 'backend'))

from tools.export_traktor import TraktorExporter

TRACKS = [
    {'path': '/Users/dj/Music/House/a & b.mp3', 'title': 'A', 'bpm': 127.5, 'key': '8A',
     'cue_points': [{'name': 'Intro', 'type': 'intro', 'time': 15.0625}]},
    {'path': '/Volumes/USB STICK/sets/c.mp3', 'title': 'C', 'bpm': 124.0},
    {'path': 'D:\\Music\\Techno\\d.mp3', 'title': 'D', 'bpm': 130.0},
]


def _export():
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, 'set.nml')
        TraktorExporter().create_playlist(TRACKS, 'My Set', out)
        return ET.parse(out).getroot()


def _locations(root):
    return [entry.find('LOCATION').attrib for entry in root.find('COLLECTION')]


def test_folders_use_traktor_separators():
    home, usb, windows = _locations(_export())
    assert home['DIR'] == '/:Users/:dj/:Music/:House/:', home['DIR']
    assert home['FILE'] == 'a & b.mp3'
    assert (usb['VOLUME'], usb['DIR']) == ('USB STICK', '/:sets/:'), usb
    assert (windows['VOLUME'], windows['DIR'], windows['FILE']) == ('D:', '/:Music/:Techno/:', 'd.mp3'), windows


def test_startup_disk_is_named_as_on_this_mac():
    if sys.platform != 'darwin':
        return
    volume = _locations(_export())[0]['VOLUME']
    assert os.path.realpath(os.path.join('/Volumes', volume)) == '/', volume


def test_playlist_refers_to_tracks_by_location():
    root = _export()
    top = root.find('PLAYLISTS/NODE')
    assert (top.get('TYPE'), top.get('NAME')) == ('FOLDER', '$ROOT'), top.attrib
    node = top.find('SUBNODES/NODE')
    assert (node.get('TYPE'), node.get('NAME')) == ('PLAYLIST', 'My Set'), node.attrib
    playlist = node.find('PLAYLIST')
    assert (playlist.get('TYPE'), playlist.get('ENTRIES')) == ('LIST', '3') and playlist.get('UUID')
    keys = [key.get('KEY') for key in playlist.findall('ENTRY/PRIMARYKEY')]
    expected = [loc['VOLUME'] + loc['DIR'] + loc['FILE'] for loc in _locations(root)]
    assert keys == expected, keys


def test_cues_are_milliseconds_and_not_hotcues():
    cue = _export().find('COLLECTION/ENTRY/CUE_V2')
    assert float(cue.get('START')) == 15062.5
    assert (cue.get('HOTCUE'), cue.get('LEN'), cue.get('REPEATS')) == ('-1', '0', '-1'), cue.attrib


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if not name.startswith('test_'):
            continue
        try:
            test()
            print(f"PASS {name}")
        except Exception as e:
            failed += 1
            print(f"FAIL {name}: {type(e).__name__} {e}")
    sys.exit(1 if failed else 0)

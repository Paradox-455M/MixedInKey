#!/usr/bin/env python3
"""
Traktor NML Exporter
Generates Native Instruments Traktor collection files (.nml).
"""

import xml.dom.minidom
import os
import logging
import re
import time
import uuid
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


def _startup_volume() -> str:
    """Name of the macOS startup disk, which /Volumes links back to /."""
    try:
        for name in os.listdir('/Volumes'):
            path = os.path.join('/Volumes', name)
            if os.path.islink(path) and os.path.realpath(path) == '/':
                return name
    except OSError:
        pass
    return 'Macintosh HD'


def traktor_location(file_path: str):
    """Split a path into Traktor's (VOLUME, DIR, FILE).

    Traktor keeps the volume apart and writes folders as /:one/:two/:
    """
    parts = [p for p in re.split(r'[\\/]', file_path) if p]
    filename = parts.pop()
    if parts and re.fullmatch(r'[A-Za-z]:', parts[0]):
        volume = parts.pop(0)
    elif len(parts) > 1 and parts[0] == 'Volumes':
        volume = parts[1]
        parts = parts[2:]
    else:
        volume = _startup_volume()
    folder = ''.join(f'/:{p}' for p in parts) + '/:'
    return volume, folder, filename

class TraktorExporter:
    """Generate Traktor NML v19 files."""
    
    def create_collection(self, tracks: List[Dict[str, Any]], output_path: str = "collection.nml"):
        """
        Create an NML file for a list of analyzed tracks.
        
        Args:
            tracks: List of analysis dicts. Must include 'file_path'.
            output_path: Destination .nml file path
        """
        doc = xml.dom.minidom.Document()
        
        # Root element
        nml = doc.createElement('NML')
        nml.setAttribute('VERSION', '19')
        doc.appendChild(nml)
        
        # Head
        head = doc.createElement('HEAD')
        head.setAttribute('COMPANY', 'Mixed In AI')
        head.setAttribute('PROGRAM', 'Mixed In AI')
        nml.appendChild(head)
        
        # Collection
        collection = doc.createElement('COLLECTION')
        collection.setAttribute('ENTRIES', str(len(tracks)))
        nml.appendChild(collection)
        
        for track_data in tracks:
            entry = self._create_entry(doc, track_data)
            if entry:
                collection.appendChild(entry)
                
        # Write to file
        xml_str = doc.toprettyxml(indent="  ")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(xml_str)
            
        return output_path

    def _create_entry(self, doc, track_data):
        file_path = track_data.get('file_path') or track_data.get('path')
        if not file_path:
            return None
            
        volume, folder, filename = traktor_location(file_path)
        
        # ENTRY
        entry = doc.createElement('ENTRY')
        entry.setAttribute('MODIFIED_DATE', time.strftime("%Y/%m/%d"))
        entry.setAttribute('MODIFIED_TIME', time.strftime("%H:%M:%S"))
        entry.setAttribute('TITLE', track_data.get('title', filename))
        entry.setAttribute('ARTIST', track_data.get('artist', 'Unknown'))
        
        # LOCATION
        location = doc.createElement('LOCATION')
        location.setAttribute('DIR', folder)
        location.setAttribute('FILE', filename)
        location.setAttribute('VOLUME', volume)
        entry.appendChild(location)
        
        # INFO
        info = doc.createElement('INFO')
        bpm = track_data.get('bpm', 0)
        if bpm:
            info.setAttribute('BITRATE', '320000') # Placeholder
            info.setAttribute('GENRE', track_data.get('genre', ''))
            key = track_data.get('key', '')
            if key:
                info.setAttribute('KEY', key)
        entry.appendChild(info)
        
        # TEMPO
        if bpm:
            tempo = doc.createElement('TEMPO')
            tempo.setAttribute('BPM', str(bpm))
            tempo.setAttribute('BPM_QUALITY', '100')
            entry.appendChild(tempo)
            
        # CUE_V2 (Cue Points)
        cues = track_data.get('cue_points', [])
        for i, cue in enumerate(cues):
            cue_node = doc.createElement('CUE_V2')
            cue_node.setAttribute('NAME', cue.get('name', f'Cue {i+1}'))
            cue_node.setAttribute('DISPL_ORDER', str(i))
            cue_node.setAttribute('TYPE', self._map_cue_type(cue.get('type', 'Cue')))
            
            # Start in ms
            start_ms = float(cue.get('time', 0)) * 1000
            cue_node.setAttribute('START', str(start_ms))
            cue_node.setAttribute('LEN', '0')
            cue_node.setAttribute('REPEATS', '-1')
            cue_node.setAttribute('HOTCUE', '-1')  # memory cue, not a pad
            
            entry.appendChild(cue_node)
            
        return entry

    def _map_cue_type(self, cue_type):
        """Map generic cue types to Traktor integers."""
        # 0=Cue, 1=Fade In, 2=Fade Out, 3=Load, 4=Grid, 5=Loop
        t = str(cue_type).lower()
        if 'intro' in t or 'mix in' in t: return '1'
        if 'outro' in t or 'mix out' in t: return '2'
        if 'loop' in t: return '5'
        return '0' # Standard Cue

    def create_playlist(self, tracks: List[Dict[str, Any]], playlist_name: str, output_path: str = "collection.nml"):
        """
        Create Traktor playlist from set plan tracks.
        Adds a PLAYLISTS section with ordered tracks.
        
        Args:
            tracks: List of track dicts with 'file_path', 'name', etc.
            playlist_name: Name for the playlist
            output_path: Destination .nml file path
        """
        doc = xml.dom.minidom.Document()
        
        # Root element
        nml = doc.createElement('NML')
        nml.setAttribute('VERSION', '19')
        doc.appendChild(nml)
        
        # Head
        head = doc.createElement('HEAD')
        head.setAttribute('COMPANY', 'Mixed In AI')
        head.setAttribute('PROGRAM', 'Mixed In AI')
        nml.appendChild(head)
        
        # Collection
        collection = doc.createElement('COLLECTION')
        collection.setAttribute('ENTRIES', str(len(tracks)))
        nml.appendChild(collection)
        
        # Create entries; playlists refer to them by volume + folder + file
        track_keys = []
        for track_data in tracks:
            entry = self._create_entry(doc, track_data)
            if entry:
                track_keys.append(''.join(traktor_location(
                    track_data.get('file_path') or track_data.get('path'))))
                collection.appendChild(entry)
        
        # Playlists section
        playlists = doc.createElement('PLAYLISTS')
        nml.appendChild(playlists)
        
        def element(parent, tag, **attributes):
            node = doc.createElement(tag)
            for name, value in attributes.items():
                node.setAttribute(name, str(value))
            parent.appendChild(node)
            return node

        root = element(playlists, 'NODE', TYPE='FOLDER', NAME='$ROOT')
        subnodes = element(root, 'SUBNODES', COUNT=1)
        node = element(subnodes, 'NODE', TYPE='PLAYLIST', NAME=playlist_name)
        playlist = element(node, 'PLAYLIST', ENTRIES=len(track_keys), TYPE='LIST', UUID=uuid.uuid4().hex)

        # Add tracks to playlist in order
        for key in track_keys:
            element(element(playlist, 'ENTRY'), 'PRIMARYKEY', TYPE='TRACK', KEY=key)
        
        # Write to file
        xml_str = doc.toprettyxml(indent="  ")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(xml_str)
        
        return output_path

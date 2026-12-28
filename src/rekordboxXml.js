const path = require('path');
const { pathToFileURL } = require('url');

// Hot cue colors, pads A to H
const HOT_CUE_COLORS = [
  [255, 0, 0], [255, 119, 0], [255, 255, 0], [0, 255, 0],
  [0, 255, 255], [0, 0, 255], [136, 0, 255], [255, 0, 255],
];

// POSITION_MARK Type codes, and the Num that marks a memory cue instead of a pad
const CUE = 0;
const LOOP = 4;
const MEMORY = -1;

function escapeXml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function filePathToUrl(filePath) {
  return pathToFileURL(path.resolve(filePath)).href.replace(/^file:\/\/\//, 'file://localhost/');
}

// Rekordbox reads positions as seconds
const seconds = (value) => Number(value || 0).toFixed(3);

const isSet = (value) => value !== undefined && value !== null;

function positionMark({ name, type = CUE, start, end, num = MEMORY, color }) {
  const attrs = [`Name="${escapeXml(name)}"`, `Type="${type}"`, `Start="${seconds(start)}"`];
  if (isSet(end)) attrs.push(`End="${seconds(end)}"`);
  attrs.push(`Num="${num}"`);
  if (color) attrs.push(`Red="${color[0]}" Green="${color[1]}" Blue="${color[2]}"`);
  return `      <POSITION_MARK ${attrs.join(' ')} />`;
}

function positionMarks(track) {
  const marks = [];

  (track.analysis?.cue_points || []).forEach((cue, idx) => {
    marks.push(positionMark({ name: cue.name || `Cue ${idx + 1}`, start: cue.time }));
  });

  // Performance pads (from MixerPanel) are the only hot cues; each keeps its slot
  (track.performanceCues || []).slice(0, HOT_CUE_COLORS.length).forEach((cue, idx) => {
    if (cue && isSet(cue.time)) {
      marks.push(positionMark({ name: `Hot Cue ${idx + 1}`, start: cue.time, num: idx, color: HOT_CUE_COLORS[idx] }));
    }
  });

  const loop = track.performanceLoop;
  if (loop?.active && isSet(loop.start) && isSet(loop.end)) {
    marks.push(positionMark({ name: `${loop.size}-beat Loop`, type: LOOP, start: loop.start, end: loop.end }));
  }

  if (isSet(track.mixInTime)) marks.push(positionMark({ name: 'Mix In', start: track.mixInTime }));
  if (isSet(track.mixOutTime)) marks.push(positionMark({ name: 'Mix Out', start: track.mixOutTime }));

  return marks;
}

// Beat grid. Needs the first beat's position, which older analyses do not have.
function tempo(track) {
  const offset = track.analysis?.beat_offset;
  const bpm = track.analysis?.grid_bpm;
  if (!isSet(offset) || !bpm) return null;
  return `      <TEMPO Inizio="${seconds(offset)}" Bpm="${Number(bpm).toFixed(2)}" Metro="4/4" Battito="1" />`;
}

function buildRekordboxXml({ tracks, playlistName, includeCuePoints = false }) {
  const entries = tracks.length;
  const safeName = playlistName || 'Mixed In AI Set';
  const lines = [];
  lines.push('<?xml version="1.0" encoding="UTF-8"?>');
  lines.push('<DJ_PLAYLISTS Version="1.0.0">');
  lines.push('  <PRODUCT Name="rekordbox" Version="7.0.4" Company="AlphaTheta"/>');
  lines.push(`  <COLLECTION Entries="${entries}">`);

  tracks.forEach((track, idx) => {
    const location = filePathToUrl(track.path);
    const bpm = track.bpm ? `AverageBpm="${Number(track.bpm).toFixed(2)}"` : '';
    const key = track.key ? `Tonality="${escapeXml(track.key)}"` : '';

    lines.push(`    <TRACK TrackID="${idx + 1}" Name="${escapeXml(track.name)}" ` +
      `Artist="${escapeXml(track.artist || 'Unknown Artist')}" ` +
      `Album="${escapeXml(track.album || 'Unknown Album')}" ` +
      `Location="${escapeXml(location)}" ${bpm} ${key}>`);

    const grid = tempo(track);
    if (grid) lines.push(grid);
    if (includeCuePoints) lines.push(...positionMarks(track));

    lines.push('    </TRACK>');
  });
  lines.push('  </COLLECTION>');
  lines.push('  <PLAYLISTS>');
  lines.push('    <NODE Type="0" Name="ROOT" Count="1">');
  lines.push(
    `      <NODE Name="${escapeXml(safeName)}" Type="1" KeyType="0" Entries="${entries}">`
  );
  tracks.forEach((track, idx) => {
    lines.push(`        <TRACK Key="${idx + 1}" />`);
  });
  lines.push('      </NODE>');
  lines.push('    </NODE>');
  lines.push('  </PLAYLISTS>');
  lines.push('</DJ_PLAYLISTS>');
  return lines.join('\n');
}

module.exports = { buildRekordboxXml, filePathToUrl };

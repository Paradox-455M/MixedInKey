// Tests for the rekordbox XML export. Run: node test_rekordbox_xml.js
const assert = require('assert');
const { buildRekordboxXml, filePathToUrl } = require('./src/rekordboxXml');

const track = {
  path: '/Users/dj/My Music/Track #1?.mp3',
  name: 'Track',
  key: '8A',
  bpm: 127.5,
  mixInTime: 0,
  mixOutTime: 200.25,
  analysis: {
    beat_offset: 0.1234,
    grid_bpm: 127.48,
    cue_points: [{ name: 'Intro', type: 'intro', time: 15.0625 }],
  },
  performanceCues: [null, null, { time: 32.5 }],
  performanceLoop: { active: true, start: 64, end: 71.5, size: 16 },
};

const build = (t = track) => buildRekordboxXml({ tracks: [t], playlistName: 'Set', includeCuePoints: true });

const elements = (xml, tag) => [...xml.matchAll(new RegExp(`<${tag} ([^>]*?)/?>`, 'g'))]
  .map((m) => Object.fromEntries([...m[1].matchAll(/(\w+)="([^"]*)"/g)].map((a) => [a[1], a[2]])));

const tests = {
  cue_times_are_seconds() {
    const starts = elements(build(), 'POSITION_MARK').map((m) => m.Start);
    assert.deepStrictEqual(starts, ['15.063', '32.500', '64.000', '0.000', '200.250']);
  },
  cue_types_are_numeric() {
    const types = elements(build(), 'POSITION_MARK').map((m) => m.Type);
    assert.deepStrictEqual(types, ['0', '0', '4', '0', '0']);
  },
  pad_cues_keep_their_slot_and_others_are_memory_cues() {
    const nums = elements(build(), 'POSITION_MARK').map((m) => m.Num);
    assert.deepStrictEqual(nums, ['-1', '2', '-1', '-1', '-1']);
  },
  bpm_keeps_its_decimals() {
    assert.strictEqual(elements(build(), 'TRACK')[0].AverageBpm, '127.50');
  },
  beat_grid_is_written() {
    assert.deepStrictEqual(elements(build(), 'TEMPO'), [
      { Inizio: '0.123', Bpm: '127.48', Metro: '4/4', Battito: '1' },
    ]);
  },
  no_beat_grid_without_a_beat_position() {
    assert.deepStrictEqual(elements(build({ ...track, analysis: {} }), 'TEMPO'), []);
  },
  location_is_a_valid_file_url() {
    assert.strictEqual(
      filePathToUrl(track.path),
      'file://localhost/Users/dj/My%20Music/Track%20%231%3F.mp3',
    );
  },
};

let failed = 0;
for (const [name, test] of Object.entries(tests)) {
  try {
    test();
    console.log(`PASS ${name}`);
  } catch (e) {
    failed += 1;
    console.log(`FAIL ${name}: ${e.message.split('\n').slice(0, 6).join(' ')}`);
  }
}
process.exit(failed ? 1 : 0);

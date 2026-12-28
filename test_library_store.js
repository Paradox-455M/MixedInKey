// Tests for library storage, run inside Electron's real browser storage:
//   npx electron test_library_store.js
const { app, BrowserWindow } = require('electron');
const fs = require('fs');
const os = require('os');
const path = require('path');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'library-test-'));
app.setPath('userData', tmp);

const source = fs.readFileSync(path.join(__dirname, 'src/renderer/libraryStore.js'), 'utf8')
  .replace(/^export /gm, '');

const helpers = `
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  const track = (i) => ({
    id: 't' + i, rating: i % 5, file: { path: '/music/' + i + '.mp3', name: i + '.mp3' },
    analysis: { bpm: 126, waveform_data: Array.from({ length: 9000 }, (_, n) => (n % 97) / 97) },
  });
  const reset = async () => { localStorage.clear(); await saveLibrary([]); await new Promise((done) => {
    const open = indexedDB.deleteDatabase('mixed-in-ai'); open.onsuccess = open.onerror = open.onblocked = done; }); };
`;

const tests = {
  holds_a_large_library: `
    const tracks = Array.from({ length: 500 }, (_, i) => track(i));
    await saveLibrary(tracks);
    const loaded = await loadLibrary();
    assert(loaded.length === 500, 'loaded ' + loaded.length);
    assert(loaded[499].analysis.waveform_data.length === 9000 && loaded[199].rating === 4, 'data lost');
  `,
  moves_the_old_library_and_removes_it: `
    localStorage.setItem('analyzedTracks', JSON.stringify([track(1), track(2)]));
    assert((await loadLibrary()).length === 2, 'old library not loaded');
    assert(localStorage.getItem('analyzedTracks') === null, 'old copy still there');
    assert((await loadLibrary()).length === 2, 'library lost after the move');
  `,
  stale_old_copy_does_not_replace_the_library: `
    await saveLibrary([track(1), track(2), track(3)]);
    localStorage.setItem('analyzedTracks', JSON.stringify([track(9)]));
    assert((await loadLibrary()).length === 3, 'old copy won');
  `,
  keeps_the_path_of_a_dropped_file: `
    // Electron's File exposes path through the prototype, which JSON.stringify skips
    const file = Object.create({ get path() { return '/music/dropped.mp3'; }, get name() { return 'dropped.mp3'; } });
    await saveLibrary([{ id: 'd', file, analysis: {} }]);
    const [loaded] = await loadLibrary();
    assert(loaded.file.path === '/music/dropped.mp3' && loaded.file.name === 'dropped.mp3', JSON.stringify(loaded.file));
  `,
};

app.whenReady().then(async () => {
  const page = path.join(tmp, 'index.html');
  fs.writeFileSync(page, '<!DOCTYPE html><title>test</title>');
  const win = new BrowserWindow({ show: false });
  await win.loadFile(page);

  let failed = 0;
  for (const [name, body] of Object.entries(tests)) {
    const script = `(async () => { ${source}\n ${helpers}\n try { await reset(); ${body}; return 'ok'; }
      catch (e) { return e.name + ': ' + e.message; } })()`;
    const result = await win.webContents.executeJavaScript(script);
    if (result !== 'ok') failed += 1;
    console.log(result === 'ok' ? `PASS ${name}` : `FAIL ${name}: ${result.slice(0, 160)}`);
  }
  fs.rmSync(tmp, { recursive: true, force: true });
  app.exit(failed ? 1 : 0);
});

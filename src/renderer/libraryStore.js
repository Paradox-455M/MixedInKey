// The track library (analyses plus ratings, notes and tags), kept in IndexedDB.
// localStorage held it before and fills up at about 300 tracks.

const DB_NAME = 'mixed-in-ai';
const STORE = 'library';
const RECORD = 'tracks';
const LEGACY_KEY = 'analyzedTracks';

// A File's path and name can live on its prototype, which JSON.stringify skips
const serialize = (tracks) => JSON.stringify(tracks.map((track) => (track.file
  ? { ...track, file: { path: track.file.path, name: track.file.name, size: track.file.size } }
  : track)));

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

// Run one request and resolve once its transaction has committed
async function transact(mode, makeRequest) {
  const db = await openDatabase();
  try {
    return await new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE, mode);
      const request = makeRequest(transaction.objectStore(STORE));
      transaction.oncomplete = () => resolve(request.result);
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    db.close();
  }
}

const read = () => transact('readonly', (store) => store.get(RECORD));
const write = (value) => transact('readwrite', (store) => store.put(value, RECORD));

export async function saveLibrary(tracks) {
  await write(serialize(tracks));
}

export async function loadLibrary() {
  const stored = await read();
  if (stored !== undefined) return JSON.parse(stored);

  // First run since the move: the old copy goes only after the new one reads back
  const legacy = localStorage.getItem(LEGACY_KEY);
  if (legacy === null) return [];
  const tracks = JSON.parse(legacy);
  await write(legacy);
  if ((await read()) === legacy) localStorage.removeItem(LEGACY_KEY);
  return tracks;
}

export async function clearLibrary() {
  await write(serialize([]));
  localStorage.removeItem(LEGACY_KEY);
}

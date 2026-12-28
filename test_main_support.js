// Tests for script lookup and the batch inactivity limit. Run: node test_main_support.js
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { backendScript, createIdleTimeout, findPython } = require('./src/mainSupport');

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const write = (...parts) => {
  const file = path.join(...parts);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, '');
  return file;
};

// Interpreters are named by path; `works` can run the analyzer, `installable` can after pip
const lookup = ({ override, venv = [], works = [], installable = [] }) => {
  const installs = [];
  const found = findPython({
    override,
    venv,
    system: ['python3'],
    preflight: (p) => works.includes(p),
    install: (p) => { installs.push(p); return installable.includes(p); },
  });
  return { found, installs };
};

const tests = {
  project_venv_wins_over_system_python() {
    const result = lookup({ venv: ['venv/python'], works: ['python3', 'venv/python'] });
    assert.deepStrictEqual(result, { found: 'venv/python', installs: [] });
  },
  override_wins_over_venv() {
    const result = lookup({ override: 'mine', venv: ['venv/python'], works: ['mine', 'venv/python'] });
    assert.deepStrictEqual(result, { found: 'mine', installs: [] });
  },
  working_python_is_used_before_anything_is_installed() {
    const result = lookup({ venv: ['venv/python'], works: ['python3'], installable: ['venv/python'] });
    assert.deepStrictEqual(result, { found: 'python3', installs: [] });
  },
  system_python_is_left_alone_when_there_is_a_venv() {
    const result = lookup({ venv: ['venv/python'], installable: ['python3', 'venv/python'] });
    assert.deepStrictEqual(result, { found: 'venv/python', installs: ['venv/python'] });
  },
  without_a_venv_the_requirements_go_to_system_python() {
    // A packaged app has no venv, so this is how a first run gets its packages
    const result = lookup({ installable: ['python3'] });
    assert.deepStrictEqual(result, { found: 'python3', installs: ['python3'] });
  },
  packaged_app_uses_the_copy_python_can_read() {
    // Electron's fs sees inside app.asar, but Python cannot open files there
    const resources = fs.mkdtempSync(path.join(os.tmpdir(), 'res-'));
    const appDir = path.join(resources, 'app.asar', 'src');
    write(appDir, 'backend', 'stems', 'separator.py');
    const real = write(resources, 'backend', 'stems', 'separator.py');
    assert.strictEqual(backendScript('stems/separator.py', { resourcesPath: resources, appDir }), real);
  },
  development_uses_the_source_tree() {
    const appDir = fs.mkdtempSync(path.join(os.tmpdir(), 'src-'));
    const real = write(appDir, 'backend', 'export_manager.py');
    assert.strictEqual(backendScript('export_manager.py', { resourcesPath: os.tmpdir() + '/none', appDir }), real);
  },
  missing_script_is_an_error() {
    assert.throws(() => backendScript('nope.py', { appDir: os.tmpdir() }), /nope\.py/);
  },
  async progress_postpones_the_limit() {
    let fired = 0;
    const timeout = createIdleTimeout(80, () => { fired += 1; });
    for (let i = 0; i < 5; i += 1) { await sleep(40); timeout.touch(); }
    assert.strictEqual(fired, 0, 'fired although work was progressing');
    await sleep(160);
    assert.strictEqual(fired, 1, 'did not fire once progress stopped');
  },
  async cleared_limit_never_fires() {
    let fired = 0;
    const timeout = createIdleTimeout(30, () => { fired += 1; });
    timeout.clear();
    timeout.touch();
    await sleep(90);
    assert.strictEqual(fired, 0);
  },
};

(async () => {
  let failed = 0;
  for (const [name, test] of Object.entries(tests)) {
    try {
      await test();
      console.log(`PASS ${name}`);
    } catch (e) {
      failed += 1;
      console.log(`FAIL ${name}: ${e.message.split('\n')[0]}`);
    }
  }
  process.exit(failed ? 1 : 0);
})();

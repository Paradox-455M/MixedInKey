const fs = require('fs');
const path = require('path');

/**
 * Path of a Python script that the interpreter can open. A packaged app keeps
 * them in resources/backend; the copy inside app.asar is visible to Node but
 * not to Python, so it must not be picked first.
 */
function backendScript(relative, { resourcesPath = process.resourcesPath, appDir = __dirname } = {}) {
  const candidates = [
    resourcesPath && path.join(resourcesPath, 'backend', relative),
    path.join(appDir, 'backend', relative),
  ];
  const found = candidates.find((file) => file && fs.existsSync(file));
  if (!found) throw new Error(`Backend script not found: ${relative}`);
  return found;
}

/** Calls onIdle once, after `ms` without a touch(). */
function createIdleTimeout(ms, onIdle) {
  let timer = setTimeout(onIdle, ms);
  return {
    touch() {
      if (timer === null) return;
      clearTimeout(timer);
      timer = setTimeout(onIdle, ms);
    },
    clear() {
      clearTimeout(timer);
      timer = null;
    },
  };
}

/**
 * Picks the Python interpreter: MIXEDIN_PYTHON, then the project venv, then the
 * system. Nothing is installed while any of them already works. Requirements go
 * into the override or venv; the system Python is only installed into when
 * neither exists, as in a packaged app.
 */
function findPython({ override, venv, system, preflight, install }) {
  const own = [override, ...venv].filter(Boolean);
  const working = [...own, ...system].find(preflight);
  if (working) return working;
  return (own.length ? own : system).find(install) || null;
}

module.exports = { backendScript, createIdleTimeout, findPython };

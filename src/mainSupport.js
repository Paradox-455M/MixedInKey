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

module.exports = { backendScript, createIdleTimeout };

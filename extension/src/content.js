// Copyright (c) 2026 Alisha Faye
// SPDX-License-Identifier: BUSL-1.1
// Change-Date: 2030-12-25 -> AGPL-3.0-or-later

// Runs on model sites only: tells the background which page this is (sites change pages without reloading).
(function () {
  const api = globalThis.browser || globalThis.chrome;
  let last = "";
  function tell() {
    if (location.href === last) return;
    last = location.href;
    try { api.runtime.sendMessage({ type: "page", url: location.href }); } catch (e) { /* extension reloaded */ }
  }
  tell();
  addEventListener("popstate", tell);
  setInterval(tell, 1500);
})();

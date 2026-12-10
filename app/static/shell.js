(function () {
  // scroll progress
  var bar = document.getElementById("progress");
  if (bar) {
    var tick = false;
    addEventListener("scroll", function () {
      if (tick) return; tick = true;
      requestAnimationFrame(function () {
        var h = document.documentElement;
        bar.style.width = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight) * 100) + "%";
        tick = false;
      });
    }, { passive: true });
  }
  // live health
  var pip = document.getElementById("pip"), txt = document.getElementById("stxt"), ms = document.getElementById("sms");
  function ping() {
    var t0 = performance.now();
    fetch("/health", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
      var ok = d && d.status === "ok";
      pip.className = "pip " + (ok ? "ok" : "bad");
      txt.textContent = ok ? "operational" : "degraded";
      ms.textContent = Math.round(performance.now() - t0) + " ms";
    }).catch(function () { pip.className = "pip bad"; txt.textContent = "unreachable"; ms.textContent = ""; });
  }
  if (pip) { ping(); setInterval(ping, 30000); }
})();

/* Showcases: proof-strip counters, hash-chain animation, anchor-flow
 * animation, feature-card reveal. Vanilla only. Animations run only
 * while their section is on screen (IntersectionObserver) and are
 * fully disabled under prefers-reduced-motion — the static HTML
 * already carries the final state and the same information. */
(function () {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- proof-strip count-up (real numbers only) ---------- */
  var counters = document.querySelectorAll(".proof-strip [data-count]");
  if (counters.length && !reduced && "IntersectionObserver" in window) {
    var strip = document.querySelector(".proof-strip");
    var counted = false;
    var cio = new IntersectionObserver(function (entries) {
      if (counted || !entries.some(function (e) { return e.isIntersecting; })) return;
      counted = true;
      cio.disconnect();
      counters.forEach(function (el) {
        var target = parseInt(el.getAttribute("data-count"), 10);
        var t0 = null, dur = 650;
        function fmt(n) { return n.toLocaleString("en-US"); }
        function step(ts) {
          if (!t0) t0 = ts;
          var p = Math.min((ts - t0) / dur, 1);
          el.textContent = fmt(Math.round(target * (1 - Math.pow(1 - p, 3))));
          if (p < 1) requestAnimationFrame(step);
          else el.textContent = fmt(target);
        }
        requestAnimationFrame(step);
      });
    }, { threshold: 0.4 });
    if (strip) cio.observe(strip);
  }

  /* ---------- feature-card staggered reveal ---------- */
  var cards = document.querySelectorAll(".feat-row, .feat-fig");
  if (cards.length) {
    if (reduced || !("IntersectionObserver" in window)) {
      cards.forEach(function (c) { c.classList.add("in"); });
    } else {
      document.documentElement.classList.add("can-reveal");
      var fio = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) { e.target.classList.add("in"); fio.unobserve(e.target); }
        });
      }, { threshold: 0.12 });
      cards.forEach(function (c, i) {
        c.style.transitionDelay = (i % 4) * 70 + "ms";
        fio.observe(c);
      });
    }
  }

  if (reduced) return; /* static HTML is the final state for both animations */

  /* ---------- showcase A: hash-chain verify -> break -> re-verify ---------- */
  var box = document.getElementById("chain-anim-box");
  if (box) {
    var blocks = box.querySelectorAll(".ca-block");
    var links = box.querySelectorAll(".ca-link");
    var status = document.getElementById("ca-status");
    var amount = document.getElementById("ca-amount");
    var timers = [], running = false;

    function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
    function clearTimers() { timers.forEach(clearTimeout); timers = []; }
    function resetChain() {
      blocks.forEach(function (b) { b.classList.remove("ok", "bad", "downstream"); });
      links.forEach(function (l) { l.classList.remove("ok", "broken"); });
      if (amount) amount.textContent = "$120.00";
      status.className = "ca-status mono";
      status.textContent = "verifying — recomputing every hash in order…";
    }
    function verifyPass(base, doneText, next) {
      blocks.forEach(function (b, i) {
        later(function () {
          b.classList.add("ok");
          if (links[i]) links[i].classList.add("ok");
        }, base + i * 260);
      });
      later(function () {
        status.className = "ca-status mono ok";
        status.textContent = doneText;
        if (next) next();
      }, base + blocks.length * 260 + 350);
    }
    function cycle() {
      if (!running) return;
      resetChain();
      verifyPass(200, "CHAIN VERIFIED ✓ — every hash recomputes clean", function () {
        later(function () {
          var victim = blocks[2];
          victim.classList.remove("ok"); victim.classList.add("bad");
          if (amount) amount.textContent = "$920.00";
          for (var i = 2; i < links.length; i++) {
            links[i].classList.remove("ok"); links[i].classList.add("broken");
          }
          for (var j = 3; j < blocks.length; j++) {
            blocks[j].classList.remove("ok"); blocks[j].classList.add("downstream");
          }
          status.className = "ca-status mono bad";
          status.textContent = "✗ VERIFICATION FAILED at seq 43 — hash mismatch; every later link is invalid";
        }, 1400);
        later(function () {
          resetChain();
          verifyPass(150, "CHAIN VERIFIED ✓ — original restored, chain re-verifies end to end", function () {
            later(cycle, 2400);
          });
        }, 3600);
      });
    }
    var aio = new IntersectionObserver(function (entries) {
      var vis = entries.some(function (e) { return e.isIntersecting; });
      if (vis && !running) { running = true; cycle(); }
      if (!vis && running) { running = false; clearTimers(); }
    }, { threshold: 0.25 });
    aio.observe(box);
  }

  /* ---------- showcase B: anchor / witness flow ---------- */
  var fbox = document.getElementById("anchor-flow-box");
  if (fbox) {
    fbox.classList.add("anim");
    var stages = fbox.querySelectorAll(".af-stage");
    var badge = document.getElementById("af-badge");
    var fstatus = document.getElementById("af-status");
    var ftimers = [], frunning = false;
    var MESSAGES = [
      "1 / 5 — the run's events land in the hash-chained store",
      "2 / 5 — the chain head is signed (Ed25519)",
      "3 / 5 — the anchor is mirrored into the public witness log",
      "4 / 5 — the anchor is published to Rekor; its inclusion proof checks out",
      "5 / 5 — an assessor verifies everything with no account and no secret"
    ];
    function flater(fn, ms) { ftimers.push(setTimeout(fn, ms)); }
    function fclear() { ftimers.forEach(clearTimeout); ftimers = []; }
    function fcycle() {
      if (!frunning) return;
      stages.forEach(function (s) { s.classList.remove("lit", "done"); });
      fbox.classList.remove("badge-on");
      stages.forEach(function (s, i) {
        flater(function () {
          stages.forEach(function (o, j) { o.classList.toggle("lit", j === i); if (j < i) o.classList.add("done"); });
          if (i === 3) fbox.classList.add("badge-on");
          fstatus.textContent = MESSAGES[i];
        }, 300 + i * 850);
      });
      flater(function () {
        stages.forEach(function (s) { s.classList.remove("lit"); s.classList.add("done"); });
        fstatus.textContent = "PROVEN IN PUBLIC — the production record's Rekor anchor is live at log index 4430772253";
      }, 300 + stages.length * 850 + 200);
      flater(fcycle, 300 + stages.length * 850 + 2600);
    }
    var fio2 = new IntersectionObserver(function (entries) {
      var vis = entries.some(function (e) { return e.isIntersecting; });
      if (vis && !frunning) { frunning = true; fcycle(); }
      if (!vis && frunning) { frunning = false; fclear(); }
    }, { threshold: 0.25 });
    fio2.observe(fbox);
  }
})();

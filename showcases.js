/* Showcases: proof-strip counters + feature-row reveal. Vanilla only.
 * The animated step-throughs (hash chain, anchor flow, completeness,
 * questionnaire, fleet flow) live in stepflow.js — one synced player
 * chrome for all of them. Counters and reveal run only while on
 * screen and are fully disabled under prefers-reduced-motion — the
 * static HTML already carries the final state. */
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

  /* ---------- feature-row staggered reveal ---------- */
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
})();

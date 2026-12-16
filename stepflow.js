/* Step-through players — the pattern Andrew pointed at on
 * wellkeptsecrets.app: a marker travels the diagram step by step, the
 * explanation panel advances in sync, Play / Pause / Replay (+ zoom on
 * the fleet graph) sit in the corner, and a step timeline under each
 * stage jumps to any step on click.
 *
 * One chrome, five players: the fleet drill flow (hero graph), the
 * hash-chain tamper showcase, the anchor / witness flow, the
 * completeness verdict, and the questionnaire mapper. Every visual
 * state depicts the product's actual mechanics and real numbers.
 * Players pause off-screen; under prefers-reduced-motion nothing
 * auto-plays and state changes are instant (the text equivalent under
 * each stage carries the same information). */
(function () {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* ================= generic step player =================
   * steps: [{label, title, body, dur, apply}]
   * chrome is built into mountEl: controls row (Play/Pause, Replay),
   * step chips, and a caption that advances in sync with apply(). */
  function makePlayer(steps, mountEl, observeEl, opts) {
    opts = opts || {};
    var idx = -1, playing = false, userPaused = false, started = false;
    var timer = null;

    var controls = el("div", "ss-controls");
    var playBtn = el("button", "flow-btn", "Play");
    playBtn.type = "button";
    var replayBtn = el("button", "flow-btn", "Replay");
    replayBtn.type = "button";
    controls.appendChild(playBtn); controls.appendChild(replayBtn);
    var chips = el("div", "ss-steps");
    var chipEls = steps.map(function (s, i) {
      var c = el("button", "ss-step");
      c.type = "button";
      c.innerHTML = "<b>" + (i + 1) + "</b>" + s.label;
      c.addEventListener("click", function () { userPaused = playing ? false : userPaused; go(i); if (!playing) pause(false); });
      chips.appendChild(c);
      return c;
    });
    var caption = el("div", "ss-caption");
    var capT = el("b", null, "");
    var capB = el("p", null, "");
    caption.appendChild(capT); caption.appendChild(capB);
    mountEl.appendChild(controls); mountEl.appendChild(chips); mountEl.appendChild(caption);

    function render() {
      chipEls.forEach(function (c, i) {
        c.classList.toggle("on", i === idx);
        c.classList.toggle("done", i < idx);
      });
      if (idx >= 0) {
        capT.textContent = "STEP " + (idx + 1) + " OF " + steps.length + " — " + steps[idx].title.toUpperCase();
        capB.textContent = steps[idx].body;
      }
      playBtn.textContent = playing ? "Pause" : "Play";
      playBtn.classList.toggle("on", playing);
    }
    function schedule() {
      clearTimeout(timer);
      if (!playing) return;
      var dur = steps[idx].dur || opts.dur || 3000;
      timer = setTimeout(function () { go((idx + 1) % steps.length); schedule(); }, dur);
    }
    function go(i) {
      idx = i;
      steps[i].apply();
      render();
    }
    function play() {
      if (idx < 0) go(0);
      playing = true; userPaused = false; started = true;
      clearTimeout(timer);
      render(); schedule();
    }
    function pause(byUser) {
      playing = false;
      if (byUser) userPaused = true;
      clearTimeout(timer); render();
    }
    playBtn.addEventListener("click", function () { playing ? pause(true) : play(); });
    replayBtn.addEventListener("click", function () { go(0); play(); });

    if (observeEl && "IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        var vis = entries.some(function (e) { return e.isIntersecting; });
        if (vis) {
          if (!started && !reduced) { started = true; setTimeout(function () { if (!userPaused) play(); }, opts.delay || 500); }
          else if (started && !playing && !userPaused) play();
        } else if (playing) pause(false);
      }, { threshold: 0.25 });
      io.observe(observeEl);
    }
    go(0);
    return { go: go, play: play, pause: pause };
  }

  /* ================= showcase A: hash chain ================= */
  (function () {
    var box = document.getElementById("chain-anim-box");
    if (!box) return;
    var show = document.getElementById("chain-anim");
    var blocks = box.querySelectorAll(".ca-block");
    var links = box.querySelectorAll(".ca-link");
    var status = document.getElementById("ca-status");
    var amount = document.getElementById("ca-amount");
    var chrome = el("div", null);
    box.appendChild(chrome);
    function clearDelays() { blocks.forEach(function (b) { b.style.transitionDelay = ""; }); }
    function setStatus(cls, text) { status.className = "ca-status mono " + cls; status.textContent = text; }
    function allOk(stagger) {
      blocks.forEach(function (b, i) {
        if (stagger && !reduced) b.style.transitionDelay = (i * 90) + "ms";
        b.classList.add("ok"); b.classList.remove("bad", "downstream");
      });
      links.forEach(function (l) { l.classList.add("ok"); l.classList.remove("broken"); });
      if (amount) amount.textContent = "$120.00";
    }
    var steps = [
      { label: "Events chain", title: "Events land in the chain",
        body: "Each event is written carrying the hash of the event before it — seq 43's hash covers seq 42's, and so on back to the first event.",
        apply: function () {
          clearDelays();
          blocks.forEach(function (b) { b.classList.remove("ok", "bad", "downstream"); });
          links.forEach(function (l) { l.classList.remove("ok", "broken"); });
          if (amount) amount.textContent = "$120.00";
          setStatus("", "six events, each chained to the one before it");
        } },
      { label: "Verify", title: "Verification recomputes every link",
        body: "The verifier recomputes each hash in order and compares it with the hash recorded in the next event. No trust, no shortcut — arithmetic.",
        apply: function () { allOk(true); setStatus("ok", "CHAIN VERIFIED ✓ — every hash recomputes clean"); } },
      { label: "One byte flips", title: "One character changes in seq 43",
        body: "The transfer in seq 43 is edited: $120.00 becomes $920.00. The event's content no longer produces the hash the record carries for it.",
        apply: function () {
          allOk(false);
          blocks[2].classList.remove("ok"); blocks[2].classList.add("bad");
          if (amount) amount.textContent = "$920.00";
          setStatus("", "seq 43 edited — its content no longer matches its recorded hash…");
        } },
      { label: "The break is exact", title: "Verification fails at seq 43",
        body: "Every later event was chained over the original seq 43, so every later link is invalid too. The failure names the exact event — not 'somewhere in the log'.",
        apply: function () {
          allOk(false);
          blocks[2].classList.remove("ok"); blocks[2].classList.add("bad");
          if (amount) amount.textContent = "$920.00";
          for (var i = 2; i < links.length; i++) { links[i].classList.remove("ok"); links[i].classList.add("broken"); }
          for (var j = 3; j < blocks.length; j++) { blocks[j].classList.remove("ok"); blocks[j].classList.add("downstream"); }
          setStatus("bad", "✗ VERIFICATION FAILED at seq 43 — hash mismatch; every later link is invalid");
        } },
      { label: "Restore", title: "Restore the original — it verifies again",
        body: "Put the original bytes back and the whole chain re-verifies end to end. That is the property an assessor relies on: the record either recomputes, or it doesn't.",
        apply: function () { allOk(true); setStatus("ok", "CHAIN VERIFIED ✓ — original restored, chain re-verifies end to end"); } }
    ];
    makePlayer(steps, chrome, show || box, { dur: 3100 });
  })();

  /* ================= showcase B: anchor / witness flow ================= */
  (function () {
    var fbox = document.getElementById("anchor-flow-box");
    if (!fbox) return;
    var show = document.getElementById("anchor-flow-sec");
    fbox.classList.add("anim");
    var stages = fbox.querySelectorAll(".af-stage");
    var fstatus = document.getElementById("af-status");
    var chrome = el("div", null);
    fbox.appendChild(chrome);
    var MESSAGES = [
      "1 / 5 — the run's events land in the hash-chained store",
      "2 / 5 — the chain head is signed (Ed25519)",
      "3 / 5 — the anchor is mirrored into the public witness log",
      "4 / 5 — the anchor is published to Rekor; its inclusion proof checks out",
      "PROVEN IN PUBLIC — the production record's Rekor anchor is live at log index 4430772253"
    ];
    var TITLES = ["The record", "The signature", "The witness", "The public log", "The assessor"];
    var BODIES = [
      "A run's events land in one append-only, hash-chained store. This is the thing every later step vouches for.",
      "The chain head — one hash summarizing the whole record — is signed with an Ed25519 key. The signature travels; the secret never does.",
      "The signed anchor is mirrored into a second, hash-chained witness log, meant to be published. A re-signed history would have to rewrite the witness chain too — in public.",
      "The anchor is published to Sigstore's Rekor transparency log. Inclusion is a proof anyone can check — the production record's anchor is live at log index 4430772253.",
      "An assessor recomputes the chain, checks the signature against the published fingerprint, and checks the Rekor inclusion — no account, no secret, no call to us."
    ];
    function applyStage(i) {
      stages.forEach(function (s, j) {
        s.classList.toggle("lit", j === i);
        s.classList.toggle("done", j < i || (i === stages.length - 1));
      });
      fbox.classList.toggle("badge-on", i >= 3);
      fstatus.textContent = MESSAGES[i];
    }
    var steps = TITLES.map(function (t, i) {
      return { label: ["Record", "Sign", "Witness", "Rekor", "Assessor"][i], title: t, body: BODIES[i],
               apply: function () { applyStage(i); } };
    });
    makePlayer(steps, chrome, show || fbox, { dur: 2700 });
  })();

  /* ================= showcase C: completeness verdict ================= */
  (function () {
    var show = document.getElementById("completeness-anim");
    if (!show) return;
    var ticksEl = document.getElementById("cp-ticks");
    var declared = document.getElementById("cp-declared");
    var held = document.getElementById("cp-held");
    var verdict = document.getElementById("cp-verdict");
    var chrome = show.querySelector(".ss-chrome");
    var ticks = [];
    for (var i = 0; i < 46; i++) { var t = el("span", null); ticksEl.appendChild(t); ticks.push(t); }
    function setVerdict(cls, text) { verdict.className = "cp-verdict mono " + cls; verdict.textContent = text; }
    var steps = [
      { label: "Run attested", title: "The producer attests the run",
        body: "When a run is captured, the producer records its expected event count inside the record itself — here, an attested run of 46 events. The claim is part of the chain, so the claim itself can't be edited quietly either.",
        apply: function () {
          ticks.forEach(function (t) { t.className = "held"; t.style.transitionDelay = ""; });
          declared.textContent = "46"; held.textContent = "46";
          setVerdict("", "COMPLETENESS: ATTESTED — a run of 46 events, counts recorded in the record");
        } },
      { label: "Counts re-derived", title: "Verification counts for itself",
        body: "The verifier never trusts the attested number. It re-derives the count from the record — event by event — and compares. Claims are checked, not believed.",
        apply: function () {
          ticks.forEach(function (t, i) {
            t.className = "scan";
            t.style.transitionDelay = reduced ? "" : (i * 22) + "ms";
          });
          setVerdict("", "RECOMPUTING — counts re-derived from the record, claims not trusted");
        } },
      { label: "A gap is named", title: "Two events are missing",
        body: "In this copy of the record, two events are gone. The re-derived count is 44 against a declared 46 — and the record says exactly which run is short.",
        apply: function () {
          ticks.forEach(function (t, i) {
            t.style.transitionDelay = "";
            t.className = i >= 44 ? "gap" : "held";
          });
          held.textContent = "44";
          setVerdict("", "DECLARED 46 — HELD 44: two events absent, and the gap is named");
        } },
      { label: "INCOMPLETE", title: "Intact, and honestly incomplete",
        body: "The chain still verifies — nothing present was altered. But completeness is a separate verdict with its own exit code (3): INCOMPLETE. A record can pass integrity and fail completeness, and the report says both, separately.",
        apply: function () {
          ticks.forEach(function (t, i) { t.className = i >= 44 ? "gap" : "held"; });
          held.textContent = "44";
          setVerdict("bad", "COMPLETENESS: INCOMPLETE — chain OK, record incomplete · exit 3");
        } }
    ];
    makePlayer(steps, chrome, show, { dur: 3200 });
  })();

  /* ================= showcase D: questionnaire ================= */
  (function () {
    var show = document.getElementById("question-anim");
    if (!show) return;
    var rows = show.querySelectorAll(".qa-row");
    var badges = show.querySelectorAll(".qa-badge");
    var tally = document.getElementById("qa-tally");
    var chrome = show.querySelector(".ss-chrome");
    function resetRows() {
      rows.forEach(function (r) { r.classList.remove("checking", "answered", "notev"); });
      badges.forEach(function (b) { b.textContent = "PENDING"; });
    }
    function answerRows() {
      rows.forEach(function (r, i) {
        r.classList.remove("checking");
        if (i < 2) { r.classList.add("answered"); badges[i].textContent = "ANSWERED"; }
        else { r.classList.add("notev"); badges[i].textContent = "NOT EVIDENCED"; }
      });
    }
    var steps = [
      { label: "Questions arrive", title: "The assessor's questionnaire lands",
        body: "CAIQ / SIG-style questions, the kind a customer's security review sends: can the logs be altered? How long are they kept? Who can check them?",
        apply: function () { resetRows(); tally.textContent = "15 QUESTIONS — awaiting the record"; } },
      { label: "State checked live", title: "Each answer is looked up in the record",
        body: "The mapper checks the record's live verified state for each question — chain, anchors, policy events, measured grades. Not the policy binder: the record.",
        apply: function () {
          resetRows();
          rows.forEach(function (r) { r.classList.add("checking"); });
          badges.forEach(function (b) { b.textContent = "CHECKING"; });
          tally.textContent = "VERIFYING THE RECORD — chain, anchors, policy events";
        } },
      { label: "Evidence or not", title: "Evidence — or NOT EVIDENCED",
        body: "Where the record carries the evidence, the answer cites it: the anchor, the Rekor inclusion, the signed retention event. Where it doesn't — here, a signer-separation claim the record's own grade contradicts — the answer is NOT EVIDENCED. It is never filled in from a policy document.",
        apply: function () { answerRows(); tally.textContent = "ANSWERS DERIVED FROM VERIFIED STATE ONLY"; } },
      { label: "The tally", title: "The tally is the point",
        body: "On the real 314-event Roth record, the mapper answered 3 of 15 questions from verified state and marked 12 NOT EVIDENCED. A questionnaire that answers everything proves nothing; one that declines proves the answers it gives.",
        apply: function () {
          answerRows();
          tally.innerHTML = "REAL RECORD — 314-EVENT ROTH RECORD: <b>3 ANSWERED</b> · <b>12 NOT EVIDENCED</b> OF 15";
        } }
    ];
    makePlayer(steps, chrome, show, { dur: 3300 });
  })();

  /* ================= fleet drill flow (hero graph) ================= */
  (function () {
    var svg = document.getElementById("graph");
    var shell = document.querySelector(".graph-shell");
    var panel = document.getElementById("node-panel");
    var chipsBox = document.getElementById("flow-steps");
    var playBtn = document.getElementById("flow-play");
    var replayBtn = document.getElementById("flow-replay");
    if (!svg || !shell || !panel || !chipsBox || !playBtn) return;
    var NS = "http://www.w3.org/2000/svg";
    var byId = {};
    (window.PROJECTS || []).forEach(function (p) { byId[p.id] = p; });

    function nodePos(id) {
      var g = svg.querySelector('.node[data-id="' + id + '"]');
      if (!g) return null;
      var ring = g.querySelector("circle.ring");
      return { x: parseFloat(ring.getAttribute("cx")), y: parseFloat(ring.getAttribute("cy")), g: g };
    }
    var hubC = svg.querySelector(".hub circle");
    var HUB = { x: parseFloat(hubC.getAttribute("cx")), y: parseFloat(hubC.getAttribute("cy")) };
    var edges = {};
    svg.querySelectorAll("line.edge").forEach(function (ln) {
      edges[Math.round(parseFloat(ln.getAttribute("x2"))) + "," + Math.round(parseFloat(ln.getAttribute("y2")))] = ln;
    });
    function edgeFor(pos) { return edges[Math.round(pos.x) + "," + Math.round(pos.y)]; }

    var halo = document.createElementNS(NS, "circle");
    halo.setAttribute("r", "12"); halo.setAttribute("class", "flow-halo"); halo.setAttribute("opacity", "0");
    var marker = document.createElementNS(NS, "circle");
    marker.setAttribute("r", "4.5"); marker.setAttribute("class", "flow-marker"); marker.setAttribute("opacity", "0");
    svg.appendChild(halo); svg.appendChild(marker);
    var cur = { x: HUB.x, y: HUB.y };

    var FLOW = [
      { id: null, chip: "The store", title: "One store, every producer",
        body: "Every project on this ring emits into a single hash-chained store — the spokes are producers, the center is the record. Follow one recorded drill run around the ring.",
        flow: "117 events · one trace ID · one chain" },
      { id: "agent-canary", chip: "Canary", title: "Gated before it runs",
        body: "agent-canary shadow-runs a candidate agent version against the current one over a golden suite. In the drill the candidate's success fell from 100% to 36% and it committed forbidden actions — the gate blocked the promotion, and the record carries the numbers that decided it.",
        flow: "A candidate config → a BLOCK decision record" },
      { id: "agent-gate", chip: "Gate", title: "Policy at the door",
        body: "Every tool call passes agent-gate: per-agent allowlists, allow / deny / require-approval policy, and screening of tool results before the agent sees them. In the drill it flagged 6 patterns in a single result — an ignore-instructions injection, an export-all-data request, a secret-exfil URL, an SSN, an email, a phone number.",
        flow: "Tool calls and results → allow / deny / approval decisions" },
      { id: "blast-radius", chip: "Blast Radius", title: "Execution with a way back",
        body: "Approved changes run inside a checkpointed execution shell. Mid-drill the process was killed with kill -9; a fresh process resumed from the checkpoint, verification failed on a bad disk, and rollback restored a byte-identical state.",
        flow: "An approved plan → executed steps, checkpoints, and — when needed — a rollback" },
      { id: "factory-floor-agent", chip: "Factory Floor", title: "Answers — or abstains",
        body: "factory-floor-agent answers only from retrieved passages, with citations, and its groundedness checker emits the decision record itself. No evidence, no answer: it abstains.",
        flow: "A question → a cited answer (or an abstention)" },
      { id: "agent-ledger", chip: "Ledger", title: "Every step metered",
        body: "agent-ledger meters every step into this same trace. The drill's cost line is real ledger accounting for that run: 42 spans, 31 billable steps, $0.57313 in total.",
        flow: "Steps → cost spans and a running total ($0.57313)" },
      { id: "agent-chaos", chip: "Chaos", title: "Attacked before production",
        body: "agent-chaos injects tool timeouts, poisoned results and prompt injection. Silent failures ran at 100% with defenses off — and 0% with them on.",
        flow: "Faults and hostile worlds → measured failure rates" },
      { id: null, chip: "Verified", title: "Verified end to end",
        body: "117 events, one trace ID, one chain — recomputed and verified end to end. Flip one character anywhere in it and verification names the exact event: the tamper test further down this page runs the real verifier in your browser.",
        flow: "One verifiable timeline — 117 / 117 verified" }
    ];

    var idx = -1, playing = false, userStopped = false, started = false;
    var timer = null, raf = null;

    var chipEls = FLOW.map(function (s, i) {
      var c = el("button", "flow-step");
      c.type = "button";
      c.innerHTML = "<b>" + (i + 1) + "</b>" + s.chip;
      c.addEventListener("click", function () { userStopped = false; go(i); if (!playing) pauseBtn(); });
      chipsBox.appendChild(c);
      return c;
    });

    function setMarker(p, op) {
      cur = { x: p.x, y: p.y };
      [marker, halo].forEach(function (m) {
        m.setAttribute("cx", p.x); m.setAttribute("cy", p.y); m.setAttribute("opacity", op);
      });
    }
    function clearHot() {
      svg.querySelectorAll(".node.flow-hot").forEach(function (g) { g.classList.remove("flow-hot"); });
      svg.querySelectorAll(".edge.flow-hot").forEach(function (ln) { ln.classList.remove("flow-hot"); });
      svg.querySelector(".hub").classList.remove("tour-hot");
    }
    function renderPanel(i) {
      var s = FLOW[i];
      var p = s.id ? byId[s.id] : byId["agent-trace"];
      panel.innerHTML =
        '<span class="np-layer">Drill flow · step ' + (i + 1) + " of " + FLOW.length + " — " + s.title + "</span>" +
        (p ? '<span class="np-provider">' + p.provider + "</span>" : "") +
        "<h3>" + (s.id || "agent-trace") + "</h3>" +
        '<p class="np-flow-body">' + s.body + "</p>" +
        '<p class="np-io"><span>flowed</span>' + s.flow + "</p>" +
        (p ? '<a class="np-link" href="' + p.url + '">github.com/hsooligan95/' + p.name + " -&gt;</a>" : "");
    }
    function renderChips() {
      chipEls.forEach(function (c, i) {
        c.classList.toggle("on", i === idx);
        c.classList.toggle("done", i < idx);
      });
      playBtn.textContent = playing ? "Pause" : "Play";
      playBtn.classList.toggle("on", playing);
    }
    function travelTo(target, done) {
      if (reduced) { setMarker(target, "1"); done(); return; }
      var from = { x: cur.x, y: cur.y }, t0 = null, DUR = 850;
      function frame(ts) {
        if (!playing && idx < 0) return;
        if (!t0) t0 = ts;
        var t = Math.min((ts - t0) / DUR, 1);
        var e = 1 - Math.pow(1 - t, 2);
        setMarker({ x: from.x + (target.x - from.x) * e, y: from.y + (target.y - from.y) * e }, "1");
        if (t < 1) raf = requestAnimationFrame(frame); else done();
      }
      raf = requestAnimationFrame(frame);
    }
    function go(i) {
      if (svg.classList.contains("touring")) { pauseBtn(); return; }
      if (raf) cancelAnimationFrame(raf);
      clearTimeout(timer);
      idx = i;
      var s = FLOW[i];
      clearHot();
      var target = HUB, pos = null;
      if (s.id) { pos = nodePos(s.id); if (pos) target = pos; }
      if (pos) {
        pos.g.classList.add("flow-hot");
        var ln = edgeFor(pos); if (ln) ln.classList.add("flow-hot");
      } else {
        svg.querySelector(".hub").classList.add("tour-hot");
      }
      renderPanel(i); renderChips();
      travelTo(target, function () {
        if (!playing) return;
        timer = setTimeout(function () { go((idx + 1) % FLOW.length); }, 2500);
      });
    }
    function play() {
      userStopped = false; started = true; playing = true;
      if (idx < 0) { go(0); renderChips(); return; }
      renderChips();
      clearTimeout(timer);
      timer = setTimeout(function () { go((idx + 1) % FLOW.length); }, 1200);
    }
    function pauseBtn() { playing = false; clearTimeout(timer); if (raf) cancelAnimationFrame(raf); renderChips(); }
    function userStop() {
      userStopped = true; /* latch even before the first start: a tour or
       * node click that lands first must never be overwritten later */
      if (!started) return;
      playing = false;
      clearTimeout(timer); if (raf) cancelAnimationFrame(raf);
      clearHot(); setMarker(cur, "0");
      renderChips();
    }
    playBtn.addEventListener("click", function () { playing ? (userStopped = true, pauseBtn()) : play(); });
    replayBtn.addEventListener("click", function () { userStopped = false; playing = true; go(0); renderChips(); });

    /* zoom: crop the viewBox toward the hub, in three stops */
    var zoomLevels = [1, 1.5, 2.2], zoomI = 0;
    function applyZoom() {
      var z = zoomLevels[zoomI], w = 1000 / z, h = 620 / z;
      svg.setAttribute("viewBox", ((1000 - w) / 2) + " " + ((620 - h) / 2) + " " + w + " " + h);
    }
    document.getElementById("flow-zin").addEventListener("click", function () { if (zoomI < zoomLevels.length - 1) { zoomI++; applyZoom(); } });
    document.getElementById("flow-zout").addEventListener("click", function () { if (zoomI > 0) { zoomI--; applyZoom(); } });

    /* the visitor takes over: any graph/panel/index interaction stops the flow */
    document.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest("#graph .node, #tour-btn, .proj-row, .talk-chip")) userStop();
    }, true);

    if ("IntersectionObserver" in window) {
      var fio = new IntersectionObserver(function (entries) {
        var vis = entries.some(function (e) { return e.isIntersecting; });
        if (vis) {
          if (svg.classList.contains("touring")) return;
          if (!started && !reduced) { started = true; setTimeout(function () { if (!userStopped && !svg.classList.contains("touring")) { playing = true; go(0); renderChips(); } }, 900); }
          else if (started && !playing && !userStopped && idx >= 0) play();
        } else if (playing) pauseBtn();
      }, { threshold: 0.3 });
      fio.observe(shell);
    }
    renderChips();
  })();
})();

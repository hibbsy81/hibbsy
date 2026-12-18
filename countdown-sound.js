/* Time-up sound for both Countdown games, made with the Web Audio API (no sound file needed).
   Browsers only allow sound after the player has tapped or pressed something, so the audio is
   unlocked on the first tap or key press. The on/off choice is remembered. */
(function () {
  'use strict';
  var KEY = 'countdown-sound';
  var ctx = null;
  var on = true;
  try { on = localStorage.getItem(KEY) !== 'off'; } catch (e) {}

  function unlock() {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!ctx) ctx = new AC();
      if (ctx.state === 'suspended') ctx.resume();
    } catch (e) {}
  }
  ['pointerdown', 'touchend', 'keydown'].forEach(function (ev) {
    document.addEventListener(ev, unlock, { passive: true });
  });

  // One soft beep: a short fade in and out stops it clicking
  function beep(freq, start, len, vol) {
    var o = ctx.createOscillator(), g = ctx.createGain();
    o.type = 'triangle';
    o.frequency.value = freq;
    o.connect(g); g.connect(ctx.destination);
    var t = ctx.currentTime + start;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + len);
    o.start(t);
    o.stop(t + len + 0.05);
  }

  // Three short beeps, then one long one
  function timeUp() {
    if (!on) return;
    unlock();
    if (!ctx) return;
    try {
      beep(880, 0.00, 0.18, 0.35);
      beep(880, 0.30, 0.18, 0.35);
      beep(880, 0.60, 0.18, 0.35);
      beep(1175, 0.95, 0.70, 0.40);
    } catch (e) {}
  }

  function isOn() { return on; }
  function setOn(v) {
    on = !!v;
    try { localStorage.setItem(KEY, on ? 'on' : 'off'); } catch (e) {}
    if (on) { unlock(); if (ctx) { try { beep(880, 0, 0.12, 0.25); } catch (e) {} } }  // a quick test beep
  }

  window.CountdownSound = { timeUp: timeUp, isOn: isOn, setOn: setOn, unlock: unlock };

  // The Sound button next to the Numbers / Letters switch
  var btn = document.getElementById('sound');
  if (btn) {
    var show = function () {
      btn.textContent = on ? 'Sound on' : 'Sound off';
      btn.setAttribute('aria-pressed', String(on));
    };
    btn.addEventListener('click', function () { setOn(!on); show(); });
    show();
  }
})();

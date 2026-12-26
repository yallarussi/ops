/* Collapse an ad slot that never filled, and show it again if it does.

   On 2026-12-26 emtehanaty.com left a 300x250 grey box on the page when Adsterra returned no
   creative, while yallarussi.com showed nothing at all. Same company, same slot, two behaviours:
   one site looks broken, the other looks like it simply has no ad.

   The rule: a slot may not stay visible and empty.
     - it is visible while it holds something (an iframe, an img, an ins, any element the network
       injected),
     - after WAIT ms with nothing in it, the slot itself is hidden,
     - if something arrives later, the slot comes back.

   Drop it on the page after the ad code, or load it with defer:
     <script src="/assets/ad-slot-collapse.js" defer></script>

   It only touches .ad-slot, and only its own style.display. It never removes the ad markup, so
   the network keeps working exactly as before. */
(function () {
  "use strict";
  var WAIT = 4000;          // how long a slot may sit empty before it is hidden
  var POLL = 1000;          // how often to re-check after that
  var slots = [];

  // An element inside a hidden slot measures 0x0, so "is it filled" must not ask the layout while
  // the slot is hidden - that would hide the slot once and never let it come back. Ask the element
  // what it is instead: an <img> that loaded has naturalWidth, an ad <iframe> is created with a
  // width and height, and any other injected node counts by being there.
  //
  // DO NOT replace this with getBoundingClientRect(). It reads 0x0 inside a display:none parent,
  // so the slot would be hidden on the first empty check and then never come back when an ad
  // finally arrives - the ads disappear for good and nothing in the page says why. This was the
  // first version of this file and it took a live test on emtehanaty.com to catch it.
  function filled(slot) {
    var kids = slot.querySelectorAll("iframe, ins, img, video, canvas, object, embed");
    for (var i = 0; i < kids.length; i++) {
      var k = kids[i];
      if (k.tagName === "IMG") {
        if (k.naturalWidth > 1 && k.naturalHeight > 1) return true;
        continue;
      }
      if (k.tagName === "IFRAME") {
        var w = parseInt(k.getAttribute("width") || "0", 10);
        var h = parseInt(k.getAttribute("height") || "0", 10);
        if (w > 1 && h > 1) return true;
        continue;
      }
      return true;   // ins / object / embed / canvas: presence is the signal
    }
    return false;
  }

  function sync(slot) {
    var has = filled(slot);
    if (has && slot.style.display === "none") slot.style.display = "";
    if (!has && slot.style.display !== "none" && slot.getAttribute("data-empty") === "1") {
      slot.style.display = "none";
    }
  }

  function start() {
    slots = [].slice.call(document.querySelectorAll(".ad-slot"));
    slots.forEach(function (slot) {
      slot.setAttribute("data-empty", "0");
      sync(slot);
    });
    setTimeout(function () {
      slots.forEach(function (slot) {
        if (!filled(slot)) {
          slot.setAttribute("data-empty", "1");
          slot.style.display = "none";
        }
      });
      // keep watching: a late fill must bring the slot back
      setInterval(function () { slots.forEach(sync); }, POLL);
      try {
        new MutationObserver(function () { slots.forEach(sync); })
          .observe(document.body, { childList: true, subtree: true });
      } catch (e) {}
    }, WAIT);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();

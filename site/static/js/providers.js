// Provider page: a name filter, a hard-cap filter, and date badges kept honest.
// Runs only in this browser. Sends nothing anywhere. The page works without it.
(function () {
  "use strict";

  var form = document.getElementById("provider-filters");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".provider"));
  if (!form || !cards.length) return;

  var nameBox = document.getElementById("filter-name");
  var capBox = document.getElementById("filter-cap");
  var count = document.getElementById("filter-count");
  var jump = document.querySelector(".jump");

  function apply() {
    var text = nameBox.value.trim().toLowerCase();
    var cap = capBox.value;
    var shown = 0;
    cards.forEach(function (card) {
      var match = (!text || card.dataset.name.indexOf(text) !== -1) && (!cap || card.dataset.cap === cap);
      card.hidden = !match;
      if (match) shown += 1;
    });
    if (jump) {
      jump.querySelectorAll("a").forEach(function (link) {
        var target = document.getElementById(link.getAttribute("href").slice(1));
        link.parentElement.hidden = !!(target && target.hidden);
      });
    }
    count.textContent = "Showing " + shown + " of " + cards.length + " providers.";
  }

  document.documentElement.classList.add("js");
  nameBox.addEventListener("input", apply);
  capBox.addEventListener("change", apply);
  apply();

  // The "re-verification due" badge is set when the site is built. If this copy of the
  // page is old, work the badge out again from today's date so it cannot go stale.
  var limit = Number(document.getElementById("providers").dataset.staleAfter);
  var today = new Date();
  document.querySelectorAll("time[data-verified]").forEach(function (el) {
    var parts = el.dataset.verified.split("-");
    var verified = Date.UTC(+parts[0], +parts[1] - 1, +parts[2]);
    var now = Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate());
    var days = Math.floor((now - verified) / 86400000);
    var badge = el.parentElement.querySelector(".badge.due");
    if (badge) badge.hidden = days <= limit;
  });

  // Open every "More about" section before printing.
  window.addEventListener("beforeprint", function () {
    document.querySelectorAll(".provider details").forEach(function (d) { d.open = true; });
  });
})();

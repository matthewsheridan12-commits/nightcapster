// $51 Self-Check page: shows the report for the provider and answers chosen, in this browser only.
// Every verdict was worked out when the site was built (scripts/nc_selfcheck.py) and is read
// from self-check-data.js. This script only looks verdicts up and shows them, with the data
// file's own words. Nothing chosen here is sent anywhere or saved. Without this script the page
// still explains each check and shows what the data says for every provider.
(function () {
  "use strict";

  var DATA = window.NIGHTCAPSTER_SELF_CHECK;
  var root = document.getElementById("self");
  if (!DATA || !root) return;

  var checklistUrl = root.dataset.checklistUrl;
  var providersUrl = root.dataset.providersUrl;

  var form = document.getElementById("self-form");
  var providerBox = document.getElementById("self-provider");
  var providerError = document.getElementById("self-provider-error");
  var summary = document.getElementById("self-summary");
  var results = document.getElementById("self-results");
  var heading = document.getElementById("self-results-title");
  var rows = document.getElementById("self-rows");
  var byHand = document.getElementById("self-by-hand");
  var entryLink = document.getElementById("self-entry-link");

  var byId = {};
  DATA.providers.forEach(function (p) { byId[p.id] = p; });

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function time(iso) {
    var t = el("time", "", iso);
    t.setAttribute("datetime", iso);
    return t;
  }

  function chosen(check) {
    var box = form.querySelector('input[name="self-' + check.id + '"]:checked');
    return box ? box.value : check["default"];
  }

  function answerLabel(check, id) {
    for (var i = 0; i < check.answers.length; i += 1) {
      if (check.answers[i].id === id) return check.answers[i].label;
    }
    return "";
  }

  function stateChip(state) {
    var chip = el("span", "self-state self-state-" + state.replace("_", "-"));
    chip.appendChild(el("span", "self-state-label", DATA.states[state].label));
    return chip;
  }

  function row(provider, check) {
    var answer = chosen(check);
    var info = provider.checks[check.id];
    var verdict = info.verdicts[answer];
    var item = el("li", "self-row");
    item.dataset.check = check.id;
    item.dataset.answer = answer;
    item.dataset.state = verdict.state;

    // 1. The check and its state.
    var title = el("h3", "self-row-title");
    title.appendChild(document.createTextNode(check.name + ": "));
    title.appendChild(stateChip(verdict.state));
    item.appendChild(title);

    // 2. The answer, and 3. the reason.
    var yours = el("p", "self-answer");
    yours.appendChild(el("strong", "", "Your answer:"));
    yours.appendChild(document.createTextNode(" " + answerLabel(check, answer)));
    item.appendChild(yours);
    item.appendChild(el("p", "self-reason", DATA.reasons[verdict.reason]));

    // 4. What the data says, word for word.
    var said = el("div", "self-data");
    said.appendChild(el("h4", "", "What the data says"));
    if (info.statuses.length) {
      var words = el("p", "self-words");
      words.appendChild(document.createTextNode("Status in the data file: "));
      info.statuses.forEach(function (s, i) {
        if (i) words.appendChild(document.createTextNode("; "));
        words.appendChild(el("code", "", s.field + ": " + s.word));
      });
      said.appendChild(words);
    }
    if (info.quotes.length) {
      info.quotes.forEach(function (q) {
        var quote = el("blockquote", "self-quote");
        quote.appendChild(el("p", "self-field")).appendChild(el("code", "", q.field));
        quote.appendChild(el("p", "self-quoted", q.text));
        said.appendChild(quote);
      });
    } else {
      said.appendChild(el("p", "self-quoted", "The data file holds no text for this check."));
    }

    // 5. Checked on, and every source of the entry.
    var checked = el("p", "self-checked");
    checked.appendChild(document.createTextNode("Checked on "));
    checked.appendChild(time(provider.last_verified));
    checked.appendChild(document.createTextNode("."));
    said.appendChild(checked);
    var sources = el("ul", "sources self-sources");
    provider.sources.forEach(function (s) {
      var li = el("li");
      var a = el("a", "", s.title);
      a.href = s.url;
      li.appendChild(a);
      li.appendChild(document.createTextNode(", read "));
      li.appendChild(time(s.accessed));
      sources.appendChild(li);
    });
    said.appendChild(sources);
    said.appendChild(el("p", "aside", DATA.sources_note));
    item.appendChild(said);

    // 6. What to change.
    if (verdict.state === "confirmed") {
      item.appendChild(el("p", "self-change self-confirmed-note", DATA.confirmed_note));
    } else {
      var change = el("div", "self-change");
      change.appendChild(el("h4", "", "What to change"));
      var steps = el("ul", "self-steps");
      check.steps.forEach(function (id) {
        var li = el("li", "", DATA.steps[id]);
        if (id === "layers") {
          var link = el("a", "", "Open the checklist");
          link.href = checklistUrl;
          li.appendChild(document.createTextNode(" "));
          li.appendChild(link);
        }
        steps.appendChild(li);
      });
      change.appendChild(steps);
      item.appendChild(change);
    }
    return item;
  }

  function hideReport() {
    results.hidden = true;
    summary.textContent = "";
  }

  function showError() {
    providerError.hidden = false;
    providerBox.setAttribute("aria-describedby", "self-provider-error");
    providerBox.setAttribute("aria-invalid", "true");
    providerBox.focus();
  }

  function clearError() {
    providerError.hidden = true;
    providerBox.removeAttribute("aria-describedby");
    providerBox.removeAttribute("aria-invalid");
  }

  function show(provider) {
    clear(rows);
    DATA.checks.forEach(function (check) { rows.appendChild(row(provider, check)); });
    clear(byHand);
    provider.verify_by_hand.forEach(function (line) { byHand.appendChild(el("li", "", line)); });
    entryLink.href = providersUrl + "#" + provider.anchor;
    heading.textContent = "Your self-check: " + provider.name;
    results.dataset.provider = provider.id;
    results.hidden = false;
    summary.textContent = "Your self-check for " + provider.name + " is shown below.";
    heading.focus();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var provider = byId[providerBox.value];
    if (!provider) {
      hideReport();
      showError();
      return;
    }
    clearError();
    show(provider);
  });

  // A report always describes the answers on screen: any change hides the old one.
  form.addEventListener("change", function (event) {
    if (event.target === providerBox && providerBox.value) clearError();
    hideReport();
  });

  document.documentElement.classList.add("js");
})();

// Wake-Up Call page: works out the bill you could wake up to, in this browser only.
// The inputs come from wake-up-call-data.js, which the site build writes from the data files.
// Nothing typed here is sent anywhere or saved. Without this script the page still shows
// the table of what the data says.
//
// The arithmetic mirrors scripts/nc_wakeup.py. The browser checks compare the two.
(function () {
  "use strict";

  var DATA = window.NIGHTCAPSTER_WAKE_UP_CALL;
  var root = document.getElementById("wake");
  if (!DATA || !root) return;

  var WINDOWS = DATA.windows_hours;
  var COMPARE_AT = DATA.compare_at_hours;
  var providersUrl = root.dataset.providersUrl;
  var incidentsUrl = root.dataset.incidentsUrl;

  var providerBox = document.getElementById("wake-provider");
  var providerNote = document.getElementById("wake-provider-note");
  var setup = document.getElementById("wake-setup");
  var rateBox = document.getElementById("wake-rate");
  var rateError = document.getElementById("wake-rate-error");
  var summary = document.getElementById("wake-summary");
  var figures = document.getElementById("wake-figures");
  var compare = document.getElementById("wake-compare");
  var cites = document.getElementById("wake-cites");
  var citesList = document.getElementById("wake-cites-list");
  var best = document.getElementById("wake-best");
  var bestText = document.getElementById("wake-best-text");
  var notes = document.getElementById("wake-notes");
  var notesList = document.getElementById("wake-notes-list");
  var words = document.getElementById("wake-text");
  var wordsList = document.getElementById("wake-text-list");
  var entryLink = document.getElementById("wake-entry-link");

  var byId = {};
  DATA.providers.forEach(function (p) { byId[p.id] = p; });
  var incidents = {};
  DATA.incidents.forEach(function (i) { incidents[i.id] = i; });

  // What the visitor has chosen, kept per provider for as long as the page is open.
  var state = {};
  var rateFrom = null;       // the incident the rate came from, until the rate is edited

  // -- Arithmetic (mirrors scripts/nc_wakeup.py) ------------------------------

  function cents(value) {
    return Math.floor(value * 100 + 0.5) / 100;
  }

  function thousands(digits) {
    return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  // A figure in whole cents. An amount above zero but under one cent is never shown as zero.
  function formatUsd(value) {
    if (value > 0 && value < 0.01) return "less than US$0.01";
    var rounded = cents(value);
    var text = Math.floor(rounded) === rounded ? String(rounded) : rounded.toFixed(2);
    var parts = text.split(".");
    parts[0] = thousands(parts[0]);
    return "US$" + parts.join(".");
  }

  // A spend rate as it was typed: up to six decimal places, not rounded to cents. It works on
  // the digits that were typed, so it gives the same text as format_rate in scripts/nc_wakeup.py.
  // Past six decimal places the last place is rounded half up.
  var RATE_PLACES = 6;
  function formatRate(typed) {
    var cleaned = String(typed).trim().replace(/^US\$|^\$/i, "").replace(/[,\s]/g, "");
    var parts = cleaned.split(".");
    var fraction = parts[1] || "";
    var zeros = new Array(RATE_PLACES + 1).join("0");
    var digits = ((parts[0] || "0") + (fraction + zeros).slice(0, RATE_PLACES)).split("");
    if (fraction.length > RATE_PLACES && fraction.charAt(RATE_PLACES) >= "5") {
      var i = digits.length - 1;
      while (i >= 0 && digits[i] === "9") { digits[i] = "0"; i -= 1; }
      if (i >= 0) digits[i] = String(Number(digits[i]) + 1);
      else digits.unshift("1");
    }
    var whole = digits.slice(0, -RATE_PLACES).join("").replace(/^0+(?=\d)/, "");
    var places = digits.slice(-RATE_PLACES).join("").replace(/0+$/, "");
    if (whole === "0" && places === "") {
      return /[1-9]/.test(cleaned) ? "less than US$0." + zeros.slice(1) + "1" : "US$0";
    }
    return "US$" + thousands(whole) + (places ? "." + places : "");
  }

  function matches(when, choices) {
    if (!when || !when.length) return true;
    return when.some(function (group) {
      return Object.keys(group).every(function (id) {
        var wanted = group[id];
        return typeof wanted === "string" ? choices[id] === wanted : wanted.indexOf(choices[id]) !== -1;
      });
    });
  }

  function lagHours(figure) {
    return figure.unit === "minutes" ? figure.value / 60 : figure.value;
  }

  function evaluate(provider, choices, amounts, rate, hours) {
    var model = provider.model;
    var limits = {};
    model.amounts.forEach(function (a) { if (a.max) limits[a.id] = a.max.value; });
    var free = rate * hours;
    var active = model.stops.filter(function (s) { return matches(s.when, choices); });
    var missing = [];
    active.forEach(function (s) {
      s.ceiling.forEach(function (term) {
        var key = term.amount;
        if (key && amounts[key] === undefined && limits[key] === undefined && missing.indexOf(key) === -1) missing.push(key);
      });
    });
    var result = { hours: hours, free: free, state: "no_stop", amount: free, unknownOvershoot: false,
                   atMost: free, binding: null, missing: missing };
    if (missing.length) {
      result.state = "needs_amount";
      result.amount = null;
      result.atMost = null;
      return result;
    }
    if (!active.length) return result;
    var firm = free;            // the most it can be, from stops whose lag is known
    var firmStop = null;
    var floor = null;           // the lowest cap among stops whose overshoot is unknown
    var floorStop = null;
    active.forEach(function (s) {
      var ceiling = 0;
      s.ceiling.forEach(function (term) {
        if (term.amount) {
          var value = amounts[term.amount];
          if (limits[term.amount] !== undefined) {
            // Never more than the documented maximum, and that maximum when nothing is typed.
            value = value === undefined ? limits[term.amount] : Math.min(value, limits[term.amount]);
          }
          ceiling += value;
        } else {
          ceiling += provider.figures[term.figure].value;
        }
      });
      if (s.overshoot.kind === "lag") {
        var total = ceiling + rate * lagHours(provider.figures[s.overshoot.figure]);
        if (cents(total) < cents(firm)) { firm = total; firmStop = s; }
      } else if (floorStop === null || cents(ceiling) < cents(floor)) {
        floor = ceiling;
        floorStop = s;
      }
    });
    if (floorStop !== null && cents(floor) < cents(firm)) {
      result.state = "stopped_unknown";
      result.amount = floor;
      result.unknownOvershoot = true;
      result.atMost = firm;
      result.binding = floorStop.id;
    } else if (firmStop !== null) {
      result.state = "stopped";
      result.amount = firm;
      result.atMost = firm;
      result.binding = firmStop.id;
    } else {
      result.state = "not_reached";
    }
    return result;
  }

  // Lower is better: first the figure itself, then the most it could be once an unknown
  // overshoot is allowed for.
  function better(a, b) {
    var x = cents(a.amount), y = cents(b.amount);
    return x < y || (x === y && cents(a.atMost) < cents(b.atMost));
  }

  function bestSingleChange(provider, choices, amounts, rate) {
    var base = evaluate(provider, choices, amounts, rate, COMPARE_AT);
    var out = { base: base, best: null, needs: [], tried: 0 };
    if (base.state === "needs_amount") return out;
    provider.model.settings.forEach(function (s) {
      if (!s.changeable || !matches(s.when, choices)) return;
      s.options.forEach(function (option) {
        if (option.id === choices[s.id]) return;
        var trial = {};
        Object.keys(choices).forEach(function (id) { trial[id] = choices[id]; });
        trial[s.id] = option.id;
        var result = evaluate(provider, trial, amounts, rate, COMPARE_AT);
        out.tried += 1;
        if (result.state === "needs_amount") {
          out.needs.push({ setting: s, option: option, missing: result.missing });
          return;
        }
        if (better(result, base) && (out.best === null || better(result, out.best.result))) {
          out.best = { setting: s, option: option, result: result,
                       saving: cents(cents(base.amount) - cents(result.amount)) };
        }
      });
    });
    return out;
  }

  // -- Small helpers for building the page with text only ---------------------

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function add(parent) {
    for (var i = 1; i < arguments.length; i += 1) {
      var child = arguments[i];
      parent.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return parent;
  }

  function timeEl(date) {
    var node = el("time", date);
    node.setAttribute("datetime", date);
    return node;
  }

  function parseAmount(text) {
    var cleaned = String(text).trim().replace(/^US\$|^\$/i, "").replace(/[,\s]/g, "");
    if (cleaned === "") return null;
    if (!/^(\d+\.?\d*|\.\d+)$/.test(cleaned)) return NaN;
    var value = Number(cleaned);
    return value > 1e12 ? NaN : value;
  }

  function hoursText(hours) {
    return hours + (hours === 1 ? " hour" : " hours");
  }

  function figureText(result) {
    if (result.state === "needs_amount") return "an amount not typed yet";
    return formatUsd(result.amount) + (result.unknownOvershoot ? " plus an unknown overshoot" : "");
  }

  // One sentence that sets a figure beside the same rate with nothing stopping spend, or null
  // when this setup's figure is not lower than the rate times the time.
  function comparisonText(result) {
    if (result.amount === null || !(cents(result.amount) < cents(result.free))) return null;
    return "With nothing stopping spend, " + hoursText(result.hours) + " at this rate would be " +
      formatUsd(result.free) + ". In this setup it is " + figureText(result) + ".";
  }

  function unique(list) {
    return list.filter(function (item, index) { return list.indexOf(item) === index; });
  }

  // -- The setup controls ------------------------------------------------------

  function current() {
    var provider = byId[providerBox.value];
    if (!state[provider.id]) {
      var choices = {};
      provider.model.settings.forEach(function (s) { choices[s.id] = s.default; });
      state[provider.id] = { choices: choices, amounts: {} };
    }
    return { provider: provider, choices: state[provider.id].choices, typed: state[provider.id].amounts };
  }

  function buildSetup() {
    var now = current();
    var provider = now.provider;
    clear(setup);
    clear(providerNote);
    add(providerNote, "This entry was last verified ", timeEl(provider.last_verified), ". ");
    var link = el("a", "Read the full entry");
    link.href = providersUrl + "#" + provider.id.replace(/_/g, "-");
    add(providerNote, link, ".");

    provider.model.settings.forEach(function (s) {
      var group = el("fieldset", null, "choice");
      group.id = "wake-set-" + s.id;
      group.appendChild(el("legend", s.label));
      if (s.assumption) {
        group.appendChild(el("p", "An assumption, not a setting you can change. It is off unless you switch it on.", "aside"));
      }
      s.options.forEach(function (option) {
        var row = el("div");
        var box = el("input");
        box.type = "radio";
        box.name = "wake-set-" + s.id;
        box.id = "wake-set-" + s.id + "-" + option.id;
        box.value = option.id;
        box.checked = now.choices[s.id] === option.id;
        box.addEventListener("change", function () {
          if (!box.checked) return;
          now.choices[s.id] = option.id;
          showSetup();
          render(true);
        });
        var label = el("label", option.label);
        label.htmlFor = box.id;
        add(row, box, label);
        group.appendChild(row);
      });
      setup.appendChild(group);
    });

    provider.model.amounts.forEach(function (a) {
      var field = el("div", null, "field");
      var label = el("label", a.label);
      var box = el("input");
      box.type = "text";
      box.inputMode = "decimal";
      box.autocomplete = "off";
      box.spellcheck = false;
      box.id = "wake-amount-" + a.id;
      label.htmlFor = box.id;
      var hint = el("p", a.hint, "aside");
      hint.id = box.id + "-hint";
      var problem = el("p", null, "error");
      problem.id = box.id + "-error";
      problem.hidden = true;
      box.setAttribute("aria-describedby", hint.id + " " + problem.id);
      box.value = now.typed[a.id] || "";
      box.addEventListener("input", function () {
        now.typed[a.id] = box.value;
        render(false);
      });
      add(field, label, box, hint, problem);
      setup.appendChild(field);
    });
    showSetup();
  }

  // A setting that depends on another choice is shown only when that choice is made.
  function showSetup() {
    var now = current();
    now.provider.model.settings.forEach(function (s) {
      document.getElementById("wake-set-" + s.id).hidden = !matches(s.when, now.choices);
    });
  }

  function readAmounts(now) {
    var amounts = {};
    var ok = true;
    now.provider.model.amounts.forEach(function (a) {
      var box = document.getElementById("wake-amount-" + a.id);
      var problem = document.getElementById("wake-amount-" + a.id + "-error");
      var value = parseAmount(box.value);
      var message = "";
      if (value !== null && isNaN(value)) {
        message = "Type an amount in US dollars using digits, for example 250 or 82314.44.";
        ok = false;
      } else if (value !== null) {
        amounts[a.id] = value;
        if (a.max && value > a.max.value) {
          message = "This is more than the documented maximum, so " + formatUsd(a.max.value) + " is used.";
        }
      }
      problem.textContent = message;
      problem.hidden = !message;
      if (value !== null && isNaN(value)) box.setAttribute("aria-invalid", "true");
      else box.removeAttribute("aria-invalid");
    });
    return ok ? amounts : null;
  }

  // -- The answer ---------------------------------------------------------------

  function stopById(provider, id) {
    return provider.model.stops.filter(function (s) { return s.id === id; })[0];
  }

  function amountLabels(provider, ids) {
    return ids.map(function (id) {
      return provider.model.amounts.filter(function (a) { return a.id === id; })[0].label;
    });
  }

  // The fields a figure rests on: the stop that binds, the stops that are switched on but
  // not reached, or, when nothing stops spend, the statements that say why.
  function citedFields(provider, choices, result) {
    var fields = [];
    if (result.binding) {
      fields = stopById(provider, result.binding).cites.slice();
    } else {
      provider.model.stops.forEach(function (s) {
        if (matches(s.when, choices)) fields = fields.concat(s.cites);
      });
      if (!fields.length) {
        provider.model.notes.forEach(function (n) {
          if (n.no_stop && matches(n.when, choices)) fields = fields.concat(n.cites);
        });
      }
      if (!fields.length) fields = ["hard_cap.behavior"];
    }
    return unique(fields);
  }

  function why(provider, result, rate) {
    var stop = result.binding ? stopById(provider, result.binding) : null;
    if (result.state === "needs_amount") {
      return "Type this to see the figure: " + amountLabels(provider, result.missing).join("; ") + ".";
    }
    if (result.state === "no_stop") {
      return "Nothing documented stops spend in this setup, so this is the rate times " + hoursText(result.hours) + ".";
    }
    if (result.state === "not_reached") {
      return "At this rate, spend does not reach a stop that is switched on within " + hoursText(result.hours) +
        ", so this is the rate times the time.";
    }
    if (result.state === "stopped") {
      var figure = provider.figures[stop.overshoot.figure];
      var extra = rate * lagHours(figure);
      return stop.label + " at " + formatUsd(result.amount - extra) + ", plus " + formatUsd(extra) + " for " +
        figure.qualified + " at your rate" + (stop.overshoot.basis === "reported" ? " (reported, not documented)" : "") +
        ". " + stop.overshoot.text;
    }
    return stop.label + " at " + formatUsd(result.amount) + ". " + stop.overshoot.text +
      " In this window it cannot be more than " + formatUsd(result.atMost) + ".";
  }

  function citation(provider, fields) {
    var item = el("li");
    add(item, "Provider entry ", el("code", provider.id), ", ", fields.length === 1 ? "field " : "fields ");
    fields.forEach(function (field, index) {
      if (index) add(item, ", ");
      item.appendChild(el("code", field));
    });
    add(item, ". Last verified ", timeEl(provider.last_verified), ". Sources for this entry: ");
    provider.sources.forEach(function (source, index) {
      if (index) add(item, "; ");
      var link = el("a", source.title);
      link.href = source.url;
      add(item, link, ", read ", timeEl(source.accessed));
    });
    add(item, ".");
    return item;
  }

  function rateCitation() {
    var item = el("li");
    var incident = rateFrom ? incidents[rateFrom] : null;
    if (!incident) return add(item, "Spend rate: typed by you. It is an assumption.");
    add(item, "Spend rate: incident ", el("code", incident.id), ", field ", el("code", "amount"), " (",
      incident.amount, "), averaged over " + hoursText(incident.window.hours) + ". ");
    incident.sources.forEach(function (source, index) {
      if (index) add(item, "; ");
      var link = el("a", source.title);
      link.href = source.url;
      add(item, link, ", read ", timeEl(source.accessed));
    });
    add(item, ".");
    return item;
  }

  // What a figure is cited to, apart from the spend rate: the fields it rests on, and whether
  // a cap or balance amount that was typed is part of it. A figure not worked out yet rests on nothing.
  function citedBy(provider, choices, result) {
    if (result.state === "needs_amount") return { fields: [], typed: false };
    var stop = result.binding ? stopById(provider, result.binding) : null;
    return { fields: citedFields(provider, choices, result),
             typed: !!stop && stop.ceiling.some(function (term) { return !!term.amount; }) };
  }

  // True when every window is cited to the same fields, so the citation can be shown once.
  function sameCitations(list) {
    function key(cited) { return cited.fields.slice().sort().join(" ") + (cited.typed ? " +typed" : ""); }
    return list.every(function (cited) { return key(cited) === key(list[0]); });
  }

  function addCitations(list, provider, cited) {
    if (cited.fields.length) list.appendChild(citation(provider, cited.fields));
    if (cited.typed) {
      list.appendChild(el("li", "Cap or balance amount: typed by you, or the documented maximum where you typed nothing."));
    }
  }

  // A result card. 'cited' is what this figure is cited to, or null when the citation is the
  // same for every window and is shown once under the cards. The spend-rate line stays in the card.
  function card(provider, result, rate, cited) {
    var item = el("li");
    item.dataset.hours = String(result.hours);
    item.dataset.state = result.state;
    item.dataset.amount = result.amount === null ? "" : cents(result.amount).toFixed(2);
    item.dataset.unknown = String(result.unknownOvershoot);
    item.dataset.atMost = result.atMost === null ? "" : cents(result.atMost).toFixed(2);
    item.dataset.binding = result.binding || "";
    item.appendChild(el("h3", "After " + hoursText(result.hours)));
    var amount = el("p", result.amount === null ? "Not worked out yet" : formatUsd(result.amount), "wake-amount");
    if (result.unknownOvershoot) amount.appendChild(el("span", "plus an unknown overshoot", "wake-plus"));
    item.appendChild(amount);
    item.appendChild(el("p", why(provider, result, rate), "wake-why"));
    if (cited) item.appendChild(el("p", "Where this comes from", "cite-head"));
    var list = el("ul", null, cited ? "cites" : "cites cites-rate");
    list.appendChild(rateCitation());
    if (cited) addCitations(list, provider, cited);
    item.appendChild(list);
    return item;
  }

  // The citation for all three figures, shown once under the cards, or nothing when each card has its own.
  function describeCitations(provider, cited) {
    clear(citesList);
    if (cited) addCitations(citesList, provider, cited);
    cites.hidden = !citesList.firstChild;
  }

  function describeBest(provider, found) {
    var base = found.base;
    var label = COMPARE_AT + "-hour";
    var text;
    best.dataset.setting = found.best ? found.best.setting.id : "";
    best.dataset.option = found.best ? found.best.option.id : "";
    best.dataset.amount = found.best ? cents(found.best.result.amount).toFixed(2) : "";
    best.dataset.saving = found.best ? found.best.saving.toFixed(2) : "";
    best.dataset.atMost = found.best && found.best.result.atMost !== null ? cents(found.best.result.atMost).toFixed(2) : "";
    best.dataset.notCompared = found.needs.map(function (need) { return need.setting.id + "=" + need.option.id; }).join(",");
    if (base.state === "needs_amount") {
      text = "Type the missing amount above first.";
    } else if (found.best) {
      var change = "Changing “" + found.best.setting.label + "” to “" + found.best.option.label + "”";
      if (found.best.saving > 0) {
        text = change + " shrinks the " + label + " figure the most: from " + figureText(base) + " to " +
          figureText(found.best.result) + ", which is " + formatUsd(found.best.saving) + " less.";
      } else {
        text = change + " does not lower the " + label + " figure of " + formatUsd(base.amount) +
          ", but it puts a known limit on the overshoot: no more than " + formatUsd(found.best.result.atMost) +
          " instead of " + formatUsd(base.atMost) + ".";
      }
    } else if (!found.tried) {
      text = "The data covers no setting you can change for this provider in this setup. Nothing more is offered here because nothing more is documented.";
    } else if (base.state === "no_stop" && !found.needs.length) {
      text = "No setting the data covers for this provider stops or caps spend in this setup.";
    } else {
      text = "No single change to a setting the data covers lowers the " + label + " figure with the amounts typed so far.";
    }
    if (found.needs.length) {
      text += " Not compared, because an amount is missing: " + unique(found.needs.map(function (need) {
        return "“" + need.option.label + "” (type: " + amountLabels(provider, need.missing).join("; ") + ")";
      })).join("; ") + ".";
    }
    bestText.textContent = text;
    best.hidden = false;
  }

  function describeComparison(base) {
    var text = base ? comparisonText(base) : null;
    compare.textContent = text || "";
    compare.hidden = !text;
  }

  function describeNotes(provider, choices, rate, fields) {
    clear(notesList);
    function line(text, cites, incident) {
      var item = el("li", text + " ");
      if (incident) {
        var link = el("a");
        link.href = incidentsUrl + incident + "/";
        link.appendChild(el("code", incident));
        add(item, "A related incident in this dataset: ", link, ". ");
      }
      cites.forEach(function (field, index) {
        if (index) add(item, " ");
        item.appendChild(el("code", field));
        if (fields.indexOf(field) === -1) fields.push(field);
      });
      notesList.appendChild(item);
    }
    provider.model.stops.forEach(function (s) {
      if (!matches(s.when, choices)) return;
      s.caveats.forEach(function (caveat) { line(s.label + ": " + caveat, s.cites); });
    });
    provider.model.notes.forEach(function (n) {
      if (!matches(n.when, choices)) return;
      var text = n.text;
      if (n.rate_times) text = text.replace("{amount}", formatUsd(rate * lagHours(provider.figures[n.rate_times])));
      line(text, n.cites, n.incident);
    });
    notes.hidden = !notesList.firstChild;
  }

  function describeWords(provider, fields) {
    clear(wordsList);
    fields.forEach(function (field) {
      var value = provider.data;
      field.split(".").forEach(function (part) { value = value[part]; });
      var row = el("div");
      var term = el("dt");
      term.appendChild(el("code", field));
      add(row, term, el("dd", String(value).replace(/\s+/g, " ")));
      wordsList.appendChild(row);
    });
    entryLink.href = providersUrl + "#" + provider.id.replace(/_/g, "-");
    words.hidden = !fields.length;
  }

  // The sentence in #wake-summary is a live region: a screen reader reads it out each time
  // its text changes. The figures on the page change with every keystroke, but the sentence
  // waits until typing pauses, so it is read out once and not once for each character. The
  // button, a choice and a change of provider say it right away.
  var PAUSE = 500;             // milliseconds after the last keystroke
  var waiting = null;          // the timer for a sentence that has not been said yet
  var sentence = "";           // what the live region says next

  function say() {
    waiting = null;
    if (summary.textContent !== sentence) summary.textContent = sentence;
  }

  function announce(text, rightAway) {
    sentence = text;
    if (waiting !== null) clearTimeout(waiting);
    if (rightAway) say();
    else waiting = setTimeout(say, PAUSE);
  }

  function quiet(message, rightAway) {
    announce(message, rightAway);
    figures.hidden = true;
    describeComparison(null);
    describeCitations(null, null);
    best.hidden = true;
    notes.hidden = true;
    words.hidden = true;
    clear(figures);
  }

  // Work out the figures and show them. 'rightAway' is false while the visitor is typing:
  // the figures still change at once, and only the sentence in the live region waits.
  function render(rightAway) {
    var now = current();
    var provider = now.provider;
    var amounts = readAmounts(now);
    var rate = parseAmount(rateBox.value);
    var badRate = rate !== null && (isNaN(rate) || rate <= 0);
    rateError.textContent = badRate ? "Type a rate above zero using digits, for example 50 or 1714.88." : "";
    rateError.hidden = !badRate;
    if (badRate) rateBox.setAttribute("aria-invalid", "true");
    else rateBox.removeAttribute("aria-invalid");
    root.dataset.provider = provider.id;
    if (rate === null) { quiet("Type a spend rate to see the figures.", rightAway); return; }
    if (badRate) { quiet("The spend rate is not a number above zero, so there are no figures yet.", rightAway); return; }
    if (amounts === null) { quiet("One of the amounts is not a number, so there are no figures yet.", rightAway); return; }

    var results = WINDOWS.map(function (hours) { return evaluate(provider, now.choices, amounts, rate, hours); });
    var cited = results.map(function (result) { return citedBy(provider, now.choices, result); });
    var once = sameCitations(cited);
    clear(figures);
    var fields = [];
    results.forEach(function (result, index) {
      figures.appendChild(card(provider, result, rate, once ? null : cited[index]));
      cited[index].fields.forEach(function (field) {
        if (fields.indexOf(field) === -1) fields.push(field);
      });
    });
    figures.hidden = false;
    describeCitations(provider, once ? cited[0] : null);
    announce(provider.short_name + " at " + formatRate(rateBox.value) + " an hour, in this setup: " +
      results.map(function (result) { return figureText(result) + " after " + hoursText(result.hours); }).join("; ") + ".",
      rightAway);
    var found = bestSingleChange(provider, now.choices, amounts, rate);
    describeComparison(found.base);
    describeBest(provider, found);
    describeNotes(provider, now.choices, rate, fields);
    describeWords(provider, fields);
  }

  // -- Wiring -------------------------------------------------------------------

  // The figures update as you type. The button is for people who would rather ask for them:
  // it moves to the answer, so a screen reader starts reading there.
  document.getElementById("wake-form").addEventListener("submit", function (event) {
    event.preventDefault();
    render(true);
    document.getElementById("wake-results-title").focus();
  });
  providerBox.addEventListener("change", function () { buildSetup(); render(true); });
  rateBox.addEventListener("input", function () { rateFrom = null; render(false); });
  Array.prototype.slice.call(root.querySelectorAll("button.start")).forEach(function (button) {
    button.addEventListener("click", function () {
      rateBox.value = button.dataset.rate;
      rateFrom = button.dataset.incident;
      render(true);
      rateBox.focus();
    });
  });

  document.documentElement.classList.add("js");
  buildSetup();
  render(true);
})();

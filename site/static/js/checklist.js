// Checklist page: remember ticks in this browser, hide services you do not use, print.
// Everything is kept in localStorage on this device. Nothing is sent anywhere.
// The page works without this script; ticks are then not saved.
(function () {
  "use strict";

  var KEY = "nightcapster.checklist.v1";
  var list = document.getElementById("checklist");
  var tools = document.getElementById("checklist-tools");
  if (!list || !tools) return;

  var boxes = Array.prototype.slice.call(list.querySelectorAll('input[type="checkbox"]'));
  var progress = document.getElementById("progress");
  var resetButton = document.getElementById("reset");
  var undoButton = document.getElementById("undo");
  var services = Array.prototype.slice.call(document.querySelectorAll('#services input[type="checkbox"]'));
  var canSave = true;
  var undo = null;

  function load() {
    try {
      var saved = JSON.parse(window.localStorage.getItem(KEY) || "{}");
      return { ticks: saved.ticks || {}, hidden: saved.hidden || [] };
    } catch (error) {
      canSave = false;
      return { ticks: {}, hidden: [] };
    }
  }

  function save() {
    var state = { ticks: {}, hidden: [] };
    boxes.forEach(function (box) { if (box.checked) state.ticks[box.id] = true; });
    services.forEach(function (box) { if (!box.checked) state.hidden.push(box.value); });
    try {
      window.localStorage.setItem(KEY, JSON.stringify(state));
      canSave = true;
    } catch (error) {
      canSave = false;
    }
  }

  // Each service is a <section> named by its heading, so a whole service can be hidden.
  var groups = {};
  list.querySelectorAll("section.service").forEach(function (group) {
    groups[group.getAttribute("aria-labelledby")] = group;
  });

  function visibleBoxes() {
    return boxes.filter(function (box) { return !box.closest("section[hidden]"); });
  }

  function report(note) {
    var shown = visibleBoxes();
    var done = shown.filter(function (box) { return box.checked; }).length;
    var text = done + " of " + shown.length + " checked.";
    if (note) text += " " + note;
    if (!canSave) text += " This browser is not letting the page save, so ticks will be lost when you leave.";
    progress.textContent = text;
  }

  function showServices() {
    services.forEach(function (box) {
      if (groups[box.value]) groups[box.value].hidden = !box.checked;
    });
  }

  var state = load();
  boxes.forEach(function (box) {
    box.checked = !!state.ticks[box.id];
    box.addEventListener("change", function () {
      undo = null;
      undoButton.hidden = true;
      save();
      report();
    });
  });
  services.forEach(function (box) {
    box.checked = state.hidden.indexOf(box.value) === -1;
    box.addEventListener("change", function () {
      showServices();
      save();
      report();
    });
  });

  resetButton.addEventListener("click", function () {
    var ticked = boxes.filter(function (box) { return box.checked; });
    if (!ticked.length) { report("There were no ticks to clear."); return; }
    undo = ticked.map(function (box) { return box.id; });
    ticked.forEach(function (box) { box.checked = false; });
    save();
    undoButton.hidden = false;
    report("Cleared " + undo.length + (undo.length === 1 ? " tick." : " ticks."));
  });

  undoButton.addEventListener("click", function () {
    if (!undo) return;
    undo.forEach(function (id) {
      var box = document.getElementById(id);
      if (box) box.checked = true;
    });
    undo = null;
    undoButton.hidden = true;
    save();
    report("Ticks restored.");
    resetButton.focus();
  });

  document.getElementById("print").addEventListener("click", function () { window.print(); });

  document.documentElement.classList.add("js");
  showServices();
  report();
})();

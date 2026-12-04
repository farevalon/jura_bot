// SPDX-FileCopyrightText: 2026 The jura_bot contributors
// SPDX-License-Identifier: EUPL-1.2
//
// Filter for the code map (docs/architecture/code_map.md): shows only modules,
// classes and functions whose name or description contains the search text, and
// opens their folders; ?q=name in the URL pre-fills the filter. Does nothing on other pages.
(function () {
  function setup() {
    var input = document.getElementById("code-map-filter");
    if (!input) return;
    var count = document.getElementById("code-map-count");
    var items = Array.prototype.slice.call(document.querySelectorAll(".code-map li"));
    var folders = Array.prototype.slice.call(document.querySelectorAll(".code-map details"));
    var initial = folders.map(function (d) { return d.open; });

    function apply() {
      var query = input.value.trim().toLowerCase();
      if (!query) {
        items.forEach(function (li) { li.style.display = ""; });
        folders.forEach(function (d, i) { d.style.display = ""; d.open = initial[i]; });
        count.textContent = "";
        return;
      }
      var hits = 0;
      items.forEach(function (li) { li.style.display = "none"; });
      items.forEach(function (li) {
        // own label only: a module's <details> also contains its classes and functions
        var label = li.querySelector(":scope > a, :scope > details > summary");
        var own = (li.getAttribute("data-name") || "") + " " + (label ? label.textContent : "");
        if (own.toLowerCase().indexOf(query) === -1) return;
        hits += 1;
        // show the match, everything below it, and every ancestor
        li.querySelectorAll("li").forEach(function (c) { c.style.display = ""; });
        for (var node = li; node && !node.classList.contains("code-map"); node = node.parentElement) {
          node.style.display = "";
          if (node.tagName === "DETAILS") node.open = true;
        }
      });
      folders.forEach(function (d) {
        var visible = d.querySelector("li:not([style*='display: none'])");
        d.style.display = visible ? "" : "none";
        if (visible) d.open = true;
      });
      count.textContent = hits + (hits === 1 ? " match" : " matches");
    }
    input.addEventListener("input", apply);
    // ?q=name opens the map filtered (shareable links)
    var q = new URLSearchParams(window.location.search).get("q");
    if (q) { input.value = q; apply(); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", setup);
  else setup();
})();

/* Command palette: ⌘K / Ctrl-K opens the server-rendered destination list. */
(function () {
  "use strict";

  var dialog = document.getElementById("cmdk");
  if (!dialog) {
    return;
  }

  var openButton = document.getElementById("cmdk-open");
  var closeButton = document.getElementById("cmdk-close");
  var filterInput = document.getElementById("cmdk-filter");
  var emptyNotice = document.getElementById("cmdk-empty");
  var items = Array.prototype.slice
    .call(dialog.querySelectorAll("#cmdk-list li"))
    .filter(function (item) {
      return linkFor(item) !== null;
    });
  var lastFocused = null;

  function linkFor(item) {
    return item.querySelector("a");
  }

  function visibleLinks() {
    return items
      .filter(function (item) {
        return !item.hidden;
      })
      .map(linkFor)
      .filter(Boolean);
  }

  function applyFilter() {
    var query = (filterInput.value || "").trim().toLowerCase();
    items.forEach(function (item) {
      var link = linkFor(item);
      var label = ((link && link.dataset.label) || item.textContent || "").toLowerCase();
      item.hidden = query.length > 0 && label.indexOf(query) === -1;
    });
    var links = visibleLinks();
    links.forEach(function (link, index) {
      link.tabIndex = index === 0 ? 0 : -1;
    });
    if (emptyNotice) {
      emptyNotice.hidden = links.length > 0;
    }
  }

  function openPalette() {
    lastFocused = document.activeElement;
    dialog.hidden = false;
    filterInput.value = "";
    applyFilter();
    filterInput.focus();
  }

  function closePalette() {
    if (dialog.hidden) {
      return;
    }
    dialog.hidden = true;
    if (lastFocused && typeof lastFocused.focus === "function") {
      lastFocused.focus();
    }
  }

  function moveFocus(step) {
    var links = visibleLinks();
    if (!links.length) {
      filterInput.focus();
      return;
    }
    var current = links.indexOf(document.activeElement);
    var next = current === -1 ? 0 : (current + step + links.length) % links.length;
    links.forEach(function (link) {
      link.tabIndex = -1;
    });
    links[next].tabIndex = 0;
    links[next].focus();
  }

  if (openButton) {
    openButton.addEventListener("click", openPalette);
  }
  if (closeButton) {
    closeButton.addEventListener("click", closePalette);
  }

  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      closePalette();
    }
  });

  filterInput.addEventListener("input", applyFilter);

  dialog.addEventListener("keydown", function (event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      moveFocus(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveFocus(-1);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closePalette();
    }
  });

  document.addEventListener("keydown", function (event) {
    var isJumpKey = (event.metaKey || event.ctrlKey) && (event.key === "k" || event.key === "K");
    if (isJumpKey) {
      event.preventDefault();
      if (dialog.hidden) {
        openPalette();
      } else {
        closePalette();
      }
      return;
    }
    if (event.key === "Escape" && !dialog.hidden) {
      closePalette();
    }
  });
})();

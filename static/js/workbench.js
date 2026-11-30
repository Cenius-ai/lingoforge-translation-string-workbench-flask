/* Workbench editor.
 *
 * Each row is a real form pointing at the no-JavaScript fallback route. When JS is
 * available we intercept the submit, send the same payload as JSON with the CSRF
 * token in X-CSRF-Token, and update the chip plus the language progress meter in
 * place. Rows are re-entrancy guarded: a second click while a save is in flight is
 * ignored, so a double submit cannot create or overwrite twice.
 */
(function () {
  "use strict";

  var root = document.getElementById("workbench");
  if (!root || typeof window.fetch !== "function") {
    return;
  }

  var toast = document.getElementById("wb-toast");
  var meter = document.getElementById("wb-meter");
  var percentEl = document.getElementById("wb-percent");
  var countsEl = document.getElementById("wb-counts");
  var detailEl = document.getElementById("wb-detail");

  var STATE_LABELS = {
    untranslated: "Untranslated",
    translated: "Translated",
    fuzzy: "Needs review",
    approved: "Approved"
  };

  function announce(message) {
    if (toast) {
      toast.textContent = message;
    }
  }

  function paintProgress(progress, localeCode) {
    if (!progress) {
      return;
    }
    if (meter) {
      meter.value = progress.percent;
      meter.textContent = progress.percent + "%";
    }
    if (percentEl) {
      percentEl.textContent = progress.percent + "%";
    }
    if (countsEl) {
      countsEl.textContent =
        progress.written + " of " + progress.total + " strings translated";
    }
    if (detailEl) {
      detailEl.textContent =
        progress.approved + " approved \u00b7 " + progress.fuzzy + " review \u00b7 " + progress.open + " open";
    }
    announce("saved \u00b7 " + localeCode + " at " + progress.percent + "%");
  }

  function setBusy(form, buttons, initialDisabled, busy) {
    form.dataset.busy = busy ? "true" : "false";
    form.setAttribute("aria-busy", busy ? "true" : "false");
    buttons.forEach(function (button, index) {
      button.disabled = busy ? true : Boolean(initialDisabled[index]);
    });
  }

  function save(form, action) {
    if (form.dataset.busy === "true") {
      return;
    }
    var textarea = form.querySelector("textarea[name='text']");
    var tokenField = form.querySelector("input[name='csrf_token']");
    var endpoint = form.dataset.endpoint;
    if (!textarea || !tokenField || !endpoint) {
      return;
    }

    var buttons = Array.prototype.slice.call(form.querySelectorAll("button"));
    var initialDisabled = buttons.map(function (button) {
      return button.disabled;
    });
    var errorEl = form.querySelector("[data-role='error']");
    var statusEl = form.querySelector("[data-role='status']");
    var chip = form.querySelector("[data-role='state']");

    setBusy(form, buttons, initialDisabled, true);
    if (errorEl) {
      errorEl.hidden = true;
      errorEl.textContent = "";
    }
    if (statusEl) {
      statusEl.textContent = "saving\u2026";
    }

    fetch(endpoint, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": tokenField.value,
        Accept: "application/json"
      },
      body: JSON.stringify({ text: textarea.value, state: action })
    })
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return null;
          })
          .then(function (payload) {
            return { response: response, payload: payload };
          });
      })
      .then(function (result) {
        var payload = result.payload;
        if (!result.response.ok || !payload || payload.ok !== true) {
          var message = (payload && payload.error) || "Save failed (" + result.response.status + ").";
          throw new Error(message);
        }
        if (chip) {
          chip.className = "chip chip-" + payload.state;
          chip.textContent = STATE_LABELS[payload.state] || payload.state;
        }
        form.parentElement.dataset.state = payload.state;
        if (statusEl) {
          statusEl.textContent = "saved";
        }
        paintProgress(payload.progress, payload.locale);
      })
      .catch(function (error) {
        var message = error && error.message ? error.message : "Save failed.";
        if (errorEl) {
          errorEl.hidden = false;
          errorEl.textContent = message;
        }
        if (statusEl) {
          statusEl.textContent = "";
        }
        announce("not saved \u00b7 " + message);
      })
      .then(function () {
        setBusy(form, buttons, initialDisabled, false);
      });
  }

  root.addEventListener("submit", function (event) {
    var form = event.target.closest("form.wb-edit");
    if (!form) {
      return;
    }
    event.preventDefault();
    var action = "translated";
    if (event.submitter && event.submitter.value) {
      action = event.submitter.value;
    }
    save(form, action);
  });

  root.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey)) {
      return;
    }
    var textarea = event.target;
    if (!textarea || textarea.tagName !== "TEXTAREA") {
      return;
    }
    var form = textarea.closest("form.wb-edit");
    if (!form) {
      return;
    }
    event.preventDefault();
    var action = event.shiftKey ? "approved" : "translated";
    var button = form.querySelector("button[value='" + action + "']");
    if (button && !button.disabled) {
      save(form, action);
    }
  });
})();

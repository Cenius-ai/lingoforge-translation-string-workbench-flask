/* Show/hide the password without leaving the field. */
(function () {
  "use strict";

  var toggle = document.getElementById("reveal-password");
  var field = document.getElementById("password");
  if (!toggle || !field) {
    return;
  }

  toggle.addEventListener("click", function () {
    var reveal = field.type === "password";
    field.type = reveal ? "text" : "password";
    toggle.textContent = reveal ? "hide" : "show";
    toggle.setAttribute("aria-pressed", reveal ? "true" : "false");
    field.focus();
  });
})();

(function () {
  var root = document.documentElement;
  var saved = localStorage.getItem("theme");
  root.setAttribute("data-theme", saved || "dark");
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.getElementById("theme-btn");
    if (!b) return;
    b.onclick = function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("theme", next);
    };
  });
})();

(function () {
  var root = document.documentElement;
  var saved = localStorage.getItem("theme");
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  root.setAttribute("data-theme", dark ? "dark" : "light");
  window.toggleTheme = function () {
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    localStorage.setItem("theme", next);
    var b = document.getElementById("theme-btn");
    if (b) b.textContent = next === "dark" ? "☀️" : "🌙";
  };
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.getElementById("theme-btn");
    if (b) { b.textContent = root.getAttribute("data-theme") === "dark" ? "☀️" : "🌙"; b.onclick = window.toggleTheme; }
  });
})();

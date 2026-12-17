// AvisDarija : petites interactions du site (aucune bibliotheque externe).
(function () {
  "use strict";
  var racine = document.documentElement;

  // Theme clair / sombre : choix memorise, sinon celui du systeme.
  var bascule = document.getElementById("bascule-theme");
  if (bascule) {
    bascule.addEventListener("click", function () {
      var theme = racine.getAttribute("data-theme");     // "auto" (ancienne valeur de l'admin) = systeme
      var sombre = theme === "dark" ||
        ((!theme || theme === "auto") && matchMedia("(prefers-color-scheme: dark)").matches);
      var nouveau = sombre ? "light" : "dark";
      racine.setAttribute("data-theme", nouveau);
      try { localStorage.setItem("theme", nouveau); } catch (e) {}
    });
  }

  // Zone de saisie : compteur, ecriture detectee, exemples, Ctrl+Entree, bouton en cours.
  var zone = document.querySelector(".saisie textarea");
  if (zone) {
    var compteur = document.getElementById("compteur");
    var detecte = document.getElementById("detecte");
    var max = parseInt(zone.getAttribute("maxlength") || "1000", 10);
    var maj = function () {
      var t = zone.value;
      if (compteur) compteur.textContent = t.length + " / " + max;
      if (detecte) {
        var arabe = (t.match(/[؀-ۿ]/g) || []).length;
        var latin = (t.match(/[A-Za-z]/g) || []).length;
        detecte.innerHTML = !t.trim() ? "" :
          "Écriture détectée : <b>" + (arabe >= latin ? "arabe" : "arabizi") + "</b>";
      }
    };
    zone.addEventListener("input", maj);
    maj();
    document.querySelectorAll("[data-exemple]").forEach(function (b) {
      b.addEventListener("click", function () {
        zone.value = b.getAttribute("data-exemple");
        maj();
        zone.focus();
      });
    });
    var form = zone.form;
    zone.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); form.requestSubmit(); }
    });
    form.addEventListener("submit", function () {
      var btn = form.querySelector(".btn");
      if (btn) { btn.classList.add("charge"); btn.setAttribute("disabled", ""); btn.querySelector(".libelle").textContent = "Analyse en cours…"; }
    });
  }

  // Copie de la reference de la requete
  document.querySelectorAll("[data-copier]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (navigator.clipboard) navigator.clipboard.writeText(b.getAttribute("data-copier"));
      b.setAttribute("aria-label", "Copié");
      b.style.color = "var(--ok)";
      setTimeout(function () { b.style.color = ""; b.setAttribute("aria-label", "Copier la référence"); }, 1200);
    });
  });

  // Infobulles : tout element avec data-tip (zone de survol plus large que la marque elle-meme).
  var bulle = document.createElement("div");
  bulle.className = "bulle";
  bulle.setAttribute("role", "tooltip");
  document.body.appendChild(bulle);
  var place = function (e) {
    var x = e.clientX + 14, y = e.clientY + 14;
    var r = bulle.getBoundingClientRect();
    if (x + r.width > innerWidth - 8) x = e.clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = e.clientY - r.height - 14;
    bulle.style.left = x + "px";
    bulle.style.top = y + "px";
  };
  document.querySelectorAll("[data-tip]").forEach(function (el) {
    el.addEventListener("mouseenter", function (e) { bulle.textContent = el.getAttribute("data-tip"); bulle.classList.add("visible"); place(e); });
    el.addEventListener("mousemove", place);
    el.addEventListener("mouseleave", function () { bulle.classList.remove("visible"); });
  });
})();

// Przykladowy interfejs dotykowy Ekranis Solo: logika.
// CO: wczytuje dane.json, rysuje kafelki, przelacza ekrany, liczy czas bez dotyku.
// DLACZEGO zwykly JavaScript bez bibliotek: dziala bez internetu i laduje sie
// szybko na slabej plytce; tak samo dzialalby React czy Vue zbudowany do plikow.
(function () {
  "use strict";
  var POWROT_PO_MS = 60000; // powrot do ekranu startowego po minucie bez dotyku
  var IKONY = {
    zegar: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    mapa: '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    telefon: '<path d="M6 3h3l2 5-2 1.5a11 11 0 0 0 5.5 5.5L16 13l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 4 5a2 2 0 0 1 2-2z"/>'
  };
  var dane = null, jezyk = "pl", licznik = null;
  var $ = function (id) { return document.getElementById(id); };

  function svg(nazwa) {
    return '<svg class="ikona" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round">' + (IKONY[nazwa] || IKONY.info) + "</svg>";
  }
  function tekst(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

  function pokaz(id) {
    document.querySelectorAll(".ekran").forEach(function (e) { e.classList.toggle("widoczny", e.id === id); });
  }

  function rysuj() {
    var t = dane[jezyk];
    document.documentElement.lang = jezyk;
    $("nazwa").textContent = t.nazwa;
    $("powitanie").textContent = t.powitanie;
    $("wstecz").textContent = t.wstecz;
    document.querySelectorAll(".jezyki button").forEach(function (b) {
      b.classList.toggle("aktywny", b.dataset.jezyk === jezyk);
    });
    $("kafelki").innerHTML = t.kafelki.map(function (k, i) {
      return '<button class="kafelek" data-nr="' + i + '">' + svg(k.ikona) +
        '<span><span class="napis">' + tekst(k.napis) + '</span><br><span class="opis">' + tekst(k.opis) + "</span></span></button>";
    }).join("");
  }

  function otworz(nr) {
    var k = dane[jezyk].kafelki[nr];
    $("tytul").textContent = k.napis;
    if (k.tabela) {
      $("tresc").innerHTML = "<table>" + k.tabela.map(function (w) {
        return "<tr><td>" + tekst(w[0]) + "</td><td>" + tekst(w[1]) + "</td></tr>";
      }).join("") + "</table>";
    } else {
      $("tresc").textContent = k.tekst || "";
    }
    pokaz("szczegoly");
  }

  function aktywnosc() {
    // CO: kazde dotkniecie odlicza minute od nowa; potem ekran startowy.
    clearTimeout(licznik);
    licznik = setTimeout(function () { pokaz("start"); }, POWROT_PO_MS);
  }

  function zegar() {
    var d = new Date();
    $("zegar").textContent = d.toLocaleTimeString(jezyk === "pl" ? "pl-PL" : "en-GB", { hour: "2-digit", minute: "2-digit" });
  }

  // CO: jedno nasluchiwanie dla wszystkich przyciskow (kafelki powstaja dynamicznie).
  // Stukniecie na ekranie dotykowym przychodzi jako zwykle "click".
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.nr !== undefined) otworz(+b.dataset.nr);
    else if (b.id === "wstecz") pokaz("start");
    else if (b.dataset.jezyk) { jezyk = b.dataset.jezyk; rysuj(); zegar(); pokaz("start"); }
  });
  document.addEventListener("pointerdown", aktywnosc);
  // DLACZEGO: dlugie przytrzymanie palca otwieraloby menu kontekstowe.
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });

  fetch("dane.json")
    .then(function (r) { return r.json(); })
    .then(function (d) { dane = d; rysuj(); zegar(); setInterval(zegar, 1000); aktywnosc(); })
    .catch(function () { $("powitanie").textContent = "Brak pliku dane.json / dane.json missing"; });
})();

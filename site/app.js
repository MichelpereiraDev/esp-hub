(function () {
  var q = document.getElementById("q");
  var cards = [].slice.call(document.querySelectorAll(".pcard"));
  var chips = [].slice.call(document.querySelectorAll(".chip"));
  var none = document.getElementById("none");
  var tag = "";
  function apply() {
    var t = ((q && q.value) || "").toLowerCase().trim();
    var shown = 0;
    cards.forEach(function (c) {
      var okTag = !tag || c.dataset.tags.split("|").indexOf(tag) >= 0;
      var okText = !t || c.dataset.text.indexOf(t) >= 0;
      var ok = okTag && okText;
      c.style.display = ok ? "" : "none";
      if (ok) shown++;
    });
    if (none) none.style.display = shown ? "none" : "";
  }
  if (q) q.addEventListener("input", apply);
  chips.forEach(function (b) {
    b.addEventListener("click", function () {
      tag = tag === b.dataset.tag ? "" : b.dataset.tag;
      chips.forEach(function (x) { x.classList.toggle("on", x.dataset.tag === tag); });
      apply();
    });
  });
})();

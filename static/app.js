// Tabs and filters for the ranking page. Without JavaScript every list still shows.
(function () {
  var tabs = document.querySelectorAll('[role="tab"]');
  if (!tabs.length) return;
  document.documentElement.classList.add("js");

  function show(key) {
    tabs.forEach(function (t) {
      t.setAttribute("aria-selected", String(t.dataset.tab === key));
    });
    document.querySelectorAll(".panel").forEach(function (p) {
      p.classList.toggle("active", p.id === key);
    });
  }

  tabs.forEach(function (t) {
    t.addEventListener("click", function () {
      show(t.dataset.tab);
      history.replaceState(null, "", "#" + t.dataset.tab);
    });
  });
  var start = location.hash.slice(1);
  show(document.getElementById(start) ? start : tabs[0].dataset.tab);

  var q = document.getElementById("q");
  var city = document.getElementById("city");
  function filter() {
    var text = q.value.trim().toLowerCase();
    var c = city.value;
    document.querySelectorAll(".board li").forEach(function (li) {
      var okText = !text || li.textContent.toLowerCase().indexOf(text) !== -1 || li.dataset.langs.toLowerCase().indexOf(text) !== -1;
      var okCity = !c || li.dataset.city === c;
      li.classList.toggle("hidden", !(okText && okCity));
    });
  }
  q.addEventListener("input", filter);
  city.addEventListener("change", filter);
})();

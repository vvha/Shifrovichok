(function () {
  var tg = window.Telegram && window.Telegram.WebApp;
  var base = document.body.dataset.base || "";
  var isRoot = document.body.dataset.root === "1";

  function goBack() {
    if (history.length > 1) history.back();
    else location.href = base + "/";
  }

  function applyTheme() {
    if (tg && tg.colorScheme) document.documentElement.dataset.theme = tg.colorScheme;
  }

  if (tg) {
    tg.ready();
    tg.expand();
    applyTheme();
    tg.onEvent("themeChanged", applyTheme);
    if (tg.BackButton) {
      if (isRoot) {
        tg.BackButton.hide();
      } else {
        tg.BackButton.show();
        tg.BackButton.onClick(goBack);
      }
    }
  }

  // Кнопка «Назад» в главном меню закрывает панель и возвращает в чат с ботом
  document.addEventListener("click", function (event) {
    if (!event.target.closest("[data-close]")) return;
    event.preventDefault();
    if (tg) tg.close();
    else goBack();
  });
})();

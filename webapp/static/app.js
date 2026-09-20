(function () {
  var tg = window.Telegram && window.Telegram.WebApp;
  var base = document.body.dataset.base || "";
  var isRoot = document.body.dataset.root === "1";
  var haptic = tg && tg.HapticFeedback;

  function goBack() {
    // если у экрана есть своя кнопка «Назад» (карточка пользователя), стрелка в шапке ведёт туда же
    var link = document.querySelector("[data-back-link]");
    if (link) location.href = link.href;
    else if (history.length > 1) history.back();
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
    try {
      // шапка и фон в цвет страницы, без шва между ними
      tg.setHeaderColor("secondary_bg_color");
      tg.setBackgroundColor("secondary_bg_color");
    } catch (e) { /* старые клиенты Telegram */ }
    if (tg.BackButton) {
      if (isRoot) {
        tg.BackButton.hide();
      } else {
        tg.BackButton.show();
        tg.BackButton.onClick(goBack);
      }
    }
  }

  // Копирование: сначала современный API, запасной вариант для WebView без него
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { document.execCommand("copy") ? resolve() : reject(new Error("copy failed")); }
      catch (err) { reject(err); }
      finally { document.body.removeChild(area); }
    });
  }

  document.addEventListener("click", function (event) {
    var target = event.target;

    if (haptic && target.closest("a.row, a.btn, button.btn, .chips a, .chip")) {
      haptic.impactOccurred("light");
    }

    // «Назад» в главном меню закрывает панель и возвращает в чат с ботом
    if (target.closest("[data-close]")) {
      event.preventDefault();
      if (tg) tg.close(); else goBack();
      return;
    }

    var copyBtn = target.closest("[data-copy]");
    if (copyBtn) {
      var original = copyBtn.dataset.label || copyBtn.textContent;
      copyBtn.dataset.label = original;
      copyText(copyBtn.dataset.copy).then(function () {
        copyBtn.textContent = "Скопировано";
        copyBtn.classList.add("done");
        if (haptic) haptic.notificationOccurred("success");
      }).catch(function () {
        copyBtn.textContent = "Не удалось";
      }).then(function () {
        setTimeout(function () {
          copyBtn.textContent = original;
          copyBtn.classList.remove("done");
        }, 1600);
      });
      return;
    }

    var clearBtn = target.closest("[data-clear]");
    if (clearBtn) {
      var input = clearBtn.parentNode.querySelector("input");
      input.value = "";
      clearBtn.hidden = true;
      input.focus();
    }
  });

  // Кнопка очистки в поле поиска появляется, когда есть что стирать
  document.querySelectorAll(".field-box").forEach(function (box) {
    var input = box.querySelector("input");
    var clearBtn = box.querySelector("[data-clear]");
    if (!input || !clearBtn) return;
    input.addEventListener("input", function () { clearBtn.hidden = !input.value; });
  });

  // Счётчик знаков в текстовых полях
  document.querySelectorAll("textarea[data-max]").forEach(function (area) {
    var counter = document.querySelector("[data-counter]");
    var max = Number(area.dataset.max);
    function update() {
      if (!counter) return;
      counter.textContent = area.value.length;
      counter.classList.toggle("counter-over", area.value.length > max);
    }
    area.addEventListener("input", update);
    update();
  });

  // Защита от двойной отправки: при выгрузке это два одинаковых файла в чате
  function resetForms() {
    document.querySelectorAll("form[data-loading-form] button[type=submit]").forEach(function (btn) {
      btn.disabled = false;
      btn.classList.remove("is-loading");
    });
  }

  document.querySelectorAll("form[data-loading-form]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var btn = event.submitter || form.querySelector("button[type=submit]");
      if (!btn) return;
      btn.classList.add("is-loading");
      btn.disabled = true;
    });
  });

  // Возврат кнопкой «назад» показывает страницу из кэша: снимаем состояние загрузки
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) resetForms();
  });

  // Вибрация-отклик на экранах результата: успех, предупреждение, ошибка
  var result = document.querySelector("[data-haptic]");
  if (result && haptic) haptic.notificationOccurred(result.dataset.haptic);

  // Активный фильтр в списке виден, даже если ряд фильтров прокручен
  var current = document.querySelector(".chips [aria-current]");
  if (current && current.scrollIntoView) current.scrollIntoView({ inline: "center", block: "nearest" });
})();

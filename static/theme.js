/* Mavzu (yorug' / tungi rejim) boshqaruvi — barcha sahifalar uchun.
   Saqlash kaliti home.html bilan bir xil: mahsud2012_theme */
(function () {
    'use strict';

    var STORAGE_KEY = 'mahsud2012_theme';
    var LABELS = {
        full: { dark: '☀ Kunduzgi rejim', light: '☾ Tungi rejim' },
        icon: { dark: '☀', light: '☾' }
    };

    function isDark() {
        try {
            return localStorage.getItem(STORAGE_KEY) === 'dark';
        } catch (e) {
            return false;
        }
    }

    function syncButtons(dark) {
        var buttons = document.querySelectorAll('[data-theme-toggle]');
        for (var i = 0; i < buttons.length; i++) {
            var btn = buttons[i];
            var mode = btn.getAttribute('data-theme-toggle') === 'icon' ? 'icon' : 'full';
            btn.textContent = LABELS[mode][dark ? 'dark' : 'light'];
            btn.setAttribute('aria-pressed', dark ? 'true' : 'false');
        }
    }

    function apply(dark) {
        if (!document.body) {
            return;
        }
        document.body.classList.toggle('dark', dark);
        syncButtons(dark);
    }

    function toggle() {
        var dark = !isDark();
        try {
            localStorage.setItem(STORAGE_KEY, dark ? 'dark' : 'light');
        } catch (e) { /* xotira mavjud emas — faqat joriy sahifa uchun */ }
        apply(dark);
    }

    function init() {
        apply(isDark());
        var buttons = document.querySelectorAll('[data-theme-toggle]');
        for (var i = 0; i < buttons.length; i++) {
            buttons[i].addEventListener('click', toggle);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    window.mahsudTheme = { apply: apply, toggle: toggle, isDark: isDark };
})();

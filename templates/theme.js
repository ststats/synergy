// 밝은·어두운 모드. 첫 화면이 다른 색으로 번쩍이지 않게 <head>에서 먼저 돈다.
// 고른 값은 이 브라우저에 남고, 고른 적이 없으면 기기 설정을 따른다.
(function () {
    const KEY = 'synergy-theme';
    const root = document.documentElement;
    let theme = null;
    try {
        theme = localStorage.getItem(KEY);
    } catch (_) {}
    if (theme !== 'dark' && theme !== 'light')
        theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    const apply = () => {
        root.dataset.theme = theme;
        document
            .querySelector('meta[name="theme-color"]')
            .setAttribute('content', theme === 'dark' ? '#0f131b' : '#f2f5fa');
    };
    apply();
    document.addEventListener('click', e => {
        if (!e.target.closest('#theme-btn')) return;
        theme = theme === 'dark' ? 'light' : 'dark';
        try {
            localStorage.setItem(KEY, theme);
        } catch (_) {}
        apply();
    });
})();

const menuToggle = document.getElementById("menuToggle");
const mainNav = document.getElementById("mainNav");
const cookieBanner = document.getElementById("cookieBanner");
const acceptAllCookies = document.getElementById("acceptAllCookies");
const essentialOnlyCookies = document.getElementById("essentialOnlyCookies");
const COOKIE_STORAGE_KEY = "natureivoy_cookie_consent";

if (menuToggle && mainNav) {
    menuToggle.addEventListener("click", () => {
        const isOpen = mainNav.classList.toggle("open");
        menuToggle.setAttribute("aria-expanded", String(isOpen));
        menuToggle.textContent = isOpen ? "✕" : "☰";
    });
}

if (cookieBanner) {
    let savedChoice = null;
    try {
        savedChoice = window.localStorage.getItem(COOKIE_STORAGE_KEY);
    } catch (err) {
        savedChoice = null;
    }

    if (!savedChoice) {
        cookieBanner.hidden = false;
    }

    const savePreference = (mode) => {
        try {
            window.localStorage.setItem(COOKIE_STORAGE_KEY, mode);
        } catch (err) {
        }
        cookieBanner.hidden = true;
    };

    if (acceptAllCookies) {
        acceptAllCookies.addEventListener("click", () => savePreference("all"));
    }

    if (essentialOnlyCookies) {
        essentialOnlyCookies.addEventListener("click", () => savePreference("essential"));
    }
}
const menuToggle = document.getElementById("menuToggle");
const mainNav = document.getElementById("mainNav");
const categoryDropdown = document.getElementById("categoryDropdown");
const categoryDropdownBtn = document.getElementById("categoryDropdownBtn");
const cookieBanner = document.getElementById("cookieBanner");
const acceptAllCookies = document.getElementById("acceptAllCookies");
const essentialOnlyCookies = document.getElementById("essentialOnlyCookies");
const searchInput = document.getElementById("searchInput");
const searchClearBtn = document.getElementById("searchClearBtn");
const confettiCanvas = document.getElementById("confettiCanvas");
const COOKIE_STORAGE_KEY = "natureivoy_cookie_consent";

if (menuToggle && mainNav) {
    menuToggle.addEventListener("click", () => {
        const isOpen = mainNav.classList.toggle("open");
        menuToggle.classList.toggle("is-swapped", isOpen);
        menuToggle.setAttribute("aria-expanded", String(isOpen));
    });
}

if (categoryDropdown && categoryDropdownBtn) {
    categoryDropdownBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        const isOpen = categoryDropdown.classList.toggle("open");
        categoryDropdownBtn.setAttribute("aria-expanded", String(isOpen));
    });

    document.addEventListener("click", (event) => {
        if (!categoryDropdown.contains(event.target)) {
            categoryDropdown.classList.remove("open");
            categoryDropdownBtn.setAttribute("aria-expanded", "false");
        }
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

const syncSearchClear = () => {
    if (!searchInput || !searchClearBtn) {
        return;
    }
    searchClearBtn.classList.toggle("is-visible", searchInput.value.trim().length > 0);
};

if (searchInput && searchClearBtn) {
    syncSearchClear();
    searchInput.addEventListener("input", syncSearchClear);
    searchClearBtn.addEventListener("click", () => {
        searchInput.value = "";
        syncSearchClear();
        searchInput.focus();
    });
}

const closeToast = (toastEl) => {
    if (!toastEl || toastEl.dataset.closing === "true") {
        return;
    }
    toastEl.dataset.closing = "true";
    toastEl.classList.remove("is-open");
    toastEl.classList.add("is-closing");
    window.setTimeout(() => {
        toastEl.remove();
    }, 340);
};

document.querySelectorAll("[data-toast]").forEach((toastEl) => {
    requestAnimationFrame(() => {
        toastEl.classList.add("is-open");
    });

    const closeBtn = toastEl.querySelector(".toast-close");
    if (closeBtn) {
        closeBtn.addEventListener("click", () => closeToast(toastEl));
    }

    window.setTimeout(() => {
        closeToast(toastEl);
    }, 4500);
});

document.querySelectorAll("[data-text-reveal]").forEach((el) => {
    requestAnimationFrame(() => {
        el.classList.add("is-revealed");
    });
});

document.querySelectorAll(".media-reveal-wrap").forEach((wrap) => {
    const img = wrap.querySelector("img");
    const markLoaded = () => {
        wrap.classList.remove("is-loading");
        wrap.classList.add("is-loaded");
    };
    if (!img) {
        markLoaded();
        return;
    }
    if (img.complete && img.naturalWidth > 0) {
        markLoaded();
    } else {
        img.addEventListener("load", markLoaded, { once: true });
        img.addEventListener("error", markLoaded, { once: true });
    }
});

const popNumber = (el, nextValue) => {
    if (!el) {
        return;
    }
    if (typeof nextValue !== "undefined") {
        el.textContent = String(nextValue);
    }
    el.classList.remove("is-popping");
    void el.offsetWidth;
    el.classList.add("is-popping");
};

const postCountEl = document.querySelector("[data-count-target]");
if (postCountEl) {
    const targetCount = Number(postCountEl.dataset.countTarget || "0");
    let current = 0;
    const step = () => {
        current += 1;
        postCountEl.textContent = `${current} ${current === 1 ? "Article" : "Articles"}`;
        if (current < targetCount) {
            window.setTimeout(step, 55);
        } else {
            postCountEl.textContent = `${targetCount} ${targetCount === 1 ? "Article" : "Articles"}`;
            popNumber(postCountEl);
        }
    };
    if (targetCount > 0) {
        window.setTimeout(step, 120);
    }
}

if ("IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver(
        (entries, obs) => {
            entries.forEach((entry, index) => {
                if (entry.isIntersecting) {
                    window.setTimeout(() => {
                        entry.target.classList.add("is-revealed");
                    }, index * 70);
                    obs.unobserve(entry.target);
                }
            });
        },
        { threshold: 0.12 }
    );

    document.querySelectorAll(".skeleton-reveal").forEach((card) => {
        revealObserver.observe(card);
    });
} else {
    document.querySelectorAll(".skeleton-reveal").forEach((card) => {
        card.classList.add("is-revealed");
    });
}

document.querySelectorAll("[data-tilt]").forEach((card) => {
    const maxTilt = 6;
    card.addEventListener("mousemove", (event) => {
        const rect = card.getBoundingClientRect();
        const relX = (event.clientX - rect.left) / rect.width - 0.5;
        const relY = (event.clientY - rect.top) / rect.height - 0.5;
        const rotateY = (relX * maxTilt * 2).toFixed(2);
        const rotateX = (-relY * maxTilt * 2).toFixed(2);
        card.style.transform = `rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
    });

    card.addEventListener("mouseleave", () => {
        card.style.transform = "";
    });
});

const triggerConfetti = (originX, originY) => {
    if (!confettiCanvas) {
        return;
    }
    const ctx = confettiCanvas.getContext("2d");
    if (!ctx) {
        return;
    }
    confettiCanvas.width = window.innerWidth;
    confettiCanvas.height = window.innerHeight;

    const colors = ["#171717", "#b38a54", "#d9b37c", "#777777", "#236b35"];
    const pieces = Array.from({ length: 28 }, (_, i) => {
        const angle = (Math.PI * 2 * i) / 28 + Math.random() * 0.25;
        const speed = 3 + Math.random() * 6;
        return {
            x: originX || window.innerWidth / 2,
            y: originY || window.innerHeight / 2,
            vx: Math.cos(angle) * speed,
            vy: Math.sin(angle) * speed - 3,
            size: 5 + Math.random() * 5,
            color: colors[i % colors.length],
            rot: Math.random() * Math.PI * 2,
            vRot: (Math.random() - 0.5) * 0.25,
            alpha: 1,
        };
    });

    let frame = 0;
    const renderFrame = () => {
        frame += 1;
        ctx.clearRect(0, 0, confettiCanvas.width, confettiCanvas.height);
        let active = 0;

        pieces.forEach((p) => {
            p.x += p.vx;
            p.y += p.vy;
            p.vy += 0.22;
            p.rot += p.vRot;
            p.alpha = Math.max(0, 1 - frame / 55);

            if (p.alpha > 0.02) {
                active += 1;
                ctx.save();
                ctx.globalAlpha = p.alpha;
                ctx.translate(p.x, p.y);
                ctx.rotate(p.rot);
                ctx.fillStyle = p.color;
                ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.65);
                ctx.restore();
            }
        });

        if (active > 0 && frame < 60) {
            requestAnimationFrame(renderFrame);
        } else {
            ctx.clearRect(0, 0, confettiCanvas.width, confettiCanvas.height);
        }
    };

    requestAnimationFrame(renderFrame);
};

document.querySelectorAll("[data-like-btn]").forEach((btn) => {
    btn.addEventListener("click", (event) => {
        const isLiked = btn.classList.toggle("is-liked");
        btn.setAttribute("aria-pressed", String(isLiked));

        const iconEl = btn.querySelector(".like-icon");
        const countEl = btn.querySelector("[data-like-count]");
        let currentCount = Number(countEl ? countEl.textContent : "0") || 0;

        if (isLiked) {
            currentCount += 1;
            if (iconEl) {
                iconEl.textContent = "♥";
            }
            const rect = btn.getBoundingClientRect();
            triggerConfetti(rect.left + rect.width / 2, rect.top + rect.height / 2);
        } else {
            currentCount = Math.max(0, currentCount - 1);
            if (iconEl) {
                iconEl.textContent = "♡";
            }
        }

        popNumber(countEl, currentCount);
    });
});

document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("invalid", (event) => {
        const target = event.target;
        if (target && target.classList) {
            target.classList.remove("input-error-shake");
            void target.offsetWidth;
            target.classList.add("input-error-shake");
            window.setTimeout(() => {
                target.classList.remove("input-error-shake");
            }, 420);
        }
    }, true);
});
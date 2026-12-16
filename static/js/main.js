const menuToggle = document.getElementById("menuToggle");
const mainNav = document.getElementById("mainNav");
const categoryDropdown = document.getElementById("categoryDropdown");
const categoryDropdownBtn = document.getElementById("categoryDropdownBtn");
const cookieBanner = document.getElementById("cookieBanner");
const acceptAllCookies = document.getElementById("acceptAllCookies");
const essentialOnlyCookies = document.getElementById("essentialOnlyCookies");
const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const searchClearBtn = document.getElementById("searchClearBtn");
const confettiCanvas = document.getElementById("confettiCanvas");
const toastStack = document.querySelector(".toast-stack");
const readingProgressBar = document.getElementById("readingProgressBar");
const articleBody = document.getElementById("articleBody");
const articleToc = document.getElementById("articleToc");
const articleTocList = document.getElementById("articleTocList");
const copyLinkBtn = document.getElementById("copyLinkBtn");
const sharePostBtn = document.getElementById("sharePostBtn");
const avatarGroup = document.querySelector(".avatar-group");
const cardStack = document.querySelector(".card-stack");
const COOKIE_STORAGE_KEY = "natureivoy_cookie_consent";
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const getCsrfToken = () => {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content) {
        return meta.content;
    }
    const input = document.querySelector('input[name="_csrf_token"]');
    return input ? input.value : "";
};

const shakeElement = (el) => {
    if (!el || !el.classList || prefersReducedMotion) {
        return;
    }
    el.classList.remove("input-error-shake");
    void el.offsetWidth;
    el.classList.add("input-error-shake");
    window.setTimeout(() => {
        el.classList.remove("input-error-shake");
    }, 420);
};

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
    searchClearBtn.classList.remove("is-dissolving");
    searchClearBtn.classList.toggle("is-visible", searchInput.value.trim().length > 0);
};

if (searchInput && searchClearBtn) {
    syncSearchClear();
    searchInput.addEventListener("input", syncSearchClear);
    searchClearBtn.addEventListener("click", () => {
        if (!searchInput.value) {
            return;
        }
        if (prefersReducedMotion) {
            searchInput.value = "";
            syncSearchClear();
            searchInput.focus();
            return;
        }
        searchClearBtn.classList.add("is-dissolving");
        window.setTimeout(() => {
            searchInput.value = "";
            syncSearchClear();
            searchInput.focus();
        }, 220);
    });
}

if (searchForm && searchInput) {
    searchForm.addEventListener("submit", (event) => {
        if (!searchInput.value.trim()) {
            event.preventDefault();
            shakeElement(searchForm);
            searchInput.focus();
        }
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

const bindToastLifecycle = (toastEl) => {
    if (!toastEl) {
        return;
    }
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
};

const showToast = (message, kind = "success") => {
    if (!toastStack) {
        return;
    }
    const toastEl = document.createElement("div");
    toastEl.className = `flash ${kind} toast-item`;
    toastEl.setAttribute("role", "status");
    toastEl.setAttribute("data-toast", "");

    if (kind === "success") {
        const check = document.createElement("span");
        check.className = "success-check";
        check.setAttribute("aria-hidden", "true");
        check.textContent = "✓";
        toastEl.appendChild(check);
    }

    const msgSpan = document.createElement("span");
    msgSpan.className = "toast-message";
    msgSpan.textContent = message;
    toastEl.appendChild(msgSpan);

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast-close";
    closeBtn.setAttribute("aria-label", "Dismiss notification");
    closeBtn.textContent = "×";
    toastEl.appendChild(closeBtn);

    toastStack.appendChild(toastEl);
    bindToastLifecycle(toastEl);
};

document.querySelectorAll("[data-toast]").forEach((toastEl) => {
    bindToastLifecycle(toastEl);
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

if ("IntersectionObserver" in window && !prefersReducedMotion) {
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

if (!prefersReducedMotion) {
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

    if (avatarGroup) {
        const chips = Array.from(avatarGroup.querySelectorAll(".avatar-chip"));
        avatarGroup.addEventListener("mousemove", (event) => {
            const rect = avatarGroup.getBoundingClientRect();
            const relX = (event.clientX - rect.left) / rect.width - 0.5;
            chips.forEach((chip, idx) => {
                const spread = (idx - (chips.length - 1) / 2) * 5;
                const shiftX = (relX * 8 + spread).toFixed(1);
                chip.style.transform = `translate3d(${shiftX}px, -4px, 0) scale(1.06)`;
            });
        });
        avatarGroup.addEventListener("mouseleave", () => {
            chips.forEach((chip) => {
                chip.style.transform = "";
            });
        });
    }

    if (cardStack) {
        const stackTop = cardStack.querySelector(".stack-top");
        cardStack.addEventListener("mousemove", (event) => {
            const rect = cardStack.getBoundingClientRect();
            const relX = (event.clientX - rect.left) / rect.width - 0.5;
            const relY = (event.clientY - rect.top) / rect.height - 0.5;
            if (stackTop) {
                const moveX = (-6 + relX * 12).toFixed(1);
                const moveY = (-6 + relY * 9).toFixed(1);
                const rotY = (relX * 7).toFixed(1);
                const rotX = (-relY * 5).toFixed(1);
                stackTop.style.transform = `translate3d(${moveX}px, ${moveY}px, 16px) rotateX(${rotX}deg) rotateY(${rotY}deg)`;
            }
        });
        cardStack.addEventListener("mouseleave", () => {
            if (stackTop) {
                stackTop.style.transform = "";
            }
        });
    }
}

const triggerConfetti = (originX, originY) => {
    if (!confettiCanvas || prefersReducedMotion) {
        return;
    }
    const ctx = confettiCanvas.getContext("2d");
    if (!ctx) {
        return;
    }
    confettiCanvas.width = window.innerWidth;
    confettiCanvas.height = window.innerHeight;

    const colors = ["#0c233c", "#078673", "#d62935", "#ece1db", "#4b6178"];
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
    btn.classList.add("like-btn-3d");

    btn.addEventListener("pointerdown", () => {
        btn.classList.add("is-pressed-3d");
    });

    ["pointerup", "pointerleave", "pointercancel"].forEach((evtName) => {
        btn.addEventListener(evtName, () => {
            btn.classList.remove("is-pressed-3d");
        });
    });

    btn.addEventListener("click", async () => {
        const postId = btn.dataset.postId;
        const iconEl = btn.querySelector(".like-icon");
        const countEl = btn.querySelector("[data-like-count]");
        const wasLiked = btn.classList.contains("is-liked");
        const prevCount = Number(countEl ? countEl.textContent : "0") || 0;

        const nextLiked = !wasLiked;
        const optimisticCount = nextLiked ? prevCount + 1 : Math.max(0, prevCount - 1);

        btn.classList.toggle("is-liked", nextLiked);
        btn.setAttribute("aria-pressed", String(nextLiked));
        if (iconEl) {
            iconEl.textContent = nextLiked ? "♥" : "♡";
        }
        popNumber(countEl, optimisticCount);

        if (nextLiked) {
            const rect = btn.getBoundingClientRect();
            triggerConfetti(rect.left + rect.width / 2, rect.top + rect.height / 2);
        }

        if (!postId) {
            return;
        }

        try {
            const response = await fetch(`/api/posts/${encodeURIComponent(postId)}/like`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": getCsrfToken(),
                },
                body: JSON.stringify({ action: "toggle" }),
            });

            if (!response.ok) {
                throw new Error("Like request failed");
            }

            const data = await response.json();
            const confirmedLiked = Boolean(data.liked);
            const confirmedLikes = Number(data.likes);

            btn.classList.toggle("is-liked", confirmedLiked);
            btn.setAttribute("aria-pressed", String(confirmedLiked));
            if (iconEl) {
                iconEl.textContent = confirmedLiked ? "♥" : "♡";
            }
            if (!Number.isNaN(confirmedLikes) && countEl) {
                countEl.textContent = String(confirmedLikes);
            }
        } catch (err) {
            btn.classList.toggle("is-liked", wasLiked);
            btn.setAttribute("aria-pressed", String(wasLiked));
            if (iconEl) {
                iconEl.textContent = wasLiked ? "♥" : "♡";
            }
            if (countEl) {
                countEl.textContent = String(prevCount);
            }
            showToast("Could not update like right now.", "error");
        }
    });
});

if (readingProgressBar && articleBody) {
    const updateReadingProgress = () => {
        const rect = articleBody.getBoundingClientRect();
        const docScrollTop = window.scrollY || window.pageYOffset || 0;
        const bodyTop = rect.top + docScrollTop;
        const bodyHeight = articleBody.offsetHeight;
        const viewportHeight = window.innerHeight || 1;
        const scrollableDistance = Math.max(1, bodyHeight - viewportHeight * 0.45);
        const progress = Math.min(100, Math.max(0, ((docScrollTop - bodyTop + 120) / scrollableDistance) * 100));
        readingProgressBar.style.width = `${progress.toFixed(1)}%`;
    };

    window.addEventListener("scroll", updateReadingProgress, { passive: true });
    window.addEventListener("resize", updateReadingProgress);
    updateReadingProgress();
}

if (articleBody && articleToc && articleTocList) {
    const headings = Array.from(articleBody.querySelectorAll("h3, h4"));
    if (headings.length >= 2) {
        const seenSlugs = new Map();
        headings.forEach((heading, idx) => {
            const rawText = (heading.textContent || "").trim();
            const baseId = rawText
                .toLowerCase()
                .replace(/[^a-z0-9]+/g, "-")
                .replace(/^-+|-+$/g, "") || `section-${idx + 1}`;
            const count = seenSlugs.get(baseId) || 0;
            seenSlugs.set(baseId, count + 1);
            const headingId = count > 0 ? `${baseId}-${count + 1}` : baseId;
            heading.id = headingId;

            const li = document.createElement("li");
            if (heading.tagName === "H4") {
                li.classList.add("toc-subitem");
            }

            const link = document.createElement("a");
            link.href = `#${headingId}`;
            link.textContent = rawText;

            li.appendChild(link);
            articleTocList.appendChild(li);
        });
        articleToc.hidden = false;
    }
}

const copyTextToClipboard = async (text) => {
    if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
    }
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    const ok = document.execCommand("copy");
    helper.remove();
    return ok;
};

if (copyLinkBtn) {
    copyLinkBtn.addEventListener("click", async () => {
        const targetUrl = copyLinkBtn.dataset.shareUrl || window.location.href;
        try {
            const copied = await copyTextToClipboard(targetUrl);
            if (copied) {
                showToast("Article link copied to clipboard.", "success");
            } else {
                showToast("Unable to copy link automatically.", "error");
            }
        } catch (err) {
            showToast("Unable to copy link automatically.", "error");
        }
    });
}

if (sharePostBtn) {
    sharePostBtn.addEventListener("click", async () => {
        const shareUrl = sharePostBtn.dataset.shareUrl || window.location.href;
        const shareTitle = sharePostBtn.dataset.shareTitle || document.title;
        const shareText = sharePostBtn.dataset.shareText || "";

        if (navigator.share) {
            try {
                await navigator.share({
                    title: shareTitle,
                    text: shareText,
                    url: shareUrl,
                });
                return;
            } catch (err) {
                if (err && err.name === "AbortError") {
                    return;
                }
            }
        }

        try {
            const copied = await copyTextToClipboard(shareUrl);
            if (copied) {
                showToast("Share URL copied to clipboard.", "success");
            }
        } catch (err) {
            showToast("Unable to share link.", "error");
        }
    });
}

document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("invalid", (event) => {
        const target = event.target;
        if (target && target.classList) {
            shakeElement(target);
        }
    }, true);
});
(() => {
    "use strict";

    const shell = document.querySelector(".app-shell");
    const loader = document.getElementById("page-loader");
    const mobileMenu = document.getElementById("mobile-menu");
    const mobileScrim = document.getElementById("mobile-scrim");
    const collapseButton = document.getElementById("sidebar-collapse");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (window.lucide) {
        const iconNames = {
            "icon-grid": "layout-dashboard",
            "icon-database": "database",
            "icon-sliders": "sliders-horizontal",
            "icon-network": "network",
            "icon-file": "file-text",
            "icon-settings": "settings",
            "icon-search": "search",
            "icon-bell": "bell",
            "icon-menu": "menu",
            "icon-chevron": "chevron-right",
            "icon-arrow": "arrow-up-right",
            "icon-trending": "trending-up",
            "icon-basket": "shopping-basket",
            "icon-layers": "layers",
            "icon-chart": "bar-chart-3",
            "icon-spark": "sparkles",
            "icon-clock": "clock-3",
            "icon-inbox": "inbox",
            "icon-close": "x",
        };
        document.querySelectorAll(".icon use[href^='#icon-']").forEach((use) => {
            const iconName = iconNames[use.getAttribute("href").slice(1)];
            if (iconName) use.parentElement.setAttribute("data-lucide", iconName);
        });
        window.lucide.createIcons({ attrs: { class: "icon" } });
    }

    window.addEventListener("load", () => {
        window.setTimeout(() => loader?.classList.add("is-done"), reducedMotion ? 0 : 140);
    }, { once: true });

    const setMobileNav = (isOpen) => {
        shell?.classList.toggle("mobile-nav-open", isOpen);
        mobileMenu?.setAttribute("aria-expanded", String(isOpen));
        mobileMenu?.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
    };

    mobileMenu?.addEventListener("click", () => {
        setMobileNav(!shell?.classList.contains("mobile-nav-open"));
    });
    mobileScrim?.addEventListener("click", () => setMobileNav(false));
    document.querySelectorAll(".side-nav .nav-link, .sidebar-bottom .nav-link").forEach((link) => {
        link.addEventListener("click", () => setMobileNav(false));
    });

    collapseButton?.addEventListener("click", () => {
        const collapsed = shell?.classList.toggle("sidebar-collapsed") ?? false;
        collapseButton.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
        collapseButton.setAttribute("title", collapsed ? "Expand sidebar" : "Collapse sidebar");
    });

    const closePopovers = (except) => {
        document.querySelectorAll(".popover-wrap.is-open").forEach((wrap) => {
            if (wrap !== except) {
                wrap.classList.remove("is-open");
                wrap.querySelector("button")?.setAttribute("aria-expanded", "false");
            }
        });
    };

    document.querySelectorAll(".popover-wrap > button").forEach((button) => {
        button.addEventListener("click", (event) => {
            event.stopPropagation();
            const wrap = button.closest(".popover-wrap");
            const shouldOpen = !wrap?.classList.contains("is-open");
            closePopovers(wrap);
            wrap?.classList.toggle("is-open", shouldOpen);
            button.setAttribute("aria-expanded", String(shouldOpen));
        });
    });

    const search = document.getElementById("page-search");
    const searchWrap = search?.closest(".global-search");
    const searchResults = document.getElementById("page-search-results");
    const searchItems = Array.from(document.querySelectorAll("[data-search-item]"));
    const searchEmpty = document.getElementById("search-empty");

    searchWrap?.addEventListener("click", () => {
        if (window.matchMedia("(max-width: 760px)").matches && !searchWrap.classList.contains("is-searching")) {
            searchWrap.classList.add("is-searching");
            search?.focus();
        }
    });

    const updateSearch = () => {
        const query = search?.value.trim().toLowerCase() ?? "";
        let visibleCount = 0;
        searchItems.forEach((item) => {
            const matches = !query || item.dataset.searchItem.includes(query);
            item.hidden = !matches;
            if (matches) visibleCount += 1;
        });
        if (searchEmpty) searchEmpty.style.display = visibleCount ? "none" : "block";
        const isOpen = Boolean(query);
        searchWrap?.classList.toggle("is-open", isOpen);
        search?.setAttribute("aria-expanded", String(isOpen));
        if (window.matchMedia("(max-width: 760px)").matches) {
            searchWrap?.classList.toggle("is-searching", isOpen);
        }
    };

    search?.addEventListener("focus", () => {
        if (search.value.trim()) updateSearch();
        if (window.matchMedia("(max-width: 760px)").matches) searchWrap?.classList.add("is-searching");
    });
    search?.addEventListener("input", updateSearch);
    search?.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            search.value = "";
            updateSearch();
            search.blur();
        }
        if (event.key === "Enter") {
            searchResults?.querySelector("a:not([hidden])")?.click();
        }
    });

    document.addEventListener("click", (event) => {
        if (!event.target.closest(".popover-wrap")) closePopovers();
        if (!event.target.closest(".global-search")) {
            searchWrap?.classList.remove("is-open", "is-searching");
            search?.setAttribute("aria-expanded", "false");
        }
    });
    document.addEventListener("keydown", (event) => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
            event.preventDefault();
            search?.focus();
        }
        if (event.key === "Escape") {
            closePopovers();
            setMobileNav(false);
        }
    });

    document.querySelectorAll("[data-count]").forEach((element) => {
        const target = Number(element.dataset.count);
        if (!Number.isFinite(target)) return;
        if (reducedMotion || target === 0) {
            element.textContent = new Intl.NumberFormat().format(target);
            return;
        }
        const duration = 850;
        const start = performance.now();
        const animate = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            element.textContent = new Intl.NumberFormat().format(Math.round(target * eased));
            if (progress < 1) window.requestAnimationFrame(animate);
        };
        window.requestAnimationFrame(animate);
    });

    const chartDataElement = document.getElementById("dashboard-chart-data");
    if (chartDataElement && window.Chart) {
        const data = JSON.parse(chartDataElement.textContent);
        const gridColor = "rgba(255,255,255,.055)";
        const tickColor = "#777d8a";
        Chart.defaults.color = tickColor;
        Chart.defaults.font.family = '"DM Sans", sans-serif';

        const commonScales = () => ({
            x: {
                grid: { color: gridColor, drawBorder: false },
                ticks: { color: tickColor, font: { size: 9 }, maxRotation: 0 },
                border: { display: false },
            },
            y: {
                grid: { color: gridColor, drawBorder: false },
                ticks: { color: tickColor, font: { size: 9 } },
                border: { display: false },
            },
        });
        const commonOptions = () => ({
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: reducedMotion ? 0 : 750, easing: "easeOutQuart" },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: "#20232d",
                    borderColor: "rgba(255,255,255,.1)",
                    borderWidth: 1,
                    titleColor: "#fff",
                    bodyColor: "#c5c8d1",
                    padding: 10,
                    displayColors: false,
                },
            },
        });
        const renderChart = (id, type, config, hasData) => {
            const canvas = document.getElementById(id);
            if (!canvas) return;
            const emptyState = canvas.parentElement.querySelector(".chart-empty");
            if (emptyState) emptyState.hidden = hasData;
            const options = commonOptions();
            if (type !== "doughnut" && type !== "scatter") options.scales = commonScales();
            if (type === "scatter") {
                options.scales = commonScales();
                options.scales.x.title = { display: true, text: "Support %" };
                options.scales.y.title = { display: true, text: "Confidence %" };
                options.plugins.tooltip.callbacks = {
                    label: (c) => `${c.raw.rule}: support ${c.raw.x}%, confidence ${c.raw.y}%`,
                };
            }
            if (type === "doughnut") {
                options.cutout = "72%";
                options.plugins.legend = {
                    display: hasData,
                    position: "bottom",
                    labels: { color: tickColor, usePointStyle: true, pointStyle: "circle", padding: 14, font: { size: 9 } },
                };
            }
            new Chart(canvas, { type, data: config, options });
        };

        renderChart(
            "transaction-chart",
            "bar",
            {
                labels: data.transaction_distribution.labels,
                datasets: [{
                    label: "Transactions",
                    data: data.transaction_distribution.values,
                    backgroundColor: "rgba(139,92,246,.62)",
                    hoverBackgroundColor: "#a988f3",
                    borderRadius: 4,
                    maxBarThickness: 26,
                }],
            },
            data.transaction_distribution.labels.length > 0,
        );
        renderChart(
            "items-chart",
            "doughnut",
            {
                labels: data.frequent_items.labels,
                datasets: [{
                    data: data.frequent_items.values,
                    backgroundColor: ["#8b5cf6", "#d6b46a", "#728fe2", "#9d8bd0", "#64748b"],
                    borderColor: "#141720",
                    borderWidth: 3,
                    hoverOffset: 4,
                }],
            },
            data.frequent_items.labels.length > 0,
        );
        renderChart(
            "confidence-chart",
            "line",
            {
                labels: data.rule_confidence.labels,
                datasets: [{
                    label: "Confidence",
                    data: data.rule_confidence.values,
                    borderColor: "#a58af0",
                    backgroundColor: "rgba(139,92,246,.12)",
                    fill: true,
                    tension: .36,
                    pointRadius: 3,
                    pointHoverRadius: 5,
                    pointBackgroundColor: "#c0aaff",
                }],
            },
            data.rule_confidence.labels.length > 0,
        );
        renderChart(
            "support-chart",
            "scatter",
            {
                datasets: [{
                    label: "Association rules",
                    data: data.support_confidence.points,
                    backgroundColor: "rgba(214,180,106,.72)",
                    pointRadius: 5,
                    pointHoverRadius: 7,
                }],
            },
            data.support_confidence.points.length > 0,
        );
    }
})();
(() => {
  const views = {
    home: document.getElementById("view-home"),
    find: document.getElementById("view-find"),
    loading: document.getElementById("view-loading"),
    results: document.getElementById("view-results"),
  };

  const form = document.getElementById("prefs-form");
  const submitBtn = document.getElementById("submit-btn");
  const buttonLabel = document.getElementById("button-label");
  const buttonIcon = document.getElementById("button-icon");
  const formAlert = document.getElementById("form-alert");
  const formError = document.getElementById("form-error");
  const locationSelect = document.getElementById("location");
  const cuisineInput = document.getElementById("cuisine");
  const cuisinePills = document.getElementById("cuisine-pills");
  const headerLocation = document.getElementById("header-location");

  const loadingCopy = document.getElementById("loading-copy");
  const statusPipeline = document.getElementById("status-pipeline");

  const resultsSuccess = document.getElementById("results-success");
  const resultsEmpty = document.getElementById("results-empty");
  const resultsError = document.getElementById("results-error");
  const resultsList = document.getElementById("results-list");
  const resultsHeading = document.getElementById("results-heading");
  const resultsMetaLine = document.getElementById("results-meta-line");
  const resultsMeta = document.getElementById("results-meta");
  const resultsKicker = document.getElementById("results-kicker");
  const fallbackNote = document.getElementById("fallback-note");
  const emptyMessage = document.getElementById("empty-message");
  const errorMessage = document.getElementById("error-message");
  const detailPanel = document.getElementById("detail-panel");
  const editPrefsBtn = document.getElementById("edit-prefs-btn");
  const retryBtn = document.getElementById("retry-btn");

  const DEFAULT_LOCALITY = "Indiranagar";
  const FEATURED_CUISINES = [
    "south indian",
    "north indian",
    "italian",
    "chinese",
    "cafe",
    "fast food",
  ];

  let requestSeq = 0;
  let activeController = null;
  let lastPrefs = null;
  let lastPayload = null;
  let pipelineTimer = null;

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function titleCase(value) {
    return String(value)
      .split(" ")
      .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : part))
      .join(" ");
  }

  function setActiveNav(name) {
    document.querySelectorAll("[data-nav]").forEach((el) => {
      if (!el.classList.contains("nav-pill")) return;
      el.classList.toggle("is-active", el.getAttribute("data-nav") === name);
    });
  }

  function currentHash() {
    return (window.location.hash || "#home").replace("#", "") || "home";
  }

  function showView(name) {
    Object.entries(views).forEach(([key, el]) => {
      if (!el) return;
      const active = key === name;
      el.hidden = !active;
      el.classList.toggle("is-active", active);
    });
    setActiveNav(name === "loading" || name === "results" ? "find" : name);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function navigate(name) {
    if (name === "how") {
      if (currentHash() !== "how") {
        window.location.hash = "how";
        return;
      }
      showView("home");
      requestAnimationFrame(() => {
        document.getElementById("how")?.scrollIntoView({ behavior: "smooth" });
      });
      setActiveNav("how");
      return;
    }

    // Always show the target view. Setting the same hash does not fire hashchange.
    showView(name);
    if (currentHash() !== name) {
      window.location.hash = name;
    }
  }

  function setFormError(message) {
    if (!message) {
      formAlert.hidden = true;
      formError.textContent = "";
      return;
    }
    formAlert.hidden = false;
    formError.textContent = message;
  }

  function setSubmitting(isSubmitting) {
    submitBtn.disabled = isSubmitting;
    buttonLabel.textContent = isSubmitting
      ? "Finding recommendations..."
      : "Get recommendations";
    buttonIcon.textContent = isSubmitting ? "hourglass_top" : "arrow_forward";
  }

  function budgetLabel(budget) {
    if (budget === "low") return "Low budget";
    if (budget === "high") return "High budget";
    return "Medium budget";
  }

  function collectPrefs() {
    const location = locationSelect.value.trim();
    const budget = form.budget.value;
    const cuisine = cuisineInput.value.trim();
    const minRating = Number(
      form.querySelector('input[name="min_rating"]:checked')?.value ?? 4
    );
    const topK = Number(
      form.querySelector('input[name="top_k"]:checked')?.value ?? 5
    );
    const extras = [...form.querySelectorAll('input[name="tags"]:checked')].map(
      (el) => el.value
    );

    if (!location) {
      throw new Error("Please pick a neighborhood or location to continue.");
    }
    if (!budget) {
      throw new Error("Please choose a budget.");
    }

    const body = {
      location,
      budget,
      min_rating: minRating,
      top_k: topK,
      extras,
    };
    if (cuisine) {
      body.cuisine = cuisine;
    }
    return body;
  }

  function formatRating(rating) {
    if (rating === null || rating === undefined || rating === "") {
      return "Unrated";
    }
    return `${escapeHtml(rating)}`;
  }

  function resetPipeline() {
    if (!statusPipeline) return;
    const steps = statusPipeline.querySelectorAll(".pipeline-step");
    steps.forEach((step, index) => {
      step.classList.remove("is-done", "is-active", "is-queued");
      if (index === 0) step.classList.add("is-done");
      else if (index === 1) step.classList.add("is-active");
      else step.classList.add("is-queued");
    });
    const states = statusPipeline.querySelectorAll(".step-state");
    if (states[0]) states[0].textContent = "Completed";
    if (states[1]) states[1].textContent = "Active";
    if (states[2]) states[2].textContent = "Queued";
  }

  function advancePipeline() {
    if (!statusPipeline) return;
    const steps = statusPipeline.querySelectorAll(".pipeline-step");
    if (steps[1]) {
      steps[1].classList.remove("is-active");
      steps[1].classList.add("is-done");
      const state = steps[1].querySelector(".step-state");
      if (state) state.textContent = "Completed";
    }
    if (steps[2]) {
      steps[2].classList.remove("is-queued");
      steps[2].classList.add("is-active");
      const state = steps[2].querySelector(".step-state");
      if (state) state.textContent = "Finalizing";
    }
  }

  function renderDetail(item, location) {
    detailPanel.hidden = false;
    document.getElementById("detail-rank").textContent = `#${item.rank}`;
    document.getElementById("detail-title").textContent = item.name || "";
    document.getElementById("detail-subtitle").textContent = location || "";
    document.getElementById("detail-explanation").textContent =
      item.explanation || "No explanation available.";
    document.getElementById("detail-cuisine").textContent = item.cuisine || "—";
    document.getElementById("detail-cost").textContent =
      item.estimated_cost || "—";
    document.getElementById("detail-rating").textContent =
      item.rating == null ? "Unrated" : `${item.rating}★`;
    document.getElementById("detail-location").textContent = location || "—";
  }

  function renderResults(payload, prefs) {
    const recs = payload.recommendations || [];
    resultsSuccess.hidden = true;
    resultsEmpty.hidden = true;
    resultsError.hidden = true;
    fallbackNote.hidden = !payload.used_fallback;

    const cuisineBit = prefs.cuisine ? titleCase(prefs.cuisine) : "Any cuisine";
    resultsKicker.textContent = `Live match · ${prefs.location}`;
    resultsMetaLine.textContent = [
      prefs.location,
      budgetLabel(prefs.budget),
      cuisineBit,
      prefs.min_rating > 0 ? `${prefs.min_rating}+ ★` : "Any rating",
    ].join(" · ");

    if (!recs.length) {
      emptyMessage.textContent =
        payload.message ||
        "No restaurants matched. Try a broader location, another budget, or a lower minimum rating.";
      resultsEmpty.hidden = false;
      resultsHeading.textContent = "No matches yet";
      return;
    }

    resultsHeading.textContent = `${recs.length} place${
      recs.length === 1 ? "" : "s"
    } that match your taste`;
    resultsMeta.textContent = [
      payload.matched_count != null ? `${payload.matched_count} matched` : null,
      payload.candidate_count != null
        ? `${payload.candidate_count} shortlisted`
        : null,
      payload.model ? `model ${payload.model}` : null,
      payload.request_id ? `request ${payload.request_id.slice(0, 8)}` : null,
    ]
      .filter(Boolean)
      .join(" · ");

    resultsList.innerHTML = recs
      .map((item, index) => {
        const delay = Math.min(index * 40, 240);
        const best = index === 0;
        return `
          <li>
            <article
              class="result-card${best ? " is-selected" : ""}"
              style="animation-delay:${delay}ms"
              data-index="${index}"
              tabindex="0"
              role="button"
              aria-label="View details for ${escapeHtml(item.name)}"
            >
              <div class="result-card-top">
                <span class="rank-badge${best ? " best" : ""}">
                  ${best ? "#1 Best Match" : `#${escapeHtml(item.rank)}`}
                </span>
              </div>
              <h3>${escapeHtml(item.name)}</h3>
              <p class="result-facts">
                ${escapeHtml(item.cuisine || "—")}
                · ${escapeHtml(item.estimated_cost || "—")} budget
              </p>
              <div class="result-rating">
                <span class="material-symbols-outlined filled">star</span>
                ${formatRating(item.rating)}
              </div>
              <div class="why-box">
                <span class="material-symbols-outlined filled">auto_awesome</span>
                <div>
                  <strong>Why this fits</strong>
                  <p>${escapeHtml(item.explanation || "")}</p>
                </div>
              </div>
            </article>
          </li>
        `;
      })
      .join("");

    resultsSuccess.hidden = false;
    renderDetail(recs[0], prefs.location);

    resultsList.querySelectorAll(".result-card").forEach((card) => {
      const activate = () => {
        resultsList
          .querySelectorAll(".result-card")
          .forEach((el) => el.classList.remove("is-selected"));
        card.classList.add("is-selected");
        const idx = Number(card.getAttribute("data-index"));
        renderDetail(recs[idx], prefs.location);
      };
      card.addEventListener("click", activate);
      card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          activate();
        }
      });
    });
  }

  function showResultsError(message) {
    resultsSuccess.hidden = true;
    resultsEmpty.hidden = true;
    resultsError.hidden = false;
    errorMessage.textContent = message;
    resultsHeading.textContent = "Something went wrong";
    resultsMetaLine.textContent = "";
    fallbackNote.hidden = true;
  }

  function fillLocationSelect(items) {
    const localities = items.filter((item) => {
      const lower = String(item).trim().toLowerCase();
      return lower && lower !== "bangalore" && lower !== "bengaluru" && lower !== "blr";
    });
    const selected = localities.includes(DEFAULT_LOCALITY)
      ? DEFAULT_LOCALITY
      : localities[0] || "";
    const options = [`<option value="">Select a Bangalore locality</option>`];
    for (const item of localities) {
      const isSelected = item === selected ? " selected" : "";
      options.push(
        `<option value="${escapeHtml(item)}"${isSelected}>${escapeHtml(item)}</option>`
      );
    }
    locationSelect.innerHTML = options.join("");
    if (selected) {
      locationSelect.value = selected;
      headerLocation.innerHTML = `
        <span class="material-symbols-outlined">location_on</span>
        <span>Bengaluru / ${escapeHtml(selected)}</span>
      `;
    }
  }

  function renderCuisinePills(items) {
    const lowerItems = items.map((item) => String(item).toLowerCase());
    const picks = FEATURED_CUISINES.filter((c) => lowerItems.includes(c));
    const extras = lowerItems
      .filter((c) => !FEATURED_CUISINES.includes(c))
      .slice(0, 4);
    const cuisines = [...picks, ...extras];

    const buttons = [
      `<button type="button" class="pill is-active" data-cuisine="">Any Cuisine</button>`,
      ...cuisines.map(
        (c) =>
          `<button type="button" class="pill" data-cuisine="${escapeHtml(c)}">${escapeHtml(
            titleCase(c)
          )}</button>`
      ),
    ];
    cuisinePills.innerHTML = buttons.join("");
    cuisineInput.value = "";
  }

  function onCuisinePillClick(event) {
    const button = event.target.closest("[data-cuisine]");
    if (!button) return;
    const cuisine = button.getAttribute("data-cuisine") || "";
    cuisinePills.querySelectorAll(".pill").forEach((pill) => {
      pill.classList.toggle("is-active", pill === button);
    });
    cuisineInput.value = cuisine;
  }

  async function loadMeta() {
    try {
      const [cuisinesRes, locationsRes] = await Promise.all([
        fetch("/meta/cuisines"),
        fetch("/meta/locations"),
      ]);

      if (locationsRes.ok) {
        const data = await locationsRes.json();
        fillLocationSelect(data.items || []);
      }

      if (cuisinesRes.ok) {
        const data = await cuisinesRes.json();
        renderCuisinePills(data.items || []);
      }
    } catch {
      // Meta helpers are optional; form still works with defaults.
    }
  }

  async function runRecommend(prefs) {
    if (activeController) {
      activeController.abort();
    }
    const controller = new AbortController();
    activeController = controller;
    const seq = ++requestSeq;
    lastPrefs = prefs;

    navigate("loading");
    setSubmitting(true);
    resetPipeline();
    clearTimeout(pipelineTimer);
    pipelineTimer = setTimeout(advancePipeline, 1800);

    loadingCopy.innerHTML = `Looking for spots in <strong>${escapeHtml(
      prefs.location
    )}</strong> matching <strong>${escapeHtml(
      budgetLabel(prefs.budget)
    )}</strong>${
      prefs.cuisine
        ? ` and <strong>${escapeHtml(titleCase(prefs.cuisine))}</strong>`
        : ""
    }.`;

    try {
      const response = await fetch("/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(prefs),
        signal: controller.signal,
      });

      if (seq !== requestSeq) return;

      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }

      navigate("results");

      if (!response.ok) {
        const detail =
          (payload && (payload.detail || payload.message)) ||
          `Request failed (${response.status}).`;
        const readable = Array.isArray(detail)
          ? detail.map((d) => d.msg || JSON.stringify(d)).join(" ")
          : String(detail);
        showResultsError(readable);
        return;
      }

      lastPayload = payload;
      renderResults(payload, prefs);
    } catch (err) {
      if (err.name === "AbortError") return;
      if (seq !== requestSeq) return;
      navigate("results");
      showResultsError(
        "Could not reach the recommendation service. Is the API server running?"
      );
    } finally {
      if (seq === requestSeq) {
        setSubmitting(false);
        activeController = null;
      }
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    setFormError("");
    let body;
    try {
      body = collectPrefs();
    } catch (err) {
      setFormError(err.message || "Please check the form.");
      return;
    }
    runRecommend(body);
  }

  function routeFromHash() {
    const hash = currentHash();
    if (hash === "how") {
      showView("home");
      requestAnimationFrame(() => {
        document.getElementById("how")?.scrollIntoView({ behavior: "smooth" });
      });
      setActiveNav("how");
      return;
    }
    if (hash === "find" || hash === "loading") {
      // Keep form visible if a request is mid-flight only for loading hash.
      if (hash === "loading" && activeController) {
        showView("loading");
        return;
      }
      showView("find");
      return;
    }
    if (hash === "results" && lastPrefs) {
      showView("results");
      if (lastPayload) {
        renderResults(lastPayload, lastPrefs);
      }
      return;
    }
    showView("home");
  }

  document.querySelectorAll("[data-nav]").forEach((el) => {
    el.addEventListener("click", (event) => {
      const target = el.getAttribute("data-nav");
      if (!target) return;
      event.preventDefault();
      navigate(target);
    });
  });

  locationSelect.addEventListener("change", () => {
    const value = locationSelect.value;
    if (!value) return;
    headerLocation.innerHTML = `
      <span class="material-symbols-outlined">location_on</span>
      <span>Bengaluru / ${escapeHtml(value)}</span>
    `;
  });

  cuisinePills.addEventListener("click", onCuisinePillClick);
  form.addEventListener("submit", onSubmit);
  editPrefsBtn.addEventListener("click", () => {
    navigate("find");
  });
  retryBtn.addEventListener("click", () => {
    if (lastPrefs) {
      runRecommend(lastPrefs);
      return;
    }
    navigate("find");
  });

  window.addEventListener("hashchange", routeFromHash);
  routeFromHash();
  loadMeta();
})();

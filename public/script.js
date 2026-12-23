const $ = (id) => document.getElementById(id);
const input = $("q"), stateSelect = $("state"), statusSelect = $("status");

let page = 1;
let request = null;   // the request in progress, so a newer one can cancel it
let typingTimer = null;

// Build an element. Text is always inserted as text, never as HTML.
function el(tag, className, ...children) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.append(...children);
    return node;
}

function button(label, className, onClick) {
    const node = el("button", className, label);
    node.type = "button";
    node.addEventListener("click", onClick);
    return node;
}

async function getJSON(url, signal) {
    const response = await fetch(url, { signal });
    if (!response.ok) throw new Error(`Request failed: ${response.status}`);
    return response.json();
}

const formatDate = (iso) =>
    new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB",
        { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

function formatRupees(amount) {
    const [unit, size] = amount >= 1e7 ? ["crore", 1e7] : ["lakh", 1e5];
    return `₹${(amount / size).toLocaleString("en-IN", { maximumFractionDigits: 2 })} ${unit}`;
}

function numberParts(number) {
    const parts = number.match(/^([A-Z])(\d{5})([A-Z]{2})(\d{4})([A-Z]{3})(\d{6})$/);
    if (!parts) return el("span", "number", number);
    // No real spaces are added, so selecting and copying gives the plain number.
    const [, listing, industry, ...rest] = parts;
    return el("span", "number", ...[listing + industry, ...rest].map((p) => el("span", "", p)));
}

function copyButton(number) {
    const node = button("Copy number", "copy", async () => {
        try {
            await navigator.clipboard.writeText(number);
            node.textContent = "Copied";
        } catch {
            node.textContent = "Select the number to copy it";
        }
        setTimeout(() => (node.textContent = "Copy number"), 2000);
    });
    node.setAttribute("aria-label", `Copy company number ${number}`);
    return node;
}

function companyRow(c) {
    const statusClass = "status status-" + c.status.toLowerCase().replaceAll(" ", "-");
    const row = el("li", "company",
        el("div", "company-head", el("h3", "", c.name), el("span", statusClass, c.status)));

    if (c.old_name) {
        const matched = c.matched_on === "old_name" ? " is-match" : "";
        row.append(el("p", "old-name" + matched, `Formerly ${c.old_name}`));
    }
    row.append(el("div", "number-row", numberParts(c.company_number), copyButton(c.company_number)));
    if (c.same_name_count > 1) {
        row.append(el("p", "same-name",
            `${c.same_name_count} companies share this name. Check the number.`));
    }

    const facts = [
        ["State", c.state],
        ["Incorporated", formatDate(c.incorporated)],
        ["Paid-up capital", formatRupees(c.paid_up_capital_inr)],
    ];
    row.append(el("dl", "", ...facts.map(([term, value]) =>
        el("div", "", el("dt", "", term), el("dd", "", value)))));
    return row;
}

function showNotice(...children) {
    $("notice").replaceChildren(...children);
    $("notice").hidden = false;
}

function updateControls() {
    $("clear").hidden = !input.value;
    $("limit-note").hidden = input.value.length < input.maxLength;
    $("reset").hidden = !stateSelect.value && !statusSelect.value;
    $("examples").hidden = Boolean(input.value);
    for (const select of [stateSelect, statusSelect]) {
        select.classList.toggle("is-set", Boolean(select.value));
    }
}

// Keep the search in the address bar so it can be bookmarked or shared.
function searchParams() {
    const params = new URLSearchParams();
    if (input.value.trim()) params.set("q", input.value.trim());
    if (stateSelect.value) params.set("state", stateSelect.value);
    if (statusSelect.value) params.set("status", statusSelect.value);
    return params;
}

function summaryText(data) {
    const count = data.total.toLocaleString("en-IN");
    if (data.kind === "no_words") return "Nothing to search for";
    if (data.kind !== "ok") return "Keep typing";
    if (!data.total) return "No matches";
    if (!data.query) return `${count} ${data.total === 1 ? "company" : "companies"}, A to Z`;
    return `${count} ${data.total === 1 ? "match" : "matches"} for “${data.query}”`;
}

function showData(data) {
    if (data.page === 1) $("results").replaceChildren();
    $("results").append(...data.results.map(companyRow));
    $("summary").textContent = summaryText(data);
    $("more").hidden = !data.has_more;

    const hidden = data.query ? data.hidden_by_filters : 0;
    $("hidden-note").hidden = !(hidden && data.total);
    $("hidden-note").textContent =
        `${hidden} more ${hidden === 1 ? "match is" : "matches are"} outside these filters.`;

    if (data.total) return;

    if (data.kind !== "ok") {
        showNotice(el("p", "", data.message));
    } else if (stateSelect.value || statusSelect.value) {
        showNotice(
            el("p", "", hidden
                ? `${hidden} ${hidden === 1 ? "match is" : "matches are"} hidden by your filters.`
                : "Nothing matches this search with these filters."),
            button("Clear filters", "button", clearFilters));
    } else {
        showNotice(
            el("p", "", "No company matches this search. Try one of these:"),
            el("ul", "",
                el("li", "", "Check the spelling."),
                el("li", "", "Use fewer words, such as only the first part of the name."),
                el("li", "", "Try an old name or the company number.")),
            button("Clear search", "button", clearSearch));
    }
}

async function runSearch(nextPage = 1) {
    clearTimeout(typingTimer);
    request?.abort();
    request = new AbortController();
    const { signal } = request;

    const params = searchParams();
    history.replaceState(null, "", params.size ? `?${params}` : location.pathname);
    params.set("page", nextPage);

    $("notice").hidden = true;
    if (nextPage === 1) $("more").hidden = true;
    $("more").disabled = true;
    // Only mention loading if the answer is slow, to avoid flicker.
    const slow = setTimeout(() => {
        if (nextPage === 1) {
            $("summary").textContent = "Searching…";
            $("results").classList.add("is-stale");
        } else {
            $("more").textContent = "Loading…";
        }
    }, 400);

    try {
        const data = await getJSON(`api/companies?${params}`, signal);
        page = nextPage;
        showData(data);
    } catch (error) {
        if (signal.aborted) return;
        if (nextPage === 1) {
            $("results").replaceChildren();
            $("hidden-note").hidden = true;
            $("more").hidden = true;
            $("summary").textContent = "Search is unavailable";
        }
        showNotice(
            el("p", "", "The companies could not be loaded. Check your connection and try again."),
            button("Try again", "button", async () => {
                await loadFilters();
                updateControls();
                runSearch(nextPage);
            }));
    } finally {
        clearTimeout(slow);
        if (!signal.aborted) {
            $("results").classList.remove("is-stale");
            $("more").disabled = false;
            $("more").textContent = "Show more";
        }
    }
}

function clearSearch() {
    input.value = "";
    updateControls();
    runSearch();
    input.focus();
}

function clearFilters() {
    stateSelect.value = statusSelect.value = "";
    updateControls();
    runSearch();
}

// Fill the dropdowns, keeping whatever is already selected.
let filtersLoaded = false;

async function loadFilters() {
    if (filtersLoaded) return;
    try {
        const data = await getJSON("api/filters");
        for (const [select, values] of [[stateSelect, data.states], [statusSelect, data.statuses]]) {
            const chosen = select.value.toLowerCase();
            select.replaceChildren(select.options[0], ...values.map((v) => new Option(v)));
            select.value = values.find((v) => v.toLowerCase() === chosen) ?? "";
        }
        filtersLoaded = true;
    } catch {
        // The search request shows the error and the "Try again" button.
    }
}

input.addEventListener("input", () => {
    updateControls();
    request?.abort();   // results for the old text are no longer wanted
    $("more").hidden = true;  // it belongs to the old results
    clearTimeout(typingTimer);
    typingTimer = setTimeout(runSearch, 250);
});
$("search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch();
    input.blur();       // closes the keyboard on phones
});
stateSelect.addEventListener("change", () => { updateControls(); runSearch(); });
statusSelect.addEventListener("change", () => { updateControls(); runSearch(); });
$("clear").addEventListener("click", clearSearch);
$("reset").addEventListener("click", clearFilters);
$("more").addEventListener("click", () => runSearch(page + 1));
$("examples").addEventListener("click", (event) => {
    if (!event.target.matches("button")) return;
    input.value = event.target.textContent;
    updateControls();
    runSearch();
});

async function start() {
    const params = new URLSearchParams(location.search);
    input.value = (params.get("q") || "").slice(0, input.maxLength);
    // Select the filters from the link now, so they survive if loading fails.
    for (const [select, name] of [[stateSelect, "state"], [statusSelect, "status"]]) {
        const wanted = params.get(name);
        if (wanted) {
            select.add(new Option(wanted));
            select.value = wanted;
        }
    }
    await loadFilters();
    updateControls();
    runSearch();
}

start();
const editor = document.querySelector("#sql-editor");
const runButton = document.querySelector("#run-query");
const clearButton = document.querySelector("#clear-query");
const errorBox = document.querySelector("#sql-error");
const status = document.querySelector("#query-status");
const emptyState = document.querySelector("#results-empty");
const resultsWrap = document.querySelector("#results-wrap");
const resultsTable = document.querySelector("#results-table");

function setLoading(isLoading) {
  runButton.disabled = isLoading;
  runButton.textContent = isLoading ? "Running..." : "Run query";
}

function renderResults(result) {
  const head = resultsTable.querySelector("thead");
  const body = resultsTable.querySelector("tbody");
  head.replaceChildren();
  body.replaceChildren();

  const headerRow = document.createElement("tr");
  result.columns.forEach((column) => {
    const cell = document.createElement("th");
    cell.textContent = column;
    headerRow.appendChild(cell);
  });
  head.appendChild(headerRow);

  result.rows.forEach((row) => {
    const tableRow = document.createElement("tr");
    row.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value === null ? "NULL" : String(value);
      if (value === null) cell.classList.add("null-value");
      tableRow.appendChild(cell);
    });
    body.appendChild(tableRow);
  });

  emptyState.hidden = result.rows.length > 0;
  if (!result.rows.length) {
    emptyState.textContent = "The query completed with no matching rows.";
  }
  resultsWrap.hidden = result.rows.length === 0;
  const suffix = result.truncated ? " (first 500 shown)" : "";
  status.textContent = `${result.row_count} rows${suffix} · ${result.elapsed_ms} ms`;
}

async function runQuery() {
  errorBox.hidden = true;
  setLoading(true);
  status.textContent = "Query running...";
  try {
    const response = await fetch(window.SQL_WORKBENCH_CONFIG.queryUrl, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({query: editor.value}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The query could not be run.");
    renderResults(result);
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
    status.textContent = "Query failed.";
  } finally {
    setLoading(false);
  }
}

runButton.addEventListener("click", runQuery);
clearButton.addEventListener("click", () => {
  editor.value = "";
  editor.focus();
});

editor.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    runQuery();
  }
});

document.querySelectorAll(".catalog-preview").forEach((button) => {
  button.addEventListener("click", () => {
    editor.value = `SELECT *\nFROM ${button.dataset.table}\nLIMIT 50;`;
    runQuery();
  });
});

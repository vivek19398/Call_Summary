const form = document.querySelector("#summary-form");
const transcript = document.querySelector("#transcript");
const fileInput = document.querySelector("#file");
const fileName = document.querySelector("#file-name");
const sampleSelect = document.querySelector("#sample-select");
const submitButton = document.querySelector("#submit-button");
const copyButton = document.querySelector("#copy-button");
const summary = document.querySelector("#summary");
const emptyState = document.querySelector("#empty-state");
const errorBox = document.querySelector("#error");
const count = document.querySelector("#count");
const metrics = document.querySelector("#metrics");
const callId = document.querySelector("#call-id");
const participantCount = document.querySelector("#participant-count");
const topicCount = document.querySelector("#topic-count");
const findingCount = document.querySelector("#finding-count");
const piiCount = document.querySelector("#pii-count");
const productOwnerLink = document.querySelector("#product-owner-link");
const actionItems = document.querySelector("#action-items");
const actionItemsList = document.querySelector("#action-items-list");
const evaluationPanel = document.querySelector("#evaluation-panel");
const evaluationScore = document.querySelector("#evaluation-score");
const evaluationVerdict = document.querySelector("#evaluation-verdict");
const evaluationModels = document.querySelector("#evaluation-models");
const evaluationCriteria = document.querySelector("#evaluation-criteria");
const evaluationIssues = document.querySelector("#evaluation-issues");
const evaluationRecommendations = document.querySelector("#evaluation-recommendations");
const chatPanel = document.querySelector("#chat-panel");
const chatForm = document.querySelector("#chat-form");
const chatQuestion = document.querySelector("#chat-question");
const chatSubmit = document.querySelector("#chat-submit");
const chatMessages = document.querySelector("#chat-messages");
let activeCallId = "";

fileInput.addEventListener("change", () => {
  fileName.textContent = fileInput.files[0]?.name || "No file selected";
});

sampleSelect.addEventListener("change", async () => {
  if (!sampleSelect.value) return;

  clearError();
  try {
    const response = await fetch(`/samples/${encodeURIComponent(sampleSelect.value)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load the sample.");
    transcript.value = data.transcript;
    fileInput.value = "";
    fileName.textContent = "No file selected";
    transcript.focus();
  } catch (error) {
    showError(error.message);
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();
  setLoading(true);

  try {
    const response = await fetch("/summarize", {
      method: "POST",
      body: new FormData(form),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not generate the summary.");

    summary.textContent = data.summary;
    summary.hidden = false;
    emptyState.hidden = true;
    actionItemsList.replaceChildren();
    for (const item of data.action_items) {
      const listItem = document.createElement("li");
      listItem.textContent = item;
      actionItemsList.appendChild(listItem);
    }
    actionItems.hidden = data.action_items.length === 0;
    renderEvaluation(data);
    count.textContent = `${data.character_count.toLocaleString()} / 1,500`;
    participantCount.textContent = data.metrics.participants;
    topicCount.textContent = data.metrics.topics;
    findingCount.textContent = data.metrics.findings;
    piiCount.textContent = data.metrics.protected_pii;
    metrics.hidden = false;
    callId.textContent = `Call ID: ${data.call_id}`;
    callId.hidden = false;
    activeCallId = data.call_id;
    chatPanel.hidden = false;
    if (data.product_owner_url) {
      productOwnerLink.href = data.product_owner_url;
      productOwnerLink.hidden = false;
    }
    copyButton.disabled = false;
  } catch (error) {
    showError(error.message);
  } finally {
    setLoading(false);
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = chatQuestion.value.trim();
  if (!question || !activeCallId) return;

  appendChatMessage(question, "user");
  chatQuestion.value = "";
  chatSubmit.disabled = true;
  chatSubmit.textContent = "Thinking...";

  try {
    const response = await fetch(`/api/calls/${encodeURIComponent(activeCallId)}/chat`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not answer the question.");
    appendChatMessage(data.answer, "assistant");
  } catch (error) {
    appendChatMessage(error.message, "guardrail");
  } finally {
    chatSubmit.disabled = false;
    chatSubmit.textContent = "Ask";
    chatQuestion.focus();
  }
});

copyButton.addEventListener("click", async () => {
  await navigator.clipboard.writeText(summary.textContent);
  copyButton.textContent = "Copied";
  window.setTimeout(() => {
    copyButton.textContent = "Copy";
  }, 1400);
});

function setLoading(isLoading) {
  submitButton.disabled = isLoading;
  submitButton.textContent = isLoading ? "Processing layers..." : "Process call";
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.hidden = true;
  errorBox.textContent = "";
}

function appendChatMessage(text, kind) {
  const message = document.createElement("div");
  message.className = `chat-message ${kind}`;
  message.textContent = text;
  chatMessages.appendChild(message);
  message.scrollIntoView({behavior: "smooth", block: "nearest"});
}

function renderEvaluation(data) {
  const evaluation = data.evaluation;
  evaluationScore.textContent = evaluation.overall_score;
  evaluationVerdict.textContent = evaluation.verdict;
  evaluationVerdict.className = `evaluation-verdict ${evaluation.verdict}`;
  evaluationModels.textContent =
    `Generated by ${data.generation_model} · Evaluated by ${data.evaluator_model} · ` +
    `${evaluation.profile_label} profile · ${evaluation.confidence}% confidence`;

  evaluationCriteria.replaceChildren();
  for (const [name, item] of Object.entries(evaluation.criteria)) {
    const card = document.createElement("div");
    const label = document.createElement("span");
    const score = document.createElement("strong");
    const reason = document.createElement("small");
    label.textContent = name.replaceAll("_", " ");
    score.textContent = item.score;
    reason.textContent = item.reason || "No evaluator note.";
    card.append(label, score, reason);
    evaluationCriteria.appendChild(card);
  }

  renderList(evaluationIssues, evaluation.issues, "No material issues identified.");
  renderList(
    evaluationRecommendations,
    evaluation.recommended_improvements,
    "No changes recommended.",
  );
  evaluationPanel.hidden = false;
}

function renderList(container, items, emptyMessage) {
  container.replaceChildren();
  const values = items.length ? items : [emptyMessage];
  for (const value of values) {
    const item = document.createElement("li");
    item.textContent = value;
    container.appendChild(item);
  }
}

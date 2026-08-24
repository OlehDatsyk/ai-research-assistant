/**
 * app.js
 * ======
 * Vanilla JS frontend for the AI Research Assistant. No build step
 * required - this file is loaded directly by the Jinja2 templates and
 * talks to the FastAPI backend defined in routers/*.py.
 *
 * The file is organized into small modules (Api, Toast, ChatPage,
 * ResearchPage, DashboardPage, ReportPage) and self-initializes based on
 * which DOM elements are present on the current page.
 */

(function () {
  "use strict";

  // ------------------------------------------------------------------
  // API client
  // ------------------------------------------------------------------

  const Api = {
    async get(url) {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`GET ${url} failed: ${res.status}`);
      return res.json();
    },
    async post(url, body) {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      });
      if (!res.ok) throw new Error(`POST ${url} failed: ${res.status}`);
      return res.json();
    },
    async patch(url, body) {
      const res = await fetch(url, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      });
      if (!res.ok) throw new Error(`PATCH ${url} failed: ${res.status}`);
      return res.json();
    },
    async del(url) {
      const res = await fetch(url, { method: "DELETE" });
      if (!res.ok && res.status !== 204)
        throw new Error(`DELETE ${url} failed: ${res.status}`);
    },
    /**
     * Consume a text/event-stream POST endpoint, invoking `onEvent(eventName, data)`
     * for each SSE frame received.
     */
    async postStream(url, body, onEvent) {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      });
      if (!res.ok || !res.body)
        throw new Error(`POST ${url} failed: ${res.status}`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let frameEnd;
        while ((frameEnd = buffer.indexOf("\n\n")) !== -1) {
          const frame = buffer.slice(0, frameEnd);
          buffer = buffer.slice(frameEnd + 2);
          const lines = frame.split("\n");
          let eventName = "message";
          let data = "";
          for (const line of lines) {
            if (line.startsWith("event:")) eventName = line.slice(6).trim();
            if (line.startsWith("data:")) data += line.slice(5).trim();
          }
          try {
            onEvent(eventName, data ? JSON.parse(data) : {});
          } catch (e) {
            onEvent(eventName, {});
          }
        }
      }
    },
  };

  // ------------------------------------------------------------------
  // Toast notifications
  // ------------------------------------------------------------------

  const Toast = {
    show(message, timeout = 2600) {
      const el = document.getElementById("toast");
      if (!el) return;
      el.textContent = message;
      el.classList.add("show");
      clearTimeout(el._timer);
      el._timer = setTimeout(() => el.classList.remove("show"), timeout);
    },
  };

  // ------------------------------------------------------------------
  // Small helpers
  // ------------------------------------------------------------------

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  function renderInlineMarkdown(text) {
    // Minimal inline markdown (bold/italic/code/links) for chat bubbles.
    let html = escapeHtml(text);
    html = html.replace(
      /```([\s\S]*?)```/g,
      (_, code) => `<pre><code>${code}</code></pre>`,
    );
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    html = html.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener">$1</a>',
    );
    html = html.replace(/\n/g, "<br/>");
    return html;
  }

  function timeAgo(isoString) {
    if (!isoString) return "";
    const then = new Date(isoString + "Z");
    const diffMs = Date.now() - then.getTime();
    const diffMin = Math.round(diffMs / 60000);
    if (diffMin < 1) return "just now";
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.round(diffMin / 60);
    if (diffHr < 24) return `${diffHr}h ago`;
    return `${Math.round(diffHr / 24)}d ago`;
  }

  // ==================================================================
  // Chat + Research page (index.html)
  // ==================================================================

  const ChatPage = {
    conversationId: null,
    pollTimer: null,

    init() {
      const chatLog = document.getElementById("chat-log");
      if (!chatLog) return; // not on this page

      this.chatLog = chatLog;
      this.input = document.getElementById("chat-input");
      this.sendBtn = document.getElementById("send-btn");
      this.emptyState = document.getElementById("chat-empty-state");

      this.sendBtn.addEventListener("click", () => this.sendMessage());
      this.input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          this.sendMessage();
        }
      });
      this.input.addEventListener("input", () => {
        this.input.style.height = "auto";
        this.input.style.height = Math.min(this.input.scrollHeight, 160) + "px";
      });

      document
        .getElementById("new-conversation-btn")
        .addEventListener("click", () => {
          this.conversationId = null;
          this.chatLog.innerHTML = "";
          this.chatLog.appendChild(this.emptyState);
          this.loadConversations();
        });

      document
        .getElementById("start-research-btn")
        .addEventListener("click", () => this.startResearch());

      this.loadConversations();
    },

    async loadConversations() {
      const container = document.getElementById("conversation-list");
      try {
        const conversations = await Api.get("/api/memory/conversations");
        if (!conversations.length) {
          container.innerHTML =
            '<div class="empty-state text-sm">No conversations yet.</div>';
          return;
        }
        container.innerHTML = "";
        conversations.forEach((c) => {
          const a = document.createElement("a");
          a.href = "#";
          a.className =
            "list-item" + (c.id === this.conversationId ? " active" : "");
          a.innerHTML = `<div class="list-item__title">${escapeHtml(c.title)}</div>
                          <div class="list-item__meta">${c.message_count} messages · ${timeAgo(c.updated_at)}</div>`;
          a.addEventListener("click", (e) => {
            e.preventDefault();
            this.openConversation(c.id);
          });
          container.appendChild(a);
        });
      } catch (e) {
        container.innerHTML =
          '<div class="empty-state text-sm">Could not load conversations.</div>';
      }
    },

    async openConversation(id) {
      this.conversationId = id;
      const detail = await Api.get(`/api/memory/conversations/${id}`);
      this.chatLog.innerHTML = "";
      detail.messages.forEach((m) => this.renderMessage(m.role, m.content, []));
      this.loadConversations();
    },

    renderMessage(role, content, toolCalls) {
      if (this.emptyState && this.emptyState.parentNode)
        this.emptyState.remove();
      const wrap = document.createElement("div");
      wrap.className = `msg ${role === "user" ? "user" : "assistant"}`;
      const toolsHtml =
        toolCalls && toolCalls.length
          ? `<div class="msg__tools">${toolCalls.map((t) => `<span class="tool-chip">🔧 ${escapeHtml(t)}</span>`).join("")}</div>`
          : "";
      wrap.innerHTML = `
        <div class="msg__avatar">${role === "user" ? "You" : "AI"}</div>
        <div>
          <div class="msg__bubble">${renderInlineMarkdown(content)}</div>
          ${toolsHtml}
        </div>`;
      this.chatLog.appendChild(wrap);
      this.chatLog.scrollTop = this.chatLog.scrollHeight;
      return wrap.querySelector(".msg__bubble");
    },

    renderTyping() {
      if (this.emptyState && this.emptyState.parentNode)
        this.emptyState.remove();
      const wrap = document.createElement("div");
      wrap.className = "msg assistant";
      wrap.innerHTML = `
        <div class="msg__avatar">AI</div>
        <div class="msg__bubble"><span class="typing-indicator"><span></span><span></span><span></span></span></div>`;
      this.chatLog.appendChild(wrap);
      this.chatLog.scrollTop = this.chatLog.scrollHeight;
      return wrap;
    },

    async sendMessage() {
      const text = this.input.value.trim();
      if (!text) return;
      this.input.value = "";
      this.input.style.height = "auto";
      this.renderMessage("user", text, []);

      const typingEl = this.renderTyping();
      this.sendBtn.disabled = true;

      const toolCalls = [];
      let accumulated = "";

      try {
        await Api.postStream(
          "/api/chat/stream",
          { message: text, conversation_id: this.conversationId },
          (eventName, data) => {
            if (eventName === "start") {
              this.conversationId = data.conversation_id;
            } else if (eventName === "tool_call") {
              toolCalls.push(data.tool);
            } else if (eventName === "token" && data.content) {
              accumulated = data.content; // AgentExecutor emits full output at final step
            } else if (eventName === "error") {
              accumulated = `⚠️ ${data.error || "Something went wrong."}`;
            }
          },
        );
      } catch (e) {
        accumulated =
          "⚠️ Failed to reach the assistant. Check that the server is running and OPENAI_API_KEY is set.";
      }

      typingEl.remove();
      this.renderMessage(
        "assistant",
        accumulated || "(no response)",
        toolCalls,
      );
      this.sendBtn.disabled = false;
      this.loadConversations();
    },

    // ----------------------------------------------------------------
    // Research mode
    // ----------------------------------------------------------------

    async startResearch() {
      const topic = document.getElementById("research-topic").value.trim();
      const depth = document.getElementById("research-depth").value;
      if (!topic) {
        Toast.show("Enter a research topic first.");
        return;
      }

      const btn = document.getElementById("start-research-btn");
      btn.disabled = true;
      btn.textContent = "Starting...";

      try {
        const job = await Api.post("/api/research", { topic, depth });
        document
          .getElementById("research-ledger-container")
          .classList.remove("hidden");
        this.setLedgerStage("planning");
        this.updateStatusBadge("running");
        this.pollResearch(job.id);
        Toast.show("Research started.");
      } catch (e) {
        Toast.show("Failed to start research.");
      } finally {
        btn.disabled = false;
        btn.textContent = "Start research";
      }
    },

    setLedgerStage(stage) {
      const order = [
        "planning",
        "tool_selection_and_execution",
        "reasoning",
        "finalize",
      ];
      const idx = order.indexOf(stage);
      document.querySelectorAll(".ledger__step").forEach((el, i) => {
        el.classList.remove("active", "done");
        if (i < idx) el.classList.add("done");
        if (i === idx) el.classList.add("active");
      });
    },

    updateStatusBadge(status) {
      const badge = document.getElementById("research-status-badge");
      badge.className = `badge ${status}`;
      badge.textContent = status;
    },

    pollResearch(jobId) {
      clearInterval(this.pollTimer);
      // Simulate ledger progress while we wait for the background job,
      // since the workflow itself doesn't push incremental status yet.
      let simulatedStage = 0;
      const stages = [
        "planning",
        "tool_selection_and_execution",
        "reasoning",
        "finalize",
      ];

      this.pollTimer = setInterval(async () => {
        try {
          const result = await Api.get(`/api/research/${jobId}`);
          this.updateStatusBadge(result.status);

          if (result.status === "running" || result.status === "pending") {
            simulatedStage = Math.min(simulatedStage + 1, stages.length - 1);
            this.setLedgerStage(stages[simulatedStage]);
          }

          if (result.status === "completed") {
            clearInterval(this.pollTimer);
            this.setLedgerStage("finalize");
            document
              .querySelectorAll(".ledger__step")
              .forEach((el) => el.classList.add("done"));
            const link = document.getElementById("research-report-link");
            link.href = `/reports/${result.report.id}`;
            link.classList.remove("hidden");
            document.getElementById("ledger-final-detail").textContent =
              "Report ready";
            Toast.show("Research complete!");
          } else if (result.status === "failed") {
            clearInterval(this.pollTimer);
            Toast.show(
              `Research failed: ${result.error_message || "unknown error"}`,
            );
          }
        } catch (e) {
          clearInterval(this.pollTimer);
        }
      }, 2500);
    },
  };

  // ==================================================================
  // Dashboard page (dashboard.html)
  // ==================================================================

  const DashboardPage = {
    init() {
      const container = document.getElementById("dashboard-conversations");
      if (!container) return; // not on this page

      this.loadConversations();
      this.loadReports();
      this.loadJobs();

      document
        .getElementById("search-btn")
        .addEventListener("click", () => this.search());
      document
        .getElementById("search-input")
        .addEventListener("keydown", (e) => {
          if (e.key === "Enter") this.search();
        });
    },

    async loadConversations() {
      const container = document.getElementById("dashboard-conversations");
      const conversations = await Api.get("/api/memory/conversations");
      if (!conversations.length) {
        container.innerHTML =
          '<div class="empty-state text-sm">No conversations yet.</div>';
        return;
      }
      container.innerHTML = "";
      conversations.forEach((c) => {
        const div = document.createElement("div");
        div.className = "card";
        div.innerHTML = `
          <div class="flex justify-between items-center">
            <div>
              <div class="list-item__title">${escapeHtml(c.title)}</div>
              <div class="list-item__meta">${c.message_count} messages · updated ${timeAgo(c.updated_at)}</div>
            </div>
            <div class="flex gap-8">
              <a class="btn btn-sm" href="/">Open</a>
              <button class="btn btn-sm delete-conv">Delete</button>
            </div>
          </div>`;
        div
          .querySelector(".delete-conv")
          .addEventListener("click", async () => {
            await Api.del(`/api/memory/conversations/${c.id}`);
            Toast.show("Conversation deleted.");
            this.loadConversations();
          });
        container.appendChild(div);
      });
    },

    async loadReports() {
      const container = document.getElementById("dashboard-reports");
      const reports = await Api.get("/api/reports");
      if (!reports.length) {
        container.innerHTML =
          '<div class="empty-state text-sm">No reports yet. Start a research job from the Workspace.</div>';
        return;
      }
      container.innerHTML = "";
      reports.forEach((r) => {
        const div = document.createElement("a");
        div.className = "card list-item";
        div.href = `/reports/${r.id}`;
        div.innerHTML = `
          <div class="list-item__title">${escapeHtml(r.topic)}</div>
          <div class="list-item__meta">${timeAgo(r.created_at)}</div>
          <div class="text-sm mt-8 text-muted">${escapeHtml(r.executive_summary).slice(0, 140)}...</div>`;
        container.appendChild(div);
      });
    },

    async loadJobs() {
      const container = document.getElementById("dashboard-jobs");
      const jobs = await Api.get("/api/research");
      if (!jobs.length) {
        container.innerHTML =
          '<div class="empty-state text-sm">No research jobs yet.</div>';
        return;
      }
      container.innerHTML = "";
      jobs.forEach((j) => {
        const div = document.createElement("div");
        div.className = "card flex justify-between items-center";
        div.innerHTML = `
          <div>
            <div class="list-item__title">${escapeHtml(j.topic)}</div>
            <div class="list-item__meta">${j.depth} · ${timeAgo(j.created_at)}</div>
          </div>
          <span class="badge ${j.status}">${j.status}</span>`;
        container.appendChild(div);
      });
    },

    async search() {
      const q = document.getElementById("search-input").value.trim();
      const resultsEl = document.getElementById("search-results");
      if (!q) return;
      resultsEl.innerHTML =
        '<div class="text-sm text-muted">Searching...</div>';
      try {
        const results = await Api.get(
          `/api/memory/search?q=${encodeURIComponent(q)}`,
        );
        if (!results.length) {
          resultsEl.innerHTML =
            '<div class="empty-state text-sm">No matches found.</div>';
          return;
        }
        resultsEl.innerHTML = "";
        results.forEach((r) => {
          const a = document.createElement("a");
          a.href = "/";
          a.className = "list-item";
          a.innerHTML = `<div class="list-item__title">${escapeHtml(r.title)}</div>
                          <div class="text-sm mt-8">${escapeHtml(r.snippet)}</div>
                          <div class="list-item__meta">${r.matched_role} · ${timeAgo(r.created_at)}</div>`;
          resultsEl.appendChild(a);
        });
      } catch (e) {
        resultsEl.innerHTML =
          '<div class="empty-state text-sm">Search failed.</div>';
      }
    },
  };

  // ==================================================================
  // Report page (report.html)
  // ==================================================================

  const ReportPage = {
    async init() {
      const body = document.body;
      const reportId = body.dataset.reportId;
      if (!reportId) return; // not on this page

      const metaEl = document.getElementById("report-meta");
      const contentEl = document.getElementById("report-content");

      try {
        const report = await Api.get(`/api/reports/${reportId}`);
        metaEl.textContent = `Generated ${new Date(report.created_at + "Z").toLocaleString()} · ${report.sources.length} sources`;
        const html = window.marked
          ? window.marked.parse(report.markdown)
          : `<pre>${escapeHtml(report.markdown)}</pre>`;
        contentEl.innerHTML = html;
        document.title = `${report.topic} - Report`;

        ["md", "txt", "json"].forEach((fmt) => {
          const link = document.getElementById(`export-${fmt}`);
          if (link)
            link.href = `/api/reports/${reportId}/export?fmt=${fmt === "md" ? "markdown" : fmt}`;
        });
      } catch (e) {
        contentEl.innerHTML = "<p>Could not load this report.</p>";
      }
    },
  };

  // ------------------------------------------------------------------
  // Init
  // ------------------------------------------------------------------

  document.addEventListener("DOMContentLoaded", () => {
    ChatPage.init();
    DashboardPage.init();
    ReportPage.init();
  });
})();

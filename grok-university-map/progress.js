/*! Deep AI Lab course progress — shared by overview + five maps */
(function (global) {
  "use strict";

  var KEY_DONE = "deepailab_completed_courses";
  var KEY_STAR = "deepailab_bookmarked_courses";
  var listeners = [];

  /** Keep #fragment; drop query/tracking; strip trailing slash; lowercase. */
  function normalizeId(url) {
    if (!url) return "";
    var raw = String(url).trim();
    if (!raw) return "";
    try {
      var a = document.createElement("a");
      a.href = raw;
      var path = (a.pathname || "").replace(/\/+$/, "");
      var host = (a.hostname || "").toLowerCase();
      var proto = (a.protocol || "https:").toLowerCase();
      var hash = a.hash || ""; // includes leading #
      if (hash === "#") hash = "";
      // a.hash keeps fragment; do NOT drop it
      return (proto + "//" + host + path + hash).toLowerCase();
    } catch (e) {
      // Fallback: manual
      var s = raw.toLowerCase();
      var q = s.indexOf("?");
      var h = s.indexOf("#");
      if (q >= 0 && (h < 0 || q < h)) {
        // remove query but keep hash after it if misplaced; standard URLs have ? before #
        if (h < 0) s = s.slice(0, q);
        else s = s.slice(0, q) + s.slice(h);
      }
      s = s.replace(/\/+(?=#|$)/, "");
      return s;
    }
  }

  function readArr(key) {
    try {
      var raw = localStorage.getItem(key);
      if (!raw) return [];
      var v = JSON.parse(raw);
      if (!Array.isArray(v)) return [];
      var out = [];
      var seen = Object.create(null);
      for (var i = 0; i < v.length; i++) {
        var id = normalizeId(v[i]);
        if (!id || seen[id]) continue;
        seen[id] = 1;
        out.push(id);
      }
      return out;
    } catch (e) {
      return [];
    }
  }

  function writeArr(key, arr) {
    localStorage.setItem(key, JSON.stringify(arr));
  }

  function toggleIn(key, url) {
    var id = normalizeId(url);
    if (!id) return { id: "", on: false, list: readArr(key) };
    // Re-read before write to avoid cross-tab overwrite
    var list = readArr(key);
    var idx = list.indexOf(id);
    var on;
    if (idx >= 0) {
      list.splice(idx, 1);
      on = false;
    } else {
      list.push(id);
      on = true;
    }
    writeArr(key, list);
    notify();
    return { id: id, on: on, list: list };
  }

  function has(key, url) {
    var id = normalizeId(url);
    if (!id) return false;
    return readArr(key).indexOf(id) >= 0;
  }

  function notify() {
    var snap = counts();
    for (var i = 0; i < listeners.length; i++) {
      try { listeners[i](snap); } catch (e) {}
    }
  }

  function onChange(fn) {
    if (typeof fn === "function") listeners.push(fn);
    return function off() {
      listeners = listeners.filter(function (x) { return x !== fn; });
    };
  }

  function counts() {
    return {
      completed: readArr(KEY_DONE).length,
      bookmarked: readArr(KEY_STAR).length
    };
  }

  function isCompleted(url) { return has(KEY_DONE, url); }
  function isBookmarked(url) { return has(KEY_STAR, url); }
  function toggleCompleted(url) { return toggleIn(KEY_DONE, url); }
  function toggleBookmarked(url) { return toggleIn(KEY_STAR, url); }
  function getCompleted() { return readArr(KEY_DONE).slice(); }
  function getBookmarked() { return readArr(KEY_STAR).slice(); }

  function mergeImport(payload) {
    var addedDone = 0, addedStar = 0;
    var done = readArr(KEY_DONE);
    var star = readArr(KEY_STAR);
    var seenD = Object.create(null), seenS = Object.create(null);
    done.forEach(function (x) { seenD[x] = 1; });
    star.forEach(function (x) { seenS[x] = 1; });
    (payload.completed || []).forEach(function (u) {
      var id = normalizeId(u);
      if (!id || seenD[id]) return;
      seenD[id] = 1; done.push(id); addedDone++;
    });
    (payload.bookmarked || []).forEach(function (u) {
      var id = normalizeId(u);
      if (!id || seenS[id]) return;
      seenS[id] = 1; star.push(id); addedStar++;
    });
    writeArr(KEY_DONE, done);
    writeArr(KEY_STAR, star);
    notify();
    return { addedCompleted: addedDone, addedBookmarked: addedStar, completed: done.length, bookmarked: star.length };
  }

  function exportPayload() {
    return { completed: getCompleted(), bookmarked: getBookmarked() };
  }

  function toProgressCode(payload) {
    var json = JSON.stringify(payload || exportPayload());
    // btoa needs latin1; use unescape/encodeURIComponent for unicode safety
    return btoa(unescape(encodeURIComponent(json)));
  }

  function fromProgressCode(code) {
    var raw = String(code || "").trim();
    if (!raw) throw new Error("empty");
    var json;
    try {
      json = decodeURIComponent(escape(atob(raw)));
    } catch (e1) {
      // maybe raw JSON
      json = raw;
    }
    var obj = JSON.parse(json);
    if (!obj || typeof obj !== "object") throw new Error("invalid");
    if (!Array.isArray(obj.completed) || !Array.isArray(obj.bookmarked)) throw new Error("missing arrays");
    return { completed: obj.completed, bookmarked: obj.bookmarked };
  }

  // Agent tool learning preset (180). Overview only.
  var AGENT_TOOL_IDS = ["https://learn.grok.com/courses/coding-agents","https://learn.grok.com/courses/getting-started-with-grok-build","https://learn.grok.com/courses/directing-agents","https://learn.grok.com/courses/rules-skills-and-mcps","https://learn.grok.com/courses/ship-code-at-scale-with-grok-bot-and-cursor","https://learn.grok.com/courses/cloud-agents-and-automations-building-a-self-driving-codebase","https://grok.com/guides/bot/best-practices-for-building-team-bots","https://grok.com/guides/bot/grok-bot-for-engineering","https://grok.com/guides/bot/grok-bot-for-mobile-app-development","https://grok.com/guides/bot/how-i-run-multiple-teams-of-grok-bots","https://academy.claude.com/courses/claude-code-101","https://academy.claude.com/courses/claude-code-in-action","https://academy.claude.com/courses/introduction-to-model-context-protocol","https://academy.claude.com/courses/model-context-protocol-advanced-topics","https://academy.claude.com/courses/introduction-to-subagents","https://academy.claude.com/courses/introduction-to-agent-skills","https://academy.claude.com/courses/tool-use-with-the-messages-api","https://antigravity.google/docs/learn/how-agents-work","https://antigravity.google/docs/learn/verification-and-guardrails","https://antigravity.google/docs/learn/choosing-a-surface","https://antigravity.google/docs/learn/extending-antigravity","https://antigravity.google/docs/learn/choosing-an-agent-pattern","https://antigravity.google/docs/learn/working-remotely","https://antigravity.google/docs/learn/permissions-and-unattended-runs","https://antigravity.google/docs/learn/build-3d-browser-world","https://antigravity.google/docs/learn/build-live-bouncing-ball-odds-game","https://antigravity.google/docs/learn/build-3d-pop-out-poster-studio","https://www.skills.google/course_templates/1685","https://www.skills.google/course_templates/1751","https://www.skills.google/course_templates/1832","https://codelabs.developers.google.com/getting-started-google-antigravity","https://codelabs.developers.google.com/getting-started-agy-ide","https://codelabs.developers.google.com/working-remotely-with-google-antigravity","https://codelabs.developers.google.com/building-with-google-antigravity","https://codelabs.developers.google.com/antigravity-cli-hands-on","https://codelabs.developers.google.com/genai-for-dev-antigravity-cli","https://codelabs.developers.google.com/get-started-with-antigravity-on-google-cloud","https://codelabs.developers.google.com/next26/kcc-ops-skill-antigravity","https://codelabs.developers.google.com/antigravity/how-to-create-agent-skills-for-antigravity-cli","https://codelabs.developers.google.com/antigravity/how-to-migrate-from-firebase-studio-to-antigravity","https://codelabs.developers.google.com/sdd-agy-cli","https://codelabs.developers.google.com/serve-open-models-cloud-run-antigravity","https://codelabs.developers.google.com/gemini-match3-golang","https://www.skills.google/focuses/163036","https://www.skills.google/focuses/167205","https://www.skills.google/focuses/132622","https://www.skills.google/focuses/156389","https://www.skills.google/focuses/132619","https://www.skills.google/focuses/167163","https://www.skills.google/course_templates/1769","https://www.skills.google/course_templates/1562","https://www.skills.google/course_templates/1586","https://www.skills.google/course_templates/1772","https://www.skills.google/course_templates/1778","https://www.skills.google/course_templates/1563","https://www.skills.google/course_templates/1596","https://www.skills.google/course_templates/1564","https://www.skills.google/course_templates/1584","https://www.skills.google/course_templates/1771","https://www.skills.google/course_templates/1162","https://www.skills.google/course_templates/1459","https://developers.google.com/program/gear","https://github.com/google-gemini/cookbook/blob/main/examples/agent_module_eu_ai_act_compliance.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/agents_function_calling_barista_bot.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/autonomous_video_production_with_omni_and_agents.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/governed_function_calling_with_pii_and_cost_guardrails.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/pramagent_trust_layer_for_gemini.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/gemini_google_adk_model_guardrails.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/google-adk/getting_started_with_adk.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/langchain/sql_agent_gemini_langchain.ipynb","https://github.com/google-gemini/cookbook/blob/main/examples/weaviate/query-agent-as-a-tool.ipynb","https://github.com/google-gemini/cookbook/blob/main/quickstarts/function_calling.ipynb","https://github.com/google-gemini/cookbook/blob/main/quickstarts/get_started_managed_agents.ipynb","https://github.com/google-gemini/cookbook/blob/main/quickstarts/rest/function_calling_rest.ipynb","https://github.com/google-gemini/cookbook/blob/main/quickstarts/rest/function_calling_config_rest.ipynb","https://microsoft.github.io/generative-ai-for-beginners#/11-integrating-with-function-calling/readme","https://microsoft.github.io/generative-ai-for-beginners#/17-ai-agents/readme","https://microsoft.github.io/ai-agents-for-beginners/00-course-setup","https://microsoft.github.io/ai-agents-for-beginners/01-intro-to-ai-agents","https://microsoft.github.io/ai-agents-for-beginners/02-explore-agentic-frameworks","https://microsoft.github.io/ai-agents-for-beginners/03-agentic-design-patterns","https://microsoft.github.io/ai-agents-for-beginners/04-tool-use","https://microsoft.github.io/ai-agents-for-beginners/05-agentic-rag","https://microsoft.github.io/ai-agents-for-beginners/06-building-trustworthy-agents","https://microsoft.github.io/ai-agents-for-beginners/07-planning-design","https://microsoft.github.io/ai-agents-for-beginners/08-multi-agent","https://microsoft.github.io/ai-agents-for-beginners/09-metacognition","https://microsoft.github.io/ai-agents-for-beginners/10-ai-agents-production","https://microsoft.github.io/ai-agents-for-beginners/11-agentic-protocols","https://microsoft.github.io/ai-agents-for-beginners/12-context-engineering","https://microsoft.github.io/ai-agents-for-beginners/13-agent-memory","https://microsoft.github.io/ai-agents-for-beginners/14-microsoft-agent-framework","https://microsoft.github.io/ai-agents-for-beginners/15-browser-use","https://microsoft.github.io/ai-agents-for-beginners/16-deploying-scalable-agents","https://microsoft.github.io/ai-agents-for-beginners/17-creating-local-ai-agents","https://microsoft.github.io/ai-agents-for-beginners/18-securing-ai-agents","https://github.com/microsoft/mcp-for-beginners/blob/main/00-introduction/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/01-coreconcepts/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/01-coreconcepts/mcp-2026-07-28.md","https://github.com/microsoft/mcp-for-beginners/blob/main/02-security/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/02-security/samples/cimd-dcr-auth/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/01-first-server/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/10-advanced/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/11-simple-auth/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/12-mcp-hosts/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/13-mcp-inspector/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/15-mcp-apps/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/16-foundry-toolbox/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/17-stateless-core/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/18-multi-round-trip/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/19-subscriptions/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/02-client/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/20-migrate-legacy-peer/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/03-llm-client/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/04-vscode/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/05-stdio-server/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/06-http-streaming/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/07-aitk/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/08-testing/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/03-gettingstarted/09-deployment/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/04-practicalimplementation/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/04-practicalimplementation/pagination/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/04-practicalimplementation/caching/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/06-communitycontributions/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/06-communitycontributions/discover-vs-trust/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/07-lessonsfromearlyadoption/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/07-lessonsfromearlyadoption/microsoft-mcp-servers.md","https://github.com/microsoft/mcp-for-beginners/blob/main/08-bestpractices/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/08-bestpractices/reliability-sidecars/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/08-bestpractices/tool-design/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/09-casestudy/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/09-casestudy/docs-mcp/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/10-streamliningaiworkflowsbuildinganmcpserverwithaitoolkit/lab1/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/10-streamliningaiworkflowsbuildinganmcpserverwithaitoolkit/lab2/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/10-streamliningaiworkflowsbuildinganmcpserverwithaitoolkit/lab3/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/10-streamliningaiworkflowsbuildinganmcpserverwithaitoolkit/lab4/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/12-tooling/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/12-tooling/01-copilot-app/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-integration/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-realtimestreaming/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-realtimesearch/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-security-entra/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-foundry-agent-integration/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-contextengineering/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-transport/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-protocol-features/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-adversarial-agents/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-foundry-toolbox/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-beta-extensions/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-multi-modality/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-tasks/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-gateway-policy/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-enterprise-auth/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-oauth2-demo/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-root-contexts/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-routing/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-sampling/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-scaling/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/mcp-security/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/05-advancedtopics/web-search-mcp/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/00-introduction/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/09-vs-code/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/10-deployment/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/10-deployment/two-replicas/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/11-monitoring/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/12-best-practices/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/01-architecture/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/02-security/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/03-setup/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/04-database/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/05-mcp-server/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/06-tools/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/07-semantic-search/readme.md","https://github.com/microsoft/mcp-for-beginners/blob/main/11-mcpserverhandsonlabs/08-testing/readme.md","https://github.com/microsoft/mastering-github-copilot-for-paired-programming/tree/main/using-github-copilot-coding-agent","https://github.com/microsoft/mastering-github-copilot-for-paired-programming/tree/main/integrate-mcp-with-copilot","https://academy.openai.com/public/courses/design-and-build-agentic-systems-k5uke","https://academy.openai.com/public/courses/get-started-with-codex-jkhsq","https://academy.openai.com/public/courses/extend-codex-workflows-4e61p","https://academy.openai.com/public/courses/scale-codex-across-teams-and-systems-jr83a"];
  var AGENT_SET = null;
  function agentSet() {
    if (!AGENT_SET) {
      AGENT_SET = Object.create(null);
      for (var i = 0; i < AGENT_TOOL_IDS.length; i++) AGENT_SET[AGENT_TOOL_IDS[i]] = 1;
    }
    return AGENT_SET;
  }
  function isAgentTool(url) {
    return !!agentSet()[normalizeId(url)];
  }

  function matchesLearn(url, learn) {
    if (!learn || learn === "all") return true;
    if (learn === "done") return isCompleted(url);
    if (learn === "todo") return !isCompleted(url);
    if (learn === "star") return isBookmarked(url);
    return true;
  }

  function groupStats(urls) {
    var total = 0, done = 0, starred = 0;
    for (var i = 0; i < urls.length; i++) {
      var u = urls[i];
      if (!u) continue;
      total++;
      if (isCompleted(u)) done++;
      if (isBookmarked(u)) starred++;
    }
    return { total: total, done: done, starred: starred };
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c];
    });
  }

  function cardCtrlsHTML(url) {
    var id = normalizeId(url);
    var done = isCompleted(url);
    var star = isBookmarked(url);
    // Use span[role=button] so controls can sit inside card <button> without invalid nested buttons
    return '<span class="prog-ctrls" data-prog-url="' + esc(id) + '">'
      + '<span role="button" tabindex="0" class="prog-check' + (done ? " is-on" : "") + '" data-prog="done" data-url="' + esc(url) + '" title="標記已完成" aria-label="標記已完成" aria-pressed="' + (done ? "true" : "false") + '">'
      + (done ? "✓ 已完成" : "未完成") + "</span>"
      + '<span role="button" tabindex="0" class="prog-star' + (star ? " is-on" : "") + '" data-prog="star" data-url="' + esc(url) + '" title="星星收藏" aria-label="星星收藏" aria-pressed="' + (star ? "true" : "false") + '">'
      + (star ? "★" : "☆") + "</span>"
      + "</span>";
  }

  function groupMetaHTML(urls) {
    var st = groupStats(urls);
    if (!st.total) return "";
    return '<span class="prog-group-meta">'
      + '<span class="prog-group-done">已完成 ' + st.done + "/" + st.total + "</span>"
      + (st.starred ? '<span class="prog-group-star" title="組內有收藏">★</span>' : "")
      + "</span>";
  }

  function flyMemberCtrlsHTML(url) {
    // Compact for fly list members
    return cardCtrlsHTML(url);
  }

  function detailBtnsHTML(url) {
    var done = isCompleted(url);
    var star = isBookmarked(url);
    return '<button type="button" class="prog-detail-done' + (done ? " is-on" : "") + '" data-prog="done" data-url="' + esc(url) + '">'
      + (done ? "✓ 已完成" : "標記已完成") + "</button>"
      + '<button type="button" class="prog-detail-star' + (star ? " is-on" : "") + '" data-prog="star" data-url="' + esc(url) + '" title="星星收藏" aria-label="星星收藏">'
      + (star ? "★ 已收藏" : "☆ 收藏") + "</button>";
  }

  function syncMarks(root) {
    var scope = root || document;
    scope.querySelectorAll("[data-prog-url], .card[data-url], .flycard[data-url], .prog-check[data-url], .prog-star[data-url]").forEach(function () {});
    // Update control buttons
    scope.querySelectorAll('[data-prog="done"]').forEach(function (btn) {
      var url = btn.getAttribute("data-url");
      var on = isCompleted(url);
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      if (btn.classList.contains("prog-detail-done")) btn.textContent = on ? "✓ 已完成" : "標記已完成";
      else if (btn.classList.contains("prog-check")) btn.textContent = on ? "✓ 已完成" : "未完成";
    });
    scope.querySelectorAll('[data-prog="star"]').forEach(function (btn) {
      var url = btn.getAttribute("data-url");
      var on = isBookmarked(url);
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      if (btn.classList.contains("prog-detail-star")) btn.textContent = on ? "★ 已收藏" : "☆ 收藏";
      else if (btn.classList.contains("prog-star")) btn.textContent = on ? "★" : "☆";
    });
    // Card opacity
    scope.querySelectorAll(".card[data-url], .flycard[data-url]").forEach(function (el) {
      var url = el.getAttribute("data-url");
      el.classList.toggle("is-completed", isCompleted(url));
    });
    // Table rows
    scope.querySelectorAll("tr[data-url]").forEach(function (tr) {
      var url = tr.getAttribute("data-url");
      tr.classList.toggle("is-completed", isCompleted(url));
      var cb = tr.querySelector(".prog-row-check");
      if (cb) cb.checked = isCompleted(url);
      var st = tr.querySelector(".prog-row-star");
      if (st) {
        var on = isBookmarked(url);
        st.classList.toggle("is-on", on);
        st.textContent = on ? "★" : "☆";
        st.setAttribute("aria-pressed", on ? "true" : "false");
      }
    });
    // Group metas
    scope.querySelectorAll(".gcard[data-member-urls], .guide-group[data-member-urls]").forEach(function (el) {
      var urls = (el.getAttribute("data-member-urls") || "").split("\n").filter(Boolean);
      var meta = el.querySelector(".prog-group-meta");
      var html = groupMetaHTML(urls);
      if (meta) meta.outerHTML = html || '<span class="prog-group-meta"></span>';
      else if (html) {
        var slot = el.querySelector(".meta, .m, .gcount");
        if (slot) slot.insertAdjacentHTML("beforebegin", html);
        else el.insertAdjacentHTML("beforeend", html);
      }
    });
  }

  function handleProgClick(e) {
    var btn = e.target.closest("[data-prog]");
    if (!btn) return false;
    e.preventDefault();
    e.stopPropagation();
    var url = btn.getAttribute("data-url");
    if (!url) return true;
    if (btn.getAttribute("data-prog") === "done") {
      // Always toggle; capture-phase + preventDefault means checkbox checked state is stale
      toggleCompleted(url);
    } else if (btn.getAttribute("data-prog") === "star") {
      toggleBookmarked(url);
    }
    return true;
  }

  function injectStyles() {
    if (document.getElementById("deepailab-progress-style")) return;
    var css = [
      ".prog-ctrls{position:static;display:flex;justify-content:flex-end;align-items:center;gap:4px;width:100%;margin:0 0 6px}",
      ".card,.gcard,.flycard,.guide-group{position:relative}",
      ".card.is-completed,.flycard.is-completed{opacity:.72}",
      "tr.is-completed{opacity:.78}",
      ".prog-check,.prog-star,.prog-row-star,.prog-detail-done,.prog-detail-star{font:inherit;cursor:pointer;border:1px solid var(--rule,#DDD6D1);background:#fff;border-radius:999px;line-height:1.2;display:inline-flex;align-items:center;justify-content:center;user-select:none}",
      ".prog-check{font-size:11px;font-weight:700;padding:2px 7px;color:var(--muted,#5B5752)}",
      ".prog-check.is-on{background:#E7F6EC;border-color:#2F6B4F;color:#2F6B4F}",
      ".prog-star,.prog-row-star{font-size:14px;padding:0 6px;min-width:28px;height:24px;color:var(--muted,#5B5752)}",
      ".prog-star.is-on,.prog-row-star.is-on,.prog-detail-star.is-on{color:#B8450A;border-color:#E0C9A8;background:#FFF6EC}",
      ".prog-group-meta{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;color:#2F6B4F;margin-top:6px}",
      ".prog-group-star{color:#B8450A}",
      ".prog-detail-done,.prog-detail-star{display:inline-flex;align-items:center;margin-left:8px;padding:8px 14px;font-weight:700;font-size:14px;border-radius:999px}",
      ".prog-detail-done.is-on{background:#E7F6EC;border-color:#2F6B4F;color:#2F6B4F}",
      ".acts{display:flex;flex-wrap:wrap;align-items:center;gap:8px}",
      ".prog-stats{font-size:13px;color:var(--muted,#5B5752);margin-left:6px}",
      ".prog-backup-btn{border:1px solid var(--rule,#DDD6D1);background:#fff;border-radius:10px;padding:7px 12px;font-weight:600;font-size:13px;cursor:pointer}",
      ".prog-backup-btn:hover{background:var(--accent-soft,#F6E4CC);border-color:var(--accent,#D1500A)}",
      ".prog-presets{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 12px}",
      ".prog-presets .lab{font-size:12.5px;font-weight:700;color:var(--muted,#5B5752)}",
      ".prog-preset{border:1px dashed var(--accent,#D1500A);background:#fff;border-radius:999px;padding:5px 12px;font-size:12.5px;font-weight:700;color:var(--accent-deep,#B23F05);cursor:pointer}",
      ".prog-preset:hover{background:var(--accent-soft,#F6E4CC)}",
      ".prog-preset[aria-pressed=\"true\"]{background:var(--accent,#D1500A);border-style:solid;border-color:var(--accent,#D1500A);color:#fff}",
      ".purpose-help-wrap{position:relative;display:inline-flex;align-items:center;gap:6px}",
      ".purpose-help-btn{width:22px;height:22px;border-radius:999px;border:1px solid var(--rule,#DDD6D1);background:#fff;font-size:12px;font-weight:700;color:var(--muted,#5B5752);cursor:pointer;line-height:1}",
      ".purpose-help-btn[aria-expanded=\"true\"]{background:var(--accent-soft,#F6E4CC);border-color:var(--accent,#D1500A);color:var(--accent-deep,#B23F05)}",
      ".purpose-help-panel{display:none;position:absolute;left:0;top:calc(100% + 6px);z-index:25;width:min(340px,calc(100vw - 32px));background:#fff;border:1px solid var(--rule,#DDD6D1);border-radius:12px;box-shadow:0 12px 28px rgba(34,33,32,.16);padding:12px 14px;font-size:13px;line-height:1.55;color:var(--ink,#222120)}",
      ".purpose-help-panel.open{display:block}",
      ".purpose-help-panel b{display:block;margin:0 0 2px}",
      ".purpose-help-panel p{margin:0 0 8px}",
      ".purpose-help-panel p:last-child{margin-bottom:0}",
      ".prog-modal{border:1px solid var(--rule,#DDD6D1);border-radius:14px;padding:0;max-width:min(480px,calc(100vw - 24px));width:100%;background:var(--panel,#FFF8F2);color:var(--ink,#222120);box-shadow:0 16px 48px rgba(34,33,32,.22)}",
      ".prog-modal::backdrop{background:rgba(34,33,32,.45)}",
      ".prog-modal .pm-body{padding:18px 20px 20px}",
      ".prog-modal h2{margin:0 0 8px;font-size:18px}",
      ".prog-modal .pm-sum{font-size:14px;color:var(--muted,#5B5752);margin:0 0 14px}",
      ".prog-modal .pm-sec{margin:0 0 14px;padding:12px;border:1px solid var(--rule,#DDD6D1);border-radius:10px;background:#fff}",
      ".prog-modal .pm-sec h3{margin:0 0 8px;font-size:14px}",
      ".prog-modal textarea{width:100%;min-height:72px;border:1px solid var(--rule,#DDD6D1);border-radius:8px;padding:8px;font:12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;resize:vertical}",
      ".prog-modal .pm-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}",
      ".prog-modal .pm-btn{border:1px solid var(--rule,#DDD6D1);background:#fff;border-radius:999px;padding:7px 14px;font-weight:700;font-size:13px;cursor:pointer}",
      ".prog-modal .pm-btn.primary{background:var(--accent,#D1500A);border-color:var(--accent,#D1500A);color:#fff}",
      ".prog-modal .pm-msg{font-size:13px;margin:8px 0 0;color:#2F6B4F;min-height:1.2em}",
      ".prog-modal .pm-msg.err{color:#9B1C1C}",
      ".prog-modal .pm-top{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}",
      "th.prog-th,td.prog-td{width:52px;text-align:center;white-space:nowrap}",
      "td.prog-td{vertical-align:middle}",
      ".learn-chips .chip[aria-pressed=\"true\"]{background:var(--accent,#D1500A);border-color:var(--accent,#D1500A);color:#fff}"
    ].join("\n");
    var style = document.createElement("style");
    style.id = "deepailab-progress-style";
    style.textContent = css;
    document.head.appendChild(style);
  }

  function ensureBackupModal() {
    if (document.getElementById("progBackup")) return;
    var dlg = document.createElement("dialog");
    dlg.id = "progBackup";
    dlg.className = "prog-modal";
    dlg.innerHTML = ''
      + '<div class="pm-body">'
      + '<div class="pm-top"><h2>進度備份</h2><button type="button" class="pm-btn" id="progBackupClose" aria-label="關閉">關閉</button></div>'
      + '<p class="pm-sum" id="progBackupSum"></p>'
      + '<div class="pm-sec"><h3>匯出</h3>'
      + '<p style="margin:0 0 8px;font-size:13px;color:var(--muted,#5B5752)">把進度碼貼到另一部裝置，或下載 JSON 備份。</p>'
      + '<textarea id="progExportCode" readonly aria-label="進度碼"></textarea>'
      + '<div class="pm-actions">'
      + '<button type="button" class="pm-btn primary" id="progCopyCode">一鍵複製進度碼</button>'
      + '<button type="button" class="pm-btn" id="progDownloadJson">下載 .json 備份檔</button>'
      + '</div><p class="pm-msg" id="progExportMsg"></p></div>'
      + '<div class="pm-sec"><h3>匯入</h3>'
      + '<p style="margin:0 0 8px;font-size:13px;color:var(--muted,#5B5752)">貼上進度碼或上傳 .json。會與本機現有紀錄合併去重，不會清空原有進度。</p>'
      + '<textarea id="progImportCode" placeholder="在此貼上進度碼或 JSON" aria-label="匯入進度碼"></textarea>'
      + '<div class="pm-actions">'
      + '<button type="button" class="pm-btn primary" id="progImportBtn">匯入並合併</button>'
      + '<label class="pm-btn" style="display:inline-flex;align-items:center">'
      + '上傳 .json<input type="file" id="progImportFile" accept="application/json,.json" hidden>'
      + '</label></div><p class="pm-msg" id="progImportMsg"></p></div>'
      + '</div>';
    document.body.appendChild(dlg);

    function refreshExport() {
      var c = counts();
      document.getElementById("progBackupSum").textContent =
        "進度與收藏紀錄僅儲存在你目前使用的瀏覽器本機中（本站不會收集或上傳你的個人資料）。若清除瀏覽器資料或更換裝置，建議先匯出進度碼備份。";
      document.getElementById("progExportCode").value = toProgressCode();
      document.getElementById("progExportMsg").textContent = "";
      document.getElementById("progImportMsg").textContent = "";
      document.getElementById("progImportMsg").classList.remove("err");
    }

    document.getElementById("progBackupClose").addEventListener("click", function () { dlg.close(); });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });

    document.getElementById("progCopyCode").addEventListener("click", function () {
      var ta = document.getElementById("progExportCode");
      ta.select();
      var ok = false;
      try {
        ok = document.execCommand("copy");
      } catch (e) {}
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(ta.value).then(function () {
          document.getElementById("progExportMsg").textContent = "已複製進度碼。";
        }).catch(function () {
          document.getElementById("progExportMsg").textContent = ok ? "已複製進度碼。" : "複製失敗，請手動選取複製。";
        });
      } else {
        document.getElementById("progExportMsg").textContent = ok ? "已複製進度碼。" : "複製失敗，請手動選取複製。";
      }
    });

    document.getElementById("progDownloadJson").addEventListener("click", function () {
      var blob = new Blob([JSON.stringify(exportPayload(), null, 2)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "deepailab-course-progress.json";
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
      document.getElementById("progExportMsg").textContent = "已開始下載 JSON 備份檔。";
    });

    function doImport(text) {
      var msg = document.getElementById("progImportMsg");
      msg.classList.remove("err");
      try {
        var payload = fromProgressCode(text);
        var r = mergeImport(payload);
        refreshExport();
        msg.textContent = "匯入完成：新增加已完成 " + r.addedCompleted + " 筆、收藏 " + r.addedBookmarked + " 筆。現有已完成 " + r.completed + "、收藏 " + r.bookmarked + "。";
      } catch (err) {
        msg.classList.add("err");
        msg.textContent = "無法匯入：內容無效。本機進度未被改動。";
      }
    }

    document.getElementById("progImportBtn").addEventListener("click", function () {
      doImport(document.getElementById("progImportCode").value);
    });
    document.getElementById("progImportFile").addEventListener("change", function (e) {
      var f = e.target.files && e.target.files[0];
      if (!f) return;
      var reader = new FileReader();
      reader.onload = function () { doImport(String(reader.result || "")); };
      reader.onerror = function () {
        var msg = document.getElementById("progImportMsg");
        msg.classList.add("err");
        msg.textContent = "無法讀取檔案。本機進度未被改動。";
      };
      reader.readAsText(f);
      e.target.value = "";
    });

    dlg._refreshExport = refreshExport;
  }

  function openBackupModal() {
    ensureBackupModal();
    var dlg = document.getElementById("progBackup");
    dlg._refreshExport();
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
  }

  function statsText() {
    var c = counts();
    return "已完成 " + c.completed + " 項 · 已收藏 " + c.bookmarked + " 項";
  }

  // Cross-tab sync
  window.addEventListener("storage", function (e) {
    if (!e) return;
    if (e.key !== KEY_DONE && e.key !== KEY_STAR) return;
    notify();
  });

  function init() {
    injectStyles();
    ensureBackupModal();
    if (!document.__deepailabProgKey) {
      document.__deepailabProgKey = true;
      document.addEventListener("keydown", function (e) {
        if (e.key !== "Enter" && e.key !== " ") return;
        var el = e.target.closest("[data-prog][role=button]");
        if (!el) return;
        e.preventDefault();
        // synthesize click handling
        el.click();
      });
    }
  }

  global.DeepAILabProgress = {
    normalizeId: normalizeId,
    isCompleted: isCompleted,
    isBookmarked: isBookmarked,
    toggleCompleted: toggleCompleted,
    toggleBookmarked: toggleBookmarked,
    getCompleted: getCompleted,
    getBookmarked: getBookmarked,
    counts: counts,
    onChange: onChange,
    matchesLearn: matchesLearn,
    isAgentTool: isAgentTool,
    AGENT_TOOL_IDS: AGENT_TOOL_IDS,
    groupStats: groupStats,
    cardCtrlsHTML: cardCtrlsHTML,
    groupMetaHTML: groupMetaHTML,
    flyMemberCtrlsHTML: flyMemberCtrlsHTML,
    detailBtnsHTML: detailBtnsHTML,
    syncMarks: syncMarks,
    handleProgClick: handleProgClick,
    openBackupModal: openBackupModal,
    statsText: statsText,
    exportPayload: exportPayload,
    mergeImport: mergeImport,
    toProgressCode: toProgressCode,
    fromProgressCode: fromProgressCode,
    init: init
  };
})(window);

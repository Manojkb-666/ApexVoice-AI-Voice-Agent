/**
 * ApexVoice AI - Real-time Dashboard Engine
 * Zero-Credential Demo & Production Telephony Management
 */

class DashboardManager {
  constructor() {
    this.ws = null;
    this.wsReconnectInterval = 2500;
    this.waveAnimId = null;
    this.isCallActive = false;
    this.currentCallSid = null;
    this.callTimerInterval = null;
    this.callSeconds = 0;
    this.chartInstance = null;
    this.pingInterval = null;
    this.currentCallType = "DEMO";

    // Browser Microphone & Web Speech API
    this.recognition = null;
    this.isListening = false;
    this.isAgentSpeaking = false;
    this.isProcessingTurn = false;
    this._lastTranscriptKey = null;
    this._lastTranscriptTs = 0;
    this.hasSpeechRec = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
    this.audioContext = null;
    this.analyser = null;
    this.micStream = null;
    this.dataArray = null;
  }

  init() {
    this.initWebSocket();
    this.initTabs();
    this.initAudioWave();
    this.initSpeechRecognition();
    this.loadInitialData();
    this.setupEventListeners();
  }

  maskPhone(phone) {
    if (!phone || phone.length < 7) return phone || "Unknown";
    return phone.slice(0, 6) + "****" + phone.slice(-4);
  }

  // ---------- WebSocket Connection ----------
  initWebSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/dashboard`;

    const statusEl = document.getElementById("wsStatusPill");

    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        console.log("WebSocket connected to ApexVoice backend.");
        if (statusEl) {
          statusEl.textContent = "● Live WebSocket: Connected";
          statusEl.className = "status-pill online";
        }
        clearInterval(this.pingInterval);
        this.pingInterval = setInterval(() => {
          if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 15000);
      };

      this.ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          this.handleWebSocketEvent(payload);
        } catch (e) {
          console.error("Error parsing WebSocket message:", e);
        }
      };

      this.ws.onclose = () => {
        clearInterval(this.pingInterval);
        if (statusEl) {
          statusEl.textContent = "● Live WebSocket: Reconnecting...";
          statusEl.className = "status-pill offline";
        }
        setTimeout(() => this.initWebSocket(), this.wsReconnectInterval);
      };

      this.ws.onerror = (err) => {
        console.warn("WebSocket error:", err);
      };
    } catch (e) {
      console.warn("Failed to create WebSocket:", e);
    }
  }

  handleWebSocketEvent(payload) {
    const { event, data } = payload;
    console.log(`[WS Event] ${event}:`, data);

    switch (event) {
      case "call_started":
        this.onCallStarted(data);
        break;
      case "transcript_received":
        this.appendTranscript(data.speaker, data.message);
        break;
      case "ai_replied":
        this.appendTranscript(data.speaker, data.message, data.intent, data.action);
        if (data.intent) this.updateCurrentIntent(data.intent);
        if (data.conversation_state) this.updateConversationState(data.conversation_state, data);
        if (data.call_ended) {
          this.onCallEnded({ summary: "Call concluded with customer farewell." });
        }
        break;
      case "call_ended":
        if (data.conversation_state) this.updateConversationState(data.conversation_state, data);
        this.onCallEnded(data);
        break;
      default:
        break;
    }

    if (["call_started", "call_ended"].includes(event)) {
      this.refreshAnalytics();
      this.refreshCallHistory();
    }
  }

  onCallStarted(data) {
    this.isCallActive = true;
    this.currentCallSid = data.call_sid;
    this.currentCallType = data.call_type || (data.call_sid?.startsWith("CA") ? "REAL" : "DEMO");

    const masked = this.maskPhone(data.caller_number);
    const label = `Call in progress (${masked})`;
    this.setAgentStatus(true, label, this.currentCallType);
    this.startCallTimer();
    this.startWaveform();

    const transcriptEl = document.getElementById("liveTranscript");
    if (transcriptEl) transcriptEl.innerHTML = "";
    if (data.greeting) {
      this.appendTranscript("agent", data.greeting, "greeting");
    }

    const callerEl = document.getElementById("activeCallerNumber");
    if (callerEl) callerEl.textContent = masked;

    const typeTag = document.getElementById("activeCallTypeTag");
    if (typeTag) {
      typeTag.textContent = this.currentCallType;
      typeTag.className = `badge-type ${this.currentCallType.toLowerCase()}`;
    }

    const startBtn = document.getElementById("btnSimulateCall");
    const endBtn = document.getElementById("btnEndActiveCall");
    if (startBtn) startBtn.classList.add("hidden");
    if (endBtn) endBtn.classList.remove("hidden");
  }

  onCallEnded(data) {
    this.isCallActive = false;
    this.stopCallTimer();
    this.stopWaveform();
    this.setAgentStatus(false, "Agent Idle");

    if (data.summary) {
      const summaryBox = document.getElementById("liveSummaryBox");
      const summaryText = document.getElementById("liveSummaryText");
      if (summaryBox && summaryText) {
        summaryText.textContent = data.summary;
        summaryBox.classList.remove("hidden");
      }
    }

    const startBtn = document.getElementById("btnSimulateCall");
    const endBtn = document.getElementById("btnEndActiveCall");
    if (startBtn) startBtn.classList.remove("hidden");
    if (endBtn) endBtn.classList.add("hidden");
  }

  setAgentStatus(active, label, callType = "DEMO") {
    const el = document.getElementById("agentStatusBadge");
    if (!el) return;
    el.className = `agent-status-badge ${active ? "active" : "idle"}`;
    el.innerHTML = `<span class="dot"></span> ${label || (active ? "Agent Active" : "Agent Idle")}`;
  }

  startCallTimer() {
    this.stopCallTimer();
    this.callSeconds = 0;
    const timerEl = document.getElementById("liveCallTimer");
    this.callTimerInterval = setInterval(() => {
      this.callSeconds++;
      const m = String(Math.floor(this.callSeconds / 60)).padStart(2, "0");
      const s = String(this.callSeconds % 60).padStart(2, "0");
      if (timerEl) timerEl.textContent = `${m}:${s}`;
    }, 1000);
  }

  stopCallTimer() {
    if (this.callTimerInterval) {
      clearInterval(this.callTimerInterval);
      this.callTimerInterval = null;
    }
  }

  appendTranscript(speaker, message, intent = null, action = null) {
    const t = document.getElementById("liveTranscript");
    if (!t || !message) return;

    // Deduplicate identical messages arriving via both HTTP response and WebSocket broadcast
    const key = `${speaker}:${message.trim()}`;
    const now = Date.now();
    if (this._lastTranscriptKey === key && (now - this._lastTranscriptTs) < 4000) {
      return;
    }
    this._lastTranscriptKey = key;
    this._lastTranscriptTs = now;

    const placeholder = t.querySelector(".transcript-placeholder");
    if (placeholder) placeholder.remove();

    const msgDiv = document.createElement("div");
    msgDiv.className = `transcript-bubble ${speaker}`;

    const speakerLabel = speaker === "agent" ? "🤖 AI Voice Agent" : "👤 Customer";
    let metaHtml = `<span class="speaker">${speakerLabel}</span>`;
    if (intent && intent !== "greeting") {
      metaHtml += `<span class="intent-tag">${intent.toUpperCase()}</span>`;
    }
    if (action) {
      metaHtml += `<span class="action-tag">⚡ ${action}</span>`;
    }

    msgDiv.innerHTML = `
      <div class="meta">${metaHtml}</div>
      <div class="text">${this.escapeHtml(message)}</div>
    `;

    t.appendChild(msgDiv);
    t.scrollTop = t.scrollHeight;
  }

  updateCurrentIntent(intent) {
    const badge = document.getElementById("detectedIntentBadge");
    if (badge) {
      badge.textContent = intent.toUpperCase();
      badge.className = `badge-intent ${intent}`;
    }
  }

  updateConversationState(state, data = null) {
    if (!state) return;
    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    const intentEl = document.getElementById("stateCurrentIntent");
    if (intentEl) {
      const intentVal = (state.current_intent || "GENERAL").toUpperCase();
      intentEl.textContent = intentVal;
      intentEl.className = `badge-intent ${intentVal.toLowerCase()}`;
    }
    setTxt("stateDemoDate", state.requested_demo_date || "—");
    setTxt("stateDemoTime", state.requested_demo_time || "—");
    setTxt("stateBookingStatus", state.booking_status || "NOT_STARTED");
    setTxt("stateTransferStatus", state.transfer_request_status || "NOT_REQUESTED");
    setTxt("stateSupportStatus", state.support_request_status || "NOT_REQUESTED");

    if (data && data.rag_grounded !== undefined) {
      const ragEl = document.getElementById("stateRAGGrounded");
      if (ragEl) {
        if (data.rag_grounded) {
          const sources = (data.rag_sources && data.rag_sources.length > 0) ? `YES (${data.rag_sources.join(", ")})` : "YES (Verified)";
          ragEl.textContent = sources;
          ragEl.style.color = "#10b981";
        } else {
          ragEl.textContent = "NO / REFUSED";
          ragEl.style.color = "#f59e0b";
        }
      }
    }
  }

  // ---------- Audio Waveform Visualizer ----------
  initAudioWave() {
    const canvas = document.getElementById("liveWaveCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    this.drawFlatWave(canvas, ctx);
  }

  drawFlatWave(canvas, ctx) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = "#272a3e";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, canvas.height / 2);
    ctx.lineTo(canvas.width, canvas.height / 2);
    ctx.stroke();
  }

  startWaveform() {
    const canvas = document.getElementById("liveWaveCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    cancelAnimationFrame(this.waveAnimId);

    const draw = () => {
      const W = canvas.width, H = canvas.height;
      ctx.clearRect(0, 0, W, H);
      const bars = 48;
      const bw = W / bars;

      if (this.analyser && this.dataArray) {
        try {
          this.analyser.getByteFrequencyData(this.dataArray);
        } catch (e) {}
      }

      for (let i = 0; i < bars; i++) {
        let amp = 4;
        if (this.analyser && this.dataArray && this.isListening) {
          const dataIndex = Math.floor((i / bars) * this.dataArray.length);
          const val = this.dataArray[dataIndex] || 0;
          amp = Math.max(4, (val / 255) * (H * 0.9));
        } else {
          const freq = Date.now() / 160 + i * 0.45;
          amp = (Math.sin(freq) * 0.5 + 0.5) * (H * 0.8) * (0.3 + Math.random() * 0.7);
        }

        const grad = ctx.createLinearGradient(0, (H - amp) / 2, 0, (H + amp) / 2);
        if (this.isListening) {
          grad.addColorStop(0, "#ef4444");
          grad.addColorStop(1, "#f59e0b");
        } else if (this.isAgentSpeaking) {
          grad.addColorStop(0, "#10b981");
          grad.addColorStop(1, "#3b82f6");
        } else {
          grad.addColorStop(0, "#3b82f6");
          grad.addColorStop(1, "#8b5cf6");
        }
        ctx.fillStyle = grad;
        ctx.fillRect(i * bw + 2, (H - amp) / 2, bw - 4, Math.max(4, amp));
      }
      this.waveAnimId = requestAnimationFrame(draw);
    };
    draw();
  }

  stopWaveform() {
    cancelAnimationFrame(this.waveAnimId);
    const canvas = document.getElementById("liveWaveCanvas");
    if (canvas) {
      this.drawFlatWave(canvas, canvas.getContext("2d"));
    }
  }

  // ---------- Tab Switching ----------
  initTabs() {
    const tabs = document.querySelectorAll(".nav-tab");
    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        tabs.forEach((t) => t.classList.remove("active"));
        document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));

        tab.classList.add("active");
        const targetId = tab.getAttribute("data-tab");
        const pane = document.getElementById(targetId);
        if (pane) pane.classList.add("active");

        if (targetId === "tab-analytics") this.renderAnalyticsCharts();
        if (targetId === "tab-history") this.refreshCallHistory();
        if (targetId === "tab-settings") this.loadSettings();
        if (targetId === "tab-rag") this.loadRAGStatus();
        if (targetId === "tab-kb") this.loadKBRecords();
      });
    });
  }

  // ---------- Data Loading & Rendering ----------
  async loadInitialData() {
    await Promise.all([
      this.checkSystemHealth(),
      this.refreshAnalytics(),
      this.refreshCallHistory(),
      this.loadSettings()
    ]);
  }

  async checkSystemHealth() {
    const health = await window.API.getHealth();

    // Mode Pill in Navbar
    const modePill = document.getElementById("appModePill");
    if (modePill) {
      const isDemo = health.mode?.includes("Zero-Credential") || !health.integrations?.twilio;
      modePill.textContent = isDemo ? "🟡 Zero-Credential Demo Mode" : "🟢 Telephony Mode Active";
      modePill.className = `mode-pill ${isDemo ? "demo-mode" : "real-mode"}`;
    }

    // AI Provider Status in Navbar & Card
    const aiProvider = health.ai_provider || {};
    const activeProvider = aiProvider.active_provider || "RULE_BASED";
    const activeModel = aiProvider.active_model || "rule-based-v1";
    const activeEndpoint = aiProvider.ollama_available
      ? `Ollama (${aiProvider.ollama_endpoint || "127.0.0.1:11434"})`
      : (aiProvider.openai_configured ? "api.openai.com" : "Local Python Fallback");

    const aiBadge = document.getElementById("aiProviderBadge");
    if (aiBadge) {
      if (activeProvider === "OLLAMA") {
        aiBadge.textContent = `🧠 AI: OLLAMA (${activeModel})`;
        aiBadge.className = "mode-pill provider-ollama";
      } else if (activeProvider === "OPENAI") {
        aiBadge.textContent = `🧠 AI: OPENAI (${activeModel})`;
        aiBadge.className = "mode-pill provider-openai";
      } else {
        aiBadge.textContent = "🧠 AI: RULE-BASED";
        aiBadge.className = "mode-pill provider-fallback";
      }
    }

    const pillProvider = document.getElementById("pillAIActiveProvider");
    if (pillProvider) {
      pillProvider.textContent = activeProvider;
      pillProvider.className = `badge-provider ${activeProvider.toLowerCase()}`;
    }

    const modelEl = document.getElementById("providerActiveModel");
    if (modelEl) modelEl.textContent = aiProvider.ollama_available ? activeModel : (aiProvider.ollama_model || activeModel);

    const connEl = document.getElementById("providerConnectionStatus");
    if (connEl) {
      connEl.textContent = aiProvider.ollama_available ? "Connected" : (activeProvider === "OPENAI" ? "Connected" : "Disconnected");
    }

    const opModeEl = document.getElementById("providerOperatingMode");
    if (opModeEl) {
      opModeEl.textContent = activeProvider === "OLLAMA" ? "Local AI" : (activeProvider === "OPENAI" ? "Cloud AI" : "Fallback");
    }

    const endpointEl = document.getElementById("providerEndpoint");
    if (endpointEl) endpointEl.textContent = activeEndpoint;

    const warningBox = document.getElementById("providerWarningBox");
    const warningText = document.getElementById("providerWarningText");
    if (warningBox && warningText) {
      if (aiProvider.warning) {
        warningText.textContent = aiProvider.warning;
        warningBox.classList.remove("hidden");
      } else {
        warningBox.classList.add("hidden");
      }
    }

    const twilioPill = document.getElementById("pillTwilio");
    const openaiPill = document.getElementById("pillOpenAI");
    const deepgramPill = document.getElementById("pillDeepgram");

    if (twilioPill) {
      const twConfigured = health.integrations?.twilio;
      twilioPill.className = `badge-status ${twConfigured ? "connected" : "ready"}`;
      twilioPill.textContent = twConfigured ? "Twilio: Configured" : "Twilio: Demo Mode";
    }
    if (openaiPill) {
      const aiConfigured = health.integrations?.openai;
      openaiPill.className = `badge-status ${aiConfigured ? "connected" : "ready"}`;
      openaiPill.textContent = aiConfigured ? "OpenAI: Connected" : "AI: Fallback / Ollama";
    }
    if (deepgramPill) {
      const dgConfigured = health.integrations?.deepgram;
      deepgramPill.className = `badge-status ${dgConfigured ? "connected" : "ready"}`;
      deepgramPill.textContent = dgConfigured ? "Deepgram: Connected" : "Deepgram: Optional";
    }
  }

  async refreshAnalytics() {
    const data = await window.API.getAnalytics();
    if (!data) return;

    this.animateNumber("metricTotalCalls", data.total_calls);
    this.animateNumber("metricActiveCalls", data.active_calls);
    this.animateNumber("metricResolvedCalls", data.completed_calls);
    this.animateNumber("metricBookedDemos", data.booked_appointments);

    const durEl = document.getElementById("metricAvgDuration");
    if (durEl) durEl.textContent = data.avg_duration_formatted || "00:00";

    const resEl = document.getElementById("metricResolutionRate");
    if (resEl) resEl.textContent = `${data.resolution_rate_percent}%`;

    const intents = data.intents || {};
    const totalIntents = Object.values(intents).reduce((a, b) => a + b, 0) || 1;

    for (const [key, count] of Object.entries(intents)) {
      const pct = Math.round((count / totalIntents) * 100);
      const bar = document.getElementById(`barIntent_${key}`);
      const val = document.getElementById(`valIntent_${key}`);
      if (bar) bar.style.width = `${pct}%`;
      if (val) val.textContent = `${pct}% (${count})`;
    }

    this.renderAnalyticsCharts(data);
  }

  renderAnalyticsCharts(analyticsData) {
    const chartCanvas = document.getElementById("weeklyVolumeChart");
    if (!chartCanvas) return;

    const data = analyticsData?.daily_volume || [
      { day: "Mon", count: 0 }, { day: "Tue", count: 0 },
      { day: "Wed", count: 0 }, { day: "Thu", count: 0 },
      { day: "Fri", count: 0 }, { day: "Sat", count: 0 },
      { day: "Sun", count: 0 }
    ];

    if (window.Chart) {
      if (this.chartInstance) this.chartInstance.destroy();

      const labels = data.map((d) => d.day);
      const counts = data.map((d) => d.count);

      this.chartInstance = new window.Chart(chartCanvas, {
        type: "line",
        data: {
          labels,
          datasets: [{
            label: "Daily Calls",
            data: counts,
            borderColor: "#3b82f6",
            backgroundColor: "rgba(59, 130, 246, 0.15)",
            borderWidth: 3,
            fill: true,
            tension: 0.4,
            pointBackgroundColor: "#8b5cf6",
            pointRadius: 5
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { grid: { color: "#222538" }, ticks: { color: "#8a92a6", stepSize: 1 } },
            x: { grid: { color: "#222538" }, ticks: { color: "#8a92a6" } }
          },
          plugins: {
            legend: { display: false }
          }
        }
      });
    }
  }

  async refreshCallHistory() {
    const searchInput = document.getElementById("searchCallHistory");
    const statusSelect = document.getElementById("filterCallStatus");
    const typeSelect = document.getElementById("filterCallType");

    const filters = {};
    if (searchInput && searchInput.value) filters.search = searchInput.value.trim();
    if (statusSelect && statusSelect.value) filters.status = statusSelect.value;
    if (typeSelect && typeSelect.value) filters.call_type = typeSelect.value;

    const calls = await window.API.getCalls(filters);
    const tbody = document.getElementById("callHistoryTableBody");
    if (!tbody) return;

    if (!calls || calls.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No calls recorded yet. Click a quick simulation button below to test!</td></tr>`;
      return;
    }

    tbody.innerHTML = calls.map((c) => {
      const dur = c.duration ? `${Math.floor(c.duration / 60)}m ${c.duration % 60}s` : "0s";
      const startTime = new Date(c.start_time).toLocaleString();
      const statusClass = c.call_status === "completed" ? "badge-completed" : c.call_status === "in-progress" ? "badge-active" : "badge-neutral";
      const intentClass = `badge-intent ${c.detected_intent || "general"}`;
      const maskedCaller = this.maskPhone(c.caller_number);
      const isReal = c.call_type === "REAL" || c.twilio_call_sid?.startsWith("CA");
      const typeBadge = isReal
        ? `<span class="badge-type real">REAL</span>`
        : `<span class="badge-type demo">DEMO</span>`;

      return `
        <tr>
          <td><strong>#${c.id}</strong></td>
          <td>${typeBadge}</td>
          <td>${this.escapeHtml(maskedCaller)}</td>
          <td>${startTime}</td>
          <td>${dur}</td>
          <td><span class="${intentClass}">${c.detected_intent || "general"}</span></td>
          <td><span class="status-pill ${statusClass}">${c.call_status}</span></td>
          <td>
            <button class="btn-action" onclick="window.dashboard.viewCallDetail(${c.id})">🔍 Transcript</button>
          </td>
        </tr>
      `;
    }).join("");
  }

  async viewCallDetail(callId) {
    const call = await window.API.getCallDetails(callId);
    if (!call) return;

    const modal = document.getElementById("callDetailModal");
    const title = document.getElementById("modalCallTitle");
    const meta = document.getElementById("modalCallMeta");
    const transcriptsBox = document.getElementById("modalTranscripts");
    const summary = document.getElementById("modalCallSummary");

    const maskedCaller = this.maskPhone(call.caller_number);
    const isReal = call.call_type === "REAL" || call.twilio_call_sid?.startsWith("CA");
    const typeLabel = isReal ? "REAL CALL" : "DEMO SIMULATION";

    if (title) title.innerHTML = `Call #${call.id} - ${maskedCaller} <span class="badge-type ${isReal ? 'real' : 'demo'}">${typeLabel}</span>`;
    if (meta) {
      meta.innerHTML = `
        <span>Type: <b>${call.call_type || "DEMO"}</b></span>
        <span>Status: <b>${call.call_status}</b></span>
        <span>Duration: <b>${call.duration}s</b></span>
        <span>Intent: <b>${call.detected_intent}</b></span>
        <span>Appointment: <b>${call.booked_appointment ? "Booked ✅" : "No"}</b></span>
      `;
    }
    if (summary) summary.textContent = call.call_summary || "No automated summary generated yet.";

    if (transcriptsBox) {
      if (call.transcripts && call.transcripts.length > 0) {
        transcriptsBox.innerHTML = call.transcripts.map((t) => `
          <div class="transcript-bubble ${t.speaker}">
            <div class="meta"><span class="speaker">${t.speaker === "agent" ? "🤖 AI Agent" : "👤 Caller"}</span> <small>${new Date(t.timestamp).toLocaleTimeString()}</small></div>
            <div class="text">${this.escapeHtml(t.message)}</div>
          </div>
        `).join("");
      } else {
        transcriptsBox.innerHTML = `<p class="empty-hint">No transcripts recorded for this call.</p>`;
      }
    }

    if (modal) modal.classList.remove("hidden");
  }

  closeModal() {
    const modal = document.getElementById("callDetailModal");
    if (modal) modal.classList.add("hidden");
  }

  async loadSettings() {
    const data = await window.API.getSettings();
    if (!data) return;

    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val || "";
    };

    setVal("settingAgentName", data.agent_name);
    setVal("settingBusinessName", data.business_name);
    setVal("settingGreeting", data.greeting_message);
    setVal("settingPrompt", data.system_prompt);
    setVal("settingKnowledge", data.business_knowledge);

    const twilioStatus = document.getElementById("settingTwilioStatus");
    const openaiStatus = document.getElementById("settingOpenAIStatus");
    const deepgramStatus = document.getElementById("settingDeepgramStatus");
    const ollamaStatus = document.getElementById("settingOllamaStatus");
    const activeBrain = document.getElementById("settingActiveBrain");

    if (twilioStatus) twilioStatus.textContent = data.twilio_status_text || "Not Configured";
    if (openaiStatus) openaiStatus.textContent = data.openai_status_text || "Not Configured";
    if (deepgramStatus) deepgramStatus.textContent = data.deepgram_status_text || "Not Configured";
    if (ollamaStatus) ollamaStatus.textContent = data.ollama_status_text || "Daemon Offline";
    if (activeBrain) activeBrain.textContent = `${data.ai_provider_active || "RULE_BASED"} (${data.ollama_model || "local"})`;
  }

  async saveSettings() {
    const payload = {
      agent_name: document.getElementById("settingAgentName")?.value || "Ava",
      business_name: document.getElementById("settingBusinessName")?.value || "ApexCloud Solutions",
      greeting_message: document.getElementById("settingGreeting")?.value || "",
      system_prompt: document.getElementById("settingPrompt")?.value || "",
      business_knowledge: document.getElementById("settingKnowledge")?.value || "",
      transfer_phone_number: "+15559876543",
      twilio_configured: true,
      openai_configured: true,
      deepgram_configured: true
    };

    const res = await window.API.updateSettings(payload);
    alert(res.message || "Settings updated successfully!");
  }

  // ---------- Web Speech API & Browser Microphone Engine ----------
  initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      console.warn("Web Speech API not supported in this browser.");
      this.hasSpeechRec = false;
      this.setMicBanner("error", "⚠️ Web Speech API is not supported in this browser. Please use Chrome, Edge, or Safari, or use the text box below.");
      const startBtn = document.getElementById("btnStartListening");
      if (startBtn) {
        startBtn.title = "Web Speech API not supported in this browser. Use text input below.";
      }
      return;
    }

    try {
      this.recognition = new SpeechRecognition();
      this.recognition.continuous = false;
      this.recognition.interimResults = true;
      this.recognition.lang = "en-US";
      this.recognition.maxAlternatives = 1;

      this.recognition.onstart = () => {
        this.isListening = true;
        this.updateMicUI(true);
        this.setMicBanner("listening", "🎤 Listening to your Mac microphone... Speak naturally now.");
        this.startWaveform();
      };

      this.recognition.onresult = (event) => {
        let interimTranscript = "";
        let finalTranscript = "";

        for (let i = event.resultIndex; i < event.results.length; ++i) {
          const trans = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscript += trans;
          } else {
            interimTranscript += trans;
          }
        }

        const input = document.getElementById("simSpeechInput");
        if (input && interimTranscript) {
          input.value = interimTranscript;
        }

        if (finalTranscript && finalTranscript.trim().length > 0) {
          const cleanSpeech = finalTranscript.trim();
          console.log("SpeechRecognition final result:", cleanSpeech);
          if (input) input.value = cleanSpeech;
          this.setMicBanner("processing", `⏳ Heard: "${cleanSpeech}". Thinking...`);
          this.stopListening();
          this.triggerSimulationTurn(cleanSpeech);
        }
      };

      this.recognition.onerror = (event) => {
        console.warn("SpeechRecognition error:", event.error);
        this.isListening = false;
        this.updateMicUI(false);
        this.stopMicAudioStream();

        switch (event.error) {
          case "not-allowed":
          case "service-not-allowed":
            this.setMicBanner("error", "⚠️ Microphone permission denied. Please grant microphone access in your browser address bar, or use the text box below.");
            break;
          case "no-speech":
            this.setMicBanner("error", "ℹ️ No speech detected. Click Start Listening to try again, or type below.");
            break;
          case "audio-capture":
            this.setMicBanner("error", "⚠️ No microphone detected. Check your Mac audio input settings, or use text below.");
            break;
          case "network":
            this.setMicBanner("error", "⚠️ Speech recognition network error. Please use the text input below.");
            break;
          case "aborted":
            break;
          default:
            this.setMicBanner("error", `⚠️ Speech recognition notice (${event.error}). You can also type below.`);
            break;
        }
        this.stopWaveform();
      };

      this.recognition.onend = () => {
        this.isListening = false;
        this.updateMicUI(false);
        this.stopMicAudioStream();
        if (!this.isAgentSpeaking && !this.isCallActive) {
          this.stopWaveform();
        }
      };
    } catch (e) {
      console.error("Failed to initialize SpeechRecognition:", e);
      this.setMicBanner("error", "⚠️ Could not initialize Web Speech API. Use text input below.");
    }
  }

  async startListening() {
    if (!this.recognition) {
      this.initSpeechRecognition();
      if (!this.recognition) {
        alert("Web Speech API is not supported in this browser. Please use Chrome, Edge, or Safari, or type in the text box below.");
        return;
      }
    }

    // Cancel any active speech synthesis so it doesn't feed back into mic
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }

    // If no call is currently active, automatically initiate a demo session
    if (!this.isCallActive) {
      await this.startSimulatedCall();
      // Brief pause to allow greeting to settle before listening
      await new Promise((r) => setTimeout(r, 600));
    }

    try {
      await this.initMicAudioStream();
    } catch (e) {
      console.warn("Web Audio mic access warning (continuing with Web Speech):", e);
    }

    try {
      this.recognition.start();
    } catch (e) {
      console.warn("Recognition start notice:", e);
    }
  }

  stopListening() {
    if (this.recognition && this.isListening) {
      try {
        this.recognition.stop();
      } catch (e) {
        console.warn("Recognition stop error:", e);
      }
    }
    this.isListening = false;
    this.updateMicUI(false);
    this.stopMicAudioStream();
    this.stopWaveform();
    if (this.isCallActive && !this.isAgentSpeaking) {
      this.setMicBanner("ready", "🎙️ Mac Microphone Ready. Click <b>Start Listening</b> or type below.");
    }
  }

  async initMicAudioStream() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      this.micStream = stream;
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        this.audioContext = new AudioCtx();
        const source = this.audioContext.createMediaStreamSource(stream);
        this.analyser = this.audioContext.createAnalyser();
        this.analyser.fftSize = 64;
        source.connect(this.analyser);
        this.dataArray = new Uint8Array(this.analyser.frequencyBinCount);
      }
    } catch (err) {
      console.warn("Could not capture MediaStream for analyser:", err);
      if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
        this.setMicBanner("error", "⚠️ Microphone permission denied by browser. Please enable microphone permissions or use text input.");
      }
    }
  }

  stopMicAudioStream() {
    if (this.micStream) {
      this.micStream.getTracks().forEach((t) => t.stop());
      this.micStream = null;
    }
    if (this.audioContext && this.audioContext.state !== "closed") {
      this.audioContext.close().catch(() => {});
      this.audioContext = null;
      this.analyser = null;
      this.dataArray = null;
    }
  }

  updateMicUI(isListening) {
    const startBtn = document.getElementById("btnStartListening");
    const stopBtn = document.getElementById("btnStopListening");
    if (startBtn && stopBtn) {
      if (isListening) {
        startBtn.classList.add("hidden");
        stopBtn.classList.remove("hidden");
      } else {
        startBtn.classList.remove("hidden");
        stopBtn.classList.add("hidden");
      }
    }
  }

  setMicBanner(state, htmlMessage) {
    const banner = document.getElementById("micStatusBanner");
    const icon = document.getElementById("micStatusIcon");
    const text = document.getElementById("micStatusText");
    if (!banner || !text) return;

    banner.className = `mic-status-banner ${state}`;
    text.innerHTML = htmlMessage;

    if (icon) {
      switch (state) {
        case "listening":
          icon.textContent = "🔴";
          break;
        case "speaking":
          icon.textContent = "🔊";
          break;
        case "processing":
          icon.textContent = "⏳";
          break;
        case "error":
          icon.textContent = "⚠️";
          break;
        case "ready":
        default:
          icon.textContent = "🎙️";
          break;
      }
    }
  }

  // ---------- Zero-Credential Interactive Simulation ----------
  async startSimulatedCall() {
    const startRes = await window.API.simulateStart("+1 (555) 234-5678");
    if (startRes) {
      this.currentCallSid = startRes.call_sid;
      this.currentCallType = "DEMO";
      this.onCallStarted(startRes);
      this.setMicBanner("speaking", "🔊 Ava is greeting you...");
      this.speakText(startRes.greeting);
    }
  }

  async endSimulatedCall() {
    this.stopListening();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (!this.currentCallSid) return;
    const endRes = await window.API.simulateEnd(this.currentCallSid);
    if (endRes) {
      this.onCallEnded({
        summary: endRes.summary || "Simulated call concluded."
      });
      this.setMicBanner("ready", "📞 Call ended. Click <b>Start Demo Call</b> or <b>Start Listening</b> to begin a new session.");
    }
  }

  async triggerSimulationTurn(customText = null) {
    if (this.isProcessingTurn) {
      this.setMicBanner("processing", "⏳ Please wait for Ava to finish responding...");
      return;
    }

    const input = document.getElementById("simSpeechInput");
    const sendBtn = document.getElementById("btnSendSimSpeech");
    const speech = customText || (input ? input.value.trim() : "");
    if (!speech) return;

    if (input && !customText) input.value = "";

    this.isProcessingTurn = true;
    if (sendBtn) {
      sendBtn.disabled = true;
      sendBtn.textContent = "Thinking...";
    }

    try {
      // If no call is currently active, automatically initiate a demo session
      if (!this.isCallActive) {
        await this.startSimulatedCall();
        await new Promise((r) => setTimeout(r, 400));
      }

      this.appendTranscript("customer", speech);
      this.startWaveform();
      this.setMicBanner("processing", `⏳ Reasoning with Ava: "${speech.slice(0, 32)}..."`);

      const res = await window.API.simulateVoiceTurn(speech, "+1 (555) 234-5678", this.currentCallSid);
      if (res && res.reply) {
        this.currentCallSid = res.call_sid;
        this.appendTranscript("agent", res.reply, res.intent, res.action);
        this.updateCurrentIntent(res.intent);
        if (res.conversation_state) this.updateConversationState(res.conversation_state, res);

        if (res.call_ended) {
          this.onCallEnded({ summary: "Call concluded with customer farewell." });
        }

        this.speakText(res.reply);
      } else {
        this.setMicBanner("error", "⚠️ Server did not respond or returned an empty reply. Check connection.");
        this.stopWaveform();
      }
    } catch (err) {
      console.error("Simulation turn error:", err);
      this.setMicBanner("error", "⚠️ Network error communicating with ApexVoice backend.");
      this.stopWaveform();
    } finally {
      this.isProcessingTurn = false;
      if (sendBtn) {
        sendBtn.disabled = false;
        sendBtn.textContent = "Send";
      }
    }
  }

  speakText(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.0;
    utter.pitch = 1.0;

    const voices = window.speechSynthesis.getVoices();
    const preferredVoice = voices.find(
      (v) =>
        v.lang.startsWith("en") &&
        (v.name.includes("Samantha") ||
          v.name.includes("Natural") ||
          v.name.includes("Google") ||
          v.name.includes("Ava") ||
          v.name.includes("Victoria") ||
          v.name.includes("Zira"))
    );
    if (preferredVoice) utter.voice = preferredVoice;

    utter.onstart = () => {
      this.isAgentSpeaking = true;
      this.setMicBanner("speaking", "🔊 Ava is speaking...");
      this.startWaveform();
    };

    utter.onend = () => {
      this.isAgentSpeaking = false;
      this.stopWaveform();
      if (this.isCallActive) {
        this.setMicBanner("ready", "🎙️ Mac Microphone Ready. Click <b>Start Listening</b> to reply, or type below.");
      } else {
        this.setMicBanner("ready", "📞 Call ended. Click <b>Start Demo Call</b> or <b>Start Listening</b> for a new session.");
      }
    };

    utter.onerror = (e) => {
      console.warn("SpeechSynthesis error:", e);
      this.isAgentSpeaking = false;
      this.stopWaveform();
      if (this.isCallActive) {
        this.setMicBanner("ready", "🎙️ Mac Microphone Ready. Click <b>Start Listening</b> or type below.");
      }
    };

    window.speechSynthesis.speak(utter);
  }

  setupEventListeners() {
    const startListenBtn = document.getElementById("btnStartListening");
    if (startListenBtn) {
      startListenBtn.addEventListener("click", () => this.startListening());
    }

    const stopListenBtn = document.getElementById("btnStopListening");
    if (stopListenBtn) {
      stopListenBtn.addEventListener("click", () => this.stopListening());
    }

    const simBtn = document.getElementById("btnSendSimSpeech");
    const simInput = document.getElementById("simSpeechInput");
    if (simBtn) simBtn.addEventListener("click", () => this.triggerSimulationTurn());
    if (simInput) {
      simInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") this.triggerSimulationTurn();
      });
    }

    const startBtn = document.getElementById("btnSimulateCall");
    if (startBtn) {
      startBtn.addEventListener("click", () => this.startSimulatedCall());
    }

    const endBtn = document.getElementById("btnEndActiveCall");
    if (endBtn) {
      endBtn.addEventListener("click", () => this.endSimulatedCall());
    }

    // Quick testing chips
    document.querySelectorAll(".quick-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const text = chip.getAttribute("data-prompt");
        if (text) this.triggerSimulationTurn(text);
      });
    });

    const saveSettingsBtn = document.getElementById("btnSaveSettings");
    if (saveSettingsBtn) saveSettingsBtn.addEventListener("click", () => this.saveSettings());

    const searchInput = document.getElementById("searchCallHistory");
    if (searchInput) searchInput.addEventListener("input", () => this.refreshCallHistory());

    const filterStatus = document.getElementById("filterCallStatus");
    if (filterStatus) filterStatus.addEventListener("change", () => this.refreshCallHistory());

    const filterType = document.getElementById("filterCallType");
    if (filterType) filterType.addEventListener("change", () => this.refreshCallHistory());

    // RAG Knowledge Base Controls
    const btnRunRAG = document.getElementById("btnRunRAGTest");
    const ragInput = document.getElementById("ragTestInput");
    if (btnRunRAG) btnRunRAG.addEventListener("click", () => this.runRAGQueryTest());
    if (ragInput) {
      ragInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") this.runRAGQueryTest();
      });
    }

    const btnReindex = document.getElementById("btnReindexRAG");
    if (btnReindex) btnReindex.addEventListener("click", () => this.reindexRAG());

    document.querySelectorAll(".rag-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const query = chip.getAttribute("data-query");
        if (query) this.runRAGQueryTest(query);
      });
    });

    // Bengaluru Knowledge Base Management Controls
    const searchKB = document.getElementById("searchKBInput");
    if (searchKB) searchKB.addEventListener("input", () => this.loadKBRecords());

    const filterKBCat = document.getElementById("filterKBCategory");
    if (filterKBCat) filterKBCat.addEventListener("change", () => this.loadKBRecords());

    const filterKBStat = document.getElementById("filterKBStatus");
    if (filterKBStat) filterKBStat.addEventListener("change", () => this.loadKBRecords());

    const btnOpenAdd = document.getElementById("btnOpenAddKBModal");
    if (btnOpenAdd) btnOpenAdd.addEventListener("click", () => this.openAddKBModal());

    const btnImpJSON = document.getElementById("btnImportJSON");
    const btnImpCSV = document.getElementById("btnImportCSV");
    const fileInput = document.getElementById("kbFileInput");

    if (btnImpJSON && fileInput) {
      btnImpJSON.addEventListener("click", () => {
        fileInput.accept = ".json";
        fileInput.click();
      });
    }

    if (btnImpCSV && fileInput) {
      btnImpCSV.addEventListener("click", () => {
        fileInput.accept = ".csv";
        fileInput.click();
      });
    }

    if (fileInput) {
      fileInput.addEventListener("change", (e) => this.handleKBFileImport(e));
    }

    const btnReindexKB = document.getElementById("btnReindexKB");
    if (btnReindexKB) btnReindexKB.addEventListener("click", () => this.reindexFromKBTab());
  }

  // ---------- RAG & Knowledge Base Methods ----------
  async loadRAGStatus() {
    const data = await window.API.getRAGStatus();
    if (!data) return;

    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    setTxt("ragMetricDocs", data.documents_indexed || 0);
    setTxt("ragMetricChunks", data.total_chunks || 0);
    setTxt("ragMetricModel", data.embedding_model || "Dense-TFIDF-256");
    setTxt("ragMetricDB", data.vector_store_type || "SQLite & Memory");

    if (data.last_indexed_at) {
      const d = new Date(data.last_indexed_at);
      setTxt("ragMetricLastIndexed", d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    }

    const badge = document.getElementById("ragStatusBadge");
    if (badge) {
      badge.textContent = (data.status || "ONLINE").toUpperCase();
      badge.className = data.status === "online" ? "badge-status ready" : "badge-status offline";
    }
  }

  async runRAGQueryTest(customQuery = null) {
    const input = document.getElementById("ragTestInput");
    const query = customQuery || (input ? input.value.trim() : "");
    if (!query) return;

    if (input) input.value = query;

    const btn = document.getElementById("btnRunRAGTest");
    const originalText = btn ? btn.textContent : "Query Knowledge Base";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Retrieving & Validating...";
    }

    const res = await window.API.queryRAG(query);
    if (btn) {
      btn.disabled = false;
      btn.textContent = originalText;
    }

    const resultsBox = document.getElementById("ragTestResults");
    if (resultsBox) resultsBox.classList.remove("hidden");

    const verdictEl = document.getElementById("ragResultVerdict");
    if (verdictEl) {
      verdictEl.textContent = res.is_grounded ? "GROUNDED (VERIFIED)" : "UNGROUNDED / REFUSED";
      verdictEl.className = res.is_grounded ? "badge-intent support" : "badge-intent general";
      verdictEl.style.background = res.is_grounded ? "#059669" : "#dc2626";
    }

    const answerEl = document.getElementById("ragResultAnswer");
    if (answerEl) {
      answerEl.textContent = res.grounded_answer || "No response generated.";
    }

    const chunksEl = document.getElementById("ragResultChunks");
    if (chunksEl) {
      if (!res.chunks || res.chunks.length === 0) {
        chunksEl.innerHTML = `<div style="font-size:12px;color:var(--text-secondary);padding:6px;">No chunks met the verification similarity threshold.</div>`;
      } else {
        chunksEl.innerHTML = res.chunks.map(ch => `
          <div style="background:var(--bg-subtle);padding:8px 12px;border-radius:6px;border-left:3px solid #6366f1;font-size:12px;margin-bottom:6px;">
            <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
              <strong style="color:var(--text-primary);">${this.escapeHtml(ch.title)} (${this.escapeHtml(ch.document_id)})</strong>
              <span style="color:#6366f1;font-weight:600;">Score: ${(ch.score * 100).toFixed(1)}%</span>
            </div>
            <div style="color:var(--text-secondary);white-space:pre-wrap;">${this.escapeHtml(ch.text.substring(0, 200))}...</div>
          </div>
        `).join("");
      }
    }
  }

  async reindexRAG() {
    const btn = document.getElementById("btnReindexRAG");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Indexing Documents...";
    }
    await window.API.reindexRAG();
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🔄 Re-index Knowledge Base Documents";
    }
    await this.loadRAGStatus();
  }

  // ---------- Bengaluru Knowledge Base Management Methods ----------
  async loadKBRecords() {
    const searchVal = document.getElementById("searchKBInput")?.value || "";
    const categoryVal = document.getElementById("filterKBCategory")?.value || "";
    const statusVal = document.getElementById("filterKBStatus")?.value || "";

    const [records, stats] = await Promise.all([
      window.API.getKBRecords({
        search: searchVal,
        category: categoryVal,
        verification_status: statusVal,
        limit: 100
      }),
      window.API.getKBStats()
    ]);

    // Update Stats Cards
    const totalEl = document.getElementById("metricKBTotal");
    const verifiedEl = document.getElementById("metricKBVerified");
    const reviewEl = document.getElementById("metricKBReview");
    const catsEl = document.getElementById("metricKBCats");
    const badgeEl = document.getElementById("kbStatsBadge");

    const total = stats.total_records || records.length || 0;
    const verified = stats.by_status?.VERIFIED || 0;
    const review = (stats.by_status?.NEEDS_REVIEW || 0) + (stats.by_status?.SAMPLE_REFERENCE || 0);
    const catsCount = Object.keys(stats.by_category || {}).length || 6;

    if (totalEl) totalEl.textContent = total;
    if (verifiedEl) verifiedEl.textContent = verified;
    if (reviewEl) reviewEl.textContent = review;
    if (catsEl) catsEl.textContent = catsCount;
    if (badgeEl) badgeEl.textContent = `${total} Records (${verified} Verified)`;

    this.renderKBTable(records);
  }

  renderKBTable(records) {
    const tbody = document.getElementById("kbTableBody");
    if (!tbody) return;

    if (!records || records.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No knowledge records match your filter. Click "Add Record" or "Import" to get started!</td></tr>`;
      return;
    }

    const categoryIcons = {
      flights: "✈️",
      airport: "🏢",
      hotels: "🏨",
      restaurants: "🍛",
      movies: "🎬",
      general: "📍"
    };

    const statusBadges = {
      VERIFIED: `<span class="badge-status ready" style="color:#10b981;background:rgba(16,185,129,0.1);">✅ Verified</span>`,
      SAMPLE_REFERENCE: `<span class="badge-status ready" style="color:#38bdf8;background:rgba(56,189,248,0.1);">📋 Sample</span>`,
      NEEDS_REVIEW: `<span class="badge-status ready" style="color:#f59e0b;background:rgba(245,158,11,0.1);">⚠️ Review</span>`,
      EXPIRED: `<span class="badge-status ready" style="color:#ef4444;background:rgba(239,68,68,0.1);">❌ Expired</span>`
    };

    tbody.innerHTML = records.map((r) => {
      const catIcon = categoryIcons[r.category] || "📄";
      const statusBadge = statusBadges[r.verification_status] || `<span class="badge-status ready">${r.verification_status}</span>`;
      const websiteLink = r.website
        ? `<a href="${this.escapeHtml(r.website)}" target="_blank" rel="noopener" style="color:#38bdf8;text-decoration:underline;">Visit Site ↗</a>`
        : "—";
      const updatedDate = r.updated_at ? new Date(r.updated_at).toLocaleDateString() : "—";
      const areaDisplay = r.area || r.location || "Bengaluru";
      const priceDisplay = r.price_info || "—";

      return `
        <tr>
          <td>
            <strong>${this.escapeHtml(r.name)}</strong><br>
            <small style="color:var(--text-secondary);font-size:11px;">${this.escapeHtml(r.record_id)}</small>
          </td>
          <td><span style="font-size:12px;">${catIcon} ${r.category.toUpperCase()}</span></td>
          <td>${this.escapeHtml(areaDisplay)}</td>
          <td><small style="color:var(--text-primary);">${this.escapeHtml(priceDisplay)}</small></td>
          <td>${statusBadge}</td>
          <td>${websiteLink}</td>
          <td><small>${updatedDate}</small></td>
          <td>
            <div style="display:flex;gap:4px;">
              <button class="btn-action" onclick="window.dashboard.openEditKBModal('${r.record_id}')" title="Edit Record">✏️</button>
              <button class="btn-action" style="color:#ef4444;" onclick="window.dashboard.deleteKBRecord('${r.record_id}', '${this.escapeHtml(r.name)}')" title="Delete Record">🗑️</button>
            </div>
          </td>
        </tr>
      `;
    }).join("");
  }

  openAddKBModal(record = null) {
    const modal = document.getElementById("kbRecordModal");
    const title = document.getElementById("modalKBTitle");
    const editId = document.getElementById("editKBRecordId");

    if (!modal) return;

    if (record) {
      if (title) title.textContent = "Edit Knowledge Record";
      if (editId) editId.value = record.record_id;
      document.getElementById("kbInputCategory").value = record.category || "hotels";
      document.getElementById("kbInputName").value = record.name || "";
      document.getElementById("kbInputArea").value = record.area || "";
      document.getElementById("kbInputLocation").value = record.location || "";
      document.getElementById("kbInputPrice").value = record.price_info || "";
      document.getElementById("kbInputStatus").value = record.verification_status || "NEEDS_REVIEW";
      document.getElementById("kbInputWebsite").value = record.website || "";
      document.getElementById("kbInputBookingUrl").value = record.booking_url || "";
      document.getElementById("kbInputSourceUrl").value = record.source_url || "";
      document.getElementById("kbInputDesc").value = record.description || "";
    } else {
      if (title) title.textContent = "Add Knowledge Record";
      if (editId) editId.value = "";
      document.getElementById("kbInputName").value = "";
      document.getElementById("kbInputArea").value = "";
      document.getElementById("kbInputLocation").value = "";
      document.getElementById("kbInputPrice").value = "";
      document.getElementById("kbInputWebsite").value = "";
      document.getElementById("kbInputBookingUrl").value = "";
      document.getElementById("kbInputSourceUrl").value = "";
      document.getElementById("kbInputDesc").value = "";
      document.getElementById("kbInputStatus").value = "NEEDS_REVIEW";
    }

    modal.classList.remove("hidden");
  }

  async openEditKBModal(recordId) {
    const record = await window.API.getKBRecord(recordId);
    if (record) {
      this.openAddKBModal(record);
    }
  }

  closeKBModal() {
    const modal = document.getElementById("kbRecordModal");
    if (modal) modal.classList.add("hidden");
  }

  async saveKBRecord() {
    const editId = document.getElementById("editKBRecordId")?.value;
    const name = document.getElementById("kbInputName")?.value?.trim();
    if (!name) {
      alert("Record name is required.");
      return;
    }

    const payload = {
      category: document.getElementById("kbInputCategory")?.value || "general",
      name: name,
      area: document.getElementById("kbInputArea")?.value?.trim() || null,
      location: document.getElementById("kbInputLocation")?.value?.trim() || null,
      price_info: document.getElementById("kbInputPrice")?.value?.trim() || null,
      verification_status: document.getElementById("kbInputStatus")?.value || "NEEDS_REVIEW",
      website: document.getElementById("kbInputWebsite")?.value?.trim() || null,
      booking_url: document.getElementById("kbInputBookingUrl")?.value?.trim() || null,
      source_url: document.getElementById("kbInputSourceUrl")?.value?.trim() || null,
      description: document.getElementById("kbInputDesc")?.value?.trim() || null
    };

    const saveBtn = document.getElementById("btnSaveKBRecord");
    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = "Saving...";
    }

    try {
      if (editId) {
        await window.API.updateKBRecord(editId, payload);
      } else {
        await window.API.createKBRecord(payload);
      }
      this.closeKBModal();
      await this.loadKBRecords();
    } catch (e) {
      alert(`Error saving record: ${e.message}`);
    } finally {
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.textContent = "Save Record";
      }
    }
  }

  async deleteKBRecord(recordId, recordName) {
    if (!confirm(`Are you sure you want to delete "${recordName}" (${recordId})?\nThis action cannot be undone.`)) {
      return;
    }
    const res = await window.API.deleteKBRecord(recordId, true);
    if (res?.status === "deleted") {
      await this.loadKBRecords();
    } else {
      alert(`Failed to delete record: ${res?.message || "Unknown error"}`);
    }
  }

  async handleKBFileImport(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!confirm(`Import knowledge records from "${file.name}"?`)) {
      event.target.value = "";
      return;
    }

    const res = await window.API.importKBFile(file);
    event.target.value = "";

    if (res?.status === "success") {
      alert(`Successfully imported ${res.imported} records!${res.errors?.length ? ` (${res.errors.length} skipped)` : ""}`);
      await this.loadKBRecords();
    } else {
      alert(`Import failed: ${res?.detail || "Please check file format (.json or .csv)"}`);
    }
  }

  async reindexFromKBTab() {
    const btn = document.getElementById("btnReindexKB");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Reindexing...";
    }
    await window.API.reindexRAG();
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🔄 Reindex RAG";
    }
    await this.loadKBRecords();
    alert("Knowledge Base and RAG embeddings successfully re-indexed!");
  }

  animateNumber(id, target) {
    const el = document.getElementById(id);
    if (!el) return;
    const current = parseInt(el.textContent.replace(/,/g, "")) || 0;
    const dur = 600;
    const t0 = performance.now();
    const step = (t) => {
      const p = Math.min((t - t0) / dur, 1);
      el.textContent = Math.round(current + (target - current) * p).toLocaleString();
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  escapeHtml(str) {
    if (!str) return "";
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
}

window.DashboardManager = DashboardManager;

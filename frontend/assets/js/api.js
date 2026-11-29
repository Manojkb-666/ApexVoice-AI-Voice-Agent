/**
 * AI Voice Agent - API Client
 * Connects frontend dashboard to FastAPI backend REST endpoints.
 */

const API_BASE = window.location.origin;

const API = {
  // Health & System status
  async getHealth() {
    try {
      const res = await fetch(`${API_BASE}/health`);
      return await res.json();
    } catch (e) {
      console.warn("Health check error:", e);
      return {
        status: "offline",
        database: "disconnected",
        mode: "Zero-Credential Development Mode",
        integrations: { twilio: false, openai: false, deepgram: false, ollama: false },
        ai_provider: {
          active_provider: "RULE_BASED",
          active_model: "rule-based-fallback",
          status: "fallback",
          ollama_available: false
        }
      };
    }
  },

  // Analytics
  async getAnalytics() {
    try {
      const res = await fetch(`${API_BASE}/api/analytics`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching analytics:", e);
      return null;
    }
  },

  // Call History
  async getCalls(filters = {}) {
    try {
      const params = new URLSearchParams();
      if (filters.status) params.append("status", filters.status);
      if (filters.intent) params.append("intent", filters.intent);
      if (filters.call_type) params.append("call_type", filters.call_type);
      if (filters.search) params.append("search", filters.search);
      if (filters.limit) params.append("limit", filters.limit);

      const url = `${API_BASE}/api/calls?${params.toString()}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching calls:", e);
      return [];
    }
  },

  // Individual Call Details
  async getCallDetails(callId) {
    try {
      const res = await fetch(`${API_BASE}/api/calls/${callId}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn(`Error fetching call ${callId}:`, e);
      return null;
    }
  },

  // End Call
  async endCall(callId) {
    try {
      const res = await fetch(`${API_BASE}/api/calls/${callId}/end`, { method: "POST" });
      return await res.json();
    } catch (e) {
      console.warn(`Error ending call ${callId}:`, e);
      return { status: "error", message: e.message };
    }
  },

  // Settings
  async getSettings() {
    try {
      const res = await fetch(`${API_BASE}/api/settings`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching settings:", e);
      return null;
    }
  },

  async updateSettings(settingsData) {
    try {
      const res = await fetch(`${API_BASE}/api/settings`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(settingsData)
      });
      return await res.json();
    } catch (e) {
      console.warn("Error updating settings:", e);
      return { status: "error", message: e.message };
    }
  },

  // RAG & Verified Knowledge Base
  async getRAGStatus() {
    try {
      const res = await fetch(`${API_BASE}/api/rag/status`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching RAG status:", e);
      return null;
    }
  },

  async queryRAG(query, topK = 3, threshold = null) {
    try {
      const payload = { query, top_k: topK };
      if (threshold !== null) payload.threshold = threshold;
      const res = await fetch(`${API_BASE}/api/rag/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error querying RAG knowledge base:", e);
      return { is_grounded: false, error: e.message, chunks: [] };
    }
  },

  async reindexRAG() {
    try {
      const res = await fetch(`${API_BASE}/api/rag/reindex`, { method: "POST" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error reindexing RAG:", e);
      return null;
    }
  },

  // Zero-Credential Demo & Simulation APIs
  async simulateStart(callerNumber = "+1 (555) 234-5678") {
    try {
      const form = new URLSearchParams();
      form.append("caller_number", callerNumber);
      const res = await fetch(`${API_BASE}/voice/simulate/start`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: form.toString()
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error starting simulated call:", e);
      return null;
    }
  },

  async simulateVoiceTurn(speech, callerNumber = "+1 (555) 234-5678", callSid = null) {
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || null;
      const res = await fetch(`${API_BASE}/voice/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_speech: speech,
          caller_number: callerNumber,
          call_sid: callSid,
          timezone: tz
        })
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error simulating turn:", e);
      return null;
    }
  },

  async simulateEnd(callSid) {
    try {
      const res = await fetch(`${API_BASE}/voice/simulate/end/${encodeURIComponent(callSid)}`, {
        method: "POST"
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error ending simulated call:", e);
      return null;
    }
  },

  // Knowledge Base Management APIs
  async getKBRecords(filters = {}) {
    try {
      const params = new URLSearchParams();
      if (filters.category) params.append("category", filters.category);
      if (filters.area) params.append("area", filters.area);
      if (filters.verification_status) params.append("verification_status", filters.verification_status);
      if (filters.search) params.append("search", filters.search);
      if (filters.limit) params.append("limit", filters.limit);
      if (filters.offset) params.append("offset", filters.offset);

      const res = await fetch(`${API_BASE}/api/kb/records?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching KB records:", e);
      return [];
    }
  },

  async getKBRecord(recordId) {
    try {
      const res = await fetch(`${API_BASE}/api/kb/records/${encodeURIComponent(recordId)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn(`Error fetching KB record ${recordId}:`, e);
      return null;
    }
  },

  async createKBRecord(record) {
    try {
      const res = await fetch(`${API_BASE}/api/kb/records`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(record)
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error creating KB record:", e);
      return null;
    }
  },

  async updateKBRecord(recordId, record) {
    try {
      const res = await fetch(`${API_BASE}/api/kb/records/${encodeURIComponent(recordId)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(record)
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn(`Error updating KB record ${recordId}:`, e);
      return null;
    }
  },

  async deleteKBRecord(recordId, confirm = true) {
    try {
      const res = await fetch(`${API_BASE}/api/kb/records/${encodeURIComponent(recordId)}?confirm=${confirm}`, {
        method: "DELETE"
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn(`Error deleting KB record ${recordId}:`, e);
      return null;
    }
  },

  async importKBFile(file) {
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_BASE}/api/kb/import`, {
        method: "POST",
        body: formData
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error importing KB file:", e);
      return null;
    }
  },

  async getKBCategories() {
    try {
      const res = await fetch(`${API_BASE}/api/kb/categories`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching KB categories:", e);
      return { categories: [] };
    }
  },

  async getKBStats() {
    try {
      const res = await fetch(`${API_BASE}/api/kb/stats`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (e) {
      console.warn("Error fetching KB stats:", e);
      return { total_records: 0, by_status: {}, by_category: {} };
    }
  }
};

window.API = API;

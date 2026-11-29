import json
import logging
import re
from typing import List, Dict, Any, Optional
import httpx
from backend.app.config import settings
from backend.app.schemas.voice import AIResponseOutput

logger = logging.getLogger("voice_agent.ollama")

class OllamaService:
    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout_seconds = timeout_seconds or settings.OLLAMA_TIMEOUT_SECONDS
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self, timeout: Optional[httpx.Timeout] = None) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=timeout or httpx.Timeout(self.timeout_seconds, connect=2.0),
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
            )
        return self._client

    async def close(self):
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def warm_up(self) -> bool:
        """
        Pre-loads the configured Ollama model into memory with keep_alive
        so the first customer turn avoids cold-start model loading latency.
        """
        if settings.AI_PROVIDER.lower().strip() not in ["auto", "ollama"]:
            return False
        diag = await self.check_availability()
        if not diag.get("available"):
            logger.info("Ollama warm-up skipped: daemon offline.")
            return False
        try:
            client = self._get_client()
            res = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [],
                    "keep_alive": settings.OLLAMA_KEEP_ALIVE
                },
                timeout=httpx.Timeout(15.0, connect=2.0)
            )
            if res.status_code == 200:
                logger.info(f"Ollama model '{self.model}' warmed up and kept alive ({settings.OLLAMA_KEEP_ALIVE}).")
                return True
        except Exception as e:
            logger.warning(f"Ollama warm-up failed (non-fatal): {e}")
        return False

    async def check_availability(self) -> Dict[str, Any]:
        """
        Probes the local Ollama daemon at GET /api/tags.
        Fast timeout (1.5s connect) ensures instant fallback when Ollama is not running.
        """
        tags_url = f"{self.base_url}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(1.5, connect=1.0)) as client:
                res = await client.get(tags_url)
                if res.status_code == 200:
                    data = res.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    # Check if requested model or model prefix is present
                    model_present = any(
                        self.model == m or m.startswith(self.model) or self.model.startswith(m.split(":")[0])
                        for m in models
                    )
                    return {
                        "available": True,
                        "model_present": model_present,
                        "models": models,
                        "active_model": self.model,
                        "error": None
                    }
                else:
                    return {
                        "available": False,
                        "model_present": False,
                        "models": [],
                        "active_model": self.model,
                        "error": f"Ollama returned HTTP {res.status_code}"
                    }
        except httpx.ConnectError:
            return {
                "available": False,
                "model_present": False,
                "models": [],
                "active_model": self.model,
                "error": f"Connection refused on {self.base_url} (Ollama daemon is not running)"
            }
        except httpx.TimeoutException:
            return {
                "available": False,
                "model_present": False,
                "models": [],
                "active_model": self.model,
                "error": f"Timeout connecting to Ollama at {self.base_url}"
            }
        except Exception as e:
            return {
                "available": False,
                "model_present": False,
                "models": [],
                "active_model": self.model,
                "error": str(e)
            }

    def _build_system_prompt(
        self,
        custom_system_prompt: Optional[str] = None,
        custom_knowledge: Optional[str] = None,
        has_history: bool = False
    ) -> str:
        raw_prompt = custom_system_prompt or settings.SYSTEM_PROMPT
        system_instruction = (
            raw_prompt
            .replace("{agent_name}", settings.AGENT_NAME)
            .replace("{business_name}", settings.BUSINESS_NAME)
        )
        knowledge = custom_knowledge or settings.BUSINESS_KNOWLEDGE
        turn_rule = (
            "This is a follow-up turn: do NOT repeat your greeting or re-introduce yourself."
            if has_history
            else "This is the first turn: introduce yourself briefly as Ava from ApexCloud Solutions."
        )

        return (
            f"{system_instruction}\n"
            f"Turn Rule: {turn_rule}\n\n"
            f"BUSINESS KNOWLEDGE:\n{knowledge}\n\n"
            "Return ONLY valid JSON matching:\n"
            '{"reply":"1-3 concise spoken sentences, plain prose, no markdown",'
            '"detected_intent":"pricing|demo|support|transfer|general",'
            '"confidence":0.95,'
            '"action":null,'
            '"call_resolved":true,'
            '"appointment_booked":false,'
            '"transfer_requested":false,'
            '"call_ended":false,'
            '"summary_note":"brief note"}'
        )

    async def generate_response(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
        custom_system_prompt: Optional[str] = None,
        custom_knowledge: Optional[str] = None
    ) -> Optional[AIResponseOutput]:
        """
        Sends conversation to local Ollama via POST /api/chat with format="json".
        Returns AIResponseOutput on success, or None on failure (triggering fallback).
        """
        # Security: validate and sanitize input length
        clean_user_message = (user_message or "").strip()[:1000]
        if not clean_user_message:
            return None

        system_prompt = self._build_system_prompt(
            custom_system_prompt,
            custom_knowledge,
            has_history=bool(conversation_history)
        )

        messages = [{"role": "system", "content": system_prompt}]

        # Include up to last 6 turns of conversation history for multi-turn dialogue context
        for turn in conversation_history[-6:]:
            role = "assistant" if turn.get("speaker") == "agent" else "user"
            msg = (turn.get("message") or "")[:500]
            if msg:
                messages.append({"role": role, "content": msg})

        messages.append({"role": "user", "content": clean_user_message})

        chat_url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "keep_alive": settings.OLLAMA_KEEP_ALIVE,
            "options": {
                "temperature": 0.25,
                "num_predict": 140,
                "num_ctx": settings.OLLAMA_NUM_CTX
            }
        }

        try:
            client = self._get_client()
            res = await client.post(
                chat_url,
                json=payload,
                timeout=httpx.Timeout(self.timeout_seconds, connect=2.0)
            )
            if res.status_code != 200:
                logger.warning(f"Ollama chat error HTTP {res.status_code}: {res.text[:200]}")
                return None

            data = res.json()
            raw_content = data.get("message", {}).get("content", "").strip()

            # Extract JSON if wrapped in markdown code blocks
            if "```" in raw_content:
                match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_content, re.DOTALL)
                if match:
                    raw_content = match.group(1)

            parsed = json.loads(raw_content)

            reply_text = parsed.get("reply") or parsed.get("response") or parsed.get("message")
            if not reply_text or not isinstance(reply_text, str) or not reply_text.strip():
                logger.warning("Ollama JSON missing valid 'reply' field; triggering fallback.")
                return None

            # Check for explicit farewell to guarantee call_ended flag
            t = clean_user_message.lower()
            farewell_detected = any(
                w in t for w in ["bye", "goodbye", "that's all", "that is all", "nothing else", "hang up"]
            )

            return AIResponseOutput(
                reply=reply_text.strip(),
                detected_intent=parsed.get("detected_intent", "general"),
                confidence=float(parsed.get("confidence", 0.95)),
                action=parsed.get("action"),
                call_resolved=bool(parsed.get("call_resolved", True)),
                appointment_booked=bool(parsed.get("appointment_booked", False)),
                transfer_requested=bool(parsed.get("transfer_requested", False)),
                call_ended=bool(parsed.get("call_ended", False)) or farewell_detected,
                summary_note=parsed.get("summary_note")
            )
        except httpx.ConnectError:
            logger.info(f"Ollama daemon not reachable on {self.base_url}.")
            return None
        except httpx.TimeoutException:
            logger.warning(f"Ollama inference timed out after {self.timeout_seconds}s.")
            return None
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse Ollama JSON response: {e}")
            return None
        except Exception as e:
            logger.warning(f"Unexpected error during Ollama generation: {e}")
            return None

    async def generate_call_summary(self, transcripts: List[Dict[str, str]]) -> Optional[str]:
        """
        Generates a concise 1-sentence call summary from transcripts using Ollama.
        """
        if not transcripts:
            return None

        text_block = "\n".join([
            f"{t.get('speaker', 'user')}: {(t.get('message') or '')[:200]}"
            for t in transcripts[-12:]
        ])

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a call analytics assistant. Summarize this customer telephone conversation "
                    "in 1 concise sentence highlighting the customer's intent and resolution."
                )
            },
            {"role": "user", "content": text_block}
        ]

        chat_url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 80}
        }

        try:
            timeout = httpx.Timeout(self.timeout_seconds, connect=2.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                res = await client.post(chat_url, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    summary = data.get("message", {}).get("content", "").strip()
                    if summary:
                        return summary
        except Exception as e:
            logger.warning(f"Ollama call summary error: {e}")
        return None

ollama_service = OllamaService()

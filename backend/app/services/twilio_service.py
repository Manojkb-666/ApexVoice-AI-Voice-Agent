import logging
from typing import Optional, Dict
from urllib.parse import urlparse, urlunparse
from twilio.twiml.voice_response import VoiceResponse, Gather, Dial, Say
from twilio.request_validator import RequestValidator
from backend.app.config import settings

logger = logging.getLogger("voice_agent.twilio")

class TwilioService:
    def __init__(self):
        self.account_sid = settings.TWILIO_ACCOUNT_SID
        self.phone_number = settings.TWILIO_PHONE_NUMBER
        self.voice = settings.TWILIO_VOICE

    @property
    def auth_token(self) -> str:
        return settings.TWILIO_AUTH_TOKEN

    @property
    def validator(self) -> Optional[RequestValidator]:
        token = settings.TWILIO_AUTH_TOKEN
        if not token or token.startswith("your_"):
            return None
        return RequestValidator(token)

    def validate_request(
        self,
        url: str,
        params: Dict[str, str],
        signature: Optional[str],
        headers: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Validate incoming Twilio webhook signature for security.
        Bypasses check in development mode or if VALIDATE_TWILIO_SIGNATURE is false.
        Handles reverse proxy/ngrok headers (X-Forwarded-Proto, X-Forwarded-Host, PUBLIC_URL).
        """
        if not settings.VALIDATE_TWILIO_SIGNATURE:
            return True

        validator = self.validator
        if not signature or not validator:
            logger.warning("Twilio signature validation requested but signature or auth token is missing.")
            return False

        # 1. Direct URL check
        if validator.validate(url, params, signature):
            return True

        # 2. Check against PUBLIC_URL if configured
        if settings.PUBLIC_URL and not settings.PUBLIC_URL.startswith("http://localhost"):
            parsed_req = urlparse(url)
            parsed_pub = urlparse(settings.PUBLIC_URL)
            reconstructed_url = urlunparse((
                parsed_pub.scheme,
                parsed_pub.netloc,
                parsed_req.path,
                parsed_req.params,
                parsed_req.query,
                parsed_req.fragment
            ))
            if validator.validate(reconstructed_url, params, signature):
                return True

        # 3. Check with X-Forwarded headers from reverse proxy / ngrok
        if headers:
            proto = headers.get("x-forwarded-proto")
            host = headers.get("x-forwarded-host") or headers.get("host")
            if proto and host:
                parsed_req = urlparse(url)
                forwarded_url = urlunparse((
                    proto,
                    host,
                    parsed_req.path,
                    parsed_req.params,
                    parsed_req.query,
                    parsed_req.fragment
                ))
                if validator.validate(forwarded_url, params, signature):
                    return True

        logger.warning(f"Twilio signature validation failed for URL: {url}")
        return False

    def build_welcome_twiml(self, greeting: str, action_url: str) -> str:
        """
        Initial TwiML: Speaks the welcome message and initiates Gather for customer speech.
        Configured with barge-in for immediate natural interruption and phone-call speech model.
        """
        response = VoiceResponse()
        gather = Gather(
            input="speech dtmf",
            action=action_url,
            method="POST",
            timeout=3,
            speech_timeout="auto",
            speech_model="phone_call",
            barge_in=True,
            action_on_empty_result=True,
            language="en-US"
        )
        gather.say(greeting, voice=self.voice, language="en-US")
        response.append(gather)

        # Fallback if silence on initial connection
        response.say("We did not detect any speech. Please let us know how we can help, or stay on the line.", voice=self.voice)
        retry_gather = Gather(
            input="speech dtmf",
            action=action_url,
            method="POST",
            timeout=4,
            speech_timeout="auto",
            speech_model="phone_call",
            barge_in=True,
            language="en-US"
        )
        response.append(retry_gather)
        return str(response)

    def build_conversation_turn_twiml(
        self,
        reply_text: str,
        action_url: str,
        end_call: bool = False,
        transfer_number: Optional[str] = None
    ) -> str:
        """
        Builds subsequent turn TwiML with the AI's spoken reply.
        If transfer_number is provided, dials the transfer number.
        If end_call is True, speaks farewell and hangs up.
        Otherwise, opens another Gather with barge-in enabled.
        """
        response = VoiceResponse()

        if transfer_number:
            response.say(reply_text, voice=self.voice, language="en-US")
            response.say("Transferring you to our support specialist now. Please hold.", voice=self.voice)
            dial = Dial()
            dial.number(transfer_number)
            response.append(dial)
            return str(response)

        if end_call:
            response.say(reply_text, voice=self.voice, language="en-US")
            response.say("Thank you for calling ApexCloud Solutions. Have a wonderful day. Goodbye!", voice=self.voice)
            response.hangup()
            return str(response)

        # Standard conversation turn with barge-in enabled
        gather = Gather(
            input="speech dtmf",
            action=action_url,
            method="POST",
            timeout=3,
            speech_timeout="auto",
            speech_model="phone_call",
            barge_in=True,
            language="en-US"
        )
        gather.say(reply_text, voice=self.voice, language="en-US")
        response.append(gather)

        # Secondary gather if caller is still thinking
        response.say("Are you still there? Please let me know if you need anything else.", voice=self.voice)
        followup_gather = Gather(
            input="speech dtmf",
            action=action_url,
            method="POST",
            timeout=4,
            speech_timeout="auto",
            speech_model="phone_call",
            barge_in=True,
            language="en-US"
        )
        response.append(followup_gather)
        return str(response)

    def build_silence_farewell_twiml(self) -> str:
        """
        Spoken when multiple consecutive empty results are detected,
        preventing dead air from indefinitely running telephone minutes.
        """
        response = VoiceResponse()
        response.say(
            "It seems we are not receiving any input. Please feel free to call us back whenever you are ready. Thank you, goodbye!",
            voice=self.voice,
            language="en-US"
        )
        response.hangup()
        return str(response)

    def build_media_stream_twiml(self, websocket_url: str) -> str:
        """
        Twilio Media Streams: Connects telephone call audio to bidirectional WebSocket.
        """
        response = VoiceResponse()
        connect = response.connect()
        connect.stream(url=websocket_url)
        return str(response)

twilio_service = TwilioService()

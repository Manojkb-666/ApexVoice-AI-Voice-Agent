// OPTIONAL — only needed if you upgrade to real phone calls later.
// 1. Copy this file and rename the copy to: config.js
// 2. Replace the placeholder text inside the quotes with your real keys.
// 3. Never share config.js publicly.

const CONFIG = {
  TWILIO_ACCOUNT_SID: "paste-your-twilio-account-sid-here",
  TWILIO_AUTH_TOKEN:  "paste-your-twilio-auth-token-here",
  TWILIO_PHONE_NUMBER:"+15551234567",

  DEEPGRAM_API_KEY:   "paste-your-deepgram-key-here",   // speech-to-text
  OPENAI_API_KEY:     "paste-your-openai-key-here"      // agent replies
};

// In a real backend you would read these from the server, never in browser code.

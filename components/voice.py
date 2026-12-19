"""
Voice Guidance (Text-to-Speech) & Optional Speech Recognition Component for SesameAI.
Uses browser Web Speech API with graceful fallback when unsupported or permission denied.
Never makes voice input compulsory.
"""
from __future__ import annotations

import html
import streamlit.components.v1 as components

_SPEECH_LANG_MAP = {
    "gu": "gu-IN",
    "hi": "hi-IN",
    "en": "en-IN",
}


def render_speaker_button(text_to_speak: str, lang: str = "gu", label: str = "🔊 સાંભળો") -> None:
    """
    Render a touch-friendly speaker button that reads `text_to_speak` aloud
    using window.speechSynthesis, with a clear fallback note if unsupported.
    """
    safe_text = html.escape(text_to_speak, quote=True)
    safe_label = html.escape(label)
    bcp47 = _SPEECH_LANG_MAP.get(lang, "en-IN")
    uid = abs(hash(text_to_speak + lang)) % 1000000

    widget_html = f"""
    <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;margin:4px 0;">
      <button id="spk-{uid}" onclick="speak_{uid}()"
        style="
          background:#F0FDF4; color:#14532D; border:2px solid #86EFAC;
          border-radius:10px; padding:8px 16px; font-size:15px; font-weight:700;
          cursor:pointer; display:inline-flex; align-items:center; gap:8px;
        ">
        {safe_label}
      </button>
      <span id="spk-msg-{uid}" style="font-size:12px;color:#475569;margin-left:8px;"></span>
    </div>
    <script>
      function speak_{uid}() {{
        const msgEl = document.getElementById('spk-msg-{uid}');
        if (!('speechSynthesis' in window)) {{
          msgEl.innerText = 'Voice output not supported on this browser; please read the text above.';
          return;
        }}
        try {{
          window.speechSynthesis.cancel();
          const utter = new SpeechSynthesisUtterance("{safe_text}");
          utter.lang = "{bcp47}";
          utter.rate = 0.92;
          const voices = window.speechSynthesis.getVoices();
          const match = voices.find(v => v.lang && v.lang.toLowerCase().startsWith("{lang}"));
          if (match) utter.voice = match;
          msgEl.innerText = '🔊 Playing...';
          utter.onend = () => {{ msgEl.innerText = ''; }};
          utter.onerror = () => {{ msgEl.innerText = 'Audio unavailable on this device.'; }};
          window.speechSynthesis.speak(utter);
        }} catch (e) {{
          msgEl.innerText = 'Audio unavailable on this device.';
        }}
      }}
    </script>
    """
    components.html(widget_html, height=54)


def render_optional_voice_input(lang: str = "gu") -> None:
    """
    Render an optional browser SpeechRecognition helper with visible microphone status
    and clear permission/compatibility fallback (never pretends voice works if unsupported).
    """
    bcp47 = _SPEECH_LANG_MAP.get(lang, "en-IN")
    widget_html = f"""
    <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
                background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:10px 12px;">
      <button onclick="startMic()"
        style="
          background:#FFFFFF;color:#0F172A;border:1px solid #CBD5E1;border-radius:8px;
          padding:6px 12px;font-size:13px;font-weight:600;cursor:pointer;
        ">
        🎙️ Speak Place Name (Optional)
      </button>
      <span id="mic-status" style="font-size:12px;color:#475569;margin-left:8px;">
        Microphone idle (optional — you can always type or use buttons).
      </span>
      <div id="mic-transcript" style="font-size:13px;font-weight:600;color:#14532D;margin-top:6px;"></div>
    </div>
    <script>
      function startMic() {{
        const statusEl = document.getElementById('mic-status');
        const outEl = document.getElementById('mic-transcript');
        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SR) {{
          statusEl.style.color = '#D97706';
          statusEl.innerText = 'Voice recognition is not supported in this browser. Please type the name below.';
          return;
        }}
        try {{
          const rec = new SR();
          rec.lang = "{bcp47}";
          rec.interimResults = false;
          rec.maxAlternatives = 1;
          statusEl.style.color = '#0284C7';
          statusEl.innerText = 'Listening... Allow microphone permission if prompted.';
          rec.onresult = (ev) => {{
            const text = ev.results[0][0].transcript;
            statusEl.style.color = '#166534';
            statusEl.innerText = 'Heard! Copy or type this into the box below:';
            outEl.innerText = text;
          }};
          rec.onerror = (ev) => {{
            statusEl.style.color = '#DC2626';
            statusEl.innerText = 'Microphone unavailable (' + ev.error + '). Please type manually.';
          }};
          rec.start();
        }} catch (e) {{
          statusEl.style.color = '#DC2626';
          statusEl.innerText = 'Could not start microphone. Please type manually.';
        }}
      }}
    </script>
    """
    components.html(widget_html, height=84)

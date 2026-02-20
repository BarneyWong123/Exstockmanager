import os
from flask import Flask, request, jsonify
from email_parser import (
    is_addressed_to_barney,
    should_reply,
    is_acknowledgement_only,
    extract_rrp_info,
    extract_conditions,
    extract_po_number,
    extract_sender_short_name,
    strip_email_thread,
)
from response_generator import ResponseGenerator

app = Flask(__name__)

# Simple API key auth — set BARNEYBOT_API_KEY in Render env vars
API_KEY = os.environ.get("BARNEYBOT_API_KEY", "")

# Initialize generator once
generator = ResponseGenerator()


def check_api_key():
    """Validate API key from request header if one is configured."""
    if not API_KEY:
        return True  # No key configured, allow all (dev mode)
    auth_header = request.headers.get("X-API-Key", "")
    return auth_header == API_KEY


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "agent": "BarneyBot"})


@app.route("/process-email", methods=["POST"])
def process_email():
    """
    Process an incoming email and return a draft reply (or skip reason).

    Headers:
        X-API-Key: your-secret-key (required if BARNEYBOT_API_KEY is set)

    Expected JSON body:
    {
        "sender_name": "Michelle H",
        "subject": "SRI KOTA - IN25004097",
        "body": "Dear @Barney W ...",
        "to": "Barney W",
        "cc": "Shwuni Ng; Izaaz M"
    }

    Returns:
    {
        "action": "reply" | "skip",
        "reply_html": "<html>...</html>" (if reply),
        "skip_reason": "..." (if skip),
        "parsed": { ... }
    }
    """
    if not check_api_key():
        return jsonify({"error": "Unauthorized — invalid API key"}), 401

    data = request.get_json(force=True, silent=True)

    if not data:
        return jsonify({"error": "No JSON body provided"}), 400

    sender_name = data.get("sender_name", "")
    subject = data.get("subject", "")
    body = data.get("body", "")

    # --- Parse ---
    rrp_info = extract_rrp_info(body)
    conditions = extract_conditions(body)
    po_number = extract_po_number(body)
    short_name = extract_sender_short_name(sender_name)
    first_msg = strip_email_thread(body)

    parsed = {
        "sender_short_name": short_name,
        "rrp_info": rrp_info,
        "conditions": conditions,
        "po_number": po_number,
        "first_message_preview": first_msg[:200],
    }

    # --- Filter checks ---

    # 1. Is this addressed to Barney?
    if not is_addressed_to_barney(body):
        return jsonify({
            "action": "skip",
            "skip_reason": "Not addressed to @Barney W",
            "parsed": parsed,
        })

    # 2. Should we reply? (skip "Done" emails)
    if not should_reply(body):
        return jsonify({
            "action": "skip",
            "skip_reason": "Completion indicator found (Done/Inv/DO)",
            "parsed": parsed,
        })

    # 3. Skip pure acknowledgements
    if is_acknowledgement_only(body):
        return jsonify({
            "action": "skip",
            "skip_reason": "Acknowledgement only (Noted/Received/Thanks)",
            "parsed": parsed,
        })

    # --- Generate reply ---
    reply_html = generator.generate_reply(sender_name, subject, body)

    if reply_html is None:
        return jsonify({
            "action": "skip",
            "skip_reason": "Could not generate reply (model returned NO_REPLY or offline with insufficient data)",
            "parsed": parsed,
        })

    return jsonify({
        "action": "reply",
        "reply_html": reply_html,
        "parsed": parsed,
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"BarneyBot API starting on port {port}")
    print(f"API Key: {'configured' if API_KEY else 'NOT SET (open access)'}")
    app.run(host="0.0.0.0", port=port, debug=False)

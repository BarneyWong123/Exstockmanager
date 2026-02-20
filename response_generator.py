from openai import OpenAI
from config import Config
from system_prompt import BARNEYBOT_SYSTEM_PROMPT
from email_parser import (
    extract_rrp_info,
    extract_conditions,
    extract_po_number,
    extract_sender_short_name,
)


class ResponseGenerator:
    """Generates email draft replies using OpenAI with BarneyBot persona.
    Falls back to rule-based templates when offline."""

    def __init__(self):
        self.client = OpenAI(api_key=Config.OPENAI_API_KEY)
        self.model = Config.OPENAI_MODEL

    def generate_reply(self, sender_name: str, subject: str, body: str) -> str | None:
        """
        Generate a draft reply for the given email.
        Returns the HTML reply body, or None if no reply should be sent.
        Tries OpenAI first, falls back to rule-based templates if offline.
        """
        # Pre-extract structured info
        rrp_info = extract_rrp_info(body)
        conditions = extract_conditions(body)
        po_number = extract_po_number(body)
        short_name = extract_sender_short_name(sender_name)

        # Try OpenAI first
        reply = self._try_openai(sender_name, short_name, subject, body, rrp_info, conditions, po_number)

        if reply is not None:
            return reply

        # Fallback: rule-based template
        print("[Fallback] Using offline rule-based template")
        return self._rule_based_reply(short_name, rrp_info, conditions, po_number)

    def _try_openai(self, sender_name, short_name, subject, body, rrp_info, conditions, po_number) -> str | None:
        """Attempt to generate reply via OpenAI. Returns None on failure."""
        context_parts = [
            f"Sender: {sender_name} (short name: {short_name})",
            f"Subject: {subject}",
            f"Email body:\n{body[:2000]}",
        ]

        if rrp_info["type"] != "unknown":
            if rrp_info["type"] == "non_rrp":
                context_parts.append("RRP Status: Non-RRP")
            else:
                context_parts.append(f"RRP Status: RRP {rrp_info['number']}")

        if conditions:
            context_parts.append(f"Conditions detected: {', '.join(conditions)}")

        if po_number:
            context_parts.append(f"PO Number: {po_number}")

        user_prompt = (
            "Draft a reply to this email. Follow the system prompt rules EXACTLY.\n\n"
            + "\n".join(context_parts)
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": BARNEYBOT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=300,
                timeout=15,  # Fail fast if offline
            )

            reply = response.choices[0].message.content.strip()

            if "NO_REPLY" in reply:
                return None

            return reply

        except Exception as e:
            print(f"[OpenAI] Unavailable ({type(e).__name__}): {e}")
            return None  # Signal to use fallback

    def _rule_based_reply(self, short_name: str, rrp_info: dict, conditions: list, po_number: str | None) -> str | None:
        """
        Generate reply using rule-based templates (offline fallback).
        Returns None if not enough info to generate a meaningful reply.
        """
        # Build the action phrase
        if rrp_info["type"] == "non_rrp":
            action = "Kindly proceed to send ex-stock under non-RRP"
        elif rrp_info["type"] == "rrp":
            action = f"Kindly proceed to send ex-stock under RRP {rrp_info['number']}"
        elif po_number:
            action = f"Kindly proceed with delivery for {po_number}"
        else:
            # Not enough structured info to generate a confident reply offline
            print("[Fallback] Not enough structured data for rule-based reply")
            return None

        # Append conditions
        if conditions:
            action += " " + " ".join(conditions)

        # Append PO if we have RRP + PO
        if po_number and rrp_info["type"] != "unknown":
            action += f" for {po_number}"

        action += "."

        # Format as HTML
        reply = (
            f"Dear @{short_name}, <br>\n"
            f"<br>\n"
            f"{action}\n"
            f"<br><br>\n"
            f"Thank you. \n"
            f"<br><br>\n"
            f"Warm regards,"
        )

        return reply

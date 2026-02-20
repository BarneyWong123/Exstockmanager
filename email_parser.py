import re
from typing import Optional


def strip_email_thread(body: str) -> str:
    """
    Strip quoted email thread from body, keeping only the first/latest message.
    Outlook threads typically have signature blocks and 'From:' headers separating replies.
    """
    # Split on common reply separators
    separators = [
        r"\n\s*From:",                          # Outlook-style "From:" header
        r"\n\s*-{3,}\s*Original Message",       # "--- Original Message ---"
        r"\n\s*On\s+\d{1,2}/\d{1,2}/\d{2,4}",  # "On 15/11/2025, ..."
    ]

    first_message = body
    for sep in separators:
        match = re.search(sep, first_message, re.IGNORECASE)
        if match:
            first_message = first_message[:match.start()]

    # Also try to cut at signature blocks (Warm regards, etc.)
    sig_match = re.search(r"\n\s*(?:Warm\s+)?[Rr]egards,", first_message)
    if sig_match:
        first_message = first_message[:sig_match.start()]

    return first_message.strip() if first_message.strip() else body[:500]


def is_addressed_to_barney(body: str, sender_name: str = "") -> bool:
    """
    Check if the FIRST message in the email is addressed to @Barney W.
    Only checks the first message, not the full thread.
    """
    first_msg = strip_email_thread(body).lower()

    patterns = [
        r"@barney\s*w\b",
        r"@barney\s*wong\b",
        r"dear\s+barney",
        r"hi\s+barney",
        r"hello\s+barney",
    ]

    for pattern in patterns:
        if re.search(pattern, first_msg):
            return True

    return False


def extract_rrp_info(body: str) -> dict:
    """
    Extract RRP status from the first message only.
    Returns:
        {"type": "non_rrp"} if non-RRP
        {"type": "rrp", "number": "12345"} if RRP with number
        {"type": "unknown"} if no RRP info found
    """
    first_msg = strip_email_thread(body).lower()

    # Check for non-RRP first
    non_rrp_patterns = [
        r"non[\s\-]?rrp",
        r"not\s+under\s+rrp",
        r"no\s+rrp",
    ]
    for pattern in non_rrp_patterns:
        if re.search(pattern, first_msg):
            return {"type": "non_rrp"}

    # Check for RRP with number
    rrp_match = re.search(r"rrp\s*[#:]?\s*(\d+)", first_msg)
    if rrp_match:
        return {"type": "rrp", "number": rrp_match.group(1)}

    return {"type": "unknown"}


def extract_conditions(body: str) -> list:
    """
    Extract timing and delivery conditions from the first message only.
    Returns a list of condition strings.
    """
    first_msg = strip_email_thread(body).lower()
    conditions = []

    # Check for "upon customer request"
    if re.search(r"upon\s+customer\s+request", first_msg):
        conditions.append("upon customer request")

    # Check for specific send dates like "send on 15/11/2025"
    date_match = re.search(
        r"send\s+(?:on|by)\s+(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})", first_msg
    )
    if date_match:
        conditions.append(f"on {date_match.group(1)}")

    # Check for expected delivery date
    edd_match = re.search(
        r"expected\s+delivery\s+date[:\s]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
        first_msg,
    )
    if edd_match:
        conditions.append(f"on expected delivery date ({edd_match.group(1)})")
    elif re.search(r"expected\s+delivery\s+date", first_msg):
        conditions.append("on expected delivery date")

    # Check for "as per delivery date"
    if re.search(r"as\s+per\s+delivery\s+date", first_msg):
        conditions.append("as per delivery date")

    # Check for "send by tomorrow"
    if re.search(r"send\s+by\s+tomorrow", first_msg):
        conditions.append("by tomorrow")

    # Check for "immediate" or "immediately"
    if re.search(r"immediate(?:ly)?", first_msg):
        conditions.append("with immediate delivery")

    return conditions


def extract_po_number(body: str) -> Optional[str]:
    """Extract PO number from the first message (e.g., PO2511006025)."""
    first_msg = strip_email_thread(body)
    match = re.search(r"PO\s*(\d{8,})", first_msg, re.IGNORECASE)
    if match:
        return f"PO{match.group(1)}"
    return None


def should_reply(body: str) -> bool:
    """
    Determine if we should reply to this email.
    Returns False if the first message indicates completion (e.g., 'Done Inv/DO').
    """
    first_msg = strip_email_thread(body).lower()

    # Skip if email indicates completion
    skip_patterns = [
        r"done\s*[-:]\s*inv",         # "Done - Inv", "Done: Inv"
        r"done\s*[-:]\s*do",          # "Done - DO"
        r"done\s*[-:]\s*inv/do",      # "Done - Inv/DO"
        r"done\s+inv",                 # "Done Inv"
        r"done\s+do",                  # "Done DO"  
        r"done\s+inv/do",             # "Done Inv/DO"
        r"done\s*[-:]\s*s\d+",        # "Done - S500050956"
        r"done\s+delivery",
        r"noted\s+on\s+delivery",
        r"done\s*[-.]",               # Generic "Done -" or "Done."
    ]

    for pattern in skip_patterns:
        if re.search(pattern, first_msg):
            return False

    return True


def is_acknowledgement_only(body: str) -> bool:
    """
    Check if the email is just an acknowledgement that doesn't need a reply.
    E.g., 'Noted', 'Thank you', 'Thanks', 'Received', etc.
    """
    first_msg = strip_email_thread(body).lower()

    # Strip greeting lines like "Dear @Barney W," or "Hi Barney,"
    clean = re.sub(r"(?:dear|hi|hello)\s+@?[\w\s]+[,.]?\s*", "", first_msg).strip()
    # Strip signatures
    clean = re.sub(r"(?:warm\s+)?regards,?\s*$", "", clean).strip()
    clean = re.sub(r"thank\s+you\.?\s*$", "", clean).strip()
    # Strip mailto links and other noise
    clean = re.sub(r"<mailto:[^>]+>", "", clean).strip()
    # Strip leading/trailing whitespace and newlines
    clean = clean.strip()

    ack_patterns = [
        r"^noted\.?$",
        r"^received\.?$",
        r"^thanks?\.?$",
        r"^ok\.?$",
        r"^okay\.?$",
    ]

    for pattern in ack_patterns:
        if re.search(pattern, clean):
            return True

    return False


def extract_sender_short_name(sender_name: str) -> str:
    """
    Convert a full sender name to the short @Name format.
    E.g., 'Chan Yee Fong' -> 'Chan YF'
    E.g., 'Shwuni Ng' -> 'Shwuni Ng'
    """
    if not sender_name:
        return "Team"

    parts = sender_name.strip().split()
    if len(parts) <= 2:
        return sender_name.strip()

    # For names with 3+ parts, use first name + initials of remaining
    first = parts[0]
    initials = "".join(p[0].upper() for p in parts[1:] if p)
    return f"{first} {initials}"

import re
from typing import Optional


def is_addressed_to_barney(body: str, sender_name: str = "") -> bool:
    """
    Check if the email is addressed to @Barney W or contains a direct mention.
    Also checks the To field implicitly (caller should check To field separately).
    """
    body_lower = body.lower()

    # Check for direct @mention in body
    patterns = [
        r"@barney\s*w\b",
        r"@barney\s*wong\b",
        r"dear\s+barney",
        r"hi\s+barney",
        r"hello\s+barney",
    ]

    for pattern in patterns:
        if re.search(pattern, body_lower):
            return True

    return False


def extract_rrp_info(body: str) -> dict:
    """
    Extract RRP status from email body.
    Returns:
        {"type": "non_rrp"} if non-RRP
        {"type": "rrp", "number": "12345"} if RRP with number
        {"type": "unknown"} if no RRP info found
    """
    body_lower = body.lower()

    # Check for non-RRP first
    non_rrp_patterns = [
        r"non[\s\-]?rrp",
        r"not\s+under\s+rrp",
        r"no\s+rrp",
    ]
    for pattern in non_rrp_patterns:
        if re.search(pattern, body_lower):
            return {"type": "non_rrp"}

    # Check for RRP with number
    rrp_match = re.search(r"rrp\s*[#:]?\s*(\d+)", body_lower)
    if rrp_match:
        return {"type": "rrp", "number": rrp_match.group(1)}

    return {"type": "unknown"}


def extract_conditions(body: str) -> list:
    """
    Extract timing and delivery conditions from email body.
    Returns a list of condition strings.
    """
    conditions = []
    body_lower = body.lower()

    # Check for "upon customer request"
    if re.search(r"upon\s+customer\s+request", body_lower):
        conditions.append("upon customer request")

    # Check for specific send dates like "send on 15/11/2025"
    date_match = re.search(
        r"send\s+(?:on|by)\s+(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})", body_lower
    )
    if date_match:
        conditions.append(f"on {date_match.group(1)}")

    # Check for expected delivery date
    edd_match = re.search(
        r"expected\s+delivery\s+date[:\s]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
        body_lower,
    )
    if edd_match:
        conditions.append(f"on expected delivery date ({edd_match.group(1)})")
    elif re.search(r"expected\s+delivery\s+date", body_lower):
        conditions.append("on expected delivery date")

    # Check for "as per delivery date"
    if re.search(r"as\s+per\s+delivery\s+date", body_lower):
        conditions.append("as per delivery date")

    # Check for "send by tomorrow"
    if re.search(r"send\s+by\s+tomorrow", body_lower):
        conditions.append("by tomorrow")

    # Check for "immediate" or "immediately"
    if re.search(r"immediate(?:ly)?", body_lower):
        conditions.append("with immediate delivery")

    return conditions


def extract_po_number(body: str) -> Optional[str]:
    """Extract PO number from email body (e.g., PO2511006025)."""
    match = re.search(r"PO\s*(\d{8,})", body, re.IGNORECASE)
    if match:
        return f"PO{match.group(1)}"
    return None


def should_reply(body: str) -> bool:
    """
    Determine if we should reply to this email.
    Returns False if the email indicates completion (e.g., 'Done Inv/DO').
    """
    body_lower = body.lower()

    # Skip if email indicates completion
    skip_patterns = [
        r"done\s+inv",
        r"done\s+do",
        r"done\s+inv/do",
        r"done\s+delivery",
        r"noted\s+on\s+delivery",
    ]

    for pattern in skip_patterns:
        if re.search(pattern, body_lower):
            return False

    return True


def is_acknowledgement_only(body: str) -> bool:
    """
    Check if the email is just an acknowledgement that doesn't need a reply.
    E.g., 'Noted', 'Thank you', 'Thanks', 'Received', etc.
    """
    # Strip common greetings/signatures and check if body is just an ack
    clean = re.sub(r"(?:dear|hi|hello)\s+\w+[,.]?\s*", "", body.lower()).strip()
    clean = re.sub(r"(?:warm\s+)?regards,?\s*$", "", clean).strip()
    clean = re.sub(r"thank\s+you\.?\s*$", "", clean).strip()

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

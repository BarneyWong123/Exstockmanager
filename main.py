import time
import sys
from datetime import datetime

from config import Config
from outlook_client import OutlookClient
from email_parser import (
    is_addressed_to_barney,
    should_reply,
    is_acknowledgement_only,
)
from response_generator import ResponseGenerator


def process_email(email: dict, outlook: OutlookClient, generator: ResponseGenerator):
    """Process a single email: parse, generate reply, create draft."""
    sender = email["sender_name"]
    subject = email["subject"]
    body = email["body"]
    mail_item = email["mail_item"]

    print(f"\n  Processing: [{sender}] {subject}")

    # --- Filter checks ---

    # 1. Is this addressed to Barney?
    if not is_addressed_to_barney(body):
        print(f"  -> Skipped (not addressed to @Barney W)")
        return False

    # 2. Should we reply? (skip "Done" emails)
    if not should_reply(body):
        print(f"  -> Skipped (completion indicator found)")
        outlook.mark_as_read(mail_item)
        return False

    # 3. Skip pure acknowledgements
    if is_acknowledgement_only(body):
        print(f"  -> Skipped (acknowledgement only)")
        outlook.mark_as_read(mail_item)
        return False

    # --- Generate reply ---
    print(f"  -> Generating reply...")
    reply_body = generator.generate_reply(sender, subject, body)

    if reply_body is None:
        print(f"  -> No reply needed (model returned NO_REPLY)")
        outlook.mark_as_read(mail_item)
        return False

    # --- Create draft reply in Outlook ---
    print(f"  -> Creating draft reply...")
    success = outlook.create_draft_reply(mail_item, reply_body)

    if success:
        outlook.mark_as_read(mail_item)
        print(f"  [OK] Draft created successfully")
        print(f"  Reply preview: {reply_body[:150]}...")
    else:
        print(f"  [FAIL] Failed to create draft")

    return success


def run_once(outlook: OutlookClient, generator: ResponseGenerator):
    """Run a single check of the inbox."""
    emails = outlook.get_unread_emails(limit=20)

    if not emails:
        return 0

    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Found {len(emails)} unread email(s)")

    drafts_created = 0
    for email in emails:
        try:
            if process_email(email, outlook, generator):
                drafts_created += 1
        except Exception as e:
            print(f"  [ERROR] Error processing email: {e}")
            continue

    return drafts_created


def main():
    print("=" * 60)
    print("  BarneyBot - Email Draft Agent")
    print("  Barney Wong | Clinical Sales | Biomed Global")
    print("=" * 60)

    # --- Validate config ---
    if not Config.OPENAI_API_KEY:
        print("\n[ERROR] OPENAI_API_KEY not set in .env")
        sys.exit(1)

    print(f"\nModel: {Config.OPENAI_MODEL}")
    print(f"Poll interval: {Config.POLL_INTERVAL_SECONDS}s")
    print(f"Monitoring folder: {Config.OUTLOOK_FOLDER}")

    # --- Connect to Outlook ---
    print("\nConnecting to Outlook...")
    outlook = OutlookClient(
        account_name=Config.OUTLOOK_ACCOUNT,
        folder_name=Config.OUTLOOK_FOLDER,
    )
    if not outlook.connect():
        print("[ERROR] Could not connect to Outlook. Make sure Outlook is running.")
        sys.exit(1)

    # --- Initialize response generator ---
    generator = ResponseGenerator()
    print("OpenAI client initialized.")

    # --- Main loop ---
    print(f"\n{'-' * 60}")
    print("Monitoring inbox... Press Ctrl+C to stop.\n")

    try:
        while True:
            try:
                drafts = run_once(outlook, generator)
                if drafts > 0:
                    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Created {drafts} draft(s)")
            except Exception as e:
                print(f"\n[ERROR] {e}")

            time.sleep(Config.POLL_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print("\n\nBarneyBot stopped. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()

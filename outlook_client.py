import win32com.client
from datetime import datetime


class OutlookClient:
    """Outlook COM automation client for reading emails and creating draft replies."""

    def __init__(self, account_name=None, folder_name=None):
        self.outlook = None
        self.namespace = None
        self.account_name = account_name  # e.g., "barney.w@biomedglobal.com"
        self.folder_name = folder_name    # e.g., "Exstock to send"

    def connect(self):
        """Connect to the running Outlook instance via COM."""
        try:
            self.outlook = win32com.client.Dispatch("Outlook.Application")
            self.namespace = self.outlook.GetNamespace("MAPI")
            user = self.namespace.CurrentUser
            print(f"[Outlook] Connected as: {user.Name}")
            return True
        except Exception as e:
            print(f"[Outlook] Error connecting: {e}")
            return False

    def _get_target_folder(self):
        """Get the target folder to monitor. Only uses the configured folder, no Inbox fallback."""
        if self.folder_name and self.account_name:
            root = self.namespace.Folders(self.account_name)
            folder = root.Folders(self.folder_name)
            return folder
        elif self.folder_name:
            # Try to find folder under all stores
            for store in self.namespace.Folders:
                try:
                    folder = store.Folders(self.folder_name)
                    print(f"[Outlook] Found '{self.folder_name}' under '{store.Name}'")
                    return folder
                except Exception:
                    continue
            raise RuntimeError(f"Folder '{self.folder_name}' not found in any store.")
        else:
            raise RuntimeError("No folder configured. Set OUTLOOK_FOLDER in .env.")

    def get_unread_emails(self, limit=20):
        """
        Fetch unread emails from the target folder.
        Returns a list of dicts with email metadata + the raw COM MailItem reference.
        """
        if not self.namespace:
            if not self.connect():
                return []

        try:
            folder = self._get_target_folder()
            items = folder.Items
            items.Sort("[ReceivedTime]", True)  # Most recent first

            # Filter for unread only
            unread_items = items.Restrict("[Unread] = True")

            emails = []
            count = 0

            for item in unread_items:
                if count >= limit:
                    break

                try:
                    # Only process MailItems (Class 43), skip meetings/etc
                    if item.Class != 43:
                        continue

                    # Extract CC recipients
                    cc_list = []
                    for recipient in item.Recipients:
                        # Type 2 = CC, Type 3 = BCC
                        if recipient.Type == 2:
                            cc_list.append({
                                "name": recipient.Name,
                                "address": self._get_smtp_address(recipient),
                            })

                    emails.append({
                        "sender_name": item.SenderName,
                        "sender_email": self._get_sender_email(item),
                        "subject": item.Subject or "",
                        "body": item.Body or "",
                        "html_body": item.HTMLBody or "",
                        "cc_list": cc_list,
                        "received_time": str(item.ReceivedTime),
                        "mail_item": item,  # Keep COM reference for reply
                    })
                    count += 1

                except Exception:
                    continue

            return emails

        except Exception as e:
            print(f"[Outlook] Error fetching emails: {e}")
            return []

    def create_draft_reply(self, mail_item, html_body):
        """
        Create a draft reply to the given mail item.
        The reply preserves all original CC recipients.
        """
        try:
            reply = mail_item.Reply()

            # Preserve original CC recipients
            for recipient in mail_item.Recipients:
                if recipient.Type == 2:  # CC
                    reply.Recipients.Add(recipient.Address or recipient.Name)

            # Set HTML body -- Outlook will append the original email thread below
            reply.HTMLBody = html_body + reply.HTMLBody

            reply.Save()  # Save as draft
            print(f"[Outlook] Draft reply created for: {mail_item.Subject}")
            return True

        except Exception as e:
            print(f"[Outlook] Error creating draft reply: {e}")
            return False

    def mark_as_read(self, mail_item):
        """Mark an email as read after processing."""
        try:
            mail_item.UnRead = False
            mail_item.Save()
        except Exception as e:
            print(f"[Outlook] Error marking as read: {e}")

    def _get_sender_email(self, mail_item):
        """Extract the sender's SMTP email address."""
        try:
            if mail_item.SenderEmailType == "EX":
                # Exchange address -- resolve to SMTP
                sender = mail_item.Sender
                if sender:
                    prop = sender.GetExchangeUser()
                    if prop:
                        return prop.PrimarySmtpAddress
            return mail_item.SenderEmailAddress or ""
        except Exception:
            return mail_item.SenderEmailAddress or ""

    def _get_smtp_address(self, recipient):
        """Extract SMTP address from a Recipient COM object."""
        try:
            prop_accessor = recipient.PropertyAccessor
            # PR_SMTP_ADDRESS property tag
            smtp = prop_accessor.GetProperty(
                "http://schemas.microsoft.com/mapi/proptag/0x39FE001E"
            )
            return smtp
        except Exception:
            return recipient.Address or ""

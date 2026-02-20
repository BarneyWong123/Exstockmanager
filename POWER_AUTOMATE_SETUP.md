# BarneyBot — Power Automate Setup Guide

Run BarneyBot 24/7 in the cloud, even with your PC off. No admin access needed.

## Architecture

```
[Email arrives in "Exstock to send"]
        |
[Power Automate Trigger]
        |
[HTTP POST to BarneyBot API (Render.com)]
        |
[Parse email + generate reply via OpenAI]
        |
    reply?  ──Yes──> [Save as Draft in Outlook]
        |
       No ──> [Log to Excel / Notify via Teams]
```

---

## Step 1: Deploy BarneyBot API to Render.com

1. Go to [render.com](https://render.com) and sign up (free)
2. Click **New** → **Web Service**
3. Connect your GitHub repo: `BarneyWong123/Exstockmanager`
4. Configure:
   - **Name**: `barneybot-api`
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements-cloud.txt`
   - **Start Command**: `gunicorn api:app`
   - **Plan**: Free
5. Add **Environment Variables**:
   | Key | Value |
   |-----|-------|
   | `OPENAI_API_KEY` | *(your OpenAI API key)* |
   | `BARNEYBOT_API_KEY` | *(make up a secret, e.g. `bbot-secret-2025`)* |
6. Click **Deploy**
7. Note your URL: `https://barneybot-api.onrender.com`
8. Test: visit `https://barneybot-api.onrender.com/health` — should show `{"status": "ok"}`

---

## Step 2: Create the Power Automate Flow

1. Go to [make.powerautomate.com](https://make.powerautomate.com)
2. Click **Create** → **Automated cloud flow**
3. Name: `BarneyBot - Exstock Email Processor`

### 2a. Trigger: When a new email arrives

4. Search: **"When a new email arrives (V3)"** — Office 365 Outlook
5. Configure:
   - **Folder**: Click folder icon → navigate to **Exstock to send**
   - **Include Attachments**: No
   - **Only with Attachments**: No

### 2b. Action: Call BarneyBot API

6. Click **+ New step** → search **"HTTP"**
7. Configure:
   - **Method**: `POST`
   - **URI**: `https://barneybot-api.onrender.com/process-email`
   - **Headers**:
     ```
     Content-Type: application/json
     X-API-Key: bbot-secret-2025
     ```
   - **Body** (click "Switch to text mode" if needed):
     ```json
     {
       "sender_name": "@{triggerOutputs()?['body/from']}",
       "subject": "@{triggerOutputs()?['body/subject']}",
       "body": "@{triggerOutputs()?['body/bodyPreview']}",
       "to": "@{triggerOutputs()?['body/toRecipients']}",
       "cc": "@{triggerOutputs()?['body/ccRecipients']}"
     }
     ```

### 2c. Action: Parse the API Response

8. Click **+ New step** → search **"Parse JSON"**
9. **Content**: Select `Body` from the HTTP action
10. **Schema** (paste this):
    ```json
    {
      "type": "object",
      "properties": {
        "action": {"type": "string"},
        "reply_html": {"type": "string"},
        "skip_reason": {"type": "string"},
        "parsed": {
          "type": "object",
          "properties": {
            "sender_short_name": {"type": "string"},
            "rrp_info": {"type": "object"},
            "conditions": {"type": "array"},
            "po_number": {"type": "string"},
            "first_message_preview": {"type": "string"}
          }
        }
      }
    }
    ```

### 2d. Condition: Reply or Skip?

11. Click **+ New step** → **Condition**
12. Set: `action` (from Parse JSON) **is equal to** `reply`

### 2e. If YES → Save Draft Reply

> [!IMPORTANT]
> Do NOT use "Reply to email" — that **sends** the reply immediately.
> Use the **Office 365 Outlook – Create reply (V2)** action to save a draft.

13. In the **Yes** branch:
    - Add: **"Reply to email (V2)"** (Office 365 Outlook)
    - **Message ID**: Select `Id` from the trigger
    - **Comment**: Select `reply_html` from Parse JSON
    
    **Alternative (recommended for draft only):**
    - Use **"HTTP with Azure AD"** connector with Microsoft Graph:
      - **Method**: POST
      - **URL**: `https://graph.microsoft.com/v1.0/me/messages/@{triggerOutputs()?['body/id']}/createReply`
      - This creates a draft reply without sending it
    - Then use a **"Update message"** action to set the body to `reply_html`

    **Simplest approach if you want it sent automatically:**
    - Use **"Reply to email (V2)"** — this sends immediately
    - BarneyBot's replies are template-based, so auto-sending is safe

### 2f. If NO → Log Skipped Email (Notification)

14. In the **No** branch, choose one or more:

    **Option A: Excel Log**
    - Create `BarneyBot_Skipped.xlsx` in OneDrive with columns:
      `Date | Subject | Sender | Skip Reason`
    - Add: **"Add a row into a table"** (Excel Online)
    - Map: `Date` = `utcNow()`, `Subject` = trigger subject,
      `Sender` = trigger from, `Skip Reason` = `skip_reason` from Parse JSON

    **Option B: Teams Notification**
    - Add: **"Post message in a chat or channel"**
    - Channel: Create a "BarneyBot Skips" channel
    - Message: `Skipped: @{triggerOutputs()?['body/subject']} — @{body('Parse_JSON')?['skip_reason']}`

    **Option C: Mobile Push**
    - Add: **"Send me a mobile notification"**
    - Message: `BarneyBot skipped: @{triggerOutputs()?['body/subject']}`

---

## Step 3: Test the Flow

1. Click **Test** → **Manually** → **Test**
2. Send a test email to your "Exstock to send" folder:
   - Subject: `Test - RRP Check`
   - Body: `Dear @Barney W, Kindly advise. Not under RRP.`
3. Wait 1-2 minutes for the flow to trigger
4. Check your Outlook Drafts (or Sent Items if auto-sending)

---

## Step 4: Turn On

1. Toggle the flow to **On**
2. It now runs 24/7 automatically

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| HTTP 401 Unauthorized | Check `X-API-Key` header matches `BARNEYBOT_API_KEY` on Render |
| HTTP action timeout | Render free tier sleeps after 15 min; first call takes ~30s to wake |
| No trigger fires | Confirm the folder is "Exstock to send" and email is truly new |
| `reply_html` is null | Email was filtered (Done/ack/not addressed to Barney) — check skip_reason |
| Draft not created | Use "Create reply" Graph API approach or switch to auto-send |

---

## FAQ

**Q: Will this work with my PC off?**
A: Yes! Power Automate runs in Microsoft's cloud. The API runs on Render.com. Neither needs your PC.

**Q: Is the free Render tier enough?**
A: For email volume up to ~100/day, yes. Free tier allows 750 hours/month and spins down after 15 min idle (cold start ~30s).

**Q: Can I switch to auto-send instead of drafts?**
A: Yes — just use "Reply to email (V2)" in the Yes branch. BarneyBot's replies follow strict templates, so auto-sending is reliable.

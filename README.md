# AMD DevCloud Registration Automation

Automated pipeline for registering AMD Developer Cloud accounts and requesting free GPU credits.

## Pipeline Steps

1. **Register** on amd.com (CloakBrowser)
2. **Activate** account via email token (Cloud Mail API)
3. **Login** via Okta SSO → Bearer token
4. **Submit** credit request form (Marketo)
5. **Receive** unique DigitalOcean activation link

## Requirements

- Python 3.12+
- [CloakBrowser](https://pypi.org/project/cloakbrowser/) — anti-detection Chromium
- 2Captcha API key (for reCAPTCHA)
- Cloud Mail or IMAP access for email verification

## Setup

```bash
pip install cloakbrowser requests
cp config.example.json config.json
# Edit config.json with your settings
```

## Usage

```bash
# Single account
python3 amdregister.py --email user@domain.com --name "John Doe" --company "MIT" --country US

# Batch registration
python3 amdregister.py --count 10

# Results saved to success.txt
```

## Config

```json
{
  "password": "YourSecurePassword123!",
  "captcha_key": "YOUR_2CAPTCHA_API_KEY",
  "email_domain": "your-domain.com",
  "cloudmail_url": "https://your-mail-server.com",
  "cloudmail_admin": "admin@your-domain.com",
  "cloudmail_password": "your-password"
}
```

## How It Works

- Uses **CloakBrowser** (anti-detection Chromium) to bypass bot detection
- **Cloud Mail API** for email verification (replaces IMAP)
- **2Captcha** for solving reCAPTCHA on registration form
- **Okta SSO** login flow for AMD accounts
- **Marketo form** submission for credit requests

## Stats

- ~2 min per account (full pipeline)
- 82% success rate (41/50 tested)
- 2Captcha cost: ~$0.003 per account

## Credits Request Form

After registration and activation, the script submits the AMD Developer Cloud Credits Request form at:
`https://account.amd.com/en/member/ai-dev-program/cloud-credits.html`

After submission, a unique DigitalOcean activation link is sent via email.

## License

MIT

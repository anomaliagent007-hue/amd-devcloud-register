"""
Cloud Mail API wrapper for AMD Register
Replaces IMAP with Cloud Mail REST API
"""
import requests
import re
import time

class CloudMailFetcher:
    def __init__(self, base_url, admin_email, admin_password):
        self.base_url = base_url.rstrip('/')
        self.admin_email = admin_email
        self.admin_password = admin_password
        self.token = None
        self._login()
    
    def _login(self):
        """Login and get JWT token"""
        r = requests.post(f"{self.base_url}/api/login", json={
            "email": self.admin_email,
            "password": self.admin_password
        })
        data = r.json()
        if data.get("code") == 200:
            self.token = data["data"]["token"]
        else:
            raise Exception(f"Login failed: {data}")
    
    def _headers(self):
        return {"Authorization": self.token}
    
    def create_account(self, email, name=None):
        """Create a new email account"""
        r = requests.post(f"{self.base_url}/api/account/add", 
            json={"email": email, "name": name or email.split("@")[0]},
            headers=self._headers()
        )
        data = r.json()
        if data.get("code") == 200:
            return True
        elif "already" in data.get("message", "").lower() or "isRegAccount" in data.get("message", ""):
            return True  # Already exists
        else:
            print(f"  Create account error: {data}")
            return False
    
    def get_account_id(self, email):
        """Get account ID by email"""
        r = requests.get(f"{self.base_url}/api/account/list",
            headers=self._headers()
        )
        data = r.json()
        if data.get("code") == 200:
            for acc in data["data"]:
                if acc["email"] == email:
                    return acc["accountId"]
        return None
    
    def get_emails(self, account_id=None, size=50):
        """Get emails - uses allEmail/list for catch-all, email/list for specific account"""
        if account_id:
            # Specific account
            r = requests.get(
                f"{self.base_url}/api/email/list",
                params={
                    "accountId": account_id,
                    "type": 0,
                    "size": size,
                    "emailId": 9999999999,
                    "timeSort": 0
                },
                headers=self._headers()
            )
            data = r.json()
            if data.get("code") == 200:
                return data["data"]["list"]
        else:
            # All emails (catch-all)
            r = requests.get(
                f"{self.base_url}/api/allEmail/list",
                params={"page": 1, "size": size},
                headers=self._headers()
            )
            data = r.json()
            if data.get("code") == 200:
                return data["data"].get("list", [])
        return []
    
    def wait_for_email(self, email_addr, timeout=120, subject_filter=None, from_filter=None):
        """Wait for any email matching filters"""
        print(f"  [CloudMail] Waiting for email to {email_addr} ({timeout}s)...")
        
        # Try to create account first (for email/list queries)
        self.create_account(email_addr)
        account_id = self.get_account_id(email_addr)
        
        start = time.time()
        seen_ids = set()
        
        while time.time() - start < timeout:
            try:
                # Search both specific account AND all emails (catch-all)
                emails = []
                if account_id:
                    emails += self.get_emails(account_id=account_id)
                emails += self.get_emails()  # catch-all
                
                for email in emails:
                    email_id = email.get("emailId")
                    if email_id in seen_ids:
                        continue
                    seen_ids.add(email_id)
                    
                    # Check recipient match
                    to_email = email.get("toEmail", "") or email.get("to_email", "")
                    recipient = email.get("recipient", "")
                    if email_addr.lower() not in str(to_email).lower() and email_addr.lower() not in str(recipient).lower():
                        continue
                    
                    subject = (email.get("subject", "") or "").lower()
                    from_addr = (email.get("sendEmail", "") or email.get("from", "") or "").lower()
                    body = email.get("text", "") or email.get("content", "") or email.get("html", "") or ""
                    
                    # Apply filters
                    if subject_filter and subject_filter.lower() not in subject:
                        continue
                    if from_filter and from_filter.lower() not in from_addr:
                        continue
                    
                    # Found matching email - extract useful content
                    clean = re.sub(r'<[^>]+>', ' ', body)
                    return {
                        "subject": email.get("subject", ""),
                        "from": from_addr,
                        "body": clean,
                        "raw": email
                    }
            except Exception as e:
                print(f"  [CloudMail] Error: {e}")
            
            time.sleep(10)
        
        print(f"  [CloudMail] Timeout waiting for email")
        return None
    
    def wait_for_token(self, email_addr, timeout=120, subject_filter="activate"):
        """Wait for activation token in email"""
        result = self.wait_for_email(email_addr, timeout=timeout, subject_filter=subject_filter)
        if not result:
            return None
        
        body = result["body"]
        
        # Look for activation token patterns
        patterns = [
            r'Access Token is:[\s|]+([A-Za-z0-9_\-]{5,30})',
            r'token[:\s]+([A-Za-z0-9_\-]{5,30})',
            r'verification code[:\s]+(\d{6})',
            r'(\d{6})',
            r'code[:\s]+([A-Za-z0-9_\-]{5,30})',
        ]
        
        for pattern in patterns:
            m = re.search(pattern, body, re.I)
            if m:
                print(f"  [CloudMail] Token found: {m.group(1)}")
                return m.group(1)
        
        print(f"  [CloudMail] No token pattern found in email body")
        return None
    
    def wait_for_otp(self, email_addr, timeout=120, from_filter="account.help@amd.com"):
        """Wait for OTP code in email (subject contains 'verification code' or 'one-time')"""
        print(f"  [CloudMail] Waiting for OTP email to {email_addr} ({timeout}s)...")
        
        # Create account if needed
        self.create_account(email_addr)
        account_id = self.get_account_id(email_addr)
        
        start = time.time()
        seen_ids = set()
        
        while time.time() - start < timeout:
            try:
                emails = []
                if account_id:
                    emails += self.get_emails(account_id=account_id)
                emails += self.get_emails()
                
                for email in emails:
                    email_id = email.get("emailId")
                    if email_id in seen_ids:
                        continue
                    seen_ids.add(email_id)
                    
                    from_addr = (email.get("sendEmail", "") or email.get("from", "") or "").lower()
                    subject = (email.get("subject", "") or "").lower()
                    
                    # Must match from filter AND be OTP-related subject
                    if from_filter.lower() not in from_addr:
                        continue
                    if not any(kw in subject for kw in ["verification", "one-time", "otp", "code"]):
                        continue
                    
                    # Try the built-in code field first (Cloud Mail AI extraction)
                    code_field = (email.get("code", "") or "").strip()
                    if code_field and re.match(r'^\d{4,8}$', code_field):
                        print(f"  [CloudMail] OTP from code field: {code_field}")
                        return code_field
                    
                    # Fallback: extract from body
                    body = email.get("text", "") or email.get("content", "") or email.get("html", "") or ""
                    clean = re.sub(r'<[^>]+>', ' ', body)
                    clean = re.sub(r'\s+', ' ', clean).strip()
                    
                    m = re.search(r'(\d{4,8})', clean)
                    if m:
                        print(f"  [CloudMail] OTP found: {m.group(1)}")
                        return m.group(1)
            except Exception as e:
                print(f"  [CloudMail] Error: {e}")
            
            time.sleep(5)
        
        print(f"  [CloudMail] OTP timeout")
        return None

# Test
if __name__ == "__main__":
    fetcher = CloudMailFetcher(
        base_url="https://kawaidrop.my.id",
        admin_email="admin@kawaidrop.my.id",
        admin_password="Weqsda123!"
    )
    print(f"CloudMail connected! Token: {fetcher.token[:30]}...")
    
    accounts = requests.get(
        "https://kawaidrop.my.id/api/account/list",
        headers=fetcher._headers()
    ).json()
    print(f"Accounts: {len(accounts.get('data', []))}")
    for a in accounts.get("data", []):
        print(f"  {a['email']} (ID: {a['accountId']})")
    
    # List all emails
    emails = fetcher.get_emails()
    print(f"\nTotal emails in system: {len(emails)}")

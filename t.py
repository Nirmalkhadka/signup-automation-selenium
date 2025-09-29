import imaplib
M = imaplib.IMAP4_SSL("imap.gmail.com", 993)
M.login("nirmal205818@gmail.com", "twdr dxwt hujg aewo")
print("Login OK")
for mailbox in ["INBOX", "[Gmail]/Promotions", "[Gmail]/All Mail", "[Gmail]/Spam", "[Gmail]/Trash"]:
    try:
        M.select(mailbox, readonly=True)
        typ, data = M.search(None, '(UNSEEN)')
        print(f"{mailbox}: {len(data[0].split())} unread emails")
        M.close()
    except Exception as e:
        print(f"Error in {mailbox}: {e}")
M.logout()
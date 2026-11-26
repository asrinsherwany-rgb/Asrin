"""Run a clean local instance with a separate database and a private administrator account."""
import os, secrets, getpass
from pathlib import Path
root=Path(__file__).resolve().parent
data=root/'data_clean'; data.mkdir(exist_ok=True)
key=data/'session.key'
if not key.exists(): key.write_text(secrets.token_hex(32))
os.environ.update(DEMO_MODE='false',DATA_DIR=str(data),DATABASE_URL='sqlite:///'+str(data/'civiccloud.db'),SESSION_SECRET=key.read_text().strip(),HTTPS_ONLY='false')
if not (data/'civiccloud.db').exists():
    print('Create a private administrator account for this instance.')
    email=input('Administrator email: ').strip().lower()
    if '@' not in email: raise SystemExit('Enter a valid email address and restart.')
    password=getpass.getpass('Administrator password (12 or more characters): ')
    if len(password)<12: raise SystemExit('Choose a password of at least 12 characters and restart.')
    if password!=getpass.getpass('Confirm password: '): raise SystemExit('Passwords do not match. Restart to try again.')
    os.environ.update(ADMIN_EMAIL=email,ADMIN_PASSWORD=password)
import uvicorn
from app import app
print('Open http://127.0.0.1:8000. Register a separate citizen account through the website.')
uvicorn.run(app,host='127.0.0.1',port=8000)

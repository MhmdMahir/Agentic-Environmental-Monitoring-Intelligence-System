import os

os.environ["MLFLOW_TRACKING_URI"] = ""  # keep test runs out of the chatbot experiment, whatever backend/.env says

for k, v in {
    "CASDOOR_ENDPOINT": "http://casdoor.test",
    "CASDOOR_CLIENT_ID": "cid",
    "CASDOOR_CLIENT_SECRET": "secret",
    "CASDOOR_ORG": "acme",
    "CASDOOR_APP": "app",
}.items():
    os.environ.setdefault(k, v)

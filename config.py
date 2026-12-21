import os

ZIP_CODE = "08831"     

LATITUDE = 40.3364
LONGITUDE = -74.433


FOLDER = os.path.dirname(os.path.abspath(__file__))

DATABASE_FILE = os.path.join(FOLDER, "airwatch.db")  
KEY_FILE = os.path.join(FOLDER, "api_key.txt")        
SCHEMA_FILE = os.path.join(FOLDER, "schema.sql")      
LOG_FILE = os.path.join(FOLDER, "collector.log")      

USER_AGENT = "AirWatch student project (harshsaurabh2002@gmail.com)"


def get_api_key():
    """Read the secret AirNow key from api_key.txt."""
    with open(KEY_FILE) as f:
        return f.read().strip()    
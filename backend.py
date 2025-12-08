from pypdf import PdfReader
from google import genai
from google.genai import types 
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta
import sys
import re
import json 
import os
import uuid

def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# Load the env file from the correct location
env_path = get_resource_path('.env')
load_dotenv(env_path)


def trimText(text):
    
    textCleaned = text.encode('ascii', 'ignore').decode('ascii')

    textCleaned = textCleaned.replace('\n', ' ')
    textCleaned = textCleaned.replace('\r', ' ')
    textCleaned = textCleaned.replace('\t', ' ')

    textCleaned = " ".join(textCleaned.split())
    return textCleaned


def readPDF(path):

    #Open PDF file
    reader = PdfReader(path)

    finalString = ""

    for n in reader.pages:
        index = n.extract_text()
        finalString = finalString + index

    finalString = trimText(finalString)
    print(f"Read in pdf: {finalString}")

    return finalString

def extractDatesQuery(syllabus_text):
    
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not found in environment variables")
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    print(f"Querying Gemini API...")

    prompt = f"""
    "You are a professional data extraction and formatting API. Your sole function is to parse the user's provided text (a syllabus) and 
    return a complete, valid JSON object containing only the requested information. You MUST NOT include any conversational text, explanations, or 
    markdown fences (```json). Extract all graded submissions (assignments, exams, quizzes, projects) from the text below.
    For each submission, find its **Name**, **Due Date**, **Class Number**. For all date formats use:the precise **YYYY-MM-DD** format, assume the current year if not in document (2025).  Output Format: Return a single JSON object with the key 'assignments', 
    which contains an array of assignment objects. JSON Schema: 'assignments': 'name': '<Assignment Name>', 'date' '<Due Date or Deadline>', 'class' '<Class Number>'
    **SYLLABUS TEXT TO ANALYZE:** {syllabus_text}"
    """
    
    response = client.models.generate_content(
        model="gemini-2.5-flash", contents=prompt
    )
    
    print(response.text)
    print(f'Recieved response')

    return response.text

def cleanJSON(text):
    match = re.search(r'\{.*}', text, re.DOTALL)
    if match:
            return match.group(0)
    return text

def icsFactory(jsonString, outputFile):
    
    cleanedText = cleanJSON(jsonString)
    print(f"cleaned JSON String: {cleanedText}")
    #parse string into actual JSON data
    events = json.loads(cleanedText)
    
    print(f"Generating ics file...")

    #loop through events and add to ics file
    icsContent = "BEGIN:VCALENDAR\nVERSION:2.0\n"

    for event in events['assignments']:

        uid = str(uuid.uuid4())
        dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        dtstart = event['date'].replace('-', '')
        dtend = (datetime.strptime(event['date'], '%Y-%m-%d') + timedelta(days=1)).strftime("%Y%m%d")

        icsContent += (
        "BEGIN:VEVENT\n"
        f"UID:{uid}\n"
        f"DTSTAMP:{dtstamp}\n"
        f"DTSTART:{dtstart}\n"
        f"DTEND:{dtend}\n"
        f"SUMMARY:{event['name']}\n"
        f"DESCRIPTION:{event['class']}\n"
        "END:VEVENT\n" 
        )

    icsContent += "END:VCALENDAR"

    with open(outputFile, 'w') as f:
        f.write(icsContent)

    print('[Created .ics file]')

    return 0

#path = 'cs560n460x25outline.pdf'
#text = readPDF(path)
#response = extractDatesQuery(text)
#icsFactory(response, 'assignments2.ics')


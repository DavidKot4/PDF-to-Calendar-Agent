from pypdf import PdfReader
from google import genai
from dotenv import load_dotenv
import json 
from datetime import datetime, timezone, timedelta
import os
import uuid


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

    return finalString

def extractDatesQuery(syllabus_text):
    
    load_dotenv()
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

    client = genai.Client(api_key=GEMINI_API_KEY)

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
    
    return response.text

def icsFactory(jsonString):
    #parse string into actual JSON data
    events = json.loads(jsonString)
    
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

    with open('assignments.ics', 'w') as f:
        f.write(icsContent)

    print('Created .ics file')

    return 0

path = '.\syllabusatf25.pdf'
text = readPDF(path)
gemResponse = extractDatesQuery(text)
icsFactory(gemResponse)
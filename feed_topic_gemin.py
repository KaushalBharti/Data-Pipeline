import json
import time
import PyPDF2
import os
import re
import google.generativeai as genai
from supabase import create_client, Client

# ==============================================================
# CONFIGURATION
# ==============================================================
# In GitHub Actions, these will be read securely from Secrets.
# If running locally, it falls back to your hardcoded keys.
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# Initialize Supabase and Gemini
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
genai.configure(api_key=GEMINI_API_KEY)

# Use the fast and free Flash model, specifically asking it to output JSON
model = genai.GenerativeModel(
    'gemini-3.5-flash',
    generation_config={"response_mime_type": "application/json"}
)

# ==============================================================
# HELPER: CLEAN ID GENERATION
# ==============================================================
def generate_clean_id(class_name, subject_name, topic):
    """Strips all commas, periods, and symbols to ensure the ID matches Flutter exactly."""
    raw_id = f"{class_name}_{subject_name}_{topic}".lower()
    clean_id = re.sub(r'[^a-z0-9]', '_', raw_id) # Replace anything not a letter/number with underscore
    clean_id = re.sub(r'_+', '_', clean_id)      # Remove duplicate underscores
    return clean_id.strip('_')                   # Remove trailing underscores

# ==============================================================
# PDF EXTRACTION
# ==============================================================
def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        print(f"📄 Successfully extracted {len(text)} characters from {pdf_path}")
        return text
    except Exception as e:
        print(f"❌ Error reading PDF: {e}")
        return None

# ==============================================================
# THE AI AGENT FUNCTION (USING GEMINI)
# ==============================================================
def generate_topic_content_from_context(class_name, subject_name, topic_title, context_text):
    print(f"🤖 Gemini is generating content for: {topic_title}...")
    
    clean_topic_id = generate_clean_id(class_name, subject_name, topic_title)
    
    prompt = f"""
    You are an expert AI teacher. Extract educational content about "{topic_title}" for Class {class_name} {subject_name} strictly based on the provided Reference Material.
    
    REFERENCE MATERIAL:
    {context_text[:30000]} # Gemini can handle much more text than Hugging Face!

    INSTRUCTIONS:
    Output strictly valid JSON. Use this exact structure:
    {{
      "topicId": "{clean_topic_id}",
      "title": "{topic_title}",
      "blocks": [
        {{
          "type": "theory",
          "data": {{ "text": "A clear definition extracted from the text." }}
        }},
        {{
          "type": "stepGuide",
          "data": {{ "steps": ["Step 1", "Step 2", "Step 3"] }}
        }},
        {{
          "type": "example",
          "data": {{ "title": "Real world use", "content": "An example from the text." }}
        }},
        {{
          "type": "quiz",
          "data": {{ "question": "A multiple choice question based on the text?", "options": ["A", "B", "C", "D"], "answerIndex": 0 }}
        }}
      ]
    }}
    """

    try:
        response = model.generate_content(prompt)
        return json.loads(response.text)
    except Exception as e:
        print(f"❌ API Error: {e}")
        return None

# ==============================================================
# MAIN WORKFLOW
# ==============================================================
def main():
    class_name = "Class 10"
    subject_name = "Science"
    
    # In GitHub Actions, the file path must be relative to the project root!
    # If running locally on D: drive, you might need to adjust this temporarily.
    pdf_path = "scripts/scewicne10.pdf" 
    
    topics_to_extract = [
        "Balancing Chemical Equations",
        "Types of Chemical Reactions",
        "Chemical Properties of Acids and Bases",
        "Importance of pH in Everyday Life",
        "Reactivity Series",
        "Extraction of Metals from Ores",
        "Covalent Bonding in Carbon",
        "Homologous Series and Nomenclature",
        "Autotrophic and Heterotrophic Nutrition",
        "Transportation and Excretion in Humans",
        "Human Nervous System",
        "Plant Hormones",
        "Modes of Asexual Reproduction",
        "Sexual Reproduction in Flowering Plants and Humans",
        "Mendel's Laws of Inheritance",
        "Sex Determination",
        "Image Formation by Spherical Mirrors",
        "Refraction through Lenses",
        "Defects of Vision and their Correction",
        "Dispersion and Scattering of Light",
        "Ohm's Law and Resistance",
        "Heating Effect of Electric Current",
        "Magnetic Field Lines",
        "Force on a Current-Carrying Conductor",
        "Ecosystem and Food Chains",
        "Ozone Depletion and Waste Management"
    ]

    if not os.path.exists(pdf_path):
        print(f"❌ Could not find {pdf_path}. Make sure it is inside your 'scripts' folder!")
        return
        
    pdf_text = extract_text_from_pdf(pdf_path)
    if not pdf_text:
        return

    for topic in topics_to_extract:
        content_json = generate_topic_content_from_context(class_name, subject_name, topic, pdf_text)
        
        if content_json:
            topic_id = generate_clean_id(class_name, subject_name, topic)
            row_data = {
                "topic_id": topic_id,
                "class_name": class_name,
                "subject_name": subject_name,
                "content_json": content_json
            }
            
            try:
                supabase.table('topic_contents').upsert(row_data).execute()
                print(f"✅ Successfully inserted '{topic}' into Supabase!")
            except Exception as e:
                print(f"❌ Failed to insert '{topic}' into database: {e}")
                
        # ⚠️ CRITICAL: Sleep for 6 seconds to avoid Gemini API Rate Limits (15 Requests Per Minute)
        print("⏳ Waiting 6 seconds to prevent API ban...")
        time.sleep(6)

if __name__ == "__main__":
    main()

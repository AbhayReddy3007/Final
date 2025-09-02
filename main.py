from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import requests
import re
import datetime
from ppt_generator import create_ppt
import os

app = FastAPI()

# ---------------- CONFIG ----------------
MISTRAL_API_KEY = ("NpdF3J5TwGB4Ex6j4U4Ci6UKXa2b3O1O")
API_URL = "https://api.mistral.ai/v1/chat/completions"

# ---------------- MODELS ----------------
class ChatRequest(BaseModel):
    message: str


class Slide(BaseModel):
    title: str
    description: str


class Outline(BaseModel):
    title: str
    slides: List[Slide]


class EditRequest(BaseModel):
    outline: Outline
    feedback: str


class GeneratePPTRequest(BaseModel):
    description: str = ""
    outline: Optional[Outline] = None


# ---------------- HELPERS ----------------
def extract_slide_count(description: str, default: int = 5) -> int:
    m = re.search(r"(\d+)\s*slides?", description, re.IGNORECASE)
    if m:
        total = int(m.group(1))
        return max(1, total - 1)
    return default - 1


def infer_title(description: str) -> str:
    description = description.strip()
    m = re.search(
        r"(?:ppt|presentation)\s+on\s+([A-Za-z0-9\s.&'\-]{2,80})",
        description,
        re.IGNORECASE,
    )
    if m:
        return re.sub(r"\s+in\s+\d+\s+slides?$", "", m.group(1).strip(), flags=re.IGNORECASE)
    return description.title() or "Presentation"


def parse_points(points_text: str):
    points = []
    current_title, current_bullets = None, []

    text = points_text.replace("•", "- ").replace("–", "- ")
    lines = [re.sub(r"[#*`>]", "", ln).strip() for ln in text.splitlines()]

    for line in lines:
        if not line or "Would you like" in line:
            continue
        m = re.match(r"^\s*Slide\s*(\d+)\s*:\s*(.+)$", line, re.IGNORECASE)
        if m:
            if current_title:
                points.append({"title": current_title, "description": "\n".join(current_bullets)})
            current_title, current_bullets = m.group(2).strip(), []
            continue
        if line.startswith("-"):
            bullet_text = line.lstrip("-").strip()
            if bullet_text:
                current_bullets.append(bullet_text)
        else:
            if line.strip():
                current_bullets.append(line.strip())

    if current_title:
        points.append({"title": current_title, "description": "\n".join(current_bullets)})

    return points


def sanitize_filename(name: str) -> str:
    return re.sub(r'[^A-Za-z0-9_.-]', '_', name)


def clean_title(title: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", title).strip()


def call_mistral(description: str, num_content_slides: int):
    headers = {"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "mistral-medium-latest",
        "messages": [
            {
                "role": "system",
                "content": f"You are a presentation generator. Generate exactly {num_content_slides} content slides (excluding the title slide).",
            },
            {
                "role": "user",
                "content": f"""Create a PowerPoint on: {description}.

Generate exactly {num_content_slides} content slides, no more and no less.

Format strictly like this:
Slide 1: <Title>
- Bullet
- Bullet
- Bullet

... up to Slide {num_content_slides}.
""",
            },
        ],
        "max_tokens": 3000,
        "temperature": 0.4,
    }

    response = requests.post(API_URL, json=payload, headers=headers, timeout=90)
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)

    data = response.json()
    points_text = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
    points = parse_points(points_text)
    return points


def is_ppt_request(text: str) -> bool:
    return "ppt" in text.lower() or "presentation" in text.lower()


# ---------------- ROUTES ----------------
@app.post("/chat")
def chat(req: ChatRequest):
    """Chatbot endpoint: detects PPT vs normal chat"""
    if is_ppt_request(req.message):
        return {"response": "📑 I can help you create a PPT! Tell me more details (topic, slides, etc.)."}
    headers = {"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"}
    payload = {"model": "mistral-small-latest", "messages": [{"role": "user", "content": req.message}], "max_tokens": 256}
    response = requests.post(API_URL, headers=headers, json=payload)
    if response.status_code != 200:
        return {"error": response.text}
    data = response.json()
    return {"response": data["choices"][0]["message"]["content"]}


@app.post("/generate-outline")
def generate_outline(request: GeneratePPTRequest):
    title = infer_title(request.description)
    num_content_slides = extract_slide_count(request.description, default=5)
    points = call_mistral(request.description, num_content_slides)
    return {"title": title, "slides": points}


@app.post("/edit-outline")
def edit_outline(request: EditRequest):
    headers = {"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"}

    outline_text = ""
    for idx, slide in enumerate(request.outline.slides, start=1):
        outline_text += f"Slide {idx}: {slide.title}\n"
        for bullet in slide.description.split("\n"):
            outline_text += f"- {bullet}\n"

    payload = {
        "model": "mistral-medium-latest",
        "messages": [
            {"role": "system", "content": "You are an assistant that edits PowerPoint outlines. Always follow the requested changes carefully."},
            {"role": "user", "content": f"Here is the outline:\n\n{outline_text}\nFeedback: \"{request.feedback}\".\n\nReturn the UPDATED outline."},
        ],
        "max_tokens": 3000,
        "temperature": 0.4,
    }

    response = requests.post(API_URL, json=payload, headers=headers, timeout=90)
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)

    data = response.json()
    points_text = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
    points = parse_points(points_text)

    return {"title": request.outline.title, "slides": points}


@app.post("/generate-ppt")
def generate_ppt(req: GeneratePPTRequest):
    if req.outline:
        title = clean_title(req.outline.title)
        points = [{"title": clean_title(s.title), "description": s.description} for s in req.outline.slides]
    else:
        title = clean_title(infer_title(req.description))
        num_content_slides = extract_slide_count(req.description, default=5)
        points = call_mistral(req.description, num_content_slides)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = sanitize_filename(title.replace(" ", "_"))
    filename = f"{safe_title}_{timestamp}.pptx"
    create_ppt(title, points, filename=filename)

    return FileResponse(filename, media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation", filename=filename)

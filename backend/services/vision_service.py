"""
EduMorph+ — Vision Service (Phase 6)
Accepts an image (diagram, whiteboard, textbook page) and generates
an educational explanation using Groq's vision-capable model.
"""
import base64
import logging
from pathlib import Path
from backend.services.llm_service import get_llm_service

logger = logging.getLogger(__name__)


def encode_image_b64(file_bytes: bytes) -> str:
    return base64.standard_b64encode(file_bytes).decode("utf-8")


async def analyze_image(
    image_bytes: bytes,
    mime_type: str,
    question: str,
    context_chunks: list[str] = None
) -> str:
    """
    Send an image + a question to a vision LLM.
    Falls back to text-only if vision model unavailable.
    """
    llm = get_llm_service()
    b64 = encode_image_b64(image_bytes)

    curriculum_ctx = ("\n\nCurriculum context:\n" + "\n\n".join(context_chunks)
                      if context_chunks else "")

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                },
                {
                    "type": "text",
                    "text": (f"You are an educational AI tutor. Analyze this image and answer the question.\n"
                             f"Question: {question}{curriculum_ctx}\n\n"
                             f"Provide: (1) what the image shows, (2) answer to the question, "
                             f"(3) key educational concepts illustrated.")
                }
            ],
        }
    ]

    # Use llama-4 vision model (upgrade from llama-3.1)
    try:
        response = llm.client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",  # Groq vision model
            messages=messages,
            temperature=0.2,
            max_tokens=1024
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Vision model failed ({e}), falling back to text-only")
        # Text-only fallback
        text_resp = llm.client.chat.completions.create(
            model=llm.settings.llm_model,
            messages=[{"role": "user",
                       "content": f"The student uploaded an image they cannot describe. "
                                  f"Answer this question educationally: {question}"}],
            max_tokens=512
        )
        return text_resp.choices[0].message.content.strip()

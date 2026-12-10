import re
from pathlib import Path
from pydantic import BaseModel, Field, ValidationError

try:
    from llm import LLMManager
except ImportError:
    from src.llm import LLMManager

llmManager = LLMManager()

class DocumentValidationResult(BaseModel):
    is_contract: bool = Field(description="True if the document is a legal contract, agreement, deed, or MoU.")
    is_indian_jurisdiction: bool = Field(description="True if governed by Indian laws, involves Indian entities/addresses, or uses Indian legal formatting (e.g., non-judicial stamp paper, INR/Rs., Indian Contract Act).")
    document_type: str = Field(description="Detected document type (e.g., 'Service Agreement', 'NDA', 'Lease Deed', 'Resume', 'Invoice').")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0.")
    rejection_reason: str | None = Field(description="Clear user-friendly reason if rejected, else null.")

INDIAN_CONTRACT_MARKERS = [
    r"\bagreement\b", r"\bcontract\b", r"\bdeed\b", r"\bmemorandum of understanding\b", r"\bmou\b",
    r"\bwhereas\b", r"\bhereinafter\b", r"\bwitnesseth\b", r"\bindemnif", r"\bjurisdiction\b",
    r"\bparties\b", r"\bclause\b", r"\bschedule\b", r"\bannexure\b"
]

INDIAN_LOCALE_MARKERS = [
    r"\bindia\b", r"\bindian contract act\b", r"\bstamp paper\b", r"\bnon-judicial\b",
    r"\brs\.?\b", r"\binr\b", r"\brupees\b", r"\bdelhi\b", r"\bmumbai\b", r"\bbengaluru\b",
    r"\bgurugram\b", r"\bhyderabad\b", r"\bchennai\b", r"\bkolkata\b", r"\bpune\b",
    r"\barbitration and conciliation act\b", r"\bcompanies act\b"
]


def quick_heuristic_check(full_text: str):  # -> tuple[bool, str]
    text_lower = full_text.lower().strip()
    
    if len(text_lower) < 300:
        return False, "Document contains too little readable text. Please upload a valid text-based or OCR-processed contract."
        
    contract_hits = sum(1 for pattern in INDIAN_CONTRACT_MARKERS if re.search(pattern, text_lower))
    if contract_hits < 2:
        return False, "Uploaded file does not appear to be a legal contract or agreement."
        
    return True, "Passed heuristic check"

def build_validator_prompt(full_text: str): #  -> str
    # Send the first 4000 chars (preamble, parties, stamp paper) 
    # AND the last 2500 chars (governing law, jurisdiction, signature block)
    head = full_text[:100]
    tail = full_text[-100:] if len(full_text) > 100 else ""
    
    return f"""
    Analyze this document excerpt:

    --- START OF DOCUMENT ---
    {head}

    --- END OF DOCUMENT (Governing Law / Signatures) ---
    {tail}
    """

def validate_document(doc_meta: list[dict] | None = None, ai_model: str | None = None) -> DocumentValidationResult:
    
    full_text = "\n".join(
        str(page.get("text", "")).strip()
        for page in doc_meta
        if isinstance(page, dict) and str(page.get("text", "")).strip()
    )
    # Quick heuristic check
    is_valid, rejection_reason = quick_heuristic_check(full_text)
    if not is_valid:
        return DocumentValidationResult(
            is_contract=False,
            is_indian_jurisdiction=False,
            document_type="Unknown",
            confidence=0.0,
            rejection_reason=rejection_reason
        )
    
    prompt = build_validator_prompt(full_text)
    
    system_prompt = {
        "role": "system",
        "content": """
        You are a document classifier for Indian legal contracts.

        Decide whether the supplied text is a legal contract, agreement, deed,
        memorandum of understanding, or another enforceable written agreement.
        Decide whether it is connected to Indian jurisdiction based on governing
        law, Indian parties or addresses, stamp paper, INR/Rs., Indian statutes,
        or Indian legal terminology.

        Return ONLY a valid JSON object with exactly these fields:
        - is_contract: boolean
        - is_indian_jurisdiction: boolean
        - document_type: concise human-readable document type
        - confidence: number between 0.0 and 1.0
        - rejection_reason: null when accepted; otherwise a clear, user-friendly reason

        If the document is not a contract or is not legally usable, set
        is_contract to false and provide rejection_reason. Do not include markdown
        or extra text.
        """,
    }
    if ai_model:
        llmManager.model = ai_model
        
    llm_response = llmManager.generate_json_response(
        system_prompt,
        prompt,
        temperature=0.1,
        max_tokens=1000,
        timeout=300.0,
    )

    if not isinstance(llm_response, dict):
        return DocumentValidationResult(
            is_contract=False,
            is_indian_jurisdiction=False,
            document_type="Unknown",
            confidence=0.0,
            rejection_reason=str(llm_response),
        )

    try:
        result = DocumentValidationResult(**llm_response)
    except ValidationError:
        return DocumentValidationResult(
            is_contract=False,
            is_indian_jurisdiction=False,
            document_type="Unknown",
            confidence=0.0,
            rejection_reason="The document could not be validated because the LLM returned an invalid response.",
        )

    if not result.is_contract:
        result.rejection_reason = result.rejection_reason or "Uploaded file does not appear to be a valid legal contract or agreement."

    return result
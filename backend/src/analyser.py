import json
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
from src.vectordb import search_points, scrolled_search
from src.llm import LLMManager
from src.logger import getLogger
from src.config import SOURCE_CONFIG

logger = getLogger(__name__, "analyser.log")

def analyze_contract(user_collection_name: str, doc_id: str, doc_name: str, progress_callback=None, ai_model=None, cancel_event=None):
    """
    Analyzes a contract by retrieving its chunks and cross-referencing them with legal knowledge.
    """
    analyzer = LegalAnalyzer()
    analyzer.llm.model = ai_model or analyzer.llm.model  # Override model if provided
    return analyzer.analyze_contract(user_collection_name, doc_id, doc_name, progress_callback, ai_model, cancel_event)

class LegalAnalyzer:
    def __init__(self):
        self.llm = LLMManager()
    
    def _get_legal_context(self, search_vector: list, max_point=5):
        # Perform vector search in Qdrant knowledgebase collection
        search_results = search_points(
            collection_name="legal_knowledgebase",
            query_vector=search_vector,
            limit=max_point,
        )
        # Parse out the context text payloads
        context_snippets = []
        for point in search_results:
            payload = point.payload
            context_snippets.append(payload)
        return context_snippets
    
    def analyze_contract(self, user_collection_name: str, doc_id:str, doc_name:str, progress_callback=None, ai_model=None, cancel_event=None):
        """
        Pulls saved chunks AND their mathematical vectors from the user's collection,
        cross-references them with the laws, and runs the audit analysis loop.
        """
        def is_cancelled() -> bool:
            return bool(cancel_event and cancel_event.is_set())
        
        def emit(data):
            if progress_callback:
                progress_callback(data)
                    
        doc_link_map = {
            doc["document_id"]: doc["link"] for doc in SOURCE_CONFIG
        }
        self.llm.refresh_active_llm_provider()
        self.llm.model = ai_model or self.llm.model 
        logger.info(f"Starting analysis for {doc_name}")        
        emit({"type": "running", "message": f"Collecting Clauses/Rules from your document"})
        analysis_report = []
        all_points = []
        next_offset = None
        
        while True:   
            if is_cancelled():
                logger.info(f"Analysis cancelled for {doc_name}")
                emit({"type": "cancelled", "message": f"Analysis cancelled for {doc_name}"})
                return []
            scroll_results, next_offset = scrolled_search(
                collection_name=user_collection_name,
                document_id=doc_id,
                limit=100,
                with_payload=True,
                with_vectors=True,
                offset=next_offset
            )
            logger.info(f"Retrieved {len(scroll_results)} chunks from collection {user_collection_name}")
            
            if not scroll_results:
                logger.warning(f"No document chunks found for collection {user_collection_name}")
                emit({"type": "error", "message": f"Knowledgebase not found for {doc_name}"})
                return []
            all_points.extend(scroll_results)
            logger.info(f"Next offset for scrolling: {next_offset}")
            if next_offset is None:
                logger.info(f"No more chunks to scroll for collection {user_collection_name}")
                emit({"type": "running", "message": f"All related information retrieved from knowledgebase"})
                break
            logger.info(f"Continuing to scroll for more chunks from collection {user_collection_name}")
            
            # Sort the results by chunk index to read the contract sequentially
        logger.info(f"Sorting {len(all_points)} chunks by their chunk_id for sequential reading.")
        
        sorted_points = sorted(all_points, key=lambda x: x.payload["metadata"]["sequence_number"])
        
        logger.info(f"Starting audit loop for {len(sorted_points)} points.")

        def analyze_point(point): 
            if is_cancelled():
                return None
            chunk_text = point.payload.get("text", "")
            saved_vector = point.vector
            chunk_id = point.payload.get("chunk_id", "")
            if not chunk_text or not saved_vector:
                logger.warning(f"Skipping chunk_id {chunk_id} due to missing text or vector.")
                return None

            legal_context = self._get_legal_context(saved_vector, max_point=2)
            logger.info(f"Retrieved legal context for chunk_id {chunk_id}")
            return {
                "chunk_id": chunk_id,
                "payload": point.payload,
                "legal_context": legal_context,
            }

        batch_size = 4 if str(self.llm.provider).lower() == 'groq' else 1
        valid_points = []
        max_workers = min(4, max(1, len(sorted_points)))
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(analyze_point, point) for point in sorted_points]
            for future in as_completed(futures): 
                if is_cancelled():
                    for f in futures:
                        f.cancel()
                        emit({"type": "cancelled", "message": f"Analysis cancelled for {doc_name}"})
                        return []
                result = future.result()
                if result is not None:
                    valid_points.append(result)

        valid_points.sort(key=lambda item: item["payload"].get("metadata", {}).get("sequence_number", 0)) 
        system_prompt = "You are a legal auditor."
        strict_system = (
            f"{system_prompt}\n\n"
            "CRITICAL: Return ONLY a valid JSON object. "
            "Do not include markdown code fences, explanations, or extra text." 
            # """
            # LEGAL AUDIT RULES:
            # 1. DISTINGUISH VIOLATION VS. SILENCE: Only mark "compliance_status": "issue_found" if the clause actively contradicts, violates, or omits a mandatory requirement from the provided legal_context. If the clause is standard commercial boilerplate and does not conflict with the provided statutes, mark it as "compliant" (or "needs_review" with severity "low").
            # 2. STRICT CITATION GROUNDING: Whenever "compliance_status" is "issue_found", you MUST populate "reference_document_name" and "document_id" directly from the provided legal_context metadata. Never leave them empty when reporting a high-severity issue.
            # 3. CONFIDENCE CALIBRATION: Set "confidence" between 0.5 and 1.0 only when a specific statutory provision in legal_context directly governs the clause.
            # """
        )
        system_prompt = {"role": "system", "content": strict_system}
        emit({"type": "running", "message": f"Analysing your document"})
        for batch_start in range(0, len(valid_points), batch_size):
            if is_cancelled():
                logger.info(f"Analysis cancelled during batch processing for {doc_name}")
                emit({"type": "cancelled", "message": f"Analysis cancelled for {doc_name}"})
                return {"summary": None, "stats": None, "cancelled": True, "partial_results": analysis_report}
            
            batch = valid_points[batch_start:batch_start + batch_size]
            if not batch:
                continue

            batch_prompt = self.get_batch_analysis_prompt(batch)
            logger.info("Batch prompt length: %d; batch_size=%d", len(batch_prompt), len(batch)) 
            
            response = self.llm.generate_json_response(system_prompt, batch_prompt, 0.1, self.llm.max_tokens, [], timeout=30.0)

            if is_cancelled():
                emit({"type": "cancelled", "message": f"Analysis cancelled for {doc_name}"})
                return {"summary": None, "stats": None, "cancelled": True, "partial_results": analysis_report}
        
            if isinstance(response, dict):
                responses = response.get("results", [response])
            elif isinstance(response, list):
                responses = response
            else:
                logger.error(f"Error from LLM Call : {response}")
                continue
            
            for item in responses:
                if item: 
                    if item.get('reference_document_name') is not None and item.get('reference_document_name') != "":
                        analysis_report.append(item)
                        if isinstance(item, dict): 
                            doc_id = item.get("document_id")
                            emit({"type": "citation", "message": item})
                    logger.info(f" isinstance :: {isinstance(item, dict)}")
                    logger.info(f"compliance_status: {item.get('compliance_status')}")
                    logger.info(f"Current analysis report length: {len(analysis_report)}")
        
        logger.info(f"Completed analysis for collection {user_collection_name}") 
        
        if is_cancelled():
            emit({"type": "cancelled", "message": f"Analysis cancelled for {doc_name}"})
            return {"summary": None, "stats": None, "cancelled": True, "partial_results": analysis_report}
        
        emit({"type": "running", "message": f"Analysed. Generating summary"})
        rprompt, exact_stats = self.generate_summary_prompt(analysis_report)
                
        logger.info("Report summary prompt length: %d; ", len(rprompt)) 
        sresponse = self.llm.generate_json_response(system_prompt, rprompt, 0.1, self.llm.max_tokens, [], timeout=300.0)

        return {"summary":sresponse, "stats":exact_stats}

    def get_batch_analysis_prompt(self, batch):
        clauses = []
        for item in batch:
            payload = item["payload"]
            logger.info(f"Preparing prompt for chunk_id: {payload.get('chunk_id', '')}")
            logger.info(f"Preparing prompt for source link: {payload.get('source_link', '')}")
            logger.info(f"Preparing prompt for document name: {payload.get('document_name', '')}")
            legal_context = item["legal_context"]
            compact_legal_context = []
            for entry in legal_context[:2]:
                if isinstance(entry, dict): 
                    compact_legal_context.append({
                        "chunk_id": entry.get("chunk_id", ""),
                        "text": str(entry.get("text", ""))[:400],
                        "document_id": entry.get("document_id", ""),
                        "document_name": entry.get("document_name", ""),
                        "act_name": entry.get("act_name", ""),
                        "section_number": entry.get("section_number", ""),
                        "section_title": entry.get("section_title", ""),
                        "source_link": entry.get("source_link", ""),
                        "page_start" : entry.get("page_start", ""),
                        "page_end" : entry.get("page_end", ""),
                    })
            clauses.append({
                "chunk_id": payload.get("chunk_id", ""),
                "document_name": payload.get("document_name", ""),
                "text": str(payload.get("text", ""))[:800],
                "metadata": payload.get("metadata", {}), 
                "legal_context": compact_legal_context,
            })

        clauses_json = json.dumps(clauses, ensure_ascii=False, indent=2)

        return (
            """
            You are an Indian Legal Contract Analysis Assistant.
            Analyze the contract clauses below using only the supplied legal knowledge base records.
            You must respond strictly with a valid JSON object.
            Return valid JSON only in this shape:
            {
              "results": [
                {
                  "chunk_id": "",
                  "compliance_status": "no_issue_found | issue_found",
                  "severity": "none | low | medium | high",
                  "original_clause": "",
                  "issues": "",
                  "reference_document_name":"exact document_name field in the legal_context provided (do NOT invent document_name)",
                  "source_link":"exact source_link field in the legal_context provided (do NOT invent URL or source)",
                  "recommended_fix":"",
                  "document_id" : "exact document_id field of the matched reference_document_name in the legal_context provided (do NOT use section or article names)", 
                  "confidence" : 0.0
                }
              ]
            }

            Rules:
            1. Use only the provided legal_context for each clause.
            2. Do not invent legal acts, sections, cases, or citations.
            3. If no evidence is retrieved, state that clearly.
            4. If an issue is found, provide a clear description.
            5. If an issue is found, provide a recommended fix that is concise and actionable.
            6. If no issue is found, set severity to "none" and confidence to 1.0.
            7. Keep each result compact and JSON-serializable.
            
            legal_context:
            """
            + clauses_json
        )

    def generate_summary_prompt(self, all_results: list) -> tuple[str, dict]:
        issues = [r for r in all_results if r.get("compliance_status") == "issue_found" or r.get("compliance_status") == "no_issue_found"]

        stats = {
            "total_clauses": len(all_results),
            "issues_found": len(issues),
            "high": sum(1 for r in issues if r.get("severity") == "high"),
            "medium": sum(1 for r in issues if r.get("severity") == "medium"),
            "low": sum(1 for r in issues if r.get("severity") == "low"),
            "none": sum(1 for r in issues if r.get("severity") == "none"),      
        }

        payload = json.dumps({"statistics": stats, "issues": issues})

        prompt = f"""You are a Senior Indian Legal Contract Reviewer. Summarize the contract analysis below into valid JSON only.
        
        Schema:
        {{
        "overall_risk_level": "No Risk | Low | Medium | High",
        "compliance_score": 0,
        "executive_summary": "2-3 sentence overview of contract compliance under Indian law.",
        "priority_actions": ["Top actionable fix 1", "Top actionable fix 2"]
        }}

        Rules:
        1. Rely strictly on the provided data; do not invent issues or laws.
        2. Score 0-100 (100 = no issues; deduct based on severity and count).
        3. Order "priority_actions" from highest to lowest risk.
        4. Output raw JSON only, no markdown.

        Data:
        {payload}"""

        return prompt, stats

    def get_remediation_prompt(self, patch: dict):
        """Frame one selected patch as an instruction for the remediation LLM."""
        chunk_id = patch.get("chunk_id", "")
        issues = patch.get("issues", "")
        if isinstance(issues, (dict, list)):
            issues = json.dumps(issues, ensure_ascii=False)

        return f'''Rewrite the following contract clause to apply the recommended remediation.

        ### Context
        - Reference Policy/Standard: {patch.get("reference_document_name", "")}
        - Severity: {patch.get("severity", "")}
        - Identified Issues: {issues}
        - Recommended Fix Instruction: {patch.get("recommended_fix", "")}

        ### Original Clause
        """
        {patch.get("original_clause", "")}
        """

        Return a JSON object matching this exact schema:
        {{
        "chunk_id": "{chunk_id}",
        "severity" : "The exact severity provided in ### Context"
        "original_clause": "The exact, original clause provided in ### Original Clause",
        "patched_clause": "The exact, complete rewritten clause text ready for direct replacement.",
        "change_summary": "A brief, 1-sentence summary of the specific edits made for the audit log."
        }}'''

    async def apply_remediation(self, patches: list, ai_model: str = None, cancel_event=None) -> list:
        """Apply remediation to selected patches using parallel asynchronous LLM calls.""" 
        
        def is_cancelled() -> bool:
            return bool(cancel_event and cancel_event.is_set())
        
        if is_cancelled():
            logger.info("Remediation cancelled before validation.")
            return []
        
        if not isinstance(patches, list):
            raise ValueError("patches must be an array")

        required_fields = (
            "chunk_id",
            "compliance_status",
            "severity",
            "original_clause",
            "issues",
            "reference_document_name",
            "recommended_fix",
            "confidence",
        )

        valid_patches = [] 
        self.llm.refresh_active_llm_provider()
        self.llm.model = ai_model or self.llm.model  # Override model if provided
        for patch in patches: 
            if not isinstance(patch, dict):
                logger.warning("Skipping remediation patch because it is not a JSON object")
                continue
            missing = [field for field in required_fields if field not in patch]
            if missing:
                logger.warning(
                    "Skipping remediation patch chunk_id=%s; missing fields: %s",
                    patch.get("chunk_id", ""),
                    ", ".join(missing),
                )
                continue
            valid_patches.append(patch)
            
        if not valid_patches or is_cancelled():
            return []
        
        system_prompt = {
            "role": "system",
            "content": """You are an expert legal contract editor. Your sole task is to rewrite a specific contract clause to resolve identified compliance issues based on a recommended fix.
            STRICT RULES:
            1. Preserve the exact numbering, formatting, capitalization of defined terms, and legal tone of the original clause.
            2. Apply ONLY the changes necessary to satisfy the "Recommended Fix" and resolve the "Issues". Do not rewrite unrelated parts of the clause.
            3. Do not add conversational filler, explanations, or markdown formatting outside the requested JSON structure.
            4. Ensure the output is drop-in ready to directly replace the original clause in the final contract.
            5. You must respond strictly with a valid JSON object.
            Return strictly valid JSON only matching the requested schema.""",
        }
        
        is_local = getattr(self.llm, "provider", "").lower() == "ollama"
        semaphore = asyncio.Semaphore(1 if is_local else 4)
        
        async def remediate_one(patch: dict):
            chunk_id = patch.get("chunk_id", "")
            
            if is_cancelled():
                logger.info("Skipping queued remediation for chunk_id=%s due to cancellation", chunk_id)
                return {
                    "chunk_id": chunk_id,
                    "severity": patch.get("severity", ""),
                    "original_clause": patch.get("original_clause", ""),
                    "patched_clause": "",
                    "change_summary": "",
                    "success": False,
                    "cancelled": True,
                    "error": "Cancelled by user",
                }
            
            async with semaphore:
                if is_cancelled():
                    return {
                        "chunk_id": chunk_id,
                        "severity": patch.get("severity", ""),
                        "original_clause": patch.get("original_clause", ""),
                        "patched_clause": "",
                        "change_summary": "",
                        "success": False,
                        "cancelled": True,
                        "error": "Cancelled by user",
                    }


            prompt = self.get_remediation_prompt(patch)
            try:
                response = await asyncio.to_thread(
                    self.llm.generate_json_response,
                    system_prompt,
                    prompt,
                    0.1,
                    self.llm.max_tokens,
                    [],
                    300.0,
                )
            except Exception as exc:
                logger.error("Remediation LLM call failed for chunk_id=%s: %s", patch.get("chunk_id", ""), exc)
                return {
                    "chunk_id": patch.get("chunk_id", ""),
                    "severity": patch.get("severity", ""),
                    "original_clause" : patch.get("original_clause", ""),
                    "patched_clause": "",
                    "change_summary": "",
                    "success": False,
                    "error": str(exc),
                }
            if is_cancelled() or (isinstance(response, dict) and response.get("status") == "cancelled"):
                logger.info("Remediation aborted mid-generation for chunk_id=%s", chunk_id)
                return {
                    "chunk_id": chunk_id,
                    "severity": patch.get("severity", ""),
                    "original_clause": patch.get("original_clause", ""),
                    "patched_clause": "",
                    "change_summary": "",
                    "success": False,
                    "cancelled": True,
                    "error": "Cancelled by user",
                }
            if not isinstance(response, dict):
                return {
                    "chunk_id": patch.get("chunk_id", ""),
                    "severity": patch.get("severity", ""),
                    "original_clause" : patch.get("original_clause", ""),
                    "patched_clause": "",
                    "change_summary": "",
                    "success": False,
                    "error": str(response),
                }

            patched_clause = response.get("patched_clause", "")
            change_summary = response.get("change_summary", "")
            if not patched_clause:
                return {
                    "chunk_id": patch.get("chunk_id", ""),
                    "severity": patch.get("severity", ""),
                    "original_clause" : patch.get("original_clause", ""),
                    "patched_clause": "",
                    "change_summary": "",
                    "success": False,
                    "error": "LLM returned no patched_clause",
                }

            return {
                "chunk_id": response.get("chunk_id", patch.get("chunk_id", "")),
                "severity": response.get("severity", patch.get("severity", "")),
                "original_clause" : response.get("original_clause", patch.get("original_clause", "")),
                "patched_clause": patched_clause,
                "change_summary": change_summary,
                "success": True,
            }

        if not valid_patches:
            return []

        return await asyncio.gather(*(remediate_one(patch) for patch in valid_patches))

    
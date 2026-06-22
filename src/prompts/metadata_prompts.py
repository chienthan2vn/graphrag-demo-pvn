METADATA_SYSTEM_PROMPT = """You are a metadata extractor. Output only valid JSON without markdown wrapping."""

METADATA_USER_PROMPT_TEMPLATE = """Based on the following document summary, extract the Domain (e.g., Economics, Computer Science, Cybersecurity) and Document Type (e.g., Research Paper, News Article, Blog Post). Note that a document can have multiple domains.

Document Summary:
{final_summary}

Respond ONLY with a valid JSON object matching this schema exactly:
{{
  "domain_name": list of strings ,
  "doc_type": string
}}"""
